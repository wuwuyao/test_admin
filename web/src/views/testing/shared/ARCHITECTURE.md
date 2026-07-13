# 测试平台存储架构

## 分层

```
Vue 页面 → api/index.js → testing-repository.js
                              ├─ llm.client（始终请求后端 LLM）
                              └─ storage adapter
                                    ├─ local.adapter（localStorage）
                                    └─ http.adapter（/api/v1/testing/*）
```

后端：

```
API routes (platform.py) → platform_service → repository factory
                                                  ├─ memory（默认）
                                                  └─ database（占位，接 Tortoise）
```

## 切换存储

| 环境 | 前端 | 后端 |
|------|------|------|
| 开发默认 | `VITE_TESTING_STORAGE=local` | `TESTING_STORAGE=memory` |
| 统一 API | `VITE_TESTING_STORAGE=api` | `TESTING_STORAGE=memory` |
| 落库 | `VITE_TESTING_STORAGE=api` | `TESTING_STORAGE=database`（实现 `database.py` 后） |

## 后期接库步骤

1. 在 `app/models/` 增加 Tortoise 模型（字段与 `schemas/testing_platform.py` 一致）
2. 实现 `repositories/database.py`
3. `.env` 设置 `TESTING_STORAGE=database`
4. 前端保持 `VITE_TESTING_STORAGE=api`

页面与 `api/index.js` 无需修改。
