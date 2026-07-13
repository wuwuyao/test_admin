"""API 自动化测试 REST API。"""

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, ValidationError

from app.core.ctx import CTX_USER_ID
from app.schemas.base import Fail, Success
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
from app.services.testing import LLMServiceError
from app.services.testing.api_automation import api_testing_service
from app.services.testing.api_automation.executor_service import ApiTestExecutorError

router = APIRouter(prefix="/api-auto", tags=["API自动化测试"])


class ApiPendingCaseBatchIn(BaseModel):
    batch_id: str | None = Field(default=None, alias="batchId")
    task_id: str | None = Field(default=None, alias="taskId")
    api_id: str | None = Field(default=None, alias="apiId")
    api_name: str = Field(default="", alias="apiName")
    cases: list[dict] = Field(default_factory=list)
    case_count: int | None = Field(default=None, alias="caseCount")


def _current_user_id() -> int | None:
    try:
        return CTX_USER_ID.get()
    except LookupError:
        return None


# ---------- 环境 ----------
@router.get("/environments", summary="测试环境列表")
async def list_environments():
    return Success(data=await api_testing_service.list_environments())


@router.post("/environments", summary="创建测试环境")
async def create_environment(req_in: TestEnvironmentCreate):
    return Success(data=await api_testing_service.create_environment(req_in))


@router.put("/environments", summary="更新测试环境")
async def update_environment(req_in: TestEnvironmentUpdate):
    data = await api_testing_service.update_environment(req_in)
    if not data:
        return Fail(code=404, msg="环境不存在")
    return Success(data=data)


@router.delete("/environments/{env_id}", summary="删除测试环境")
async def delete_environment(env_id: str):
    ok = await api_testing_service.delete_environment(env_id)
    if not ok:
        return Fail(code=404, msg="环境不存在")
    return Success(data=True)


# ---------- 接口定义 ----------
@router.get("/definitions", summary="接口定义列表")
async def list_definitions(keyword: str = Query("", description="关键词")):
    return Success(data=await api_testing_service.list_definitions(keyword=keyword))


@router.post("/definitions/validate", summary="调试发送接口请求")
async def validate_definition(req_in: ValidateDefinitionIn):
    try:
        data = await api_testing_service.validate_definition(req_in)
        return Success(data=data)
    except ApiTestExecutorError as exc:
        return Fail(code=400, msg=str(exc))
    except ValueError as exc:
        return Fail(code=400, msg=str(exc))


@router.get("/definitions/{api_id}", summary="接口定义详情")
async def get_definition(api_id: str):
    data = await api_testing_service.get_definition(api_id)
    if not data:
        return Fail(code=404, msg="接口不存在")
    return Success(data=data)


@router.post("/definitions", summary="创建接口定义")
async def create_definition(req_in: ApiDefinitionCreate):
    data = await api_testing_service.create_definition(req_in, created_by=_current_user_id())
    return Success(data=data)


@router.put("/definitions", summary="更新接口定义")
async def update_definition(req_in: ApiDefinitionUpdate):
    data = await api_testing_service.update_definition(req_in)
    if not data:
        return Fail(code=404, msg="接口不存在")
    return Success(data=data)


@router.delete("/definitions/{api_id}", summary="删除接口定义")
async def delete_definition(api_id: str):
    ok = await api_testing_service.delete_definition(api_id)
    if not ok:
        return Fail(code=404, msg="接口不存在")
    return Success(data=True)


# ---------- 用例 ----------
@router.get("/cases", summary="API 测试用例列表")
async def list_cases(
    api_id: str | None = Query(None, alias="apiId"),
    keyword: str = Query(""),
):
    return Success(data=await api_testing_service.list_cases(api_id=api_id, keyword=keyword))


@router.get("/cases/{case_id}", summary="API 测试用例详情")
async def get_case(case_id: str):
    data = await api_testing_service.get_case(case_id)
    if not data:
        return Fail(code=404, msg="用例不存在")
    return Success(data=data)


