"""AI 生成用例入库前的字段归一化，避免 Pydantic 校验导致 500。"""

from __future__ import annotations

import re
from typing import Any

VALID_CASE_TYPES = frozenset({"positive", "negative", "boundary", "auth", "business"})
VALID_METHODS = frozenset({"GET", "POST", "PUT", "DELETE", "PATCH"})
VALID_ASSERTION_TYPES = frozenset({"status_code", "json_path", "response_time", "field_exists", "field_type"})
VALID_OPERATORS = frozenset({
    "equals",
    "not_equals",
    "contains",
    "exists",
    "not_exists",
    "greater_than",
    "less_than",
})

_ASSERTION_TYPE_ALIASES = {
    "statuscode": "status_code",
    "status": "status_code",
    "jsonpath": "json_path",
    "responsetime": "response_time",
    "fieldexists": "field_exists",
    "fieldtype": "field_type",
}

_OPERATOR_ALIASES = {
    "equals": "equals",
    "not_equals": "not_equals",
    "notequals": "not_equals",
    "contains": "contains",
    "exists": "exists",
    "not_exists": "not_exists",
    "notexists": "not_exists",
    "greater_than": "greater_than",
    "greaterthan": "greater_than",
    "less_than": "less_than",
    "lessthan": "less_than",
}


def _to_snake(name: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(name).strip())
    return s.replace("-", "_").lower()


def _normalize_assertion_type(raw: Any) -> str | None:
    if raw is None or raw == "":
        return None
    key = _to_snake(str(raw)).replace(" ", "_")
    key = _ASSERTION_TYPE_ALIASES.get(key.replace("_", ""), key)
    if key not in VALID_ASSERTION_TYPES:
        compact = key.replace("_", "")
        key = _ASSERTION_TYPE_ALIASES.get(compact, key)
    return key if key in VALID_ASSERTION_TYPES else None


def _normalize_operator(raw: Any) -> str:
    key = _to_snake(str(raw or "equals")).replace(" ", "_")
    compact = key.replace("_", "")
    key = _OPERATOR_ALIASES.get(key, _OPERATOR_ALIASES.get(compact, key))
    return key if key in VALID_OPERATORS else "equals"


def _looks_like_json_path(value: Any) -> bool:
    return isinstance(value, str) and value.strip().startswith("$")


def _normalize_assertion_item(item: dict[str, Any]) -> dict[str, Any] | None:
    a_type = _normalize_assertion_type(item.get("type"))
    if not a_type:
        return None

    operator = _normalize_operator(item.get("operator"))
    path = item.get("path")
    value = item.get("value")
    if value is None and "expected" in item:
        value = item.get("expected")

    if a_type == "json_path":
        if not path and _looks_like_json_path(value):
            return {
                "type": "field_exists",
                "path": str(value).strip(),
                "operator": "exists",
                "value": True,
            }
        if _looks_like_json_path(path) and str(path).strip().endswith(".code") and str(value) == "200":
            return {
                "type": "field_exists",
                "path": str(path).strip(),
                "operator": "exists",
                "value": True,
            }

    if a_type in {"field_exists", "field_type"} and not path and _looks_like_json_path(value):
        path = str(value).strip()
        value = True if a_type == "field_exists" else None

    return {
        "type": a_type,
        "path": path,
        "operator": operator,
        "value": value,
    }


def normalize_assertions(assertions: Any) -> list[dict[str, Any]]:
    if not isinstance(assertions, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in assertions:
        if not isinstance(item, dict):
            continue
        normalized_item = _normalize_assertion_item(item)
        if normalized_item:
            normalized.append(normalized_item)
    return normalized


def normalize_case_for_save(
    raw: dict[str, Any],
    *,
    api_id: str,
    default_method: str = "GET",
    default_path: str = "/",
) -> dict[str, Any]:
    req = raw.get("request") if isinstance(raw.get("request"), dict) else {}
    exp = raw.get("expected") if isinstance(raw.get("expected"), dict) else {}

    method = str(req.get("method") or raw.get("method") or default_method).upper()
    if method not in VALID_METHODS:
        dm = str(default_method or "GET").upper()
        method = dm if dm in VALID_METHODS else "GET"

    case_type = _to_snake(str(raw.get("caseType") or raw.get("case_type") or "positive"))
    if case_type not in VALID_CASE_TYPES:
        case_type = "positive"

    status = exp.get("statusCode") if "statusCode" in exp else exp.get("status_code")
    if status is not None and status != "":
        try:
            status = int(status)
        except (TypeError, ValueError):
            status = None
    else:
        status = None

    return {
        "apiId": api_id or str(raw.get("apiId") or raw.get("api_id") or ""),
        "caseName": str(raw.get("caseName") or raw.get("case_name") or "未命名用例"),
        "caseType": case_type,
        "priority": str(raw.get("priority") or "P1"),
        "description": str(raw.get("description") or ""),
        "enabled": bool(raw.get("enabled", True)),
        "request": {
            "method": method,
            "url": str(req.get("url") or raw.get("url") or default_path),
            "headers": req.get("headers") if isinstance(req.get("headers"), dict) else {},
            "query": req.get("query") if isinstance(req.get("query"), dict) else {},
            "body": req.get("body"),
        },
        "expected": {
            "statusCode": status,
            "assertions": normalize_assertions(exp.get("assertions")),
            "meta": {
                "testPoint": raw.get("testPoint") or raw.get("test_point") or exp.get("testPoint") or exp.get("test_point") or "",
                "coverageTags": raw.get("coverageTags") or raw.get("coverage_tags") or exp.get("coverageTags") or exp.get("coverage_tags") or [],
            },
        },
        "source": str(raw.get("source") or "ai"),
    }
