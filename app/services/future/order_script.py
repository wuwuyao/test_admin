"""
Future 合约铺单相关脚本

职责：
- 撤单（一键平仓）：通过 openapi_perf_common 封装的一键平仓接口实现
- 开仓（铺单一次）：根据前端传入的配置 ID，从数据库读取配置后调用合约开仓接口
"""

import asyncio
from time import time as _time
from typing import Dict, Optional

import httpx

from app.log import logger
from app.models.admin import FutureOrder
from app.settings.config import settings
from app.services.future.openapi_perf_common import (
    ApiKey,
    order_batch_cancel,
    order_open,
    get_market_index,
)

SERVER_TIME_PATH = "/v2/server/time"

# 运行中的任务管理：{order_id: asyncio.Task}
_running_tasks: Dict[int, asyncio.Task] = {}

# 按 “环境编码 + 用户ID” 固定配置 ApiKey
# env 使用 settings.ROBOT_API_URLS 的 key，如：test / pre / prod
# 目前只配置：预发布环境(pre) + 用户1
_FIXED_API_KEYS: Dict[str, Dict[str, ApiKey]] = {
    # 预发布环境用户1（示例）
    "pre": {
        "1": ApiKey(
            username="pre_user1",
            uid="1",
            access_key="aXUcAx10gPu1vATV",
            secret_key="UWbg181LokZMXgpyCqyvTknfDrfbaX5o",
        ),
        # 如需用户2，按需在此处新增：
        # "2": ApiKey(...),
    },
    # 如需更多环境/用户，在这里继续添加
     "test": {
        "1": ApiKey(
            username="test_user1",
            uid="1",
            access_key="tWVEZf59bskF09VO",
            secret_key="jB3oQ5LLqwP26kC28sdN828u42peh3pT",
        ),
        # 如需用户2，按需在此处新增：
        # "2": ApiKey(...),
    },
}


def _get_openapi_base_url(env: str) -> str:
    """根据环境获取 OpenAPI 基础地址"""
    base = settings.ROBOT_API_URLS.get(env)
    if not base:
        raise ValueError(f"未配置环境对应的 OpenAPI 地址: env={env!r}")
    return base.rstrip("/")


def _get_fixed_key(env: str, user_id: str) -> ApiKey:
    """
    根据环境和用户ID获取固定配置的 ApiKey

    当前逻辑：
    - 只按 env + user_id 在 _FIXED_API_KEYS 中查找
    - user_id 例如为 "1"、"2"
    - 前端页面选择的“用户1 / 用户2”会把对应编号传进来
    """
    env_map: Optional[Dict[str, ApiKey]] = _FIXED_API_KEYS.get(env)
    if not env_map:
        raise ValueError(f"当前环境未配置固定 ApiKey: env={env!r}")

    key = env_map.get(str(user_id))
    if not key:
        raise ValueError(f"当前环境未配置该用户的 ApiKey: env={env!r}, user_id={user_id!r}")

    return key


