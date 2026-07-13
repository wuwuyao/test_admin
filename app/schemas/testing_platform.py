"""测试平台实体 Schema（与将来 Tortoise 表字段对齐，API 使用 camelCase 别名）。"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RequirementStatus = Literal["draft", "parsed", "generated", "reviewed"]
CaseType = Literal["functional", "exception", "boundary", "permission"]
CaseReviewStatus = Literal["pending", "passed", "rejected"]
ExecutionResult = Literal["passed", "failed"]
FeedbackCategory = Literal[
    "requirement_gap",
    "step_error",
    "env_issue",
    "expectation_mismatch",
]


class TestingSchemaBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class RequirementBase(TestingSchemaBase):
    title: str
    module: str = ""
    source_type: str = Field(default="text", alias="sourceType")
    content: str = ""
    business_rules: str = Field(default="", alias="businessRules")
    risk_points: str = Field(default="", alias="riskPoints")
    function_points: str = Field(default="", alias="functionPoints")
    status: RequirementStatus = "draft"
    prompt_template_id: str = Field(default="template-default-v1", alias="promptTemplateId")


class RequirementCreate(RequirementBase):
    pass


class RequirementUpdate(TestingSchemaBase):
    id: str
    title: str | None = None
    module: str | None = None
    source_type: str | None = Field(default=None, alias="sourceType")
    content: str | None = None
    business_rules: str | None = Field(default=None, alias="businessRules")
    risk_points: str | None = Field(default=None, alias="riskPoints")
    function_points: str | None = Field(default=None, alias="functionPoints")
    status: RequirementStatus | None = None
    prompt_template_id: str | None = Field(default=None, alias="promptTemplateId")


class RequirementOut(RequirementBase):
    id: str
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class TestCaseBase(TestingSchemaBase):
    requirement_id: str = Field(alias="requirementId")
    title: str
    precondition: str = ""
    steps: str = ""
    expected_result: str = Field(default="", alias="expectedResult")
    type: CaseType = "functional"
    case_level: str = Field(default="P1", alias="caseLevel")
    review_status: CaseReviewStatus = Field(default="pending", alias="reviewStatus")
    quality_score: int | None = Field(default=None, alias="qualityScore")
    test_result: str | None = Field(default=None, alias="testResult")
    source: str = "manual"
    batch_id: str | None = Field(default=None, alias="batchId")


class TestCaseCreate(TestCaseBase):
    id: str | None = None


class TestCaseUpdate(TestingSchemaBase):
    id: str
    title: str | None = None
    precondition: str | None = None
    steps: str | None = None
    expected_result: str | None = Field(default=None, alias="expectedResult")
    type: CaseType | None = None
    case_level: str | None = Field(default=None, alias="caseLevel")
    review_status: CaseReviewStatus | None = Field(default=None, alias="reviewStatus")
    quality_score: int | None = Field(default=None, alias="qualityScore")
    test_result: str | None = Field(default=None, alias="testResult")
    source: str | None = None


class TestCaseOut(TestCaseBase):
    id: str
    created_at: str = Field(alias="createdAt")
    updated_at: str = Field(alias="updatedAt")


class AdoptCasesIn(TestingSchemaBase):
    requirement_id: str = Field(alias="requirementId")
    cases: list[dict[str, Any]] = Field(default_factory=list)
    dedup: bool = True


class ReviewCaseIn(TestingSchemaBase):
    case_id: str = Field(alias="caseId")
    status: CaseReviewStatus
    reviewer: str = "当前用户"
    comment: str = ""


class ReviewRecordOut(TestingSchemaBase):
    id: str
    case_id: str = Field(alias="caseId")
    status: CaseReviewStatus
    reviewer: str
    comment: str = ""
    created_at: str = Field(alias="createdAt")


class ExecutionFeedbackIn(TestingSchemaBase):
    case_id: str = Field(alias="caseId")
    requirement_id: str = Field(alias="requirementId")
    result: ExecutionResult
    category: FeedbackCategory
    remark: str = ""
    request_snapshot: dict[str, Any] | None = Field(default=None, alias="requestSnapshot")
    response_snapshot: dict[str, Any] | None = Field(default=None, alias="responseSnapshot")


class FeedbackItemOut(ExecutionFeedbackIn):
    id: str
    created_at: str = Field(alias="createdAt")


class TraceabilityRowOut(TestingSchemaBase):
    requirement_id: str = Field(alias="requirementId")
    requirement_title: str = Field(alias="requirementTitle")
    requirement_status: RequirementStatus = Field(alias="requirementStatus")
    case_count: int = Field(alias="caseCount")
    reviewed_count: int = Field(alias="reviewedCount")
    feedback_count: int = Field(alias="feedbackCount")
    latest_updated_at: str = Field(alias="latestUpdatedAt")
