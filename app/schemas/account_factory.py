from pydantic import BaseModel, Field, field_validator


class AccountPreviewIn(BaseModel):
    email_prefix: str = Field(default="hb_test", alias="emailPrefix")
    email_domain: str = Field(default="163.com", alias="emailDomain")
    start_number: int = Field(default=1, alias="startNumber", ge=0)
    batch_size: int = Field(default=10, alias="batchSize", ge=1, le=100000)
    number_width: int = Field(default=4, alias="numberWidth", ge=1, le=12)

    class Config:
        populate_by_name = True


class AccountRegisterTaskCreate(AccountPreviewIn):
    name: str = Field(default="")
    env: str = Field(default="test")
    base_url: str = Field(default="", alias="baseUrl")
    register_path: str = Field(default="/uc/register/email", alias="registerPath")
    concurrency: int = Field(default=1, ge=1, le=50)
    default_password: str = Field(default="Test123456", alias="defaultPassword")
    simulate: bool = Field(default=True)

    @field_validator("email_prefix", "email_domain", "env", "register_path", "default_password")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("不能为空")
        return value.strip()

    class Config:
        populate_by_name = True


class AccountTaskListQuery(BaseModel):
    keyword: str = ""
    status: str = ""
    env: str = ""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, alias="pageSize", ge=1, le=100)

    class Config:
        populate_by_name = True
