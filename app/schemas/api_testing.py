"""API 自动化测试 Schema（与将来数据库表对齐）。"""

from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

HttpMethod = Literal["GET", "POST", "PUT", "DELETE", "PATCH"]
ParamIn = Literal["query", "path", "header", "body"]
ParamType = Literal["string", "number", "boolean", "object", "array"]
AuthType = Literal["none", "bearer", "api_key", "basic", "custom"]
ApiCaseType = Literal["positive", "negative", "boundary", "auth", "business"]
AssertionType = Literal["status_code", "json_path", "response_time", "field_exists", "field_type"]
AssertionOperator = Literal[
    "equals",
    "not_equals",
    "contains",
    "exists",
    "not_exists",
    "greater_than",
    "less_than",
]


class ApiSchemaBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")


class ApiParameterSchema(ApiSchemaBase):
    name: str
    in_: ParamIn = Field(alias="in")
    type: ParamType = "string"
    required: bool = False
    example: Any = None
    description: str = ""


class ApiDefinitionCreate(ApiSchemaBase):
    name: str
    description: str = ""
    method: HttpMethod = "GET"
    path: str
    headers: dict[str, Any] = Field(default_factory=dict)
    parameters: list[ApiParameterSchema] = Field(default_factory=list)
    body_type: str = Field(default="json", alias="bodyType")
    body_schema: dict[str, Any] | None = Field(default=None, alias="bodySchema")
    auth_type: AuthType = Field(default="none", alias="authType")
    auth_config: dict[str, Any] = Field(default_factory=dict, alias="authConfig")
    business_rules: str = Field(default="", alias="businessRules")


class ApiDefinitionUpdate(ApiSchemaBase):
    id: str
    name: str | None = None
    description: str | None = None
    method: HttpMethod | None = None
    path: str | None = None
    headers: dict[str, Any] | None = None
    parameters: list[ApiParameterSchema] | None = None
    body_type: str | None = Field(default=None, alias="bodyType")
    body_schema: dict[str, Any] | None = Field(default=None, alias="bodySchema")
    auth_type: AuthType | None = Field(default=None, alias="authType")
    auth_config: dict[str, Any] | None = Field(default=None, alias="authConfig")
    business_rules: str | None = Field(default=None, alias="businessRules")


class ApiDefinitionOut(ApiDefinitionCreate):
    id: str
    created_by: int | None = Field(default=None, alias="createdBy")
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class BaseUrlModuleSchema(ApiSchemaBase):
    module: str = "默认模块"
    base_url: str = Field(default="", alias="baseUrl")
    is_default: bool = Field(default=False, alias="isDefault")


class EnvVariableRowSchema(ApiSchemaBase):
    name: str = ""
    remote_value: str = Field(default="", alias="remoteValue")
    local_value: str = Field(default="", alias="localValue")
    follow_remote: bool = Field(default=True, alias="followRemote")


class TestEnvironmentCreate(ApiSchemaBase):
    name: str
    base_url: str = Field(default="", alias="baseUrl")
    variables: dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    base_url_modules: list[BaseUrlModuleSchema | dict[str, Any]] = Field(
        default_factory=list, alias="baseUrlModules"
    )
    variable_rows: list[EnvVariableRowSchema | dict[str, Any]] = Field(
        default_factory=list, alias="variableRows"
    )


class TestEnvironmentUpdate(ApiSchemaBase):
    id: str
    name: str | None = None
    base_url: str | None = Field(default=None, alias="baseUrl")
    variables: dict[str, Any] | None = None
    description: str | None = None
    base_url_modules: list[BaseUrlModuleSchema | dict[str, Any]] | None = Field(
        default=None, alias="baseUrlModules"
    )
    variable_rows: list[EnvVariableRowSchema | dict[str, Any]] | None = Field(
        default=None, alias="variableRows"
    )


class TestEnvironmentOut(TestEnvironmentCreate):
    id: str
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class AssertionSchema(ApiSchemaBase):
    type: AssertionType
    path: str | None = None
    operator: AssertionOperator = "equals"
    value: Any = Field(default=None, validation_alias=AliasChoices("value", "expected"))


