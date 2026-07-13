import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from tortoise import Tortoise

from app.core.exceptions import SettingNotFound
from app.core.init_app import (
    init_data,
    make_middlewares,
    register_exceptions,
    register_routers,
)
from app.log import logger

try:
    from app.settings.config import settings
except ImportError:
    raise SettingNotFound("Can not import settings")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时初始化
    try:
        await init_data()
    except Exception as e:
        logger.error(f"Application initialization failed: {str(e)}", exc_info=True)
        raise
    
    yield
    
    # 关闭时清理资源
    try:
        # 停止所有运行中的铺单任务
        from app.services.future.order_script import OrderScript
        await OrderScript.stop_all_running_tasks()
    except Exception as e:
        logger.warning(f"Error stopping running tasks: {str(e)}")
    
    try:
        await Tortoise.close_connections()
    except Exception as e:
        logger.warning(f"Error closing database connections: {str(e)}")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_TITLE,
        description=settings.APP_DESCRIPTION,
        version=settings.VERSION,
        openapi_url="/openapi.json",
        middleware=make_middlewares(),
        lifespan=lifespan,
    )
    register_exceptions(app)
    register_routers(app, prefix="/api")
    return app


app = create_app()
