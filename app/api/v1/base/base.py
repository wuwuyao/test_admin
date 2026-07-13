from datetime import datetime, timedelta, timezone

from fastapi import APIRouter

from app.controllers.user import user_controller
from app.core.ctx import CTX_USER_ID
from app.core.dependency import DependAuth
from app.log import logger
from app.models.admin import Api, Menu, Role, User
from app.schemas.base import Fail, Success
from app.schemas.login import *
from app.schemas.users import UpdatePassword
from app.services.auth import ProxyLoginError, proxy_login_service
from app.settings import settings
from app.utils.jwt_utils import create_access_token
from app.utils.password import get_password_hash, verify_password

router = APIRouter()


@router.post("/access_token", summary="获取token")
async def login_access_token(credentials: CredentialsSchema):
    auth_mode = settings.AUTH_MODE.lower()
    requested_mode = (credentials.login_mode or "").lower()
    use_proxy_login = auth_mode == "proxy" or (auth_mode == "hybrid" and requested_mode == "proxy")
    if use_proxy_login:
        if not credentials.google_code:
            return Fail(msg="代理登录模式需要谷歌验证码")
        try:
            proxy_user = await proxy_login_service.login(
                username=credentials.username,
                password=credentials.password,
                google_code=credentials.google_code,
            )
        except ProxyLoginError as exc:
            return Fail(msg=str(exc))
        upstream_user_id = str(proxy_user.upstream_user_id)
        user: User | None = await user_controller.get_by_upstream_identity(
            upstream_system=settings.UPSTREAM_AUTH_SYSTEM,
            upstream_user_id=upstream_user_id,
        )
        if not user:
            user = await user_controller.get_by_username(proxy_user.username)
        if not user:
            return Fail(code=403, msg=f"账号 {proxy_user.username} 未在本系统绑定，请联系管理员")
        if not user.is_active:
            return Fail(msg="用户已被禁用")
        # 同步可复用的基础资料，不影响本系统 RBAC 权限。
        sync_changed = False
        if user.upstream_system != settings.UPSTREAM_AUTH_SYSTEM:
            user.upstream_system = settings.UPSTREAM_AUTH_SYSTEM
            sync_changed = True
        if user.upstream_user_id != upstream_user_id:
            user.upstream_user_id = upstream_user_id
            sync_changed = True
        if user.upstream_username != proxy_user.username:
            user.upstream_username = proxy_user.username
            sync_changed = True
        if proxy_user.alias and proxy_user.alias != user.alias:
            user.alias = proxy_user.alias
            sync_changed = True
        if proxy_user.phone and proxy_user.phone != user.phone:
            user.phone = proxy_user.phone
            sync_changed = True
        if proxy_user.dept_id is not None and proxy_user.dept_id != user.dept_id:
            user.dept_id = proxy_user.dept_id
            sync_changed = True
        if sync_changed:
            await user.save()
    else:
        if auth_mode not in {"local", "hybrid"}:
            logger.warning(f"Unknown AUTH_MODE={auth_mode}, fallback to local auth")
        user = await user_controller.authenticate(credentials)

    await user_controller.update_last_login(user.id)
    access_token_expires = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    refresh_token_expires = timedelta(minutes=settings.JWT_REFRESH_TOKEN_EXPIRE_MINUTES)
    expire = datetime.now(timezone.utc) + access_token_expires
    refresh_expire = datetime.now(timezone.utc) + refresh_token_expires

    data = JWTOut(
        access_token=create_access_token(
            data=JWTPayload(
                user_id=user.id,
                username=user.username,
                is_superuser=user.is_superuser,
                exp=expire,
            )
        ),
        refresh_token=create_access_token(
            data=JWTPayload(
                user_id=user.id,
                username=user.username,
                is_superuser=user.is_superuser,
                token_type="refresh",
                exp=refresh_expire,
            )
        ),
        username=user.username,
    )
    return Success(data=data.model_dump())


