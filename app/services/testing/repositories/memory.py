"""内存仓储：开发期与前端 localStorage 语义一致，后期由 database 仓储替换。"""

from __future__ import annotations

import random
import time
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from app.schemas.testing_platform import (
    AdoptCasesIn,
    ExecutionFeedbackIn,
    RequirementCreate,
    RequirementUpdate,
    ReviewCaseIn,
    TestCaseUpdate,
)
from app.services.testing.repositories.base import TestingPlatformRepository


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


def _create_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}-{random.randint(100, 999)}"


def _seed_store() -> dict[str, list[dict[str, Any]]]:
    created_at = _now_iso()
    requirement_id = _create_id("REQ")
    case_id = _create_id("TC")
    return {
        "requirements": [
            {
                "id": requirement_id,
                "title": "登录支持双因子认证",
                "module": "认证模块",
                "sourceType": "text",
                "content": "用户登录需要支持账号密码 + 验证码，连续失败5次需触发风控拦截。",
                "businessRules": "验证码5分钟有效；连续失败5次锁定30分钟。",
                "riskPoints": "验证码重放；并发登录；权限绕过。",
                "functionPoints": "",
                "status": "parsed",
                "promptTemplateId": "template-default-v1",
                "createdAt": created_at,
                "updatedAt": created_at,
            }
        ],
        "cases": [
            {
                "id": case_id,
                "batchId": _create_id("BATCH"),
                "requirementId": requirement_id,
                "title": "登录成功应返回token",
                "precondition": "用户账号可用且未锁定",
                "steps": "1. 输入正确账号密码与验证码\n2. 点击登录",
                "expectedResult": "返回token并跳转首页",
                "type": "functional",
                "caseLevel": "P1",
                "reviewStatus": "pending",
                "qualityScore": 85,
                "testResult": None,
                "source": "ai",
                "createdAt": created_at,
                "updatedAt": created_at,
            }
        ],
        "review_records": [],
        "feedback_items": [],
        "execution_records": [
            {
                "id": _create_id("EXEC"),
                "caseId": case_id,
                "requirementId": requirement_id,
                "result": "passed",
                "category": "step_error",
                "remark": "初始样例数据",
                "createdAt": created_at,
            }
        ],
    }


