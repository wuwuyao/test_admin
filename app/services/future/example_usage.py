"""
使用示例：如何在 Controller 中调用脚本

这个文件仅作为示例，展示如何使用 OrderScript
实际使用时不需要这个文件
"""

# 示例 1: 在 Controller 中导入和使用
"""
from app.services.future.order_script import OrderScript

class FutureOrderController(CRUDBase[...]):
    async def execute_script(self, order_id: int):
        # 执行单个订单脚本
        result = await OrderScript.execute_order_script(order_id, params={"key": "value"})
        return result
    
    async def batch_execute(self, env: str, user_id: str):
        # 批量执行脚本
        result = await OrderScript.batch_execute_script(env, user_id)
        return result
"""

# 示例 2: 在 API 路由中直接调用
"""
from app.services.future.order_script import OrderScript

@router.post("/execute")
async def execute_script(order_id: int):
    result = await OrderScript.execute_order_script(order_id)
    return Success(data=result)
"""

