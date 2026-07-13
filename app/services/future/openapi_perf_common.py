import asyncio
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple, Optional

import httpx

# ================== 通用配置 ==================

# 项目根目录（当前文件的上一级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 日志
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "openapi_perf_test.log"

# 是否在日志中打印接口返回内容（建议压测时保守打开，避免日志过大）
LOG_RESPONSE_BODY = True
# 打印返回内容的最大长度
LOG_RESPONSE_MAX_LEN = 500

LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


@dataclass
class ApiKey:
    username: str
    uid: str
    access_key: str
    secret_key: str


# CSV 加载功能已移除，现在只使用 _FIXED_API_KEYS 中的固定配置
# 如需使用 API key，请通过参数传入，或从 order_script.py 的 _FIXED_API_KEYS 中获取


def build_signed_request(
        key: ApiKey,
        base_body: Dict[str, Any],
        timestamp_ms: int,
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """根据你提供的 Python 示例脚本 *完全一致* 地生成签名和 headers."""

    # 1. 先构造实际发送的 body（包含可能为空的字段），并加入 timestamp
    body = dict(base_body)
    body["timestamp"] = timestamp_ms

    # 2. 按你提供的 get_key 实现来计算签名

    def bytes_to_hex(bytes_array: bytes) -> str:
        return "".join(f"{b:02x}" for b in bytes_array)

    def generate_hmac_sha256(data: str, secret: str) -> str:
        secret_key = secret.encode()
        message = data.encode()
        signature_bytes = hmac.new(secret_key, message, hashlib.sha256).digest()
        return bytes_to_hex(signature_bytes)

    # get_sort：对 JSON 的键排序，并过滤掉值为 "" 的字段
    def get_sort_from_json_str(json_str: str) -> "dict[str, Any]":
        from collections import OrderedDict as _OD

        data = json.loads(json_str, object_pairs_hook=_OD)
        sorted_data: "dict[str, Any]" = _OD()
        for k in sorted(data.keys()):
            if data[k] != "":
                sorted_data[k] = data[k]
        return sorted_data

    # get_key：完整签名逻辑
    def get_key_from_body_dict(body_dict: Dict[str, Any], secret: str) -> Tuple[str, str]:
        # 先转成 JSON 字符串，再按示例脚本 parse 回来
        json_str = json.dumps(body_dict, ensure_ascii=False, separators=(",", ":"))
        sorted_data = get_sort_from_json_str(json_str)

        # 再过滤一次空字符串（与示例脚本一致）
        filtered_data = {k: v for k, v in sorted_data.items() if v != ""}

        sign_parts: List[str] = []
        from collections import OrderedDict as _OD

        for k, v in filtered_data.items():
            # 如果 v 是数组，单独按示例脚本规则处理
            if isinstance(v, list):
                new_list: List[Any] = []
                for elem in v:
                    if isinstance(elem, dict):
                        elem_json = json.dumps(
                            elem,
                            ensure_ascii=False,
                            separators=(",", ":"),
                        )
                        sorted_elem = get_sort_from_json_str(elem_json)
                        new_list.append(_OD(sorted_elem))
                    else:
                        new_list.append(elem)

                v_str = json.dumps(new_list, ensure_ascii=False, separators=(",", ":"))
                sign_parts.append(f"{k}={v_str}")
                continue

            # 其它类型：特别处理布尔值为小写 true/false，其它直接转字符串
            if isinstance(v, bool):
                v_str = "true" if v else "false"
            else:
                v_str = str(v)

            sign_parts.append(f"{k}={v_str}")

        # 示例脚本里有 sorted(sign_str) 但没有接回变量，实际上保持的是原顺序
        sign_str = "&".join(sign_parts)
        logger.info("sign_str=%s", sign_str)

        signature = generate_hmac_sha256(sign_str, secret)
        logger.info("signature=%s", signature)
        return sign_str, signature

    _, signature = get_key_from_body_dict(body, key.secret_key)

    headers = {
        "Content-Type": "application/json",
        "X-ACCESS-KEY": key.access_key,
        "X-SIGNATURE": signature,
        "X-TIMESTAMP": str(timestamp_ms),
    }

    return headers, body


async def get_server_timestamp(
        client: httpx.AsyncClient,
        openapi_base_url: str,
        server_time_path: str,
) -> int:
    """获取服务器时间戳（毫秒）。必须使用服务器时间，不使用本地时间。"""
    server_time_resp = await client.get(openapi_base_url + server_time_path)
    server_time_resp.raise_for_status()  # 如果 HTTP 状态码不是 200，抛出异常

    server_time_data = server_time_resp.json()
    data_field = server_time_data.get("data") or server_time_data
    server_ts = (
            data_field.get("serverTime")
            or data_field.get("timestamp")
            or data_field.get("time")
            or data_field.get("server_time")
    )

    if server_ts is None:
        raise ValueError(f"无法从服务器时间响应中解析时间戳: {server_time_data}")

    return int(server_ts)


# ================== 接口封装方法 ==================


async def order_open(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        custom_id: str,
        symbol: str,
        order_type: int,  # 1限价 2市价
        side: int,  # 1 buy 2 sell
        leverage: int,
        amount: str,
        price: Optional[str] = None,  # 限价单需要
        trigger_type: Optional[int] = None,  # 1:成交价触发,2:指数价触发
        sp_price: Optional[str] = None,  # 预设止盈价格
        sl_price: Optional[str] = None,  # 预设止损价
        is_set_sp: Optional[bool] = None,  # 是否止盈
        is_set_sl: Optional[bool] = None,  # 是否止损
) -> httpx.Response:
    """
    合约开仓 - POST /v2/order/open

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        custom_id: 自定义订单id
        symbol: 交易币对
        order_type: 1限价 2市价
        side: 方向 1 buy 2 sell
        leverage: 杠杆
        amount: 下单量
        price: 下单价(限价委托使用)，非限价单不需要传
        trigger_type: 止盈止损触发类型 1:成交价触发,2:指数价触发
        sp_price: 预设止盈价格
        sl_price: 预设止损价
        is_set_sp: 是否止盈
        is_set_sl: 是否止损

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    body: Dict[str, Any] = {
        "customID": custom_id,
        "symbol": symbol,
        "type": order_type,
        "side": side,
        "leverage": leverage,
        "amount": amount,
    }

    if price is not None:
        body["price"] = price
    if trigger_type is not None:
        body["triggerType"] = trigger_type
    if sp_price is not None:
        body["spPrice"] = sp_price
    if sl_price is not None:
        body["slPrice"] = sl_price
    if is_set_sp is not None:
        body["isSetSp"] = is_set_sp
    if is_set_sl is not None:
        body["isSetSl"] = is_set_sl

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/open"

    return await client.post(url, headers=headers, content=json.dumps(signed_body))


async def order_batch_open(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        items: List[Dict[str, Any]],
) -> httpx.Response:
    """
    批量开仓 - POST /v2/order/batchOpen

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        items: 订单列表，每个 item 包含 customID, symbol, type, side, leverage, amount 等字段

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    body: Dict[str, Any] = {
        "items": items,
    }

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/batchOpen"

    return await client.post(url, headers=headers, content=json.dumps(signed_body))


async def order_cancel(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        symbol: str,
        order_id: Optional[str] = None,
        custom_id: Optional[str] = None,
        position_id: Optional[str] = None,
) -> httpx.Response:
    """
    合约撤单 - POST /v2/order/cancel

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        symbol: 交易币对
        order_id: 委托单id (orderID customID positionID 三选一)
        custom_id: 自定义订单id
        position_id: 仓位id

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    body: Dict[str, Any] = {
        "symbol": symbol,
        "orderID": order_id or "",
        "customID": custom_id or "",
        "positionID": position_id or "",
    }

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/cancel"

    return await client.post(url, headers=headers, content=json.dumps(signed_body))


async def order_batch_cancel(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        symbol: str,
        list_order_id: Optional[List[str]] = None,
        list_custom_id: Optional[List[str]] = None,
        list_position_id: Optional[List[str]] = None,
) -> httpx.Response:
    """
    批量撤单 - POST /v2/order/batchCancel

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        symbol: 交易币对
        list_order_id: 订单id列表 (listOrderID listCustomID listPositionID 三选一 或者都不填)
        list_custom_id: 自定义订单id列表
        list_position_id: 仓位id列表

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    body: Dict[str, Any] = {
        "symbol": symbol,
    }
    
    # 只有当列表参数不为空时才添加到 body 中
    if list_order_id:
        body["listOrderID"] = list_order_id
    if list_custom_id:
        body["listCustomID"] = list_custom_id
    if list_position_id:
        body["listPositionID"] = list_position_id

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/batchCancel"

    return await client.post(url, headers=headers, content=json.dumps(signed_body))


async def get_market_index(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        symbol: Optional[str] = None,
) -> httpx.Response:
    """
    查询单个币对标记价格 - GET /v2/market/index

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        symbol: 交易币对（可选，不填返回全部币对）

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    # GET 请求的参数作为 query params，需要放到 body 里用于签名
    body: Dict[str, Any] = {
        "timestamp": timestamp_ms,
    }

    if symbol:
        body["symbol"] = symbol

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/market/index"

    # GET 请求，参数作为 query string
    return await client.get(url, headers=headers, params=signed_body)


async def order_close_all(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        symbol: str,
) -> httpx.Response:
    """
    一键平仓 - POST /v2/order/closeAll

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        symbol: 交易币对

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    body: Dict[str, Any] = {
        "symbol": symbol,
    }

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/closeAll"

    return await client.post(url, headers=headers, content=json.dumps(signed_body))


async def order_unfinish(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        symbol: Optional[str] = None,
        order_id: Optional[str] = None,
        custom_id: Optional[str] = None,
        position_id: Optional[str] = None,
) -> httpx.Response:
    """
    查询未完成订单 - GET /v2/order/unFinish

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        symbol: 交易币对（可选）
        order_id: 委托单id（可选，orderID customID positionID 三选一 或者都不填）
        custom_id: 自定义订单id（可选）
        position_id: 仓位id（可选）

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    # GET 请求的参数作为 query params，需要放到 body 里用于签名
    body: Dict[str, Any] = {
        "timestamp": timestamp_ms,
    }

    if symbol:
        body["symbol"] = symbol
    if order_id:
        body["orderID"] = order_id
    if custom_id:
        body["customID"] = custom_id
    if position_id:
        body["positionID"] = position_id

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/unFinish"

    # GET 请求，参数作为 query string
    return await client.get(url, headers=headers, params=signed_body)


async def order_finished_info(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        order_id: Optional[str] = None,
        custom_id: Optional[str] = None,
        position_id: Optional[str] = None,
) -> httpx.Response:
    """
    查询已经完成订单详情 - GET /v2/order/finishedInfo

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        order_id: 委托单id（orderID customID positionID 三选一）
        custom_id: 自定义订单id
        position_id: 仓位id

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    # GET 请求的参数作为 query params，需要放到 body 里用于签名
    body: Dict[str, Any] = {
        "timestamp": timestamp_ms,
    }

    if order_id:
        body["orderID"] = order_id
    if custom_id:
        body["customID"] = custom_id
    if position_id:
        body["positionID"] = position_id

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/finishedInfo"

    # GET 请求，参数作为 query string
    return await client.get(url, headers=headers, params=signed_body)


async def order_finished(
        client: httpx.AsyncClient,
        key: ApiKey,
        openapi_base_url: str,
        server_time_path: str,
        start_time: int,
        end_time: int,
        page_index: int,
        page_size: int,
        symbol: Optional[str] = None,
) -> httpx.Response:
    """
    查询历史完成订单列表 - GET /v2/order/finished

    Args:
        client: httpx 异步客户端
        key: API key
        openapi_base_url: OpenAPI 基础地址
        server_time_path: 服务器时间接口路径
        start_time: 开始时间（时间戳，毫秒）
        end_time: 结束时间（时间戳，毫秒）
        page_index: 分页索引
        page_size: 每页条数（最大50）
        symbol: 交易币对（可选）

    Returns:
        httpx.Response
    """
    timestamp_ms = await get_server_timestamp(client, openapi_base_url, server_time_path)

    # GET 请求的参数作为 query params，需要放到 body 里用于签名
    body: Dict[str, Any] = {
        "startTime": start_time,
        "endTime": end_time,
        "pageIndex": page_index,
        "pageSize": page_size,
        "timestamp": timestamp_ms,
    }

    if symbol:
        body["symbol"] = symbol

    headers, signed_body = build_signed_request(key, body, timestamp_ms)
    url = openapi_base_url + "/v2/order/finished"

    # GET 请求，参数作为 query string
    return await client.get(url, headers=headers, params=signed_body)


async def worker(
        name: str,
        client: httpx.AsyncClient,
        keys: List[ApiKey],
        task_q: "asyncio.Queue[int]",
        stats: Dict[str, Any],
        openapi_base_url: str,
        target_path: str,
        server_time_path: str,
        http_method: str,
        base_body: Dict[str, Any],
) -> None:
    key_count = len(keys)
    while True:
        try:
            idx = task_q.get_nowait()
        except asyncio.QueueEmpty:
            return

        key = keys[idx % key_count]

        # 先获取服务器时间，用于 timestamp 和签名（必须使用服务器时间，不使用本地时间）
        server_time_resp = await client.get(openapi_base_url + server_time_path)
        server_time_resp.raise_for_status()  # 如果 HTTP 状态码不是 200，抛出异常

        server_time_data = server_time_resp.json()
        # 兼容多种返回结构：可能是 {"data": {"serverTime": 123}} 或 {"serverTime": 123} 等
        data_field = server_time_data.get("data") or server_time_data
        server_ts = (
                data_field.get("serverTime")
                or data_field.get("timestamp")
                or data_field.get("time")
                or data_field.get("server_time")
        )

        if server_ts is None:
            raise ValueError(f"无法从服务器时间响应中解析时间戳: {server_time_data}")

        timestamp_ms = int(server_ts)

        headers, body = build_signed_request(key, base_body, timestamp_ms)
        url = openapi_base_url + target_path

        start = time.perf_counter()
        try:
            if http_method.upper() == "POST":
                resp = await client.post(url, headers=headers, content=json.dumps(body))
            else:
                resp = await client.get(url, headers=headers, params=body)
            elapsed = (time.perf_counter() - start) * 1000
            stats["latencies"].append(elapsed)

            # 预先取出文本，避免多次 resp.text 解析
            resp_text = resp.text
            if LOG_RESPONSE_BODY:
                # 打到日志文件
                logger.info(
                    "[%s] 响应内容截断: %s",
                    name,
                    resp_text[:LOG_RESPONSE_MAX_LEN],
                )
                # 也直接打印到控制台，方便你在终端即时看到返回
                print(f"[{name}] response: {resp_text[:LOG_RESPONSE_MAX_LEN]}")

            if resp.status_code != 200:
                stats["http_error"] += 1
                logger.error(
                    "[%s] HTTP %s, user=%s, uid=%s, resp=%s",
                    name,
                    resp.status_code,
                    key.username,
                    key.uid,
                    resp_text[:200],
                )
            else:
                try:
                    data = resp.json()
                except Exception:  # noqa: BLE001
                    stats["parse_error"] += 1
                    logger.error(
                        "[%s] JSON 解析失败, user=%s, uid=%s, resp=%s",
                        name,
                        key.username,
                        key.uid,
                        resp_text[:200],
                    )
                else:
                    code = data.get("code")
                    success = data.get("success")
                    if code == 0 and (success is True or success is None):
                        # 成功请求，打印部分返回数据便于排查
                        try:
                            logger.info(
                                "[%s] 请求成功, user=%s, uid=%s, resp=%s",
                                name,
                                key.username,
                                key.uid,
                                json.dumps(data, ensure_ascii=False)[:500],
                            )
                        except Exception:  # noqa: BLE001
                            # 如果 json.dumps 失败，则直接打印原始 text
                            logger.info(
                                "[%s] 请求成功, user=%s, uid=%s, raw_resp=%s",
                                name,
                                key.username,
                                key.uid,
                                resp.text[:500],
                            )
                        stats["success"] += 1
                    else:
                        stats["biz_error"] += 1
                        logger.warning(
                            "[%s] 业务失败, user=%s, uid=%s, code=%s, success=%s, msg=%s",
                            name,
                            key.username,
                            key.uid,
                            code,
                            success,
                            data.get("msg"),
                        )
        except Exception as e:  # noqa: BLE001
            elapsed = (time.perf_counter() - start) * 1000
            stats["latencies"].append(elapsed)
            stats["exception"] += 1
            logger.error("[%s] 请求异常: %s", name, e)
        finally:
            task_q.task_done()


async def run_perf_test(
        openapi_base_url: str,
        target_path: str,
        server_time_path: str,
        http_method: str,
        base_body: Dict[str, Any],
        concurrency: int,
        total_requests: int,
        proxy_url: Optional[str] = None,
        keys: List[ApiKey] = None,
) -> Dict[str, Any]:
    """执行单接口压测，支持单 key 或批量 key。

    - keys 参数必须传入，不再从 CSV 加载。
    - 可以从 order_script.py 的 _FIXED_API_KEYS 中获取 ApiKey。
    """
    if keys is None or len(keys) == 0:
        raise ValueError("keys 参数必须传入，不能为空。请从 _FIXED_API_KEYS 中获取 ApiKey 并传入。")

    # 初始化任务队列
    task_q: asyncio.Queue[int] = asyncio.Queue()
    for i in range(total_requests):
        task_q.put_nowait(i)

    stats: Dict[str, Any] = {
        "success": 0,
        "http_error": 0,
        "biz_error": 0,
        "parse_error": 0,
        "exception": 0,
        "latencies": [],
    }

    timeout = httpx.Timeout(10.0, connect=5.0)

    client_kwargs: Dict[str, Any] = {"timeout": timeout, "verify": False}
    # 兼容 httpx 新版本：使用 proxy 参数；如不需要代理，可把 proxy_url 设为 None
    if proxy_url:
        client_kwargs["proxy"] = proxy_url

    async with httpx.AsyncClient(**client_kwargs) as client:
        workers = [
            asyncio.create_task(
                worker(
                    f"worker-{i + 1}",
                    client,
                    keys,
                    task_q,
                    stats,
                    openapi_base_url,
                    target_path,
                    server_time_path,
                    http_method,
                    base_body,
                ),
            )
            for i in range(concurrency)
        ]

        start = time.perf_counter()
        await task_q.join()
        for w in workers:
            w.cancel()
        end = time.perf_counter()

    duration = end - start
    total_done = (
            stats["success"]
            + stats["http_error"]
            + stats["biz_error"]
            + stats["parse_error"]
            + stats["exception"]
    )

    latencies = stats["latencies"] or [0.0]
    latencies_sorted = sorted(latencies)
    count = len(latencies_sorted)

    def pct(p: float) -> float:
        if count == 0:
            return 0.0
        k = int(p * count) - 1
        k = max(0, min(k, count - 1))
        return latencies_sorted[k]

    logger.info("===== 性能测试结果 =====")
    logger.info("总耗时: %.2f 秒", duration)
    logger.info("总请求数: %s, 实际完成: %s", total_requests, total_done)
    logger.info("QPS: %.2f", total_done / duration if duration > 0 else 0.0)
    logger.info("成功数: %s", stats["success"])
    logger.info(
        "错误统计: http_error=%s, biz_error=%s, parse_error=%s, exception=%s",
        stats["http_error"],
        stats["biz_error"],
        stats["parse_error"],
        stats["exception"],
    )
    logger.info(
        "延迟(ms): min=%.2f, avg=%.2f, p50=%.2f, p90=%.2f, p95=%.2f, p99=%.2f, max=%.2f",
        min(latencies_sorted),
        sum(latencies_sorted) / count,
        pct(0.5),
        pct(0.9),
        pct(0.95),
        pct(0.99),
        max(latencies_sorted),
    )

    # 附加整体统计信息
    stats["duration_sec"] = duration
    stats["total_requests"] = total_requests
    stats["total_done"] = total_done
    stats["qps"] = total_done / duration if duration > 0 else 0.0

    return stats


def main() -> None:
    """作为独立脚本运行时，不做任何具体接口配置，只给出提示。"""
    logger.info(
        "这是公共压测库模块，请在单独的配置文件中调用 run_perf_test() 来执行具体接口压测。",
    )


if __name__ == "__main__":
    main()


