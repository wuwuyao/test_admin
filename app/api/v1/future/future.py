from fastapi import APIRouter, Query
from tortoise.expressions import Q

from app.controllers.future import future_order_controller
from app.log import logger
from app.schemas.base import Fail, Success, SuccessExtra
from app.schemas.future import FutureOrderCreate, FutureOrderUpdate, FutureOrderAction

router = APIRouter()


@router.get("/list", summary="获取合约铺单配置列表")
async def list_future_orders(
    page: int = Query(1, description="页码"),
    page_size: int = Query(10, description="每页数量"),
    env: str = Query("", description="环境，用于搜索"),
    user_id: str = Query("", description="用户ID，用于搜索"),
    symbol: str = Query("", description="交易对，用于搜索"),
):
    q = Q()
    if env:
        q &= Q(env__contains=env)
    if user_id:
        q &= Q(user_id__contains=user_id)
    if symbol:
        q &= Q(symbol__contains=symbol)
    
    total, order_objs = await future_order_controller.list(page=page, page_size=page_size, search=q)
    data = [await obj.to_dict() for obj in order_objs]
    
    return SuccessExtra(data=data, total=total, page=page, page_size=page_size)


@router.get("/get", summary="根据ID获取合约铺单配置")
async def get_future_order(
    order_id: int = Query(..., description="配置ID"),
):
    try:
        order = await future_order_controller.get(id=order_id)
        order_dict = await order.to_dict()
        return Success(data=order_dict, msg="获取成功")
    except Exception as e:
        logger.error(f"获取合约铺单配置失败: {str(e)}")
        return Fail(code=400, msg=f"获取失败: {str(e)}")


@router.post("/create", summary="创建合约铺单配置")
async def create_future_order(
    order_in: FutureOrderCreate,
):
    try:
        new_order = await future_order_controller.create(obj_in=order_in)
        order_dict = await new_order.to_dict()
        return Success(data=order_dict, msg="创建成功")
    except Exception as e:
        logger.error(f"创建合约铺单配置失败: {str(e)}")
        return Fail(code=400, msg=f"创建失败: {str(e)}")


@router.post("/update", summary="更新合约铺单配置")
async def update_future_order(
    order_in: FutureOrderUpdate,
):
    try:
        updated_order = await future_order_controller.update(id=order_in.id, obj_in=order_in)
        order_dict = await updated_order.to_dict()
        return Success(data=order_dict, msg="更新成功")
    except Exception as e:
        logger.error(f"更新合约铺单配置失败: {str(e)}")
        return Fail(code=400, msg=f"更新失败: {str(e)}")


@router.delete("/delete", summary="删除合约铺单配置")
async def delete_future_order(
    order_id: int = Query(..., description="配置ID"),
):
    try:
        await future_order_controller.remove(id=order_id)
        return Success(msg="删除成功")
    except Exception as e:
        logger.error(f"删除合约铺单配置失败: {str(e)}")
        return Fail(code=400, msg=f"删除失败: {str(e)}")


@router.post("/action", summary="操作合约铺单（开始/停止/撤单）")
async def action_future_order(
    action_in: FutureOrderAction,
):
    try:
        result = await future_order_controller.action(action_in=action_in)
        return Success(data=result, msg="操作成功")
    except Exception as e:
        logger.error(f"操作合约铺单失败: {str(e)}")
        return Fail(code=400, msg=f"操作失败: {str(e)}")

