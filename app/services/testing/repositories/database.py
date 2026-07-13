from __future__ import annotations

import random
import time
from datetime import datetime
from typing import Any

from app.models.testing import (
    TestingAiTask,
    TestingCase,
    TestingExecutionRecord,
    TestingFeedback,
    TestingPendingCaseBatch,
    TestingRequirement,
    TestingReviewRecord,
)
from app.schemas.testing_platform import (
    AdoptCasesIn,
    ExecutionFeedbackIn,
    RequirementCreate,
    RequirementUpdate,
    ReviewCaseIn,
    TestCaseUpdate,
)
from app.services.testing.repositories.base import TestingPlatformRepository
from app.settings import settings


def _create_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}-{random.randint(100, 999)}"


def _dt(value: Any) -> str:
    if isinstance(value, datetime):
        return value.strftime(settings.DATETIME_FORMAT)
    return str(value or "")


def _requirement_to_dict(item: TestingRequirement) -> dict[str, Any]:
    return {
        "id": item.id,
        "title": item.title,
        "module": item.module,
        "sourceType": item.source_type,
        "content": item.content,
        "businessRules": item.business_rules,
        "riskPoints": item.risk_points,
        "functionPoints": item.function_points,
        "status": item.status,
        "promptTemplateId": item.prompt_template_id,
        "createdAt": _dt(item.created_at),
        "updatedAt": _dt(item.updated_at),
    }


def _case_to_dict(item: TestingCase) -> dict[str, Any]:
    return {
        "id": item.id,
        "batchId": item.batch_id,
        "requirementId": item.requirement_id,
        "title": item.title,
        "precondition": item.precondition,
        "steps": item.steps,
        "expectedResult": item.expected_result,
        "type": item.type,
        "caseLevel": item.case_level,
        "reviewStatus": item.review_status,
        "qualityScore": item.quality_score,
        "testResult": item.test_result,
        "source": item.source,
        "createdAt": _dt(item.created_at),
        "updatedAt": _dt(item.updated_at),
    }


