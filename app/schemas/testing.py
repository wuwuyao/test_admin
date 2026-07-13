from typing import Literal

from pydantic import BaseModel, Field


CaseType = Literal["functional", "exception", "boundary", "permission"]


class ParseRequirementIn(BaseModel):
    title: str = Field(..., description="需求标题")
    module: str = Field(default="", description="所属模块")
    content: str = Field(..., description="需求内容")


class GenerateCasesIn(BaseModel):
    requirement_id: str = Field(..., alias="requirementId", description="需求ID")
    title: str = Field(..., description="需求标题")
    module: str = Field(default="", description="所属模块")
    content: str = Field(default="", description="需求内容")
    function_points: str = Field(default="", alias="functionPoints", description="功能点文本")
    business_rules: str = Field(default="", alias="businessRules", description="业务规则文本")
    risk_points: str = Field(default="", alias="riskPoints", description="风险点文本")
    template_id: str = Field(default="", alias="templateId", description="模板ID")
    model: str = Field(default="", description="本次生成指定模型")
    dedup: bool = Field(default=True, description="是否去重")
    case_count: int | None = Field(default=None, alias="caseCount", ge=1, description="期望数量（可选）")
    types: list[CaseType] = Field(default_factory=list, description="覆盖类型")
    from_feedback: bool = Field(default=False, alias="fromFeedback", description="是否从反馈再生成")

    class Config:
        populate_by_name = True

