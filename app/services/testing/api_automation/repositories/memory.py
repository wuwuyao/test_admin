"""API 自动化测试内存仓储。"""

from __future__ import annotations

import random
import time
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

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


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S")


def _create_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}-{random.randint(100, 999)}"


def _seed() -> dict[str, list[dict[str, Any]]]:
    ts = _now_iso()
    env_id = _create_id("ENV")
    api_id = _create_id("API")
    return {
        "environments": [
            normalize_environment(
                {
                    "id": env_id,
                    "name": "测试环境",
                    "description": "默认开发环境",
                    "baseUrl": "http://127.0.0.1:10000",
                    "variableRows": [{"name": "token", "value": ""}],
                    "createdAt": ts,
                    "updatedAt": ts,
                }
            )
        ],
        "definitions": [
            {
                "id": api_id,
                "name": "获取当前用户信息",
                "description": "登录后获取 userinfo",
                "method": "GET",
                "path": "/api/v1/base/userinfo",
                "headers": {"Content-Type": "application/json"},
                "parameters": [],
                "bodySchema": None,
                "authType": "bearer",
                "authConfig": {"token": "{{token}}"},
                "businessRules": "需携带有效 token；返回 code=200 表示成功",
                "createdBy": None,
                "createdAt": ts,
                "updatedAt": ts,
            }
        ],
        "cases": [],
        "runs": [],
    }


