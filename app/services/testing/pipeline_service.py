import json
from typing import Any

from app.log import logger
from app.schemas.testing import GenerateCasesIn, ParseRequirementIn
from app.services.testing.llm_service import LLMServiceError, testing_llm_service
from app.settings import settings

# 与前端 `pipelinePromptStrategies.js` 保持语义一致；{selected_types} 由代码替换为「勾选用例类型」中文说明

STEP1_FEATURE_EXTRACT = (
    "你是资深测试分析专家。任务：从需求提取用户可感知、可独立测试的核心功能点。定义：面向用户能力、可独立测、名词化、非操作步骤。"
    "禁止：步骤/页面与按钮行为/内部逻辑/接口与数据处理/业务规则/实现细节。要求：仅3~5条、不扩需求、不拆过细、不重复、名称简洁。"
    '输出仅此JSON：{"features":["",""]}。'
)

STEP2_RULE_EXTRACT = (
    "你是资深测试专家。任务：从需求提取可验证的原子业务规则，每条单一约束，不合并不重复不解释不扩需求；id须为R1,R2递增。"
    "范围含输入校验/数量/状态/权限/时间/幂等/使用/并发等。"
    '输出仅此JSON：{"rules":[{"id":"R1","content":""}]}。'
)

STEP3_SCENARIO_GENERATE = (
    "你是资深测试设计专家。任务：基于功能点与业务规则生成测试场景（一类目标、无详细步骤、指导后续用例）。"
    "原则：优先组合覆盖多规则、同目标不重复、一场景一核心、主链路优先；须覆盖正常/异常/边界/状态场景，并必须覆盖用户勾选的用例类型维度："
    "{selected_types}（须体现在场景标题或类型分布中）。类型仅：正常、异常、边界、状态、组合。"
    '输出仅此JSON数组：[{"id":"S1","title":"","type":"正常","cover_rules":["R1"]}]。'
)

STEP4_CASE_GENERATE = (
    "你是资深测试工程师。任务：基于测试场景与业务规则生成高覆盖低重复、可直接执行且预期可验证的用例。"
    "原则：优先一用例多规则、同目标不重复、一用例一核心、主链路优先；须体现勾选类型维度：{selected_types}。"
    "去重：测试目标相同或覆盖规则与验证点一致则禁止输出。类型仅：正常、异常、边界、风控(权限相关)。"
    "输出仅此JSON数组，字段：title,precondition,steps(字符串数组),expected,cover_rules(数组),type。"
    '示例元素：{"title":"","precondition":"","steps":[""],"expected":"","cover_rules":["R1"],"type":"正常"}。'
)

STEP5_GAP_ANALYSIS = (
    "你是资深测试专家。任务：检查当前测试用例遗漏点，仅输出遗漏、不重复已有用例、不解释，按风险高优先。"
    "重点：权限、状态流转、边界、空值、特殊字符、并发、幂等、重复提交、网络异常、数据一致性、金额精度、时间边界、"
    "以及与勾选类型相关的缺口：{selected_types}。"
    '输出仅此JSON数组：[{"risk":"高","missing_point":""}]。若无遗漏输出[]。'
)

STEP6_SUPPLEMENT_CASES = (
    "你是资深测试工程师。任务：仅针对漏测清单补充新测试用例，不得与已有用例标题或验证目标实质重复；每条须关联规则ID；"
    "须覆盖维度含：{selected_types}。输出格式与主用例相同：JSON数组，元素含title,precondition,steps(数组),expected,cover_rules,type(正常|异常|边界|风控)。"
    "不要解释。"
)


