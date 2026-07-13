from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class CredentialsSchema(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str = Field(..., description="用户名称", example="admin")
    password: str = Field(..., description="密码", example="123456")
    google_code: str | None = Field(
        default=None,
        description="谷歌验证码",
        validation_alias=AliasChoices("google_code", "googleCode"),
        serialization_alias="googleCode",
    )
    login_mode: str | None = Field(
        default=None,
        description="登录模式: local/proxy",
        validation_alias=AliasChoices("login_mode", "loginMode"),
        serialization_alias="loginMode",
    )


class JWTOut(BaseModel):
    access_token: str
    refresh_token: str
    username: str


class JWTPayload(BaseModel):
    user_id: int
    username: str
    is_superuser: bool
    token_type: str = "access"
    exp: datetime


class RefreshIn(BaseModel):
    refresh_token: str = Field(..., description="刷新令牌")
