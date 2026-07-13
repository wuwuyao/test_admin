"""测试平台 CRUD API（与前端 Repository 契约一致，存储由仓储层切换）。"""

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.schemas.base import Fail, Success
from app.schemas.testing_platform import (
    AdoptCasesIn,
    ExecutionFeedbackIn,
    RequirementCreate,
    RequirementUpdate,
    ReviewCaseIn,
    TestCaseUpdate,
)
from app.services.testing.platform_service import testing_platform_service

router = APIRouter()


class PendingCaseBatchIn(BaseModel):
    batch_id: str | None = Field(default=None, alias="batchId")
    task_id: str | None = Field(default=None, alias="taskId")
    source_type: str = Field(default="requirement", alias="sourceType")
    source_id: str | None = Field(default=None, alias="sourceId")
    requirement_id: str | None = Field(default=None, alias="requirementId")
    source_title: str = Field(default="", alias="sourceTitle")
    cases: list[dict] = Field(default_factory=list)
    case_count: int | None = Field(default=None, alias="caseCount")


class AiTaskIn(BaseModel):
    id: str | None = None
    task_type: str | None = Field(default=None, alias="taskType")
    source_type: str | None = Field(default=None, alias="sourceType")
    source_id: str | None = Field(default=None, alias="sourceId")
    source_title: str | None = Field(default=None, alias="sourceTitle")
    status: str | None = None
    input_snapshot: dict | None = Field(default=None, alias="inputSnapshot")
    output_snapshot: dict | None = Field(default=None, alias="outputSnapshot")
    output_count: int | None = Field(default=None, alias="outputCount")
    error_message: str | None = Field(default=None, alias="errorMessage")
    duration_ms: int | None = Field(default=None, alias="durationMs")


@router.get("/prompt-templates", summary="Prompt 模板列表")
async def list_prompt_templates():
    data = await testing_platform_service.get_prompt_templates()
    return Success(data=data)


@router.get("/requirements", summary="需求列表")
async def list_requirements(
    keyword: str = Query("", description="关键词"),
    status: str | None = Query(None, description="状态"),
):
    data = await testing_platform_service.list_requirements(keyword=keyword, status=status)
    return Success(data=data)


@router.get("/requirements/{requirement_id}", summary="需求详情")
async def get_requirement(requirement_id: str):
    data = await testing_platform_service.get_requirement(requirement_id)
    if not data:
        return Fail(code=404, msg="需求不存在")
    return Success(data=data)


@router.post("/requirements", summary="创建需求")
async def create_requirement(req_in: RequirementCreate):
    data = await testing_platform_service.create_requirement(req_in)
    return Success(data=data)


@router.put("/requirements", summary="更新需求")
async def update_requirement(req_in: RequirementUpdate):
    data = await testing_platform_service.update_requirement(req_in)
    if not data:
        return Fail(code=404, msg="需求不存在")
    return Success(data=data)


@router.delete("/requirements/{requirement_id}", summary="删除需求")
async def delete_requirement(requirement_id: str):
    ok = await testing_platform_service.delete_requirement(requirement_id)
    if not ok:
        return Fail(code=404, msg="需求不存在")
    return Success(data=True)


@router.patch("/requirements/{requirement_id}/status", summary="更新需求状态")
async def patch_requirement_status(requirement_id: str, status: str = Query(..., description="状态")):
    data = await testing_platform_service.update_requirement(RequirementUpdate(id=requirement_id, status=status))
    if not data:
        return Fail(code=404, msg="需求不存在")
    return Success(data=data)


@router.get("/cases", summary="测试用例列表")
async def list_cases(
    keyword: str = Query("", description="关键词"),
    review_status: str | None = Query(None, alias="reviewStatus", description="评审状态"),
    requirement_id: str | None = Query(None, alias="requirementId", description="需求ID"),
):
    data = await testing_platform_service.list_cases(
        keyword=keyword,
        review_status=review_status,
        requirement_id=requirement_id,
    )
    return Success(data=data)


@router.post("/cases/adopt", summary="采纳生成的用例")
async def adopt_cases(req_in: AdoptCasesIn):
    data = await testing_platform_service.adopt_cases(req_in)
    return Success(data=data)


@router.put("/cases", summary="更新测试用例")
async def update_case(req_in: TestCaseUpdate):
    data = await testing_platform_service.update_case(req_in)
    if not data:
        return Fail(code=404, msg="用例不存在")
    return Success(data=data)


@router.delete("/cases/{case_id}", summary="删除测试用例")
async def delete_case(case_id: str):
    ok = await testing_platform_service.delete_case(case_id)
    if not ok:
        return Fail(code=404, msg="用例不存在")
    return Success(data=True)


@router.post("/cases/review", summary="评审用例")
async def review_case(req_in: ReviewCaseIn):
    data = await testing_platform_service.review_case(req_in)
    if not data:
        return Fail(code=404, msg="用例不存在")
    return Success(data=data)


@router.get("/cases/{case_id}/reviews", summary="用例评审记录")
async def list_case_reviews(case_id: str):
    data = await testing_platform_service.list_review_records(case_id)
    return Success(data=data)


@router.post("/feedback", summary="保存执行反馈")
async def save_feedback(req_in: ExecutionFeedbackIn):
    data = await testing_platform_service.save_feedback(req_in)
    return Success(data=data)


@router.get("/feedback", summary="执行反馈列表")
async def list_feedback(
    requirement_id: str | None = Query(None, alias="requirementId", description="需求ID"),
):
    data = await testing_platform_service.list_feedback(requirement_id=requirement_id)
    return Success(data=data)


@router.get("/traceability", summary="需求追溯统计")
async def traceability():
    data = await testing_platform_service.traceability()
    return Success(data=data)


@router.post("/pending-case-batches", summary="保存待采纳用例批次")
async def save_pending_case_batch(req_in: PendingCaseBatchIn):
    data = await testing_platform_service.save_pending_case_batch(req_in.model_dump(by_alias=True, exclude_none=True))
    return Success(data=data)


@router.get("/pending-case-batches", summary="待采纳用例批次列表")
async def list_pending_case_batches(
    requirement_id: str | None = Query(None, alias="requirementId"),
):
    data = await testing_platform_service.list_pending_case_batches({"requirementId": requirement_id})
    return Success(data=data)


@router.delete("/pending-case-batches/{batch_id}", summary="删除待采纳用例批次")
async def delete_pending_case_batch(batch_id: str):
    ok = await testing_platform_service.delete_pending_case_batch(batch_id)
    if not ok:
        return Fail(code=404, msg="待采纳批次不存在")
    return Success(data=True)


@router.post("/ai-tasks", summary="创建 AI 任务")
async def create_ai_task(req_in: AiTaskIn):
    data = await testing_platform_service.create_ai_task(req_in.model_dump(by_alias=True, exclude_none=True))
    return Success(data=data)


@router.put("/ai-tasks", summary="更新 AI 任务")
async def update_ai_task(req_in: AiTaskIn):
    data = await testing_platform_service.update_ai_task(req_in.model_dump(by_alias=True, exclude_none=True))
    if not data:
        return Fail(code=404, msg="AI 任务不存在")
    return Success(data=data)


@router.get("/ai-tasks", summary="AI 任务列表")
async def list_ai_tasks(
    status: str | None = Query(None),
    task_type: str | None = Query(None, alias="taskType"),
):
    data = await testing_platform_service.list_ai_tasks({"status": status, "taskType": task_type})
    return Success(data=data)
