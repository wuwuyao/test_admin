import shutil

from aerich import Command
from fastapi import FastAPI
from fastapi.middleware import Middleware
from fastapi.middleware.cors import CORSMiddleware
from tortoise.expressions import Q

from app.api import api_router
from app.controllers.api import api_controller
from app.controllers.user import UserCreate, user_controller
from app.core.exceptions import (
    DoesNotExist,
    DoesNotExistHandle,
    HTTPException,
    HttpExcHandle,
    IntegrityError,
    IntegrityHandle,
    RequestValidationError,
    RequestValidationHandle,
    ResponseValidationError,
    ResponseValidationHandle,
)
from app.log import logger
from app.models.admin import Api, Menu, Role
from app.schemas.menus import MenuType
from app.settings.config import settings

from .middlewares import BackGroundTaskMiddleware, HttpAuditLogMiddleware


def make_middlewares():
    middleware = [
        Middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
            allow_methods=settings.CORS_ALLOW_METHODS,
            allow_headers=settings.CORS_ALLOW_HEADERS,
        ),
        # Temporarily disable custom middlewares to avoid request hanging.
        # Middleware(BackGroundTaskMiddleware),
        # Middleware(
        #     HttpAuditLogMiddleware,
        #     methods=["GET", "POST", "PUT", "DELETE"],
        #     exclude_paths=[
        #         "/api/v1/base/access_token",
        #         "/docs",
        #         "/openapi.json",
        #     ],
        # ),
    ]
    return middleware


def register_exceptions(app: FastAPI):
    app.add_exception_handler(DoesNotExist, DoesNotExistHandle)
    app.add_exception_handler(HTTPException, HttpExcHandle)
    app.add_exception_handler(IntegrityError, IntegrityHandle)
    app.add_exception_handler(RequestValidationError, RequestValidationHandle)
    app.add_exception_handler(ResponseValidationError, ResponseValidationHandle)


def register_routers(app: FastAPI, prefix: str = "/api"):
    app.include_router(api_router, prefix=prefix)


async def init_superuser():
    user = await user_controller.model.exists()
    if not user:
        await user_controller.create_user(
            UserCreate(
                username="admin",
                email="admin@admin.com",
                password="123456",
                is_active=True,
                is_superuser=True,
            )
        )


async def init_menus():
    menus = await Menu.exists()
    if not menus:
        parent_menu = await Menu.create(
            menu_type=MenuType.CATALOG,
            name="系统管理",
            path="/system",
            order=1,
            parent_id=0,
            icon="carbon:gui-management",
            is_hidden=False,
            component="Layout",
            keepalive=False,
            redirect="/system/user",
        )
        children_menu = [
            Menu(
                menu_type=MenuType.MENU,
                name="用户管理",
                path="user",
                order=1,
                parent_id=parent_menu.id,
                icon="material-symbols:person-outline-rounded",
                is_hidden=False,
                component="/system/user",
                keepalive=False,
            ),
            Menu(
                menu_type=MenuType.MENU,
                name="角色管理",
                path="role",
                order=2,
                parent_id=parent_menu.id,
                icon="carbon:user-role",
                is_hidden=False,
                component="/system/role",
                keepalive=False,
            ),
            Menu(
                menu_type=MenuType.MENU,
                name="菜单管理",
                path="menu",
                order=3,
                parent_id=parent_menu.id,
                icon="material-symbols:list-alt-outline",
                is_hidden=False,
                component="/system/menu",
                keepalive=False,
            ),
            Menu(
                menu_type=MenuType.MENU,
                name="API管理",
                path="api",
                order=4,
                parent_id=parent_menu.id,
                icon="ant-design:api-outlined",
                is_hidden=False,
                component="/system/api",
                keepalive=False,
            ),
           

        ]
        await Menu.bulk_create(children_menu)
       


async def init_apis():
    apis = await api_controller.model.exists()
    if not apis:
        await api_controller.refresh_api()


async def init_db():
    from aerich.exceptions import NotSupportError
    
    command = Command(tortoise_config=settings.TORTOISE_ORM)
    try:
        await command.init_db(safe=True)
    except FileExistsError:
        pass
    except Exception as e:
        logger.warning(f"init_db error: {str(e)}. Continuing startup.")

    try:
        await command.init()
    except Exception as e:
        logger.warning(f"command.init() error: {str(e)}. Continuing startup.")
        return  # 如果 init 失败，跳过后续迁移步骤

    try:
        await command.migrate()
    except AttributeError:
        logger.warning("unable to retrieve model history from database, model history will be created from scratch")
        try:
            shutil.rmtree("migrations")
        except Exception:
            pass
        try:
            await command.init_db(safe=True)
        except Exception as e:
            logger.warning(f"Re-init_db error: {str(e)}. Continuing startup.")
    except NotSupportError as e:
        # SQLite 不支持某些操作（如 ALTER COLUMN COMMENT），记录警告但继续运行
        logger.warning(f"Aerich migration limitation (SQLite): {str(e)}. Skipping unsupported operations.")
    except Exception as e:
        # 捕获其他迁移错误，记录但不中断启动
        logger.warning(f"Migration error (non-critical): {str(e)}. Continuing startup.")

    try:
        await command.upgrade(run_in_transaction=True)
    except NotSupportError as e:
        logger.warning(f"Aerich upgrade limitation (SQLite): {str(e)}. Skipping unsupported operations.")
    except Exception as e:
        logger.warning(f"Upgrade error (non-critical): {str(e)}. Continuing startup.")

    try:
        from tortoise import Tortoise

        if not getattr(Tortoise, "_inited", False):
            await Tortoise.init(config=settings.TORTOISE_ORM)
        await Tortoise.generate_schemas(safe=True)
    except Exception as e:
        logger.warning(f"Generate schemas error (non-critical): {str(e)}. Continuing startup.")


async def init_roles():
    roles = await Role.exists()
    if not roles:
        admin_role = await Role.create(
            name="管理员",
            desc="管理员角色",
        )
        user_role = await Role.create(
            name="普通用户",
            desc="普通用户角色",
        )

        # 分配所有API给管理员角色
        all_apis = await Api.all()
        await admin_role.apis.add(*all_apis)
        # 分配所有菜单给管理员和普通用户
        all_menus = await Menu.all()
        await admin_role.menus.add(*all_menus)
        await user_role.menus.add(*all_menus)

        # 为普通用户分配基本API
        basic_apis = await Api.filter(Q(method__in=["GET"]) | Q(tags="基础模块"))
        await user_role.apis.add(*basic_apis)


async def init_data():
    """初始化应用数据，每个步骤独立处理异常，确保应用能正常启动"""
    try:
        await init_db()
    except Exception as e:
        logger.error(f"Database initialization failed: {str(e)}", exc_info=True)
        # 数据库初始化失败不应该阻止应用启动，但需要记录错误
    
    try:
        await init_superuser()
    except Exception as e:
        logger.warning(f"Superuser initialization failed: {str(e)}. Continuing startup.")
    
    try:
        await init_menus()
    except Exception as e:
        logger.warning(f"Menus initialization failed: {str(e)}. Continuing startup.")
    
    try:
        await init_apis()
    except Exception as e:
        logger.warning(f"APIs initialization failed: {str(e)}. Continuing startup.")
    
    try:
        await init_roles()
    except Exception as e:
        logger.warning(f"Roles initialization failed: {str(e)}. Continuing startup.")
