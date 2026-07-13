"""测试平台业务层：仅依赖仓储接口，不感知 memory / database。"""

from typing import Any

from app.schemas.testing_platform import (
    AdoptCasesIn,
    ExecutionFeedbackIn,
    RequirementCreate,
    RequirementUpdate,
    ReviewCaseIn,
    TestCaseUpdate,
)
from app.services.testing.repositories.factory import get_testing_platform_repository

PROMPT_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "template-default-v1",
        "name": "通用模板 v1",
        "version": "v1",
        "description": "覆盖功能、异常、边界与权限场景",
    },
    {
        "id": "template-risk-v1",
        "name": "风控模板 v1",
        "version": "v1",
        "description": "增强权限与风控相关测试点",
    },
]


class TestingPlatformService:
    def __init__(self) -> None:
        self._repo = get_testing_platform_repository()

    @property
    def repository(self):
        return self._repo

    async def get_prompt_templates(self) -> list[dict[str, Any]]:
        return PROMPT_TEMPLATES

    async def list_requirements(self, *, keyword: str = "", status: str | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_requirements(keyword=keyword, status=status)

    async def get_requirement(self, requirement_id: str) -> dict[str, Any] | None:
        return await self._repo.get_requirement(requirement_id)

    async def create_requirement(self, payload: RequirementCreate) -> dict[str, Any]:
        return await self._repo.create_requirement(payload)

    async def update_requirement(self, payload: RequirementUpdate) -> dict[str, Any] | None:
        return await self._repo.update_requirement(payload)

    async def delete_requirement(self, requirement_id: str) -> bool:
        return await self._repo.delete_requirement(requirement_id)

    async def list_cases(
        self,
        *,
        keyword: str = "",
        review_status: str | None = None,
        requirement_id: str | None = None,
    ) -> list[dict[str, Any]]:
        return await self._repo.list_cases(
            keyword=keyword,
            review_status=review_status,
            requirement_id=requirement_id,
        )

    async def adopt_cases(self, payload: AdoptCasesIn) -> list[dict[str, Any]]:
        return await self._repo.adopt_cases(payload)

    async def update_case(self, payload: TestCaseUpdate) -> dict[str, Any] | None:
        return await self._repo.update_case(payload)

    async def delete_case(self, case_id: str) -> bool:
        return await self._repo.delete_case(case_id)

    async def review_case(self, payload: ReviewCaseIn) -> dict[str, Any] | None:
        return await self._repo.review_case(payload)

    async def list_review_records(self, case_id: str) -> list[dict[str, Any]]:
        return await self._repo.list_review_records(case_id)

    async def save_feedback(self, payload: ExecutionFeedbackIn) -> dict[str, Any]:
        return await self._repo.save_feedback(payload)

    async def list_feedback(self, *, requirement_id: str | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_feedback(requirement_id=requirement_id)

    async def traceability(self) -> list[dict[str, Any]]:
        return await self._repo.traceability()

    async def save_pending_case_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._repo.save_pending_case_batch(payload)

    async def list_pending_case_batches(self, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_pending_case_batches(params or {})

    async def delete_pending_case_batch(self, batch_id: str) -> bool:
        return await self._repo.delete_pending_case_batch(batch_id)

    async def create_ai_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._repo.create_ai_task(payload)

    async def update_ai_task(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        return await self._repo.update_ai_task(payload)

    async def list_ai_tasks(self, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return await self._repo.list_ai_tasks(params or {})


testing_platform_service = TestingPlatformService()
