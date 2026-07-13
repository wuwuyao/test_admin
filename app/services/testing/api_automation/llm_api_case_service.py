"""基于 LLM 生成 API 自动化测试用例。"""

from __future__ import annotations

import json
from typing import Any

from app.schemas.api_testing import GenerateApiCasesIn
from app.services.testing.api_automation.case_normalizer import normalize_assertions
from app.services.testing.llm_service import LLMServiceError, testing_llm_service


class ApiCaseLLMService:
    async def generate_cases(self, api_definition: dict[str, Any], payload: GenerateApiCasesIn) -> list[dict[str, Any]]:
        types: list[str] = []
        if payload.include_positive:
            types.append("positive")
        if payload.include_negative:
            types.append("negative")
        if payload.include_boundary:
            types.append("boundary")
        if payload.include_auth:
            types.append("auth")
        if payload.include_business:
            types.append("business")
        if not types:
            types = ["positive", "negative"]

        system_prompt = (
            "你是资深接口测试工程师。根据接口定义生成可执行的 API 自动化测试用例。"
            "仅输出 JSON 数组，不要解释。每个元素字段必须完整："
            "caseName, caseType(positive|negative|boundary|auth|business), priority(P0|P1|P2), description, testPoint, coverageTags, "
            "request{method,url,headers,query,body}, expected{statusCode,assertions[]}。"
            "assertions 支持 type: status_code|json_path|response_time|field_exists|field_type，"
            "operator: equals|not_equals|contains|exists|not_exists|greater_than|less_than。"
            "url 使用接口 path（可含 {pathParam}），不要写完整域名。"
            "异常/边界用例应体现参数缺失、类型错误、边界值、鉴权失败、业务规则违反等场景。"
        )
        system_prompt += (
            "\nReturn strict valid JSON only: a top-level array, double-quoted keys and strings, "
            "no trailing commas, no comments, no markdown fences. Put JSONPath in assertion.path, "
            "not in assertion.value. statusCode is HTTP status only. "
            "Before writing cases, mentally enumerate test points and cover positive, required, type, format, boundary, enum, auth, business_rule, idempotent, security when applicable. "
            "coverageTags must use English tags: positive, required, type, format, boundary, enum, auth, business_rule, idempotent, security, assertion. "
            "Assertions should include HTTP status and stable JSON fields such as $.code, $.success, $.data, $.message when available."
        )
        user_prompt = json.dumps(
            {
                "api": {
                    "name": api_definition.get("name"),
                    "method": api_definition.get("method"),
                    "path": api_definition.get("path"),
                    "headers": api_definition.get("headers"),
                    "parameters": api_definition.get("parameters"),
                    "bodySchema": api_definition.get("bodySchema"),
                    "responseExamples": api_definition.get("responseExamples") or api_definition.get("responses") or api_definition.get("responseSchema"),
                    "errorCodes": api_definition.get("errorCodes") or api_definition.get("errorCodeMap"),
                    "authType": api_definition.get("authType"),
                    "businessRules": api_definition.get("businessRules"),
                },
                "caseCount": payload.case_count,
                "caseTypes": types,
                "supplementHints": payload.supplement_hints,
            },
            ensure_ascii=False,
            indent=2,
        )
        model = payload.model or None
        content = await testing_llm_service._chat(system_prompt, user_prompt, model=model)
        try:
            raw = testing_llm_service._extract_json(content)
        except LLMServiceError:
            repair_prompt = (
                "Fix the following content into one strict valid JSON array only. "
                "Do not add markdown, comments, or explanation. Preserve all fields and values when possible."
            )
            try:
                raw = await testing_llm_service.chat_json(repair_prompt, content, model=model)
            except LLMServiceError:
                return self._fallback_cases(api_definition, payload, types)
        if not isinstance(raw, list):
            return self._fallback_cases(api_definition, payload, types)
        return self._normalize_cases(raw, api_definition)

    def _fallback_cases(
        self,
        api_definition: dict[str, Any],
        payload: GenerateApiCasesIn,
        types: list[str],
    ) -> list[dict[str, Any]]:
        method = str(api_definition.get("method") or "GET").upper()
        path = str(api_definition.get("path") or "/")
        name = str(api_definition.get("name") or path or "API")
        headers = api_definition.get("headers") if isinstance(api_definition.get("headers"), dict) else {}
        parameters = api_definition.get("parameters") if isinstance(api_definition.get("parameters"), list) else []
        query = {
            str(item.get("name")): item.get("example")
            for item in parameters
            if isinstance(item, dict)
            and item.get("in") == "query"
            and item.get("name")
            and item.get("example") not in (None, "")
        }
        body = {
            str(item.get("name")): item.get("example")
            for item in parameters
            if isinstance(item, dict)
            and item.get("in") in {"body", "form", "formData"}
            and item.get("name")
        } or None
        count = max(1, min(payload.case_count or len(types) or 3, 8))
        selected_types = list(types or ["positive"])[:count]
        while len(selected_types) < count:
            selected_types.append("positive")

        cases: list[dict[str, Any]] = []
        for idx, case_type in enumerate(selected_types):
            cases.append(
                {
                    "caseName": f"{name}-{case_type}-{idx + 1}",
                    "caseType": case_type if case_type in {"positive", "negative", "boundary", "auth", "business"} else "positive",
                    "priority": "P1" if idx == 0 else "P2",
                    "description": "LLM JSON 格式异常时由系统按接口定义生成的基础可执行用例",
                    "testPoint": f"{case_type} coverage for {name}",
                    "coverageTags": self._coverage_tags(case_type, f"{name}-{case_type}"),
                    "enabled": True,
                    "request": {
                        "method": method,
                        "url": path,
                        "headers": headers,
                        "query": query,
                        "body": body,
                    },
                    "expected": {
                        "statusCode": 200,
                        "assertions": [
                            {"type": "response_time", "operator": "less_than", "value": 3000},
                            {"type": "field_exists", "path": "$", "operator": "exists", "value": True},
                        ],
                    },
                    "source": "fallback",
                }
            )
        return cases

    def _normalize_cases(self, raw_items: list[Any], api_definition: dict[str, Any]) -> list[dict[str, Any]]:
        method = str(api_definition.get("method") or "GET").upper()
        path = str(api_definition.get("path") or "/")
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_items):
            if not isinstance(item, dict):
                continue
            req = item.get("request") if isinstance(item.get("request"), dict) else {}
            exp = item.get("expected") if isinstance(item.get("expected"), dict) else {}
            case_type = str(item.get("caseType") or item.get("case_type") or "positive").lower()
            case_name = str(item.get("caseName") or item.get("case_name") or f"{api_definition.get('name')}-鐢ㄤ緥{idx + 1}")
            normalized.append(
                {
                    "caseName": str(item.get("caseName") or item.get("case_name") or f"{api_definition.get('name')}-用例{idx + 1}"),
                    "caseType": case_type if case_type in {"positive", "negative", "boundary", "auth", "business"} else "positive",
                    "priority": str(item.get("priority") or "P1"),
                    "description": str(item.get("description") or ""),
                    "testPoint": str(item.get("testPoint") or item.get("test_point") or item.get("scenario") or case_name),
                    "coverageTags": self._coverage_tags(case_type, case_name, item.get("coverageTags") or item.get("coverage_tags")),
                    "enabled": True,
                    "request": {
                        "method": str(req.get("method") or method).upper(),
                        "url": str(req.get("url") or path),
                        "headers": req.get("headers") if isinstance(req.get("headers"), dict) else {},
                        "query": req.get("query") if isinstance(req.get("query"), dict) else {},
                        "body": req.get("body"),
                    },
                    "expected": {
                        "statusCode": exp.get("statusCode") or exp.get("status_code"),
                        "assertions": normalize_assertions(exp.get("assertions")),
                    },
                    "source": "ai",
                }
            )
        return normalized

    @staticmethod
    def _coverage_tags(case_type: str, text: str, raw: Any = None) -> list[str]:
        tags: set[str] = set()
        if isinstance(raw, list):
            tags.update(str(item).strip() for item in raw if str(item).strip())
        elif isinstance(raw, str):
            tags.update(part.strip() for part in raw.replace("，", ",").split(",") if part.strip())
        if case_type:
            tags.add(case_type)
        lower = f"{case_type} {text}".lower()
        if case_type == "positive" or "success" in lower:
            tags.add("positive")
        if case_type == "negative" or any(token in lower for token in ["missing", "empty", "invalid", "required"]):
            tags.update({"negative", "required"})
        if case_type == "boundary" or any(token in lower for token in ["boundary", "min", "max", "zero"]):
            tags.add("boundary")
        if case_type == "auth" or any(token in lower for token in ["auth", "token", "permission"]):
            tags.add("auth")
        if case_type == "business" or any(token in lower for token in ["business", "status", "duplicate", "idempotent"]):
            tags.add("business_rule")
        for token in ["type", "format", "enum", "security"]:
            if token in lower:
                tags.add(token)
        tags.add("assertion")
        return sorted(tags)


api_case_llm_service = ApiCaseLLMService()