class DatabaseTestingPlatformRepository(TestingPlatformRepository):
    async def list_requirements(self, *, keyword: str = "", status: str | None = None) -> list[dict[str, Any]]:
        qs = TestingRequirement.all()
        if status:
            qs = qs.filter(status=status)
        items = await qs.order_by("-updated_at")
        if keyword:
            items = [
                item
                for item in items
                if keyword in item.title or keyword in item.module or keyword in item.content
            ]
        return [_requirement_to_dict(item) for item in items]

    async def get_requirement(self, requirement_id: str) -> dict[str, Any] | None:
        item = await TestingRequirement.get_or_none(id=requirement_id)
        return _requirement_to_dict(item) if item else None

    async def create_requirement(self, payload: RequirementCreate) -> dict[str, Any]:
        data = payload.model_dump(by_alias=False)
        item = await TestingRequirement.create(
            id=_create_id("REQ"),
            title=data["title"],
            module=data.get("module") or "",
            source_type=data.get("source_type") or "text",
            content=data.get("content") or "",
            business_rules=data.get("business_rules") or "",
            risk_points=data.get("risk_points") or "",
            function_points=data.get("function_points") or "",
            status=data.get("status") or "draft",
            prompt_template_id=data.get("prompt_template_id") or "template-default-v1",
        )
        return _requirement_to_dict(item)

    async def update_requirement(self, payload: RequirementUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=False, exclude_none=True)
        req_id = updates.pop("id")
        item = await TestingRequirement.get_or_none(id=req_id)
        if not item:
            return None
        for key, value in updates.items():
            setattr(item, key, value)
        await item.save()
        return _requirement_to_dict(item)

    async def delete_requirement(self, requirement_id: str) -> bool:
        deleted = await TestingRequirement.filter(id=requirement_id).delete()
        if deleted:
            await TestingCase.filter(requirement_id=requirement_id).delete()
            await TestingFeedback.filter(requirement_id=requirement_id).delete()
            await TestingExecutionRecord.filter(requirement_id=requirement_id).delete()
        return deleted > 0

    async def list_cases(
        self,
        *,
        keyword: str = "",
        review_status: str | None = None,
        requirement_id: str | None = None,
    ) -> list[dict[str, Any]]:
        qs = TestingCase.all()
        if review_status:
            qs = qs.filter(review_status=review_status)
        if requirement_id:
            qs = qs.filter(requirement_id=requirement_id)
        items = await qs.order_by("-updated_at")
        if keyword:
            items = [item for item in items if keyword in item.title]
        return [_case_to_dict(item) for item in items]

    async def adopt_cases(self, payload: AdoptCasesIn) -> list[dict[str, Any]]:
        if not payload.cases:
            return []
        batch_id = _create_id("BATCH")
        existing_titles = set()
        if payload.dedup:
            existing_titles = set(
                await TestingCase.all().values_list("title", flat=True)
            )
        saved: list[dict[str, Any]] = []
        adopted_by_batch: dict[str, list[dict[str, Any]]] = {}
        for index, raw in enumerate(payload.cases):
            if not isinstance(raw, dict):
                continue
            title = raw.get("title") or f"未命名用例{index + 1}"
            if payload.dedup and title in existing_titles:
                continue
            item = await TestingCase.create(
                id=raw.get("id") or _create_id("TC"),
                batch_id=raw.get("batchId") or batch_id,
                requirement_id=raw.get("requirementId") or payload.requirement_id,
                title=title,
                precondition=raw.get("precondition") or "",
                steps=raw.get("steps") or "",
                expected_result=raw.get("expectedResult") or "",
                type=raw.get("type") or "functional",
                case_level=raw.get("caseLevel") or "P1",
                review_status=raw.get("reviewStatus") or "pending",
                quality_score=raw.get("qualityScore", 80),
                test_result=raw.get("testResult"),
                source=raw.get("source") or "ai",
            )
            saved_item = _case_to_dict(item)
            saved.append(saved_item)
            if raw.get("batchId"):
                adopted_by_batch.setdefault(raw["batchId"], []).append({**raw, **saved_item})
        for pending_batch_id, adopted in adopted_by_batch.items():
            await self.prune_pending_case_batch(pending_batch_id, adopted)
        return saved

    async def update_case(self, payload: TestCaseUpdate) -> dict[str, Any] | None:
        updates = payload.model_dump(by_alias=False, exclude_none=True)
        case_id = updates.pop("id")
        item = await TestingCase.get_or_none(id=case_id)
        if not item:
            return None
        for key, value in updates.items():
            setattr(item, key, value)
        await item.save()
        return _case_to_dict(item)

    async def delete_case(self, case_id: str) -> bool:
        return await TestingCase.filter(id=case_id).delete() > 0

    async def review_case(self, payload: ReviewCaseIn) -> dict[str, Any] | None:
        item = await TestingCase.get_or_none(id=payload.case_id)
        if not item:
            return None
        item.review_status = payload.status
        await item.save()
        await TestingReviewRecord.create(
            id=_create_id("RVW"),
            case_id=payload.case_id,
            status=payload.status,
            reviewer=payload.reviewer,
            comment=payload.comment,
        )
        return _case_to_dict(item)

    async def list_review_records(self, case_id: str) -> list[dict[str, Any]]:
        items = await TestingReviewRecord.filter(case_id=case_id).order_by("-created_at")
        return [
            {
                "id": item.id,
                "caseId": item.case_id,
                "status": item.status,
                "reviewer": item.reviewer,
                "comment": item.comment,
                "createdAt": _dt(item.created_at),
            }
            for item in items
        ]

    async def save_feedback(self, payload: ExecutionFeedbackIn) -> dict[str, Any]:
        item = await TestingFeedback.create(
            id=_create_id("FB"),
            case_id=payload.case_id,
            requirement_id=payload.requirement_id,
            result=payload.result,
            category=payload.category,
            remark=payload.remark,
            request_snapshot=payload.request_snapshot,
            response_snapshot=payload.response_snapshot,
        )
        await TestingExecutionRecord.create(
            id=_create_id("EXEC"),
            case_id=payload.case_id,
            requirement_id=payload.requirement_id,
            result=payload.result,
            category=payload.category,
            remark=payload.remark,
        )
        return {
            "id": item.id,
            "caseId": item.case_id,
            "requirementId": item.requirement_id,
            "result": item.result,
            "category": item.category,
            "remark": item.remark,
            "requestSnapshot": item.request_snapshot,
            "responseSnapshot": item.response_snapshot,
            "createdAt": _dt(item.created_at),
        }

    async def list_feedback(self, *, requirement_id: str | None = None) -> list[dict[str, Any]]:
        qs = TestingFeedback.all()
        if requirement_id:
            qs = qs.filter(requirement_id=requirement_id)
        items = await qs.order_by("-created_at")
        return [
            {
                "id": item.id,
                "caseId": item.case_id,
                "requirementId": item.requirement_id,
                "result": item.result,
                "category": item.category,
                "remark": item.remark,
                "requestSnapshot": item.request_snapshot,
                "responseSnapshot": item.response_snapshot,
                "createdAt": _dt(item.created_at),
            }
            for item in items
        ]

    async def traceability(self) -> list[dict[str, Any]]:
        requirements = await TestingRequirement.all().order_by("-updated_at")
        rows: list[dict[str, Any]] = []
        for req in requirements:
            case_count = await TestingCase.filter(requirement_id=req.id).count()
            reviewed_count = await TestingCase.filter(requirement_id=req.id).exclude(review_status="pending").count()
            feedback_count = await TestingFeedback.filter(requirement_id=req.id).count()
            rows.append(
                {
                    "requirementId": req.id,
                    "requirementTitle": req.title,
                    "requirementStatus": req.status,
                    "caseCount": case_count,
                    "reviewedCount": reviewed_count,
                    "feedbackCount": feedback_count,
                    "latestUpdatedAt": _dt(req.updated_at),
                }
            )
        return rows

    async def save_pending_case_batch(self, payload: dict[str, Any]) -> dict[str, Any]:
        batch_id = payload.get("batchId") or _create_id("BATCH")
        cases = payload.get("cases") or []
        await TestingPendingCaseBatch.filter(id=batch_id).delete()
        item = await TestingPendingCaseBatch.create(
            id=batch_id,
            task_id=payload.get("taskId") or "",
            source_type=payload.get("sourceType") or "requirement",
            source_id=payload.get("sourceId") or payload.get("requirementId"),
            source_title=payload.get("sourceTitle") or "",
            cases=cases,
            case_count=payload.get("caseCount") or len(cases),
        )
        return self._pending_to_dict(item)

    async def list_pending_case_batches(self, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        params = params or {}
        qs = TestingPendingCaseBatch.all()
        requirement_id = params.get("requirementId")
        if requirement_id:
            qs = qs.filter(source_id=requirement_id)
        items = await qs.order_by("-created_at")
        return [self._pending_to_dict(item) for item in items]

    async def delete_pending_case_batch(self, batch_id: str) -> bool:
        return await TestingPendingCaseBatch.filter(id=batch_id).delete() > 0

    async def prune_pending_case_batch(self, batch_id: str, adopted_cases: list[dict[str, Any]]) -> dict[str, Any] | None:
        item = await TestingPendingCaseBatch.get_or_none(id=batch_id)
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

    async def create_ai_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        item = await TestingAiTask.create(
            id=_create_id("AITASK"),
            task_type=payload.get("taskType") or "",
            source_type=payload.get("sourceType") or "",
            source_id=payload.get("sourceId") or "",
            source_title=payload.get("sourceTitle") or "",
            status=payload.get("status") or "running",
            input_snapshot=payload.get("inputSnapshot"),
            output_snapshot=payload.get("outputSnapshot"),
            output_count=payload.get("outputCount") or 0,
            error_message=payload.get("errorMessage") or "",
            duration_ms=payload.get("durationMs") or 0,
        )
        return self._ai_task_to_dict(item)

    async def update_ai_task(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        task_id = payload.get("id")
        item = await TestingAiTask.get_or_none(id=task_id)
        if not item:
            return None
        field_map = {
            "taskType": "task_type",
            "sourceType": "source_type",
            "sourceId": "source_id",
            "sourceTitle": "source_title",
            "inputSnapshot": "input_snapshot",
            "outputSnapshot": "output_snapshot",
            "outputCount": "output_count",
            "errorMessage": "error_message",
            "durationMs": "duration_ms",
        }
        for key, value in payload.items():
            if key == "id":
                continue
            attr = field_map.get(key, key)
            if hasattr(item, attr):
                setattr(item, attr, value)
        await item.save()
        return self._ai_task_to_dict(item)

    async def list_ai_tasks(self, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        params = params or {}
        qs = TestingAiTask.all()
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("taskType"):
            qs = qs.filter(task_type=params["taskType"])
        items = await qs.order_by("-created_at")
        return [self._ai_task_to_dict(item) for item in items]

    @staticmethod
    def _pending_to_dict(item: TestingPendingCaseBatch) -> dict[str, Any]:
        return {
            "id": item.id,
            "taskId": item.task_id,
            "sourceType": item.source_type,
            "sourceId": item.source_id,
            "sourceTitle": item.source_title,
            "cases": item.cases or [],
            "caseCount": item.case_count,
            "createdAt": _dt(item.created_at),
        }

    @staticmethod
    def _ai_task_to_dict(item: TestingAiTask) -> dict[str, Any]:
        return {
            "id": item.id,
            "taskType": item.task_type,
            "sourceType": item.source_type,
            "sourceId": item.source_id,
            "sourceTitle": item.source_title,
            "status": item.status,
            "inputSnapshot": item.input_snapshot,
            "outputSnapshot": item.output_snapshot,
            "outputCount": item.output_count,
            "errorMessage": item.error_message,
            "durationMs": item.duration_ms,
            "createdAt": _dt(item.created_at),
            "updatedAt": _dt(item.updated_at),
        }
