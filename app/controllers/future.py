from typing import Dict, List

from app.core.crud import CRUDBase
from app.log import logger
from app.models.admin import FutureOrder
from app.schemas.future import FutureOrderCreate, FutureOrderUpdate, FutureOrderAction
from app.services.future.order_script import OrderScript
from tortoise.expressions import Q


class FutureOrderController(CRUDBase[FutureOrder, FutureOrderCreate, FutureOrderUpdate]):
    def __init__(self):
        super().__init__(model=FutureOrder)

    async def action(self, action_in: FutureOrderAction) -> Dict:
        """
        操作合约铺单：开始、停止、撤单
        """
        action_type = action_in.action_type
        status_map = {
            "start": 1,  # 运行中
            "stop": 2,   # 已停止
            "revoke": 3, # 已取消（撤单）
        }
        
        if action_type not in status_map:
            raise ValueError(f"不支持的操作类型: {action_type}")
        
        target_status = status_map[action_type]
        updated_count = 0
        updated_ids = []
        
        if action_type == "revoke":
            # 撤单操作：需要 order_id，从数据库获取该记录的 symbol、env、user_id
            if not action_in.order_id:
                raise ValueError("撤单操作需要提供 order_id")
            
            # 从数据库获取订单信息
            order = await self.get(id=action_in.order_id)
            if not order:
                raise ValueError(f"未找到订单: order_id={action_in.order_id}")
            
            # 执行撤单脚本，传递从数据库获取的 symbol、env、user_id
            try:
                logger.info(
                    f"[Controller] 开始执行撤单脚本: order_id={action_in.order_id}, "
                    f"user_id={order.user_id}, env={order.env}, symbol={order.symbol}"
                )
                cancel_result = await OrderScript.cancel_all_orders(
                    uid=order.user_id,
                    env=order.env,
                    symbol=order.symbol or ""
                )
                logger.info(f"[Controller] 撤单脚本执行成功: success={cancel_result.get('success', False)}")
            except Exception as e:
                logger.error(
                    f"[Controller] 执行撤单脚本失败: order_id={action_in.order_id}, "
                    f"user_id={order.user_id}, env={order.env}, symbol={order.symbol}, 错误: {str(e)}",
                    exc_info=True
                )
                raise
            
            # 更新订单状态
            order.status = target_status
            await order.save()
            updated_ids.append(order.id)
            updated_count = 1
        else:
            # 开始或停止操作：需要 order_id
            if not action_in.order_id:
                raise ValueError(f"{action_type}操作需要提供 order_id")

            order = await self.get(id=action_in.order_id)

            # 开始：启动循环铺单任务
            if action_type == "start":
                try:
                    logger.info(f"[Controller] 启动铺单任务: order_id={action_in.order_id}")
                    result = await OrderScript.start_order_script(action_in.order_id)
                    logger.info(f"[Controller] 铺单任务已启动: {result}")
                except Exception as e:
                    logger.error(f"[Controller] 启动铺单任务失败: order_id={action_in.order_id}, 错误: {str(e)}", exc_info=True)
                    raise

            # 停止：停止循环铺单任务
            if action_type == "stop":
                try:
                    logger.info(f"[Controller] 停止铺单任务: order_id={action_in.order_id}")
                    result = await OrderScript.stop_order_script(action_in.order_id)
                    logger.info(f"[Controller] 铺单任务已停止: {result}")
                except Exception as e:
                    logger.error(f"[Controller] 停止铺单任务失败: order_id={action_in.order_id}, 错误: {str(e)}", exc_info=True)
                    # 停止失败不影响状态更新

            # 更新订单状态
            order.status = target_status
            await order.save()
            updated_ids.append(order.id)
            updated_count = 1

        return {
            "count": updated_count,
            "ids": updated_ids,
            "action_type": action_type,
            "status": target_status,
        }


future_order_controller = FutureOrderController()

