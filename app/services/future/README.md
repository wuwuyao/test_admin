# Future 订单脚本使用说明

## 功能说明

`OrderScript` 类实现了交易铺单自动化脚本功能，主要包括：

1. **一键撤单** (`cancel_all_orders`): 根据uid获取所有未完成订单并批量撤单
2. **铺单** (`place_orders`): 先撤单，再根据配置进行铺单操作
3. **开始脚本** (`start_order_script`): 启动循环执行铺单脚本
4. **停止脚本** (`stop_order_script`): 停止正在运行的铺单脚本

## 配置

### 环境变量

需要在环境变量或 `.env` 文件中配置机器人API的基础URL：

```bash
ROBOT_API_BASE_URL=http://your-robot-api-url.com
```

或者在 `app/settings/config.py` 中直接配置。

## API 接口说明

脚本需要调用以下外部API接口：

### 1. 获取未完成订单
- **接口**: `GET /order/robot/unFinish?uid={uid}`
- **返回格式**: 支持多种格式
  - `[{"id": "xxx"}, ...]`
  - `{"data": [{"id": "xxx"}, ...]}`
  - `{"ids": ["xxx", ...]}`

### 2. 批量撤单
- **接口**: `POST /order/robot/batchCancelOrder`
- **参数**:
```json
{
  "ids": ["string"],
  "symbol": "",
  "uid": ""
}
```

### 3. 铺单接口（待实现）
- **接口**: `POST /order/robot/placeOrders` (需要根据实际API实现)
- **参数**: 根据铺单配置生成

## 使用方式

### 在 Controller 中使用

脚本已经集成到 `FutureOrderController` 中，当调用 `action` 方法时：

- **开始操作** (`action_type="start"`): 会自动启动铺单脚本，循环执行铺单操作
- **停止操作** (`action_type="stop"`): 会停止正在运行的铺单脚本
- **撤单操作** (`action_type="revoke"`): 会执行一键撤单脚本

### 直接调用脚本方法

```python
from app.services.future.order_script import OrderScript

# 一键撤单
result = await OrderScript.cancel_all_orders(uid="user123", symbol="BTC")

# 铺单
result = await OrderScript.place_orders(order_id=1)

# 开始脚本
result = await OrderScript.start_order_script(order_id=1)

# 停止脚本
result = await OrderScript.stop_order_script(order_id=1)
```

## 工作流程

### 开始任务流程
1. 前端点击"开始"按钮
2. 调用 `action` API，`action_type="start"`
3. Controller 调用 `OrderScript.start_order_script()`
4. 创建循环任务，按配置的 `interval_ms` 间隔执行
5. 每次循环执行 `place_orders()` 方法

### 铺单流程
1. 获取铺单配置（从数据库）
2. 先执行撤单操作（调用 `cancel_all_orders`）
3. 根据配置参数调用铺单接口（需要实现）

### 停止任务流程
1. 前端点击"停止"按钮
2. 调用 `action` API，`action_type="stop"`
3. Controller 调用 `OrderScript.stop_order_script()`
4. 取消循环任务，停止执行

## 注意事项

1. **铺单接口**: 当前 `place_orders` 方法中的铺单接口调用部分标记为 TODO，需要根据实际API实现
2. **任务管理**: 运行中的任务存储在 `_running_tasks` 字典中，以 `order_id` 为键
3. **错误处理**: 所有方法都包含异常处理和日志记录
4. **状态检查**: 循环任务会检查订单状态，如果状态不是运行中（status != 1），会自动停止

## 待完善功能

1. 实现实际的铺单API调用（在 `place_orders` 方法中）
2. 添加任务状态监控和报告
3. 支持更复杂的铺单策略
4. 添加任务执行历史记录

