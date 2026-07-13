from dataclasses import dataclass

import httpx

from app.log import logger
from app.settings import settings


@dataclass
class ProxyUser:
    upstream_user_id: int
    username: str
    alias: str | None = None
    phone: str | None = None
    dept_id: int | None = None
    auth_token: str = ""


class ProxyLoginError(Exception):
    pass


class ProxyLoginService:
    def __init__(self) -> None:
        self.base_url = settings.UPSTREAM_AUTH_BASE_URL.rstrip("/")
        self.login_path = settings.UPSTREAM_AUTH_LOGIN_PATH
        self.submit_mode = settings.UPSTREAM_AUTH_SUBMIT_MODE
        self.timeout = max(settings.UPSTREAM_AUTH_TIMEOUT_MS / 1000, 1)

    async def login(self, username: str, password: str, google_code: str | None = None) -> ProxyUser:
        params = {"username": username, "password": password}
        if google_code:
            params["googleCode"] = google_code
        response_data = await self._request_upstream(params)
        return self._parse_proxy_user(response_data)

    async def _request_upstream(self, params: dict[str, str]) -> dict:
        url = f"{self.base_url}/{self.login_path.lstrip('/')}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if self.submit_mode == "query":
                    response = await client.post(url, params=params)
                elif self.submit_mode == "json_body":
                    response = await client.post(url, json=params)
                else:
                    response = await client.post(url, data=params)
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException as exc:
            logger.warning(f"proxy login timeout: {exc}")
            raise ProxyLoginError("上游登录服务超时，请稍后重试") from exc
        except httpx.HTTPStatusError as exc:
            logger.warning(f"proxy login bad status: {exc.response.status_code}")
            raise ProxyLoginError("上游登录服务不可用，请稍后重试") from exc
        except httpx.HTTPError as exc:
            logger.warning(f"proxy login http error: {exc}")
            raise ProxyLoginError("上游登录请求失败，请稍后重试") from exc
        except Exception as exc:
            logger.exception("proxy login unexpected error")
            raise ProxyLoginError("上游登录失败，请稍后重试") from exc

    def _parse_proxy_user(self, response_data: dict) -> ProxyUser:
        admin = response_data.get("data", {}).get("admin")
        if not admin:
            msg = response_data.get("msg") or "上游登录失败"
            raise ProxyLoginError(msg)
        upstream_user_id = admin.get("id")
        auth_token = admin.get("authToken")
        username = admin.get("username")
        if upstream_user_id is None or not auth_token or not username:
            raise ProxyLoginError("上游登录响应缺少关键字段")
        return ProxyUser(
            upstream_user_id=upstream_user_id,
            username=username,
            alias=admin.get("realName"),
            phone=admin.get("mobilePhone"),
            dept_id=admin.get("departmentId"),
            auth_token=auth_token,
        )


proxy_login_service = ProxyLoginService()
