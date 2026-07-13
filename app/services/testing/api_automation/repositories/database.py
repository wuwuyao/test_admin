from __future__ import annotations

import random
import time
from datetime import datetime
from typing import Any

from app.models.testing import (
    ApiDefinition,
    ApiPendingCaseBatch,
    ApiTestCase,
    ApiTestCaseResult,
    ApiTestEnvironment,
    ApiTestRun,
)
from app.schemas.api_testing import (
    ApiDefinitionCreate,
    ApiDefinitionUpdate,
    ApiTestCaseCreate,
    ApiTestCaseUpdate,
    BatchSaveApiCasesIn,
    ExecuteCasesIn,
    TestEnvironmentCreate,
    TestEnvironmentUpdate,
)
from app.services.testing.api_automation.env_utils import normalize_environment, resolve_runtime_environment
from app.services.testing.api_automation.executor_service import execute_api_case
from app.settings import settings


def _create_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}-{random.randint(100, 999)}"


def _dt(value: Any) -> str:
    if isinstance(value, datetime):
        return value.strftime(settings.DATETIME_FORMAT)
    return str(value or "")


def _env_to_dict(item: ApiTestEnvironment) -> dict[str, Any]:
    return normalize_environment(
        {
            "id": item.id,
            "name": item.name,
            "baseUrl": item.base_url,
            "variables": item.variables or {},
            "description": item.description,
            "baseUrlModules": item.base_url_modules or [],
            "variableRows": item.variable_rows or [],
            "createdAt": _dt(item.created_at),
            "updatedAt": _dt(item.updated_at),
        }
    )


def _definition_to_dict(item: ApiDefinition) -> dict[str, Any]:
    return {
        "id": item.id,
        "name": item.name,
        "description": item.description,
        "method": item.method,
        "path": item.path,
        "headers": item.headers or {},
        "parameters": item.parameters or [],
        "bodySchema": item.body_schema,
        "bodyType": item.body_type,
        "authType": item.auth_type,
        "authConfig": item.auth_config or {},
        "businessRules": item.business_rules,
        "createdBy": item.created_by,
        "createdAt": _dt(item.created_at),
        "updatedAt": _dt(item.updated_at),
    }


def _case_to_dict(item: ApiTestCase) -> dict[str, Any]:
    expected = item.expected or {}
    meta = expected.get("meta") if isinstance(expected, dict) else {}
    if not isinstance(meta, dict):
        meta = {}
    return {
        "id": item.id,
        "apiId": item.api_id,
        "caseName": item.case_name,
        "caseType": item.case_type,
        "priority": item.priority,
        "description": item.description,
        "testPoint": meta.get("testPoint") or "",
        "coverageTags": meta.get("coverageTags") or [],
        "enabled": item.enabled,
        "request": item.request or {},
        "expected": expected,
        "source": item.source,
        "createdAt": _dt(item.created_at),
        "updatedAt": _dt(item.updated_at),
    }


