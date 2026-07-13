from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.core.ctx import CTX_USER_ID
from app.schemas.account_factory import AccountPreviewIn, AccountRegisterTaskCreate
from app.schemas.base import Fail, Success, SuccessExtra
from app.services.testing.account_factory_service import account_factory_service

router = APIRouter(prefix="/account-factory", tags=["测试账号工厂"])


def _current_user_id() -> int | None:
    try:
        return CTX_USER_ID.get()
    except LookupError:
        return None


@router.post("/preview", summary="预览批量生成的邮箱")
async def preview_accounts(req_in: AccountPreviewIn):
    return Success(data=account_factory_service.preview_accounts(req_in))


@router.post("/tasks", summary="创建批量注册任务")
async def create_task(req_in: AccountRegisterTaskCreate):
    data = await account_factory_service.create_task(req_in, created_by=_current_user_id())
    return Success(data=data)


@router.get("/tasks", summary="批量注册任务列表")
async def list_tasks(
    keyword: str = Query(""),
    status: str = Query(""),
    env: str = Query(""),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
):
    data, total = await account_factory_service.list_tasks(
        keyword=keyword,
        status=status,
        env=env,
        page=page,
        page_size=page_size,
    )
    return SuccessExtra(data=data, total=total, page=page, page_size=page_size)


@router.get("/tasks/{task_id}", summary="批量注册任务详情")
async def get_task(task_id: str):
    data = await account_factory_service.get_task(task_id)
    if not data:
        return Fail(code=404, msg="任务不存在")
    return Success(data=data)


@router.post("/tasks/{task_id}/cancel", summary="取消批量注册任务")
async def cancel_task(task_id: str):
    ok = await account_factory_service.cancel_task(task_id)
    if not ok:
        return Fail(code=404, msg="任务不存在")
    return Success(data=True)


@router.get("/tasks/{task_id}/results", summary="批量注册任务结果")
async def list_results(task_id: str, status: str = Query("")):
    return Success(data=await account_factory_service.list_results(task_id, status=status))


@router.get("/tasks/{task_id}/export.csv", summary="导出批量注册任务 CSV")
async def export_task_csv(task_id: str):
    task = await account_factory_service.get_task(task_id)
    if not task:
        return Fail(code=404, msg="任务不存在")
    csv_text = await account_factory_service.export_csv(task_id)
    filename = f"account-register-{task_id}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