@router.post("/cases", summary="创建 API 测试用例")
async def create_case(req_in: ApiTestCaseCreate):
    return Success(data=await api_testing_service.create_case(req_in))


@router.post("/cases/batch-save", summary="批量保存用例")
async def batch_save_cases(req_in: BatchSaveApiCasesIn):
    try:
        data = await api_testing_service.batch_save_cases(req_in)
        by_batch: dict[str, list[dict]] = {}
        for item in req_in.cases:
            if isinstance(item, dict) and item.get("batchId"):
                by_batch.setdefault(item["batchId"], []).append(item)
        for batch_id, adopted in by_batch.items():
            await api_testing_service.prune_pending_case_batch(batch_id, adopted)
        return Success(data=data)
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(part) for part in first.get("loc", ()))
        msg = first.get("msg", "用例数据格式不正确")
        detail = f"{loc}: {msg}" if loc else msg
        return Fail(code=400, msg=f"用例数据校验失败: {detail}")


@router.put("/cases", summary="更新 API 测试用例")
async def update_case(req_in: ApiTestCaseUpdate):
    data = await api_testing_service.update_case(req_in)
    if not data:
        return Fail(code=404, msg="用例不存在")
    return Success(data=data)


@router.delete("/cases/{case_id}", summary="删除 API 测试用例")
async def delete_case(case_id: str):
    ok = await api_testing_service.delete_case(case_id)
    if not ok:
        return Fail(code=404, msg="用例不存在")
    return Success(data=True)


@router.post("/definitions/{api_id}/generate-cases", summary="AI 生成 API 测试用例")
async def generate_cases(api_id: str, req_in: GenerateApiCasesIn):
    req_in.api_id = api_id
    try:
        data = await api_testing_service.generate_cases(req_in)
        return Success(data=data)
    except LLMServiceError as exc:
        return Fail(code=400, msg=f"生成失败: {exc}")
    except ValueError as exc:
        return Fail(code=404, msg=str(exc))


# ---------- API 待采纳批次 ----------
@router.post("/pending-case-batches", summary="保存 API 待采纳用例批次")
async def save_pending_case_batch(req_in: ApiPendingCaseBatchIn):
    data = await api_testing_service.save_pending_case_batch(req_in.model_dump(by_alias=True, exclude_none=True))
    return Success(data=data)


@router.get("/pending-case-batches", summary="API 待采纳用例批次列表")
async def list_pending_case_batches(api_id: str | None = Query(None, alias="apiId")):
    data = await api_testing_service.list_pending_case_batches(api_id=api_id)
    return Success(data=data)


@router.delete("/pending-case-batches/{batch_id}", summary="删除 API 待采纳用例批次")
async def delete_pending_case_batch(batch_id: str):
    ok = await api_testing_service.delete_pending_case_batch(batch_id)
    if not ok:
        return Fail(code=404, msg="待采纳批次不存在")
    return Success(data=True)


# ---------- 执行与报告 ----------
@router.post("/runs/execute", summary="执行 API 测试用例")
async def execute_cases(req_in: ExecuteCasesIn):
    try:
        data = await api_testing_service.execute_cases(req_in)
        return Success(data=data)
    except ApiTestExecutorError as exc:
        return Fail(code=400, msg=str(exc))
    except ValueError as exc:
        return Fail(code=400, msg=str(exc))


@router.get("/runs", summary="执行记录列表")
async def list_runs(api_id: str | None = Query(None, alias="apiId")):
    return Success(data=await api_testing_service.list_runs(api_id=api_id))


@router.get("/runs/{run_id}", summary="执行报告详情")
async def get_run(run_id: str):
    data = await api_testing_service.get_run(run_id)
    if not data:
        return Fail(code=404, msg="执行记录不存在")
    return Success(data=data)