class OrderScript:
    """开放给 Controller 调用的撤单 / 开仓脚本"""
    
    @staticmethod
    async def start_order_script(order_id: int) -> Dict:
        """
        启动循环铺单任务
        
        创建一个后台任务，定期执行铺单操作，直到调用 stop_order_script 停止
        
        Args:
            order_id: 订单配置 ID
            
        Returns:
            Dict: 包含任务启动状态
        """
        # 检查任务是否已在运行
        if order_id in _running_tasks:
            task = _running_tasks[order_id]
            if not task.done():
                logger.warning(f"[任务管理] 订单 {order_id} 的任务已在运行中")
                return {"success": True, "message": "任务已在运行中", "order_id": order_id}
            else:
                # 任务已完成，清理
                del _running_tasks[order_id]
        
        # 创建循环任务
        async def loop_place_orders():
            """循环执行铺单的协程"""
            try:
                while True:
                    # 检查订单状态，如果状态不是运行中（1），则停止
                    order = await FutureOrder.get(id=order_id)
                    if not order or order.status != 1:
                        logger.info(f"[任务管理] 订单 {order_id} 状态不是运行中，停止循环任务")
                        break
                    
                    # 执行一次铺单
                    try:
                        logger.info(f"[任务管理] 开始执行铺单循环: order_id={order_id}")
                        await OrderScript.open_from_config(order_id)
                    except Exception as e:
                        logger.error(f"[任务管理] 铺单执行失败: order_id={order_id}, 错误: {str(e)}", exc_info=True)
                    
                    # 等待间隔时间（interval_ms），如果没有配置则使用默认值 1000ms
                    interval_ms = order.interval_ms if order.interval_ms and order.interval_ms > 0 else 1000
                    await asyncio.sleep(interval_ms / 1000.0)
                    
            except asyncio.CancelledError:
                logger.info(f"[任务管理] 订单 {order_id} 的循环任务被取消")
                raise
            except Exception as e:
                logger.error(f"[任务管理] 订单 {order_id} 的循环任务异常: {str(e)}", exc_info=True)
            finally:
                # 清理任务
                if order_id in _running_tasks:
                    del _running_tasks[order_id]
                logger.info(f"[任务管理] 订单 {order_id} 的循环任务已结束")
        
        # 创建并启动任务
        task = asyncio.create_task(loop_place_orders())
        _running_tasks[order_id] = task
        
        logger.info(f"[任务管理] 订单 {order_id} 的循环任务已启动")
        return {"success": True, "message": "任务已启动", "order_id": order_id}
    
    @staticmethod
    async def stop_order_script(order_id: int) -> Dict:
        """
        停止循环铺单任务
        
        Args:
            order_id: 订单配置 ID
            
        Returns:
            Dict: 包含任务停止状态
        """
        if order_id not in _running_tasks:
            logger.warning(f"[任务管理] 订单 {order_id} 没有运行中的任务")
            return {"success": False, "message": "任务未运行", "order_id": order_id}
        
        task = _running_tasks[order_id]
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        
        del _running_tasks[order_id]
        logger.info(f"[任务管理] 订单 {order_id} 的循环任务已停止")
        return {"success": True, "message": "任务已停止", "order_id": order_id}
    
    @staticmethod
    async def stop_all_running_tasks():
        """停止所有运行中的任务（用于应用关闭时）"""
        if not _running_tasks:
            return
        
        logger.info(f"[任务管理] 正在停止 {len(_running_tasks)} 个运行中的任务")
        tasks_to_cancel = list(_running_tasks.values())
        _running_tasks.clear()
        
        for task in tasks_to_cancel:
            if not task.done():
                task.cancel()
        
        # 等待所有任务完成
        if tasks_to_cancel:
            await asyncio.gather(*tasks_to_cancel, return_exceptions=True)
        logger.info("[任务管理] 所有任务已停止")

    @staticmethod
    async def cancel_all_orders(uid: str, env: str, symbol: str = "") -> Dict:
        """
        一键撤单：调用 openapi_perf_common 中的批量撤单接口

        - 实际接口：POST /v2/order/batchCancel
        - 这里使用 uid 找到对应的 ApiKey，然后基于 env 选择 OpenAPI 域名
        - 所有列表参数都设置为空值，用于撤单所有订单
        """
        base_url = _get_openapi_base_url(env)
        api_key = _get_fixed_key(env, uid)

        async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
            start_ts = _time()
            # 构建完整请求路径用于日志
            full_path = f"{base_url}/v2/order/batchCancel"
            logger.info(
                f"[撤单] 调用 openapi batchCancel: uid={uid}, env={env}, symbol={symbol!r}, base_url={base_url}"
            )
            logger.info(f"[撤单] 完整请求路径: {full_path}")
            logger.info(
                f"[撤单] 使用 ApiKey: username={api_key.username}, access_key={api_key.access_key[:8]}..."
            )
            # 调用 batchCancel 接口，所有列表参数都设置为空值
            resp = await order_batch_cancel(
                client=client,
                key=api_key,
                openapi_base_url=base_url,
                server_time_path=SERVER_TIME_PATH,
                symbol=symbol or "",
                # list_order_id=None,  # 空值
                # list_custom_id=None,  # 空值
                # list_position_id=None,  # 空值
            )
            elapsed = (_time() - start_ts) * 1000

            text = resp.text[:500]
            logger.info(
                f"[撤单] batchCancel 返回: status={resp.status_code}, 耗时={elapsed:.2f}ms, body={text}"
            )

            try:
                data = resp.json()
            except Exception:  # noqa: BLE001
                data = {"raw": text}

            # 判断撤单成功：code==0 且 msg=="success"
            success = False
            if isinstance(data, dict):
                code = data.get("code")
                msg = data.get("msg", "")
                success = code == 0 and msg == "success"

            return {
                "success": success,
                "status_code": resp.status_code,
                "symbol": symbol or "",
                "elapsed_ms": elapsed,
                "response": data,
            }

    @staticmethod
    async def _get_mark_price(
        client: httpx.AsyncClient,
        api_key: ApiKey,
        base_url: str,
        symbol: str,
    ) -> float:
        """
        获取标记价格

        Returns:
            float: 标记价格
        """
        logger.info(f"[铺单] 获取标记价格: symbol={symbol}")
        resp = await get_market_index(
            client=client,
            key=api_key,
            openapi_base_url=base_url,
            server_time_path=SERVER_TIME_PATH,
            symbol=symbol,
        )

        try:
            data = resp.json()
            if data.get("code") != 0:
                raise ValueError(f"获取标记价格失败: {data.get('msg')}")

            market_data = data.get("data", [])
            if not market_data:
                raise ValueError("标记价格数据为空")

            # 查找对应 symbol 的价格
            for item in market_data:
                if item.get("symbol") == symbol:
                    market_price = item.get("marketPrice")
                    if market_price:
                        price = float(market_price)
                        logger.info(f"[铺单] 获取到标记价格: {price}")
                        return price

            raise ValueError(f"未找到 symbol={symbol} 的标记价格")
        except Exception as e:
            logger.error(f"[铺单] 解析标记价格失败: {str(e)}")
            raise

    @staticmethod
    async def open_from_config(order_id: int) -> Dict:
        """
        根据配置 ID 进行铺单

        步骤：
        1. 从数据库读取 FutureOrder 配置
        2. 先调用 cancel_all_orders 撤单
        3. 获取标记价格（如果需要）
        4. 计算铺单挡位价格
        5. 根据 sideMode（买/卖/双向）循环下单

        Returns:
            Dict: 包含成功数量、失败数量等统计信息
        """
        order = await FutureOrder.get(id=order_id)
        if not order:
            raise ValueError(f"未找到铺单配置: order_id={order_id}")

        # 验证必要字段
        if not order.amount:
            raise ValueError("铺单配置缺少数量(amount)")
        if not order.symbol:
            raise ValueError("铺单配置缺少交易对(symbol)")
        if not order.price_min or not order.price_max:
            raise ValueError("铺单配置缺少价格区间(price_min/price_max)")
        if not order.order_count or order.order_count < 1:
            raise ValueError("铺单配置缺少笔数(order_count)或笔数无效")

        env = order.env
        uid = order.user_id
        base_url = _get_openapi_base_url(env)
        api_key = _get_fixed_key(env, uid)

        # 解析 side 模式：1=买, 2=卖, 3=双向
        # 确保 side 是整数类型（SQLite 可能返回字符串）
        side_val = int(order.side) if order.side is not None else None
        if side_val == 1:
            side_mode = "BUY"
        elif side_val == 2:
            side_mode = "SELL"
        elif side_val == 3:
            side_mode = "BOTH"
        else:
            raise ValueError(f"无法识别的方向(side): {order.side!r}，支持：1-买, 2-卖, 3-双向")

        async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
            # 步骤1: 先撤单
            logger.info(f"[铺单] 开始铺单流程: order_id={order_id}, symbol={order.symbol}")
            cancel_result = await OrderScript.cancel_all_orders(
                uid=uid,
                env=env,
                symbol=order.symbol or "",
            )
            if not cancel_result.get("success"):
                logger.warning(f"[铺单] 撤单可能失败，但继续铺单流程: {cancel_result}")

            # 步骤2: 获取标记价格（始终从接口获取最新标记价格）
            mark_price = await OrderScript._get_mark_price(
                client=client,
                api_key=api_key,
                base_url=base_url,
                symbol=order.symbol,
            )

            # 步骤3: 计算铺单挡位价格
            price_min = float(order.price_min)
            price_max = float(order.price_max)
            order_count = int(order.order_count)

            # Step = (price_max - price_min) / (order_count - 1)
            step = (price_max - price_min) / (order_count - 1) if order_count > 1 else 0

            # k = round((mark_price - price_min) / Step) + 1
            k = round((mark_price - price_min) / step) + 1 if step > 0 else 1
            k = max(1, min(k, order_count))  # 确保 k 在有效范围内

            logger.info(
                f"[铺单] 价格计算: price_min={price_min}, price_max={price_max}, "
                f"order_count={order_count}, step={step}, mark_price={mark_price}, k={k}"
            )

            # 步骤4: 循环下单
            success_count = 0
            fail_count = 0
            order_type = 1  # 限价单
            leverage = 100  # 杠杆固定 10
            amount = str(order.amount)

            for i in range(1, order_count + 1):
                # Price_i = price_min + Step × (i - 1)
                price_i = price_min + step * (i - 1)
                price_str = f"{price_i:.8f}".rstrip("0").rstrip(".")  # 格式化价格，去除末尾0

                # 根据 sideMode 决定是否下单及方向
                should_place = False
                side_val = None

                if side_mode == "BUY":
                    if price_i <= mark_price:
                        should_place = True
                        side_val = 1  # buy
                elif side_mode == "SELL":
                    if price_i >= mark_price:
                        should_place = True
                        side_val = 2  # sell
                elif side_mode == "BOTH":
                    if i < k:
                        should_place = True
                        side_val = 1  # buy
                    elif i > k:
                        should_place = True
                        side_val = 2  # sell
                    # i == k 时不下单（标记价格位置）

                if not should_place:
                    logger.info(f"[铺单] 挡位 {i}/{order_count} 跳过: price={price_i}, side_mode={side_mode}")
                    continue

                # 生成 customID（使用空字符串，根据用户需求）
                custom_id = ""

                try:
                    logger.info(
                        f"[铺单] 下单挡位 {i}/{order_count}: price={price_i}, side={side_val}, "
                        f"amount={amount}, custom_id={custom_id}"
                    )
                    resp = await order_open(
                        client=client,
                        key=api_key,
                        openapi_base_url=base_url,
                        server_time_path=SERVER_TIME_PATH,
                        custom_id=custom_id,
                        symbol=order.symbol,
                        order_type=order_type,
                        side=side_val,
                        leverage=leverage,
                        amount=amount,
                        price=price_str,
                    )

                    text = resp.text[:500]
                    try:
                        data = resp.json()
                        code = data.get("code")
                        msg = data.get("msg", "")
                        if code == 0 and msg == "success":
                            success_count += 1
                            logger.info(f"[铺单] 挡位 {i} 下单成功")
                        else:
                            fail_count += 1
                            logger.warning(f"[铺单] 挡位 {i} 下单失败: code={code}, msg={msg}")
                    except Exception:
                        fail_count += 1
                        logger.error(f"[铺单] 挡位 {i} 下单响应解析失败: {text}")
                except Exception as e:
                    fail_count += 1
                    logger.error(f"[铺单] 挡位 {i} 下单异常: {str(e)}", exc_info=True)

                # 如果配置了间隔时间，等待后再下单
                if order.interval_ms and i < order_count:
                    import asyncio
                    await asyncio.sleep(order.interval_ms / 1000.0)

            logger.info(
                f"[铺单] 铺单完成: order_id={order_id}, 成功={success_count}, 失败={fail_count}, "
                f"总挡位={order_count}"
            )

            return {
                "success": success_count > 0,
                "order_id": order_id,
                "symbol": order.symbol,
                "success_count": success_count,
                "fail_count": fail_count,
                "total_count": order_count,
                "mark_price": mark_price,
            }


