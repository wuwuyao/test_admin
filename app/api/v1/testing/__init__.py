"""测试相关路由：需求 LLM + 平台 CRUD（API 自动化在 v1/__init__.py 单独挂载）。"""

from fastapi import APIRouter

from .platform import router as platform_router
from .testing import router as llm_router

testing_router = APIRouter()
testing_router.include_router(llm_router)
testing_router.include_router(platform_router)

__all__ = ["testing_router", "llm_router", "platform_router"]
