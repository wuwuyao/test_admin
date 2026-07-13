# 如何查看撤单脚本执行日志

## 查看方式

### 方式 1：查看控制台输出（推荐）

当你在终端运行 FastAPI 应用时，所有日志会直接输出到控制台。

**启动应用：**
```bash
python run.py
```

**查看日志：**
- 日志会实时显示在终端/控制台中
- 查找带有 `[撤单脚本]` 或 `[Controller]` 前缀的日志

**示例日志输出：**
```
INFO: [Controller] 开始执行撤单脚本: user_id=用户1, symbol=BTC, env=测试
INFO: [撤单脚本] 开始执行一键撤单: uid=用户1, symbol=BTC, env=测试
INFO: [撤单脚本] HTTP客户端已创建，base_url=http://54.179.91.133:6008
INFO: [撤单脚本] 正在获取未完成订单: uid=用户1, env=测试
INFO: [撤单脚本] 请求URL: http://54.179.91.133:6008/order/robot/unFinish, 参数: {'uid': '用户1'}
INFO: [撤单脚本] 获取未完成订单响应: {...}
INFO: [撤单脚本] 找到 3 个未完成订单: ['id1', 'id2', 'id3']
INFO: [撤单脚本] 开始批量撤单: URL=http://54.179.91.133:6008/order/robot/batchCancelOrder, 数据={...}
INFO: [撤单脚本] 批量撤单响应: {...}
INFO: [撤单脚本] 一键撤单完成: {...}
INFO: [Controller] 撤单脚本执行成功: {...}
```

### 方式 2：启用文件日志（可选）

如果需要将日志保存到文件，可以修改 `app/log/log.py`：

```python
def setup_logger(self):
    loguru_logger.remove()
    loguru_logger.add(sink=sys.stdout, level=self.level)
    
    # 添加文件日志
    loguru_logger.add(
        "logs/future_orders.log",
        level=self.level,
        rotation="100 MB",
        retention="10 days",
        encoding="utf-8"
    )
    return loguru_logger
```

然后查看日志文件：
```bash
tail -f logs/future_orders.log
```

## 日志标识说明

- `[撤单脚本]`: 撤单脚本相关的日志
- `[Controller]`: Controller 层的日志
- `[HTTP客户端]`: HTTP 请求相关的日志

## 关键日志点

1. **脚本开始**: `[撤单脚本] 开始执行一键撤单`
2. **HTTP客户端创建**: `[撤单脚本] HTTP客户端已创建`
3. **获取未完成订单**: `[撤单脚本] 正在获取未完成订单`
4. **找到订单**: `[撤单脚本] 找到 X 个未完成订单`
5. **批量撤单**: `[撤单脚本] 开始批量撤单`
6. **撤单完成**: `[撤单脚本] 一键撤单完成`
7. **错误日志**: `[撤单脚本] 一键撤单失败` (会包含详细错误信息)

## 调试技巧

1. **查看完整错误信息**: 错误日志会包含 `exc_info=True`，显示完整的堆栈跟踪
2. **检查 HTTP 请求**: 查看请求 URL 和参数，确认是否正确
3. **检查响应数据**: 查看 API 返回的响应数据格式
4. **环境确认**: 确认使用的环境 URL 是否正确

## 常见问题

### 看不到日志？

1. 确认应用正在运行
2. 检查日志级别设置（DEBUG 模式会显示更多日志）
3. 确认控制台输出没有被重定向

### 日志太多？

可以调整日志级别，只显示 INFO 及以上级别：
- 在 `app/settings/config.py` 中设置 `DEBUG = False`