class MemoryTestingPlatformRepository(TestingPlatformRepository):
    _store: dict[str, list[dict[str, Any]]] | None = None

    @classmethod
    def _get_store(cls) -> dict[str, list[dict[str, Any]]]:
        if cls._store is None:
            cls._store = _seed_store()
        return cls._store

    async def list_requirements(self, *, keyword: str = "", status: str | None = None) -> list[dict[str, Any]]:
        store = self._get_store()
        items = []
        for item in store["requirements"]:
            hit_keyword = (
                not keyword
                or keyword in item.get("title", "")
                or keyword in item.get("module", "")
                or keyword in item.get("content", "")
            )
            hit_status = not status or item.get("status") == status
            if hit_keyword and hit_status:
                items.append(deepcopy(item))
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items

    async def get_requirement(self, requirement_id: str) -> dict[str, Any] | None:
        store = self._get_store()
        for item in store["requirements"]:
            if item["id"] == requirement_id:
                return deepcopy(item)
        return None

    async def create_requirement(self, payload: RequirementCreate) -> dict[str, Any]:
        store = self._get_store()
        timestamp = _now_iso()
        entity = payload.model_dump(by_alias=True)
        entity.update(
            {
                "id": _create_id("REQ"),
                "status": entity.get("status") or "draft",
                "createdAt": timestamp,
                "updatedAt": timestamp,
            }
        )
        store["requirements"].append(entity)
        return deepcopy(entity)

    async def update_requirement(self, payload: RequirementUpdate) -> dict[str, Any] | None:
        store = self._get_store()
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        req_id = updates.pop("id")
        for idx, item in enumerate(store["requirements"]):
            if item["id"] != req_id:
                continue
            item.update(updates)
            item["updatedAt"] = _now_iso()
            return deepcopy(item)
        return None

    async def delete_requirement(self, requirement_id: str) -> bool:
        store = self._get_store()
        before = len(store["requirements"])
        store["requirements"] = [item for item in store["requirements"] if item["id"] != requirement_id]
        return len(store["requirements"]) < before

    async def list_cases(
        self,
        *,
        keyword: str = "",
        review_status: str | None = None,
        requirement_id: str | None = None,
    ) -> list[dict[str, Any]]:
        store = self._get_store()
        items = []
        for item in store["cases"]:
            hit_keyword = not keyword or keyword in item.get("title", "")
            hit_status = not review_status or item.get("reviewStatus") == review_status
            hit_req = not requirement_id or item.get("requirementId") == requirement_id
            if hit_keyword and hit_status and hit_req:
                items.append(deepcopy(item))
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items

    async def adopt_cases(self, payload: AdoptCasesIn) -> list[dict[str, Any]]:
        store = self._get_store()
        if not payload.cases:
            return []
        timestamp = _now_iso()
        batch_id = _create_id("BATCH")
        normalized: list[dict[str, Any]] = []
        for index, raw in enumerate(payload.cases):
            item = dict(raw)
            entity = {
                "id": item.get("id") or _create_id("TC"),
                "batchId": item.get("batchId") or batch_id,
                "requirementId": item.get("requirementId") or payload.requirement_id,
                "title": item.get("title") or f"未命名用例-{index + 1}",
                "precondition": item.get("precondition") or "",
                "steps": item.get("steps") or "",
                "expectedResult": item.get("expectedResult") or "",
                "type": item.get("type") or "functional",
                "caseLevel": item.get("caseLevel") or "P1",
                "reviewStatus": item.get("reviewStatus") or "pending",
                "qualityScore": item.get("qualityScore", 80),
                "testResult": item.get("testResult"),
                "source": item.get("source") or "ai",
                "createdAt": timestamp,
                "updatedAt": timestamp,
            }
            normalized.append(entity)

        if payload.dedup:
            existing_titles = {c.get("title") for c in store["cases"]}
            normalized = [c for c in normalized if c["title"] not in existing_titles]
        store["cases"].extend(normalized)
        return deepcopy(normalized)

    async def update_case(self, payload: TestCaseUpdate) -> dict[str, Any] | None:
        store = self._get_store()
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        case_id = updates.pop("id")
        for item in store["cases"]:
            if item["id"] != case_id:
                continue
            item.update(updates)
            item["updatedAt"] = _now_iso()
            return deepcopy(item)
        return None

    async def delete_case(self, case_id: str) -> bool:
        store = self._get_store()
        before = len(store["cases"])
        store["cases"] = [item for item in store["cases"] if item["id"] != case_id]
        return len(store["cases"]) < before

    async def review_case(self, payload: ReviewCaseIn) -> dict[str, Any] | None:
        store = self._get_store()
        for item in store["cases"]:
            if item["id"] != payload.case_id:
                continue
            item["reviewStatus"] = payload.status
            item["updatedAt"] = _now_iso()
            store["review_records"].append(
                {
                    "id": _create_id("RVW"),
                    "caseId": payload.case_id,
                    "status": payload.status,
                    "reviewer": payload.reviewer,
                    "comment": payload.comment,
                    "createdAt": _now_iso(),
                }
            )
            return deepcopy(item)
        return None

    async def list_review_records(self, case_id: str) -> list[dict[str, Any]]:
        store = self._get_store()
        return [deepcopy(item) for item in store["review_records"] if item.get("caseId") == case_id]

    async def save_feedback(self, payload: ExecutionFeedbackIn) -> dict[str, Any]:
        store = self._get_store()
        timestamp = _now_iso()
        item = payload.model_dump(by_alias=True)
        item.update({"id": _create_id("FB"), "createdAt": timestamp})
        store["feedback_items"].append(item)
        store["execution_records"].append(
            {
                "id": _create_id("EXEC"),
                "caseId": payload.case_id,
                "requirementId": payload.requirement_id,
                "result": payload.result,
                "category": payload.category,
                "remark": payload.remark,
                "createdAt": timestamp,
            }
        )
        return deepcopy(item)

    async def list_feedback(self, *, requirement_id: str | None = None) -> list[dict[str, Any]]:
        store = self._get_store()
        items = store["feedback_items"]
        if requirement_id:
            items = [item for item in items if item.get("requirementId") == requirement_id]
        result = [deepcopy(item) for item in items]
        result.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
        return result

    async def traceability(self) -> list[dict[str, Any]]:
        store = self._get_store()
        rows = []
        for req in store["requirements"]:
            cases = [c for c in store["cases"] if c.get("requirementId") == req["id"]]
            reviewed = [c for c in cases if c.get("reviewStatus") != "pending"]
            feedbacks = [f for f in store["feedback_items"] if f.get("requirementId") == req["id"]]
            rows.append(
                {
                    "requirementId": req["id"],
                    "requirementTitle": req.get("title", ""),
                    "requirementStatus": req.get("status", "draft"),
                    "caseCount": len(cases),
                    "reviewedCount": len(reviewed),
                    "feedbackCount": len(feedbacks),
                    "latestUpdatedAt": req.get("updatedAt", ""),
                }
            )
        return rows