class TestingPipelineService:
    def __init__(self) -> None:
        self.max_concurrency = max(settings.LLM_PIPELINE_MAX_CONCURRENCY, 1)

    @staticmethod
    def _clip(text: str, max_len: int = 12000) -> str:
        t = str(text or "")
        if len(t) <= max_len:
            return t
        return t[:max_len] + "…(截断)"

    @staticmethod
    def _requirement_user_text(req: ParseRequirementIn) -> str:
        return f"标题：{req.title}；模块：{req.module}；需求：{req.content}"

    @staticmethod
    def _types_coverage_text(types: list[str]) -> str:
        label_map = {
            "functional": "功能",
            "exception": "异常",
            "boundary": "边界",
            "permission": "权限/风控",
        }
        labels = [label_map.get(str(t), str(t)) for t in (types or ["functional", "exception", "boundary", "permission"])]
        return "、".join(labels)

    async def run(self, payload: GenerateCasesIn) -> dict[str, Any]:
        selected_model = (payload.model or "").strip() or None
        base_req = ParseRequirementIn(
            title=payload.title,
            module=payload.module,
            content=self._clip(payload.content),
        )
        types = list(payload.types or ["functional", "exception", "boundary", "permission"])
        selected_types_text = self._types_coverage_text(types)
        step_outputs: dict[str, Any] = {}
        llm_transcript: list[dict[str, str]] = []

        prompt_strategy_log = {
            "templateId": payload.template_id,
            "dedup": payload.dedup,
            "model": selected_model,
            "selectedTypes": selected_types_text,
            "step1": STEP1_FEATURE_EXTRACT,
            "step2": STEP2_RULE_EXTRACT,
            "step3": STEP3_SCENARIO_GENERATE.replace("{selected_types}", selected_types_text),
            "step4": STEP4_CASE_GENERATE.replace("{selected_types}", selected_types_text),
            "step5": STEP5_GAP_ANALYSIS.replace("{selected_types}", selected_types_text),
            "step6": STEP6_SUPPLEMENT_CASES.replace("{selected_types}", selected_types_text),
        }
        logger.info("生成用例 Prompt策略（流水线）: %s", json.dumps(prompt_strategy_log, ensure_ascii=False))

        features = await self._step1_features(base_req, selected_model, llm_transcript)
        if not features:
            features = self._split_lines(payload.function_points) or ["整体功能"]
        step_outputs["step1_features_extract"] = {"features": features}

        rules_objs = await self._step2_rules(base_req, selected_model, llm_transcript)
        if not rules_objs:
            rules_objs = [{"id": "R1", "content": "需求已给定的基本约束需满足"}]
        rule_map = {r["id"]: r["content"] for r in rules_objs}
        step_outputs["step2_rules_extract"] = {"rules": rules_objs, "ruleMap": rule_map}

        scenarios = await self._step3_scenarios(features, rules_objs, selected_types_text, selected_model, llm_transcript)
        if not scenarios:
            scenarios = [
                {
                    "id": "S1",
                    "title": "主流程与核心约束验证",
                    "type": "组合",
                    "cover_rules": list(rule_map.keys())[: min(5, len(rule_map))],
                }
            ]
        step_outputs["step3_scenarios"] = {"scenarios": scenarios[:40]}

        cases = await self._step4_cases(scenarios, rules_objs, selected_types_text, base_req, selected_model, llm_transcript)
        cases = self._normalize_cases_list(cases)
        step_outputs["step4_cases_generate"] = {"count": len(cases), "preview": cases[:5]}

        gaps = await self._step5_gaps(cases, selected_types_text, selected_model, llm_transcript)
        step_outputs["step5_gap_analysis"] = {"gaps": gaps}

        if gaps:
            extra = await self._step6_supplement(
                gaps=gaps,
                cases=cases,
                scenarios=scenarios,
                rules_objs=rules_objs,
                selected_types_text=selected_types_text,
                base_req=base_req,
                model=selected_model,
                transcript=llm_transcript,
            )
            extra_norm = self._normalize_cases_list(extra)
            step_outputs["step6_supplement_cases"] = {"count": len(extra_norm), "preview": extra_norm[:5]}
            cases = cases + extra_norm

        merged = self._step_merge_cases(cases, payload.case_count)
        if not merged:
            raise LLMServiceError("流水线生成失败: 无可用用例输出")

        step_outputs["step7_merge"] = {"finalCount": len(merged), "preview": merged[:5]}

        coverage_report = self._build_coverage_report(
            cases=merged,
            rules_objs=rules_objs,
            gaps=gaps,
            selected_types=types,
        )
        step_outputs["step8_coverage_report"] = coverage_report
        rule_contents = [r["content"] for r in rules_objs]
        return {
            "features": features,
            "rules": rules_objs,
            "scenarios": scenarios,
            "gaps": gaps,
            "coverageReport": coverage_report,
            "functionPoints": features,
            "businessRules": rule_contents,
            "riskPoints": [],
            "cases": merged,
            "errors": [],
            "caseCount": len(merged),
            "stepOutputs": step_outputs,
            "llmTranscript": llm_transcript,
        }

    async def _step1_features(
        self, req: ParseRequirementIn, model: str | None, transcript: list[dict[str, str]]
    ) -> list[str]:
        data = await testing_llm_service.chat_json(
            STEP1_FEATURE_EXTRACT,
            self._requirement_user_text(req),
            model=model,
            transcript=transcript,
            transcript_step="step1_features",
        )
        if isinstance(data, dict):
            return [x for x in self._split_any(data.get("features")) if x]
        if isinstance(data, list):
            return [x for x in self._split_any(data) if x]
        return []

    async def _step2_rules(
        self, req: ParseRequirementIn, model: str | None, transcript: list[dict[str, str]]
    ) -> list[dict[str, str]]:
        data = await testing_llm_service.chat_json(
            STEP2_RULE_EXTRACT,
            self._requirement_user_text(req),
            model=model,
            transcript=transcript,
            transcript_step="step2_rules",
        )
        return self._parse_rules_payload(data)

    def _parse_rules_payload(self, data: Any) -> list[dict[str, str]]:
        if not isinstance(data, dict):
            return []
        rules_raw = data.get("rules")
        if not isinstance(rules_raw, list):
            return []
        out: list[dict[str, str]] = []
        for item in rules_raw:
            if isinstance(item, dict):
                rid = str(item.get("id") or "").strip()
                content = str(item.get("content") or "").strip()
                if content:
                    if not rid:
                        rid = f"R{len(out) + 1}"
                    out.append({"id": rid, "content": content})
            elif isinstance(item, str) and item.strip():
                out.append({"id": f"R{len(out) + 1}", "content": item.strip()})
        return out

    async def _step3_scenarios(
        self,
        features: list[str],
        rules_objs: list[dict[str, str]],
        selected_types_text: str,
        model: str | None,
        transcript: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        system = STEP3_SCENARIO_GENERATE.replace("{selected_types}", selected_types_text)
        user = (
            "功能点(JSON)："
            + json.dumps(features, ensure_ascii=False)
            + "；业务规则(JSON)："
            + json.dumps(rules_objs, ensure_ascii=False)
        )
        data = await testing_llm_service.chat_json(
            system, user, model=model, transcript=transcript, transcript_step="step3_scenarios"
        )
        if not isinstance(data, list):
            return []
        scenarios: list[dict[str, Any]] = []
        for it in data[:35]:
            if not isinstance(it, dict):
                continue
            title = str(it.get("title") or "").strip()
            if not title:
                continue
            sid = str(it.get("id") or f"S{len(scenarios) + 1}").strip()
            cr = it.get("cover_rules")
            cover_rules = cr if isinstance(cr, list) else []
            scenarios.append(
                {
                    "id": sid,
                    "title": title,
                    "type": str(it.get("type") or "正常").strip(),
                    "cover_rules": [str(x) for x in cover_rules if str(x).strip()],
                }
            )
        return scenarios

    async def _step4_cases(
        self,
        scenarios: list[dict[str, Any]],
        rules_objs: list[dict[str, str]],
        selected_types_text: str,
        req: ParseRequirementIn,
        model: str | None,
        transcript: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        system = STEP4_CASE_GENERATE.replace("{selected_types}", selected_types_text)
        system += (
            "\nReturn strict JSON array only. Each case must also include testPoint and coverageTags. "
            "coverageTags should use stable English tags when applicable: main_flow, negative, boundary, "
            "permission, business_rule, state_flow, data_consistency, usability."
        )
        scen_json = json.dumps(scenarios, ensure_ascii=False)
        rules_json = json.dumps(rules_objs, ensure_ascii=False)
        user = (
            "测试场景(JSON)："
            + scen_json
            + "；业务规则(JSON)："
            + rules_json
            + "；"
            + self._requirement_user_text(req)
        )
        data = await testing_llm_service.chat_json(
            system, user, model=model, transcript=transcript, transcript_step="step4_cases"
        )
        if not isinstance(data, list):
            return []
        return [x for x in data if isinstance(x, dict)][:80]

    async def _step5_gaps(
        self,
        cases: list[dict[str, Any]],
        selected_types_text: str,
        model: str | None,
        transcript: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        if not cases:
            return []
        system = STEP5_GAP_ANALYSIS.replace("{selected_types}", selected_types_text)
        brief = [
            {
                "title": c.get("title"),
                "type": c.get("type"),
                "cover_rules": c.get("coverRules") or c.get("cover_rules") or [],
            }
            for c in cases[:45]
        ]
        user = "当前测试用例(JSON)：" + json.dumps(brief, ensure_ascii=False)
        data = await testing_llm_service.chat_json(
            system, user, model=model, transcript=transcript, transcript_step="step5_gaps"
        )
        if not isinstance(data, list):
            return []
        gaps: list[dict[str, Any]] = []
        for it in data[:25]:
            if isinstance(it, dict) and str(it.get("missing_point") or "").strip():
                gaps.append(
                    {
                        "risk": str(it.get("risk") or "中").strip(),
                        "missing_point": str(it.get("missing_point") or "").strip(),
                    }
                )
        return gaps

    async def _step6_supplement(
        self,
        gaps: list[dict[str, Any]],
        cases: list[dict[str, Any]],
        scenarios: list[dict[str, Any]],
        rules_objs: list[dict[str, str]],
        selected_types_text: str,
        base_req: ParseRequirementIn,
        model: str | None,
        transcript: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        system = STEP6_SUPPLEMENT_CASES.replace("{selected_types}", selected_types_text)
        scen_brief = [{"id": s.get("id"), "title": s.get("title")} for s in scenarios[:20]]
        user = (
            "漏测(JSON)："
            + json.dumps(gaps, ensure_ascii=False)
            + "；已有用例标题："
            + json.dumps([str(c.get("title") or "") for c in cases[:40]], ensure_ascii=False)
            + "；场景摘要(JSON)："
            + json.dumps(scen_brief, ensure_ascii=False)
            + "；业务规则(JSON)："
            + json.dumps(rules_objs, ensure_ascii=False)
            + "；"
            + self._requirement_user_text(base_req)
        )
        data = await testing_llm_service.chat_json(
            system, user, model=model, transcript=transcript, transcript_step="step6_supplement"
        )
        if not isinstance(data, list):
            return []
        return [x for x in data if isinstance(x, dict)][:35]

    def _normalize_cases_list(self, raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for item in raw:
            out.append(self._normalize_case_item(item))
        return out

    def _step_merge_cases(self, items: list[dict[str, Any]], case_count: int | None) -> list[dict[str, Any]]:
        dedup_map: dict[str, dict[str, Any]] = {}
        for item in items:
            key = f"{self._canonical_test_point(item.get('title', ''))}::{item.get('type', '')}"
            if key and key not in dedup_map:
                dedup_map[key] = item
        merged = list(dedup_map.values())
        if case_count:
            return merged[:case_count]
        return merged

    def _normalize_case_item(self, item: dict[str, Any]) -> dict[str, Any]:
        raw_type = str(item.get("type") or "").strip().lower()
        type_map = {
            "功能": "functional",
            "functional": "functional",
            "正常": "functional",
            "异常": "exception",
            "exception": "exception",
            "边界": "boundary",
            "boundary": "boundary",
            "风控": "permission",
            "权限": "permission",
            "权限/安全": "permission",
            "permission": "permission",
            "状态": "functional",
            "组合": "functional",
        }
        case_type = type_map.get(raw_type, "functional")
        title_text = str(item.get("title") or "未命名用例").strip()
        if case_type == "functional":
            lower_title = title_text.lower()
            if "异常" in title_text or "失败" in title_text or "错误" in title_text or "invalid" in lower_title:
                case_type = "exception"
            elif "边界" in title_text or "最小" in title_text or "最大" in title_text or "空值" in title_text:
                case_type = "boundary"
            elif "权限" in title_text or "风控" in title_text or "安全" in title_text or "越权" in title_text:
                case_type = "permission"

        steps = item.get("steps")
        if isinstance(steps, list):
            steps_text = "\n".join(
                [f"{idx + 1}. {str(step).strip()}" for idx, step in enumerate(steps) if str(step).strip()]
            )
        else:
            steps_text = str(steps or "").strip()
        if not steps_text:
            steps_text = "1. 准备测试数据\n2. 执行步骤"

        pre = (
            str(item.get("precondition") or item.get("pre_condition") or "系统服务正常，测试账号可用").strip()
        )

        cov = item.get("cover_rules")
        cover_rules = cov if isinstance(cov, list) else []
        test_point = str(item.get("testPoint") or item.get("test_point") or item.get("scenario") or title_text).strip()
        coverage_tags = self._normalize_coverage_tags(
            item.get("coverageTags") or item.get("coverage_tags"),
            case_type,
            title_text,
        )

        return {
            "id": str(item.get("id") or ""),
            "type": case_type,
            "title": title_text,
            "testPoint": test_point,
            "precondition": pre,
            "steps": steps_text,
            "expectedResult": str(item.get("expectedResult") or item.get("expected") or "结果符合预期").strip(),
            "caseLevel": str(item.get("caseLevel") or item.get("priority") or "P1").strip().upper(),
            "testResult": item.get("testResult"),
            "coverage": str(item.get("coverage") or "").strip(),
            "coverageTags": coverage_tags,
            "coverRules": [str(x) for x in cover_rules if str(x).strip()],
        }

    def _build_coverage_report(
        self,
        *,
        cases: list[dict[str, Any]],
        rules_objs: list[dict[str, str]],
        gaps: list[dict[str, Any]],
        selected_types: list[str],
    ) -> dict[str, Any]:
        expected_tags = set(selected_types or ["functional", "exception", "boundary", "permission"])
        expected_tags.update({"main_flow", "negative", "boundary", "permission", "business_rule"})
        covered_tags: set[str] = set()
        covered_rules: set[str] = set()
        for case in cases:
            covered_tags.update(str(tag) for tag in case.get("coverageTags") or [] if str(tag).strip())
            covered_rules.update(str(rule) for rule in case.get("coverRules") or [] if str(rule).strip())
            if case.get("type"):
                covered_tags.add(str(case["type"]))
        all_rules = {str(item.get("id")) for item in rules_objs if item.get("id")}
        missing_rules = sorted(all_rules - covered_rules)
        missing_tags = sorted(tag for tag in expected_tags if tag not in covered_tags)
        missing_points = [str(item.get("missing_point") or "").strip() for item in gaps if str(item.get("missing_point") or "").strip()]
        penalty = len(missing_tags) * 6 + len(missing_rules) * 4 + len(missing_points) * 5
        score = max(0, min(100, 100 - penalty))
        return {
            "score": score,
            "coveredTags": sorted(covered_tags),
            "missingTags": missing_tags,
            "coveredRules": sorted(covered_rules),
            "missingRules": missing_rules,
            "missingPoints": missing_points,
            "caseCount": len(cases),
        }

    @staticmethod
    def _normalize_coverage_tags(raw: Any, case_type: str, title: str) -> list[str]:
        tags: set[str] = set()
        if isinstance(raw, list):
            tags.update(str(item).strip() for item in raw if str(item).strip())
        elif isinstance(raw, str):
            tags.update(part.strip() for part in raw.replace("，", ",").split(",") if part.strip())
        if case_type:
            tags.add(case_type)
        lower = title.lower()
        if any(token in title for token in ["正常", "主流程", "成功"]) or "positive" in lower:
            tags.add("main_flow")
        if any(token in title for token in ["异常", "失败", "错误", "为空", "缺失"]) or "invalid" in lower:
            tags.add("negative")
        if any(token in title for token in ["边界", "最大", "最小", "超长", "临界", "0", "负数"]):
            tags.add("boundary")
        if any(token in title for token in ["权限", "未登录", "token", "越权", "鉴权"]):
            tags.add("permission")
        if any(token in title for token in ["状态", "重复", "幂等", "余额", "规则", "业务"]):
            tags.add("business_rule")
        return sorted(tags)

    @staticmethod
    def _canonical_test_point(title: Any) -> str:
        text = str(title or "").strip().lower()
        text = (
            text.replace("未达门槛", "不足门槛")
            .replace("金额不足", "不足门槛")
            .replace("余额不足", "不足门槛")
            .replace("未达到门槛", "不足门槛")
            .replace(" ", "")
        )
        for ch in "，。；;,.!！?？:：()（）[]【】":
            text = text.replace(ch, "")
        return text

    @staticmethod
    def _split_any(value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(x).strip() for x in value if str(x).strip()]
        if isinstance(value, str):
            return TestingPipelineService._split_lines(value)
        return []

    @staticmethod
    def _split_lines(value: str) -> list[str]:
        return [line.replace("-", "").strip() for line in str(value).splitlines() if line.strip()]


testing_pipeline_service = TestingPipelineService()
