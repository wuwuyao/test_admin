from __future__ import annotations

import asyncio
import csv
import io
import time
import uuid
from datetime import datetime
from typing import Any

import httpx
from tortoise.expressions import Q

from app.models.testing import TestAccountRegisterResult, TestAccountRegisterTask
from app.schemas.account_factory import AccountPreviewIn, AccountRegisterTaskCreate


def _new_id(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:24]}"


def _build_email(prefix: str, domain: str, number: int, width: int) -> str:
    return f"{prefix}{str(number).zfill(max(1, width))}@{domain}"


def _extract_value(payload: Any, *keys: str) -> str:
    if isinstance(payload, dict):
        normalized_keys = {key.lower(): key for key in keys}
        for key, value in payload.items():
            if key.lower() in normalized_keys and value is not None and value != "":
                return str(value)
        for value in payload.values():
            found = _extract_value(value, *keys)
            if found:
                return found
    if isinstance(payload, list):
        for item in payload:
            found = _extract_value(item, *keys)
            if found:
                return found
    return ""


def _format_dt(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else ""


def _response_payload(resp: httpx.Response) -> dict[str, Any] | str:
    try:
        return resp.json()
    except ValueError:
        return resp.text[:2000]


class AccountFactoryService:
    def preview_accounts(self, req: AccountPreviewIn, limit: int = 10) -> list[str]:
        count = min(req.batch_size, max(1, limit))
        return [
            _build_email(req.email_prefix, req.email_domain, req.start_number + index, req.number_width)
            for index in range(count)
        ]

    async def create_task(self, req: AccountRegisterTaskCreate, created_by: int | None = None) -> dict[str, Any]:
        task = await TestAccountRegisterTask.create(
            id=_new_id("ART"),
            name=req.name or f"{req.email_prefix}-{req.batch_size}",
            env=req.env,
            base_url=req.base_url.rstrip("/"),
            register_path=req.register_path if req.register_path.startswith("/") else f"/{req.register_path}",
            email_prefix=req.email_prefix,
            email_domain=req.email_domain,
            start_number=req.start_number,
            number_width=req.number_width,
            batch_size=req.batch_size,
            concurrency=req.concurrency,
            default_password=req.default_password,
            simulate=req.simulate,
            status="pending",
            total_count=req.batch_size,
            created_by=created_by,
        )
        asyncio.create_task(self.run_task(task.id))
        return await self.get_task(task.id)

    async def list_tasks(self, *, keyword: str = "", status: str = "", env: str = "", page: int = 1, page_size: int = 20):
        query = TestAccountRegisterTask.all()
        if keyword:
            query = query.filter(Q(name__icontains=keyword) | Q(email_prefix__icontains=keyword))
        if status:
            query = query.filter(status=status)
        if env:
            query = query.filter(env=env)
        total = await query.count()
        rows = await query.order_by("-created_at").offset((page - 1) * page_size).limit(page_size)
        return [self.serialize_task(row) for row in rows], total

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        task = await TestAccountRegisterTask.filter(id=task_id).first()
        if not task:
            return None
        data = self.serialize_task(task)
        return data

    async def list_results(self, task_id: str, *, status: str = "") -> list[dict[str, Any]]:
        query = TestAccountRegisterResult.filter(task_id=task_id)
        if status:
            query = query.filter(status=status)
        rows = await query.order_by("created_at")
        return [self.serialize_result(row) for row in rows]

    async def cancel_task(self, task_id: str) -> bool:
        task = await TestAccountRegisterTask.filter(id=task_id).first()
        if not task:
            return False
        if task.status in ("success", "failed", "cancelled"):
            return True
        task.status = "cancelled"
        task.finished_at = datetime.now()
        await task.save(update_fields=["status", "finished_at", "updated_at"])
        return True

    async def run_task(self, task_id: str) -> None:
        task = await TestAccountRegisterTask.filter(id=task_id).first()
        if not task:
            return
        if not task.simulate and not task.base_url:
            task.status = "failed"
            task.error_message = "真实注册模式必须填写 baseUrl"
            task.finished_at = datetime.now()
            await task.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
            return

        task.status = "running"
        task.started_at = datetime.now()
        await task.save(update_fields=["status", "started_at", "updated_at"])

        semaphore = asyncio.Semaphore(max(1, min(task.concurrency, task.batch_size)))
        counters = {"success": 0, "failed": 0}

        async def one(index: int) -> None:
            current = await TestAccountRegisterTask.filter(id=task_id).first()
            if current and current.status == "cancelled":
                return
            async with semaphore:
                email = _build_email(task.email_prefix, task.email_domain, task.start_number + index, task.number_width)
                result = await self._register_one(task, email)
                if result["status"] == "success":
                    counters["success"] += 1
                else:
                    counters["failed"] += 1
                await TestAccountRegisterResult.create(**result)
                await TestAccountRegisterTask.filter(id=task_id).update(
                    success_count=counters["success"],
                    failed_count=counters["failed"],
                    updated_at=datetime.now(),
                )

        try:
            await asyncio.gather(*(one(index) for index in range(task.batch_size)))
            latest = await TestAccountRegisterTask.get(id=task_id)
            if latest.status != "cancelled":
                if counters["failed"] == 0:
                    latest.status = "success"
                elif counters["success"] == 0:
                    latest.status = "failed"
                else:
                    latest.status = "partial_success"
                latest.finished_at = datetime.now()
                await latest.save(update_fields=["status", "finished_at", "updated_at"])
        except Exception as exc:  # noqa: BLE001
            await TestAccountRegisterTask.filter(id=task_id).update(
                status="failed",
                error_message=str(exc),
                finished_at=datetime.now(),
                updated_at=datetime.now(),
            )

    async def _register_one(self, task: TestAccountRegisterTask, email: str) -> dict[str, Any]:
        payload = {
            "username": email,
            "email": email,
            "password": task.default_password,
            "langcode": "zh_CN",
            "code": "9e29b3befb7ff63e5c6ee0361d584540",
            "country": "中国",
        }
        base = {
            "id": _new_id("ARR"),
            "task_id": task.id,
            "email": email,
            "password": task.default_password,
            "env": task.env,
            "request_payload": payload,
        }
        if task.simulate:
            await asyncio.sleep(0.05)
            fake_uid = str(int(time.time() * 1000))[-8:] + str(abs(hash(email)) % 1000).zfill(3)
            return {
                **base,
                "uid": fake_uid,
                "token": f"mock-token-{fake_uid}",
                "status": "success",
                "response_body": {"code": 0, "success": True, "data": {"uid": fake_uid, "token": f"mock-token-{fake_uid}"}},
                "registered_at": datetime.now(),
            }
        try:
            response_data = await asyncio.to_thread(self._call_register_api, task, payload)
            code = response_data.get("code") if isinstance(response_data, dict) else None
            ok = bool(isinstance(response_data, dict) and (code in (0, 200) or response_data.get("success") is True))
            if not ok:
                message = ""
                if isinstance(response_data, dict):
                    message = str(response_data.get("message") or response_data.get("msg") or f"code={code}")
                return {**base, "status": "failed", "error_message": message, "response_body": response_data}
            uid = _extract_value(response_data, "uid", "uId", "userId", "user_id", "memberId", "id")
            token = _extract_value(response_data, "token", "accessToken", "access_token", "authToken", "authorization")
            if not token:
                return {
                    **base,
                    "status": "failed",
                    "uid": uid,
                    "error_message": "注册成功但未从响应中解析到 token",
                    "response_body": response_data,
                }
            return {
                **base,
                "status": "success",
                "uid": uid,
                "token": token,
                "response_body": response_data,
                "registered_at": datetime.now(),
            }
        except Exception as exc:  # noqa: BLE001
            return {**base, "status": "failed", "error_message": str(exc)}

    def _call_register_api(self, task: TestAccountRegisterTask, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{task.base_url.rstrip('/')}{task.register_path}"
        headers = {
            "hc-platform": "web",
            "platform": "pc",
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/plain, */*",
            "Origin": task.base_url,
            "Referer": f"{task.base_url}/",
        }
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.post(url, data=payload, headers=headers)
            payload_data = _response_payload(resp)
            if resp.is_error:
                raise RuntimeError(f"HTTP {resp.status_code}: {payload_data}")
            return payload_data if isinstance(payload_data, dict) else {"raw": payload_data}

    async def export_csv(self, task_id: str) -> str:
        rows = await TestAccountRegisterResult.filter(task_id=task_id).order_by("created_at")
        output = io.StringIO()
        fieldnames = ["email", "uid", "token", "password", "env", "status", "error_message", "registered_at"]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                "email": row.email,
                "uid": row.uid,
                "token": row.token,
                "password": row.password,
                "env": row.env,
                "status": row.status,
                "error_message": row.error_message,
                "registered_at": row.registered_at.strftime("%Y-%m-%d %H:%M:%S") if row.registered_at else "",
            })
        return "\ufeff" + output.getvalue()

    def serialize_task(self, row: TestAccountRegisterTask) -> dict[str, Any]:
        return {
            "id": row.id,
            "name": row.name,
            "env": row.env,
            "baseUrl": row.base_url,
            "registerPath": row.register_path,
            "emailPrefix": row.email_prefix,
            "emailDomain": row.email_domain,
            "startNumber": row.start_number,
            "numberWidth": row.number_width,
            "batchSize": row.batch_size,
            "concurrency": row.concurrency,
            "simulate": row.simulate,
            "status": row.status,
            "totalCount": row.total_count,
            "successCount": row.success_count,
            "failedCount": row.failed_count,
            "errorMessage": row.error_message,
            "createdAt": _format_dt(row.created_at),
            "startedAt": _format_dt(row.started_at),
            "finishedAt": _format_dt(row.finished_at),
        }

    def serialize_result(self, row: TestAccountRegisterResult) -> dict[str, Any]:
        return {
            "id": row.id,
            "taskId": row.task_id,
            "email": row.email,
            "password": row.password,
            "uid": row.uid,
            "token": row.token,
            "env": row.env,
            "status": row.status,
            "errorMessage": row.error_message,
            "responseBody": row.response_body,
            "registeredAt": _format_dt(row.registered_at),
            "createdAt": _format_dt(row.created_at),
        }


account_factory_service = AccountFactoryService()
