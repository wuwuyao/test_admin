from fastapi import APIRouter

from app.core.dependency import DependPermission

from .apis import apis_router
from .auditlog import auditlog_router
from .base import base_router
from .depts import depts_router
from .future import future_router
from .menus import menus_router
from .roles import roles_router
from .testing import testing_router
from .testing.account_factory import router as account_factory_router
from .testing.api_automation import router as api_automation_router
from .users import users_router

v1_router = APIRouter()

v1_router.include_router(base_router, prefix="/base")
v1_router.include_router(users_router, prefix="/user", dependencies=[DependPermission])
v1_router.include_router(roles_router, prefix="/role", dependencies=[DependPermission])
v1_router.include_router(menus_router, prefix="/menu", dependencies=[DependPermission])
v1_router.include_router(apis_router, prefix="/api", dependencies=[DependPermission])
v1_router.include_router(depts_router, prefix="/dept", dependencies=[DependPermission])
v1_router.include_router(auditlog_router, prefix="/auditlog", dependencies=[DependPermission])
v1_router.include_router(future_router, prefix="/future", dependencies=[DependPermission])
v1_router.include_router(testing_router, prefix="/testing")
# 鏄惧紡鎸傝浇锛岄伩鍏?testing 鍖?__init__ 鏈儹鏇存柊鏃?api-auto 璺敱 404
v1_router.include_router(api_automation_router, prefix="/testing")
v1_router.include_router(account_factory_router, prefix="/testing")

__all__ = ["v1_router"]