class DatabaseApiTestingRepository:
    async def list_environments(self) -> list[dict[str, Any]]:
        items = await ApiTestEnvironment.all().order_by("-updated_at")
        return [_env_to_dict(item) for item in items]

    async def create_environment(self, payload: TestEnvironmentCreate) -> dict[str, Any]:
        entity = normalize_environment(payload.model_dump(by_alias=True))
        item = await ApiTestEnvironment.create(
            id=_create_id("ENV"),
            name=entity.get("name") or "测试环境",
            base_url=entity.get("baseUrl") or "",
            variables=entity.get("variables") or {},
            description=entity.get("description") or "",
            base_url_modules=entity.get("baseUrlModules") or [],
            variable_rows=entity.get("variableRows") or [],
        )
        return _env_to_dict(item)

    async def update_environment(self, payload: TestEnvironmentUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        env_id = updates.pop("id")
        item = await ApiTestEnvironment.get_or_none(id=env_id)
        if not item:
            return None
        merged = normalize_environment({**_env_to_dict(item), **updates})
        item.name = merged.get("name") or item.name
        item.base_url = merged.get("baseUrl") or ""
        item.variables = merged.get("variables") or {}
        item.description = merged.get("description") or ""
        item.base_url_modules = merged.get("baseUrlModules") or []
        item.variable_rows = merged.get("variableRows") or []
        await item.save()
        return _env_to_dict(item)

    async def delete_environment(self, env_id: str) -> bool:
        return await ApiTestEnvironment.filter(id=env_id).delete() > 0

    async def list_definitions(self, *, keyword: str = "") -> list[dict[str, Any]]:
        items = await ApiDefinition.all().order_by("-updated_at")
        if keyword:
            items = [
                item
                for item in items
                if keyword in item.name or keyword in item.path
            ]
        return [_definition_to_dict(item) for item in items]

    async def get_definition(self, api_id: str) -> dict[str, Any] | None:
        item = await ApiDefinition.get_or_none(id=api_id)
        return _definition_to_dict(item) if item else None

    async def create_definition(self, payload: ApiDefinitionCreate, created_by: int | None = None) -> dict[str, Any]:
        data = payload.model_dump(by_alias=True)
        item = await ApiDefinition.create(
            id=_create_id("API"),
            name=data.get("name") or data.get("path") or "接口",
            description=data.get("description") or "",
            method=str(data.get("method") or "GET").upper(),
            path=data.get("path") or "/",
            headers=data.get("headers") or {},
            parameters=data.get("parameters") or [],
            body_schema=data.get("bodySchema"),
            body_type=data.get("bodyType") or "json",
            auth_type=data.get("authType") or "none",
            auth_config=data.get("authConfig") or {},
            business_rules=data.get("businessRules") or "",
            created_by=created_by,
        )
        return _definition_to_dict(item)

    async def update_definition(self, payload: ApiDefinitionUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        api_id = updates.pop("id")
        item = await ApiDefinition.get_or_none(id=api_id)
        if not item:
            return None
        field_map = {
            "bodySchema": "body_schema",
            "bodyType": "body_type",
            "authType": "auth_type",
            "authConfig": "auth_config",
            "businessRules": "business_rules",
        }
        for key, value in updates.items():
            attr = field_map.get(key, key)
            if hasattr(item, attr):
                setattr(item, attr, value)
        await item.save()
        return _definition_to_dict(item)

    async def delete_definition(self, api_id: str) -> bool:
        deleted = await ApiDefinition.filter(id=api_id).delete()
        if deleted:
            await ApiTestCase.filter(api_id=api_id).delete()
            await ApiPendingCaseBatch.filter(api_id=api_id).delete()
        return deleted > 0

    async def list_cases(self, *, api_id: str | None = None, keyword: str = "") -> list[dict[str, Any]]:
        qs = ApiTestCase.all()
        if api_id:
            qs = qs.filter(api_id=api_id)
        items = await qs.order_by("-updated_at")
        if keyword:
            items = [item for item in items if keyword in item.case_name]
        return [_case_to_dict(item) for item in items]

    async def get_case(self, case_id: str) -> dict[str, Any] | None:
        item = await ApiTestCase.get_or_none(id=case_id)
        return _case_to_dict(item) if item else None

    async def create_case(self, payload: ApiTestCaseCreate) -> dict[str, Any]:
        data = payload.model_dump(by_alias=True)
        item = await ApiTestCase.create(
            id=_create_id("ATC"),
            api_id=data["apiId"],
            case_name=data["caseName"],
            case_type=data.get("caseType") or "positive",
            priority=data.get("priority") or "P1",
            description=data.get("description") or "",
            enabled=data.get("enabled", True),
            request=data.get("request") or {},
            expected=data.get("expected") or {},
            source=data.get("source") or "manual",
        )
        return _case_to_dict(item)

    async def batch_save_cases(self, payload: BatchSaveApiCasesIn) -> list[dict[str, Any]]:
        from app.services.testing.api_automation.case_normalizer import normalize_case_for_save

        api_def = await self.get_definition(payload.api_id)
        default_method = str((api_def or {}).get("method") or "GET")
        default_path = str((api_def or {}).get("path") or "/")
        saved: list[dict[str, Any]] = []
        for raw in payload.cases:
            if not isinstance(raw, dict):
                continue
            data = normalize_case_for_save(raw, api_id=payload.api_id, default_method=default_method, default_path=default_path)
            create = ApiTestCaseCreate.model_validate(data)
            saved.append(await self.create_case(create))
        return saved

    async def update_case(self, payload: ApiTestCaseUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        case_id = updates.pop("id")
        item = await ApiTestCase.get_or_none(id=case_id)
        if not item:
            return None
        field_map = {"apiId": "api_id", "caseName": "case_name", "caseType": "case_type"}
        for key, value in updates.items():
            attr = field_map.get(key, key)
            if hasattr(item, attr):
                setattr(item, attr, value)
        await item.save()
        return _case_to_dict(item)

    async def delete_case(self, case_id: str) -> bool:
        return await ApiTestCase.filter(id=case_id).delete() > 0

    async def list_runs(self, *, api_id: str | None = None) -> list[dict[str, Any]]:
        qs = ApiTestRun.all()
        if api_id:
            qs = qs.filter(api_id=api_id)
        items = await qs.order_by("-started_at")
        return [self._run_to_dict(item) for item in items]

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        item = await ApiTestRun.get_or_none(id=run_id)
        if not item:
            return None
        data = self._run_to_dict(item)
        data["caseResults"] = await self._load_case_results(item.id)
        return data

    async def execute_cases(self, payload: ExecuteCasesIn) -> dict[str, Any]:
        raw_env = await self.get_environment(payload.environment_id)
        if not raw_env:
            raise ValueError("测试环境不存在")
        env = resolve_runtime_environment(raw_env)
        case_items = await ApiTestCase.filter(id__in=payload.case_ids, enabled=True)
        if not case_items:
            raise ValueError("未找到可执行的用例")
        cases = [_case_to_dict(item) for item in case_items]
        api_id = payload.api_id or cases[0].get("apiId")
        api_def = await self.get_definition(api_id) if api_id else None

        started = datetime.now()
        case_results: list[dict[str, Any]] = []
        for case in cases:
            result = await execute_api_case(case=case, environment=env, api_definition=api_def)
            result["id"] = _create_id("CR")
            case_results.append(result)
        passed = sum(1 for item in case_results if item.get("passed"))
        total = len(case_results)
        run = await ApiTestRun.create(
            id=_create_id("RUN"),
            api_id=api_id,
            api_name=(api_def or {}).get("name"),
            environment_id=env["id"],
            environment_name=env.get("name"),
            total=total,
            passed=passed,
            failed=total - passed,
            pass_rate=round((passed / total) * 100, 2) if total else 0,
            started_at=started,
            finished_at=datetime.now(),
        )
        for result in case_results:
            await ApiTestCaseResult.create(
                id=result["id"],
                run_id=run.id,
                case_id=result.get("caseId"),
                case_name=result.get("caseName"),
                passed=bool(result.get("passed")),
                duration_ms=result.get("durationMs") or 0,
                error_message=result.get("errorMessage"),
                request_snapshot=result.get("requestSnapshot") or {},
                response_snapshot=result.get("responseSnapshot") or {},
                assertion_results=result.get("assertionResults") or [],
            )
        data = self._run_to_dict(run)
        data["caseResults"] = await self._load_case_results(run.id)
        return data

    async def get_environment(self, env_id: str) -> dict[str, Any] | None:
        item = await ApiTestEnvironment.get_or_none(id=env_id)
        return _env_to_dict(item) if item else None

    async def save_pending_case_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        batch_id = payload.get("batchId") or _create_id("APIBATCH")
        cases = payload.get("cases") or []
        await ApiPendingCaseBatch.filter(id=batch_id).delete()
        item = await ApiPendingCaseBatch.create(
            id=batch_id,
            task_id=payload.get("taskId") or "",
            api_id=payload.get("apiId"),
            api_name=payload.get("apiName") or "",
            cases=cases,
            case_count=payload.get("caseCount") or len(cases),
        )
        return self._pending_to_dict(item)

    async def list_pending_case_batches(self, *, api_id: str | None = None) -> list[dict[str, Any]]:
        qs = ApiPendingCaseBatch.all()
        if api_id:
            qs = qs.filter(api_id=api_id)
        items = await qs.order_by("-created_at")
        return [self._pending_to_dict(item) for item in items]

    async def delete_pending_case_batch(self, batch_id: str) -> bool:
        return await ApiPendingCaseBatch.filter(id=batch_id).delete() > 0

    async def prune_pending_case_batch(self, batch_id: str, adopted_cases: list[dict[str, Any]]) -> dict[str, Any] | None:
        item = await ApiPendingCaseBatch.get_or_none(id=batch_id)
        if not item:
            return None
        adopted_ids = {case.get("id") for case in adopted_cases if case.get("id")}
        adopted_keys = {case.get("_key") for case in adopted_cases if case.get("_key")}
        item.cases = [
            case
            for case in (item.cases or [])
            if not (case.get("id") in adopted_ids or case.get("_key") in adopted_keys)
        ]
        item.case_count = len(item.cases)
        if not item.cases:
            await item.delete()
            return None
        await item.save()
        return self._pending_to_dict(item)

    def _run_to_dict(self, item: ApiTestRun) -> dict[str, Any]:
        return {
            "id": item.id,
            "apiId": item.api_id,
            "apiName": item.api_name,
            "environmentId": item.environment_id,
            "environmentName": item.environment_name,
            "total": item.total,
            "passed": item.passed,
            "failed": item.failed,
            "passRate": item.pass_rate,
            "startedAt": _dt(item.started_at),
            "finishedAt": _dt(item.finished_at),
        }

    async def _load_case_results(self, run_id: str) -> list[dict[str, Any]]:
        items = await ApiTestCaseResult.filter(run_id=run_id)
        return [
            {
                "id": item.id,
                "caseId": item.case_id,
                "caseName": item.case_name,
                "passed": item.passed,
                "durationMs": item.duration_ms,
                "errorMessage": item.error_message,
                "requestSnapshot": item.request_snapshot or {},
                "responseSnapshot": item.response_snapshot or {},
                "assertionResults": item.assertion_results or [],
            }
            for item in items
        ]

    @staticmethod
    def _pending_to_dict(item: ApiPendingCaseBatch) -> dict[str, Any]:
        return {
            "id": item.id,
            "batchId": item.id,
            "taskId": item.task_id,
            "apiId": item.api_id,
            "apiName": item.api_name,
            "cases": item.cases or [],
            "caseCount": item.case_count,
            "createdAt": _dt(item.created_at),
        }