class MemoryApiTestingRepository:
    _store: dict[str, list[dict[str, Any]]] | None = None

    @classmethod
    def _get(cls) -> dict[str, list[dict[str, Any]]]:
        if cls._store is None:
            cls._store = _seed()
        return cls._store

    # --- environments ---
    async def list_environments(self) -> list[dict[str, Any]]:
        seen: set[str] = set()
        items: list[dict[str, Any]] = []
        for raw in self._get()["environments"]:
            env_id = raw.get("id")
            if not env_id or env_id in seen:
                continue
            seen.add(env_id)
            items.append(deepcopy(normalize_environment(raw)))
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items

    async def create_environment(self, payload: TestEnvironmentCreate) -> dict[str, Any]:
        ts = _now_iso()
        entity = normalize_environment(payload.model_dump(by_alias=True))
        entity.update({"id": _create_id("ENV"), "createdAt": ts, "updatedAt": ts})
        self._get()["environments"].append(entity)
        return deepcopy(entity)

    async def update_environment(self, payload: TestEnvironmentUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        env_id = updates.pop("id")
        for item in self._get()["environments"]:
            if item["id"] == env_id:
                merged = normalize_environment({**item, **updates})
                item.clear()
                item.update(merged)
                item["updatedAt"] = _now_iso()
                return deepcopy(item)
        return None

    async def delete_environment(self, env_id: str) -> bool:
        store = self._get()["environments"]
        before = len(store)
        self._get()["environments"] = [x for x in store if x["id"] != env_id]
        return len(self._get()["environments"]) < before

    # --- definitions ---
    async def list_definitions(self, *, keyword: str = "") -> list[dict[str, Any]]:
        items = []
        for item in self._get()["definitions"]:
            if keyword and keyword not in (item.get("name") or "") and keyword not in (item.get("path") or ""):
                continue
            items.append(deepcopy(item))
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items

    async def get_definition(self, api_id: str) -> dict[str, Any] | None:
        for item in self._get()["definitions"]:
            if item["id"] == api_id:
                return deepcopy(item)
        return None

    async def create_definition(self, payload: ApiDefinitionCreate, created_by: int | None = None) -> dict[str, Any]:
        ts = _now_iso()
        entity = payload.model_dump(by_alias=True)
        entity.update({"id": _create_id("API"), "createdBy": created_by, "createdAt": ts, "updatedAt": ts})
        self._get()["definitions"].append(entity)
        return deepcopy(entity)

    async def update_definition(self, payload: ApiDefinitionUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        api_id = updates.pop("id")
        for item in self._get()["definitions"]:
            if item["id"] == api_id:
                item.update(updates)
                item["updatedAt"] = _now_iso()
                return deepcopy(item)
        return None

    async def delete_definition(self, api_id: str) -> bool:
        store = self._get()
        before = len(store["definitions"])
        store["definitions"] = [x for x in store["definitions"] if x["id"] != api_id]
        store["cases"] = [x for x in store["cases"] if x.get("apiId") != api_id]
        return len(store["definitions"]) < before

    # --- cases ---
    async def list_cases(self, *, api_id: str | None = None, keyword: str = "") -> list[dict[str, Any]]:
        items = []
        for item in self._get()["cases"]:
            if api_id and item.get("apiId") != api_id:
                continue
            if keyword and keyword not in (item.get("caseName") or ""):
                continue
            items.append(deepcopy(item))
        items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
        return items

    async def get_case(self, case_id: str) -> dict[str, Any] | None:
        for item in self._get()["cases"]:
            if item["id"] == case_id:
                return deepcopy(item)
        return None

    async def create_case(self, payload: ApiTestCaseCreate) -> dict[str, Any]:
        ts = _now_iso()
        entity = payload.model_dump(by_alias=True)
        entity.update({"id": _create_id("ATC"), "createdAt": ts, "updatedAt": ts})
        self._get()["cases"].append(entity)
        return deepcopy(entity)

    async def batch_save_cases(self, payload: BatchSaveApiCasesIn) -> list[dict[str, Any]]:
        from app.services.testing.api_automation.case_normalizer import normalize_case_for_save

        api_def = await self.get_definition(payload.api_id)
        default_method = str((api_def or {}).get("method") or "GET")
        default_path = str((api_def or {}).get("path") or "/")
        saved: list[dict[str, Any]] = []
        for raw in payload.cases:
            if not isinstance(raw, dict):
                continue
            data = normalize_case_for_save(
                raw,
                api_id=payload.api_id,
                default_method=default_method,
                default_path=default_path,
            )
            create = ApiTestCaseCreate.model_validate(data)
            saved.append(await self.create_case(create))
        return saved

    async def update_case(self, payload: ApiTestCaseUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=True, exclude_none=True)
        case_id = updates.pop("id")
        for item in self._get()["cases"]:
            if item["id"] == case_id:
                if "request" in updates and isinstance(updates["request"], dict):
                    item["request"] = updates.pop("request")
                if "expected" in updates and isinstance(updates["expected"], dict):
                    item["expected"] = updates.pop("expected")
                item.update(updates)
                item["updatedAt"] = _now_iso()
                return deepcopy(item)
        return None

    async def delete_case(self, case_id: str) -> bool:
        store = self._get()["cases"]
        before = len(store)
        self._get()["cases"] = [x for x in store if x["id"] != case_id]
        return len(self._get()["cases"]) < before

    # --- runs ---
    async def list_runs(self, *, api_id: str | None = None) -> list[dict[str, Any]]:
        items = []
        for item in self._get()["runs"]:
            if api_id and item.get("apiId") != api_id:
                continue
            brief = deepcopy(item)
            brief.pop("caseResults", None)
            items.append(brief)
        items.sort(key=lambda x: x.get("startedAt", ""), reverse=True)
        return items

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        for item in self._get()["runs"]:
            if item["id"] == run_id:
                return deepcopy(item)
        return None

    async def execute_cases(self, payload: ExecuteCasesIn) -> dict[str, Any]:
        store = self._get()
        raw_env = next((x for x in store["environments"] if x["id"] == payload.environment_id), None)
        if not raw_env:
            raise ValueError("测试环境不存在")
        env = resolve_runtime_environment(raw_env)

        cases = [x for x in store["cases"] if x["id"] in payload.case_ids and x.get("enabled", True)]
        if not cases:
            raise ValueError("未找到可执行的用例")

        api_id = payload.api_id or cases[0].get("apiId")
        api_def = await self.get_definition(api_id) if api_id else None

        started = _now_iso()
        case_results: list[dict[str, Any]] = []
        for case in cases:
            result = await execute_api_case(case=case, environment=env, api_definition=api_def)
            result["id"] = _create_id("CR")
            case_results.append(result)

        passed = sum(1 for r in case_results if r.get("passed"))
        total = len(case_results)
        run = {
            "id": _create_id("RUN"),
            "apiId": api_id,
            "apiName": (api_def or {}).get("name"),
            "environmentId": env["id"],
            "environmentName": env.get("name"),
            "total": total,
            "passed": passed,
            "failed": total - passed,
            "passRate": round((passed / total) * 100, 2) if total else 0,
            "startedAt": started,
            "finishedAt": _now_iso(),
            "caseResults": case_results,
        }
        store["runs"].append(run)
        return deepcopy(run)
