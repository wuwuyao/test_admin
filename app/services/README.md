# Services 目录说明

此目录用于存放各种业务脚本和服务，按模块组织。

## 目录结构

```
app/services/
├── __init__.py
├── future/              # Future 模块相关脚本
│   ├── __init__.py
│   └── order_script.py  # 订单相关脚本
├── other_module/        # 其他模块脚本（示例）
│   ├── __init__.py
│   └── xxx_script.py
└── README.md
```

## 使用方式

### 在 Controller 中使用

```python
from app.services.future.order_script import OrderScript

# 在 controller 方法中调用
async def some_method(self, order_id: int):
    result = await OrderScript.execute_order_script(order_id, params={})
    return result
```

### 添加新模块脚本

1. 在 `app/services/` 下创建新模块目录，例如 `app/services/trading/`
2. 创建 `__init__.py` 和脚本文件
3. 在 controller 中导入使用

## 命名规范

- 模块目录名：小写，使用下划线（如 `future`, `trading_engine`）
- 脚本文件名：小写，使用下划线，以 `_script.py` 结尾（如 `order_script.py`）
- 类名：大驼峰（如 `OrderScript`, `TradingScript`）