class ApiCaseRequestSchema(ApiSchemaBase):
    method: HttpMethod
    url: str
    headers: dict[str, Any] = Field(default_factory=dict)
    query: dict[str, Any] = Field(default_factory=dict)
    body: Any = None


class ApiCaseExpectedSchema(ApiSchemaBase):
    status_code: int | None = Field(default=None, alias="statusCode")
    assertions: list[AssertionSchema] = Field(default_factory=list)


class ApiTestCaseCreate(ApiSchemaBase):
    api_id: str = Field(alias="apiId")
    case_name: str = Field(alias="caseName")
    case_type: ApiCaseType = Field(default="positive", alias="caseType")
    priority: str = "P1"
    description: str = ""
    enabled: bool = True
    request: ApiCaseRequestSchema
    expected: ApiCaseExpectedSchema
    source: str = "manual"


class ApiTestCaseUpdate(ApiSchemaBase):
    id: str
    case_name: str | None = Field(default=None, alias="caseName")
    case_type: ApiCaseType | None = Field(default=None, alias="caseType")
    priority: str | None = None
    description: str | None = None
    enabled: bool | None = None
    request: ApiCaseRequestSchema | None = None
    expected: ApiCaseExpectedSchema | None = None


class ApiTestCaseOut(ApiTestCaseCreate):
    id: str
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class GenerateApiCasesIn(ApiSchemaBase):
    api_id: str = Field(default="", alias="apiId")
    model: str = ""
    case_count: int = Field(default=8, alias="caseCount", ge=1, le=30)
    include_positive: bool = Field(default=True, alias="includePositive")
    include_negative: bool = Field(default=True, alias="includeNegative")
    include_boundary: bool = Field(default=True, alias="includeBoundary")
    include_auth: bool = Field(default=True, alias="includeAuth")
    include_business: bool = Field(default=True, alias="includeBusiness")
    supplement_hints: list[str] = Field(default_factory=list, alias="supplementHints")


class BatchSaveApiCasesIn(ApiSchemaBase):
    api_id: str = Field(alias="apiId")
    cases: list[dict[str, Any]] = Field(default_factory=list)


class ValidateDefinitionIn(ApiSchemaBase):
    environment_id: str = Field(alias="environmentId")
    definition: dict[str, Any] = Field(default_factory=dict)


class ExecuteCasesIn(ApiSchemaBase):
    case_ids: list[str] = Field(default_factory=list, alias="caseIds")
    environment_id: str = Field(alias="environmentId")
    api_id: str | None = Field(default=None, alias="apiId")


class AssertionResultOut(ApiSchemaBase):
    type: str
    path: str | None = None
    operator: str | None = None
    expected: Any = None
    actual: Any = None
    passed: bool
    message: str = ""


class TestCaseResultOut(ApiSchemaBase):
    id: str
    case_id: str = Field(alias="caseId")
    case_name: str = Field(alias="caseName")
    passed: bool
    duration_ms: int = Field(alias="durationMs")
    error_message: str | None = Field(default=None, alias="errorMessage")
    request_snapshot: dict[str, Any] = Field(default_factory=dict, alias="requestSnapshot")
    response_snapshot: dict[str, Any] = Field(default_factory=dict, alias="responseSnapshot")
    assertion_results: list[AssertionResultOut] = Field(default_factory=list, alias="assertionResults")


class TestRunOut(ApiSchemaBase):
    id: str
    api_id: str | None = Field(default=None, alias="apiId")
    api_name: str | None = Field(default=None, alias="apiName")
    environment_id: str = Field(alias="environmentId")
    environment_name: str | None = Field(default=None, alias="environmentName")
    total: int = 0
    passed: int = 0
    failed: int = 0
    pass_rate: float = Field(default=0, alias="passRate")
    started_at: str = Field(alias="startedAt")
    finished_at: str | None = Field(default=None, alias="finishedAt")
    case_results: list[TestCaseResultOut] = Field(default_factory=list, alias="caseResults")