@router.post("/refresh_token", summary="刷新token")
async def refresh_access_token(req_in: RefreshIn):
    from app.utils.jwt_utils import decode_token
    import jwt

    try:
        payload = decode_token(req_in.refresh_token)
    except jwt.ExpiredSignatureError:
        return Fail(code=401, msg="刷新令牌已过期")
    except jwt.DecodeError:
        return Fail(code=401, msg="无效的刷新令牌")
    except Exception:
        return Fail(code=401, msg="刷新令牌校验失败")

    if payload.get("token_type") != "refresh":
        return Fail(code=401, msg="令牌类型错误")
    user_id = payload.get("user_id")
    user = await User.filter(id=user_id).first()
    if not user or not user.is_active:
        return Fail(code=401, msg="用户不存在或已禁用")

    now = datetime.now(timezone.utc)
    access_expire = now + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    refresh_expire = now + timedelta(minutes=settings.JWT_REFRESH_TOKEN_EXPIRE_MINUTES)
    data = JWTOut(
        access_token=create_access_token(
            data=JWTPayload(
                user_id=user.id,
                username=user.username,
                is_superuser=user.is_superuser,
                exp=access_expire,
            )
        ),
        refresh_token=create_access_token(
            data=JWTPayload(
                user_id=user.id,
                username=user.username,
                is_superuser=user.is_superuser,
                token_type="refresh",
                exp=refresh_expire,
            )
        ),
        username=user.username,
    )
    return Success(data=data.model_dump())


@router.get("/userinfo", summary="查看用户信息", dependencies=[DependAuth])
async def get_userinfo():
    user_id = CTX_USER_ID.get()
    user_obj = await user_controller.get(id=user_id)
    data = await user_obj.to_dict(exclude_fields=["password"])
    data["avatar"] = "https://b0.bdstatic.com/ugc/cXQkOFFycfYbqshIFjnXqQd9e028f9b414fb03cadc17881f88cd92.jpg@h_1280"
    return Success(data=data)


@router.get("/usermenu", summary="查看用户菜单", dependencies=[DependAuth])
async def get_user_menu():
    user_id = CTX_USER_ID.get()
    user_obj = await User.filter(id=user_id).first()
    menus: list[Menu] = []
    if user_obj.is_superuser:
        menus = await Menu.all()
    else:
        role_objs: list[Role] = await user_obj.roles
        for role_obj in role_objs:
            menu = await role_obj.menus
            menus.extend(menu)
        menus = list(set(menus))
    parent_menus: list[Menu] = []
    for menu in menus:
        if menu.parent_id == 0:
            parent_menus.append(menu)
    res = []
    for parent_menu in parent_menus:
        parent_menu_dict = await parent_menu.to_dict()
        parent_menu_dict["children"] = []
        for menu in menus:
            if menu.parent_id == parent_menu.id:
                parent_menu_dict["children"].append(await menu.to_dict())
        res.append(parent_menu_dict)
    return Success(data=res)


@router.get("/userapi", summary="查看用户API", dependencies=[DependAuth])
async def get_user_api():
    user_id = CTX_USER_ID.get()
    user_obj = await User.filter(id=user_id).first()
    if user_obj.is_superuser:
        api_objs: list[Api] = await Api.all()
        apis = [api.method.lower() + api.path for api in api_objs]
        return Success(data=apis)
    role_objs: list[Role] = await user_obj.roles
    apis = []
    for role_obj in role_objs:
        api_objs: list[Api] = await role_obj.apis
        apis.extend([api.method.lower() + api.path for api in api_objs])
    apis = list(set(apis))
    return Success(data=apis)


@router.post("/update_password", summary="修改密码", dependencies=[DependAuth])
async def update_user_password(req_in: UpdatePassword):
    user_id = CTX_USER_ID.get()
    user = await user_controller.get(user_id)
    verified = verify_password(req_in.old_password, user.password)
    if not verified:
        return Fail(msg="旧密码验证错误！")
    user.password = get_password_hash(req_in.new_password)
    await user.save()
    return Success(msg="修改成功")
