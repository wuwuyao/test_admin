"""API 测试断言引擎（MVP）。"""

from __future__ import annotations

import json
from typing import Any


def _parse_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"true", "1", "yes", "y"}:
            return True
        if text in {"false", "0", "no", "n"}:
            return False
    return None


def _parse_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _values_equal(actual: Any, expected: Any) -> bool:
    actual_bool = _parse_bool(actual)
    expected_bool = _parse_bool(expected)
    if actual_bool is not None and expected_bool is not None:
        return actual_bool == expected_bool

    actual_number = _parse_number(actual)
    expected_number = _parse_number(expected)
    if actual_number is not None and expected_number is not None:
        return actual_number == expected_number

    return str(actual) == str(expected)


def _extract_json_path(data: Any, path: str | None) -> Any:
    if not path:
        return data
    raw = path.strip()
    if raw.startswith("$."):
        raw = raw[2:]
    elif raw.startswith("$"):
        raw = raw[1:].lstrip(".")
    if not raw:
        return data
    cur: Any = data
    for segment in raw.split("."):
        if cur is None:
            return None
        if "[" in segment:
            key, _, rest = segment.partition("[")
            if key:
                if isinstance(cur, dict):
                    cur = cur.get(key)
                else:
                    return None
            index_text = rest.rstrip("]")
            try:
                index = int(index_text)
            except ValueError:
                return None
            if isinstance(cur, list) and 0 <= index < len(cur):
                cur = cur[index]
            else:
                return None
        elif isinstance(cur, dict):
            cur = cur.get(segment)
        else:
            return None
    return cur


def _compare(operator: str, actual: Any, expected: Any) -> tuple[bool, str]:
    op = (operator or "equals").lower()
    if op == "exists":
        ok = actual is not None and actual != ""
        return ok, "字段存在" if ok else "字段不存在或为空"
    if op == "not_exists":
        ok = actual is None or actual == ""
        return ok, "字段不存在" if ok else f"字段仍存在: {actual}"
    if op == "equals":
        ok = _values_equal(actual, expected)
        return ok, f"期望 {expected}，实际 {actual}"
    if op == "not_equals":
        ok = not _values_equal(actual, expected)
        return ok, f"期望不等于 {expected}，实际 {actual}"
    if op == "contains":
        ok = str(expected) in str(actual)
        return ok, f"期望包含 {expected}，实际 {actual}"
    if op in {"greater_than", "less_than"}:
        try:
            a = float(actual)
            e = float(expected)
        except (TypeError, ValueError):
            return False, f"无法比较数值: actual={actual}, expected={expected}"
        ok = a > e if op == "greater_than" else a < e
        return ok, f"比较 {a} {op} {e}"
    return False, f"不支持的操作符: {operator}"


def run_assertions(
    *,
    status_code: int,
    response_body: Any,
    response_text: str,
    duration_ms: int,
    expected_status: int | None,
    assertions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    if expected_status is not None:
        passed = status_code == expected_status
        results.append(
            {
                "type": "status_code",
                "path": None,
                "operator": "equals",
                "expected": expected_status,
                "actual": status_code,
                "passed": passed,
                "message": "状态码符合预期" if passed else f"状态码不符，期望 {expected_status}，实际 {status_code}",
            }
        )

    parsed_body: Any = response_body
    if parsed_body is None and response_text:
        try:
            parsed_body = json.loads(response_text)
        except Exception:
            parsed_body = None

    for item in assertions:
        a_type = str(item.get("type") or "").lower()
        operator = str(item.get("operator") or "equals")
        path = item.get("path")
        expected = item.get("value")

        if a_type == "status_code":
            if expected is None:
                expected = item.get("expected")
            try:
                expected_code = int(expected)
            except (TypeError, ValueError):
                expected_code = None
            passed = expected_code is not None and status_code == expected_code
            results.append(
                {
                    "type": "status_code",
                    "path": None,
                    "operator": "equals",
                    "expected": expected_code,
                    "actual": status_code,
                    "passed": passed,
                    "message": "鐘舵€佺爜绗﹀悎棰勬湡" if passed else f"鐘舵€佺爜涓嶇锛屾湡鏈?{expected_code}锛屽疄闄?{status_code}",
                }
            )
            continue

        if a_type == "response_time":
            try:
                limit = float(expected)
            except (TypeError, ValueError):
                limit = 1000.0
            passed = duration_ms < limit
            results.append(
                {
                    "type": "response_time",
                    "path": None,
                    "operator": "less_than",
                    "expected": limit,
                    "actual": duration_ms,
                    "passed": passed,
                    "message": "响应时间符合预期" if passed else f"响应超时: {duration_ms}ms >= {limit}ms",
                }
            )
            continue

        if a_type == "json_path":
            actual = _extract_json_path(parsed_body, path)
            passed, message = _compare(operator, actual, expected)
            results.append(
                {
                    "type": "json_path",
                    "path": path,
                    "operator": operator,
                    "expected": expected,
                    "actual": actual,
                    "passed": passed,
                    "message": message,
                }
            )
            continue

        if a_type == "field_exists":
            actual = _extract_json_path(parsed_body, path)
            passed = actual is not None
            results.append(
                {
                    "type": "field_exists",
                    "path": path,
                    "operator": "exists",
                    "expected": True,
                    "actual": actual,
                    "passed": passed,
                    "message": "字段存在" if passed else "字段不存在",
                }
            )
            continue

        if a_type == "field_type":
            actual = _extract_json_path(parsed_body, path)
            type_name = str(expected or "string").lower()
            type_map = {
                "string": str,
                "number": (int, float),
                "boolean": bool,
                "object": dict,
                "array": list,
            }
            expected_cls = type_map.get(type_name, str)
            passed = isinstance(actual, expected_cls) if actual is not None else False
            results.append(
                {
                    "type": "field_type",
                    "path": path,
                    "operator": "equals",
                    "expected": type_name,
                    "actual": type(actual).__name__ if actual is not None else None,
                    "passed": passed,
                    "message": "类型符合" if passed else f"类型不符，期望 {type_name}",
                }
            )
            continue

        results.append(
            {
                "type": a_type or "unknown",
                "path": path,
                "operator": operator,
                "expected": expected,
                "actual": None,
                "passed": False,
                "message": f"不支持的断言类型: {a_type}",
            }
        )

    return results
