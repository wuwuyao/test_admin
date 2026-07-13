from typing import Any

from app.schemas.api_testing import (
    ApiDefinitionCreate,
    ApiDefinitionUpdate,
    ApiTestCaseCreate,
    ApiTestCaseUpdate,
    BatchSaveApiCasesIn,
    ExecuteCasesIn,
    GenerateApiCasesIn,
    TestEnvironmentCreate,
    TestEnvironmentUpdate,
    ValidateDefinitionIn,
)
from app.services.testing.api_automation.env_utils import resolve_runtime_environment
from app.services.testing.api_automation.executor_service import debug_api_definition
from app.services.testing.api_automation.llm_api_case_service import api_case_llm_service
from app.services.testing.api_automation.repositories.factory import get_api_testing_repository


class ApiTestingService:
    def __init__(self) -> None:
        self._repo = get_api_testing_repository()

    async def list_environments(self) -> list[dict[str, Any]]:
        return await self._repo.list_environments()

    async def create_environment(self, payload: TestEnvironmentCreate) -> dict[str, Any]:
        return await self._repo.create_environment(payload)

    async def update_environment(self, payload: TestEnvironmentUpdate) -> dict[str, Any] | None:
        return await self._repo.update_environment(payload)

    async def delete_environment(self, env_id: str) -> bool:
        return await self._repo.delete_environment(env_id)

    async def list_definitions(self, *, keyword: str = "") -> list[dict[str, Any]]:
        return await self._repo.list_definitions(keyword=keyword)

    async def get_definition(self, api_id: str) -> dict[str, Any] | None:
        return await self._repo.get_definition(api_id)

    async def create_definition(self, payload: ApiDefinitionCreate, created_by: int | None = None) -> dict[str, Any]:
        return await self._repo.create_definition(payload, created_by=created_by)

    async def update_definition(self, payload: ApiDefinitionUpdate) -> dict[str, Any] | None:
        return await self._repo.update_definition(payload)

    async def delete_definition(self, api_id: str) -> bool:
        return await self._repo.delete_definition(api_id)

    async def validate_definition(self, payload: ValidateDefinitionIn) -> dict[str, Any]:
        envs = await self._repo.list_environments()
        raw_env = next((item for item in envs if item.get("id") == payload.environment_id), None)
        if not raw_env:
            raise ValueError("测试环境不存在")
        environment = resolve_runtime_environment(raw_env)
        definition = payload.definition or {}
        if not definition.get("path"):
            raise ValueError("接口 Path 不能为空")
        return await debug_api_definition(api_definition=definition, environment=environment)

    async def list_cases(self, *, api_id: str | None = None, keyword: str = "") -> list[dict[str, Any]]:
        return await self._repo.list_cases(api_id=api_id, keyword=keyword)

    async def get_case(self, case_id: str) -> dict[str, Any] | None:
        return await self._repo.get_case(case_id)

    async def create_case(self, payload: ApiTestCaseCreate) -> dict[str, Any]:
        return await self._repo.create_case(payload)

    async def batch_save_cases(self, payload: BatchSaveApiCasesIn) -> list[dict[str, Any]]:
        return await self._repo.batch_save_cases(payload)

    async def update_case(self, payload: ApiTestCaseUpdate) -> dict[str, Any] | None:
        return await self._repo.update_case(payload)

    async def delete_case(self, case_id: str) -> bool:
        return await self._repo.delete_case(case_id)

    async def generate_cases(self, payload: GenerateApiCasesIn) -> list[dict[str, Any]]:
        api_def = await self._repo.get_definition(payload.api_id)
        if not api_def:
            raise ValueError("接口不存在")
        return await api_case_llm_service.generate_cases(api_def, payload)

    async def list_runs(self, *, api_id: str | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_runs(api_id=api_id)

    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        return await self._repo.get_run(run_id)

    async def execute_cases(self, payload: ExecuteCasesIn) -> dict[str, Any]:
        return await self._repo.execute_cases(payload)

    async def save_pending_case_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._repo.save_pending_case_batch(payload)

    async def list_pending_case_batches(self, *, api_id: str | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_pending_case_batches(api_id=api_id)

    async def delete_pending_case_batch(self, batch_id: str) -> bool:
        return await self._repo.delete_pending_case_batch(batch_id)

    async def prune_pending_case_batch(self, batch_id: str, adopted_cases: list[dict[str, Any]]) -> dict[str, Any] | None:
        return await self._repo.prune_pending_case_batch(batch_id, adopted_cases)


api_testing_service = ApiTestingService()
