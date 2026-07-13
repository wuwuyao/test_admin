"""API 用例执行器：组装请求、发送 HTTP、运行断言。"""

from __future__ import annotations

import json
import re
import time
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx

from app.services.testing.api_automation.assertion_engine import run_assertions
from app.services.testing.api_automation.case_normalizer import normalize_assertions
from app.settings import settings

_VAR_PATTERN = re.compile(r"\{\{(\w+)\}\}")
_PATH_PARAM_PATTERN = re.compile(r"\{(\w+)\}")


class ApiTestExecutorError(Exception):
    pass


def _replace_variables(value: Any, variables: dict[str, Any]) -> Any:
    if isinstance(value, str):
        def repl(match: re.Match) -> str:
            key = match.group(1)
            return str(variables.get(key, match.group(0)))

        return _VAR_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _replace_variables(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace_variables(v, variables) for v in value]
    return value


def _apply_path_params(path: str, query: dict[str, Any], parameters: list[dict[str, Any]]) -> str:
    path_params = {p["name"]: p.get("example") for p in parameters if p.get("in") == "path"}
    path_params.update({k: v for k, v in query.items() if f"{{{k}}}" in path})

    def repl(match: re.Match) -> str:
        name = match.group(1)
        val = path_params.get(name, "")
        return str(val) if val is not None else ""

    return _PATH_PARAM_PATTERN.sub(repl, path)


def _build_url(base_url: str, path: str, query: dict[str, Any]) -> str:
    base = base_url.rstrip("/")
    p = path if path.startswith("/") else f"/{path}"
    url = f"{base}{p}" if not path.startswith("http") else path
    if query:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}{urlencode(query)}"
    return url


def _validate_url_allowed(url: str) -> None:
    if not settings.API_TEST_ALLOW_ANY_HOST:
        host = (urlparse(url).hostname or "").lower()
        allowed = {h.lower() for h in settings.API_TEST_ALLOWED_HOSTS if h}
        if host not in allowed:
            raise ApiTestExecutorError(f"目标主机未在白名单: {host}")


def _merge_auth_headers(auth_type: str, auth_config: dict[str, Any], headers: dict[str, Any], variables: dict[str, Any]) -> dict[str, Any]:
    merged = dict(headers or {})
    cfg = _replace_variables(auth_config or {}, variables)
    if auth_type == "bearer":
        token = cfg.get("token") or variables.get("token") or variables.get("accessToken")
        if token:
            merged.setdefault("Authorization", f"Bearer {token}")
    elif auth_type == "api_key":
        header_name = cfg.get("headerName") or cfg.get("header_name") or "X-API-Key"
        key = cfg.get("apiKey") or cfg.get("api_key") or variables.get("apiKey")
        if key:
            merged[header_name] = str(key)
    elif auth_type == "basic":
        import base64

        user = str(cfg.get("username") or "")
        password = str(cfg.get("password") or "")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        merged.setdefault("Authorization", f"Basic {token}")
    return merged


def _build_body_from_definition(api_definition: dict[str, Any], parameters: list[dict[str, Any]]) -> tuple[Any, str]:
    body_type = str(api_definition.get("bodyType") or "json").lower()
    body_params = [p for p in parameters if p.get("in") in {"body", "form", "formData"}]
    body_schema = api_definition.get("bodySchema")

    if body_type in {"none", ""}:
        return None, body_type
    if body_type == "text":
        if body_params:
            return str(body_params[0].get("example") or ""), body_type
        return str(body_schema or ""), body_type
    if body_type in {"form-data", "form_data", "formdata"}:
        data = {
            str(p.get("name")): p.get("example")
            for p in body_params
            if p.get("name")
        }
        return data or None, "form-data"
    if body_type in {"x-www-form-urlencoded", "urlencoded"}:
        data = {
            str(p.get("name")): p.get("example")
            for p in body_params
            if p.get("name")
        }
        return data or None, body_type
    if body_schema and isinstance(body_schema, dict):
        return body_schema, body_type
    if body_params:
        data = {
            str(p.get("name")): p.get("example")
            for p in body_params
            if p.get("name")
        }
        return data or None, body_type
    return body_schema, body_type


def _build_request_from_definition(api_definition: dict[str, Any]) -> dict[str, Any]:
    parameters = list(api_definition.get("parameters") or [])
    method = str(api_definition.get("method") or "GET").upper()
    path = str(api_definition.get("path") or "/")
    headers = dict(api_definition.get("headers") or {})

    query: dict[str, Any] = {}
    for param in parameters:
        if param.get("in") != "query" or not param.get("name"):
            continue
        example = param.get("example")
        if example is not None and example != "":
            query[str(param["name"])] = example

    for param in parameters:
        if param.get("in") != "header" or not param.get("name"):
            continue
        example = param.get("example")
        if example is not None and example != "":
            headers.setdefault(str(param["name"]), str(example))

    body, body_type = _build_body_from_definition(api_definition, parameters)
    return {
        "method": method,
        "path": path,
        "headers": headers,
        "query": query,
        "body": body,
        "bodyType": body_type,
    }


async def debug_api_definition(
    *,
    api_definition: dict[str, Any],
    environment: dict[str, Any],
) -> dict[str, Any]:
    """按接口定义示例值发送一次调试请求（发送请求弹窗）。"""
    variables = dict(environment.get("variables") or {})
    parameters = list(api_definition.get("parameters") or [])
    built = _build_request_from_definition(api_definition)

    method = built["method"]
    path = built["path"]
    query = dict(built["query"])
    headers = dict(built["headers"])
    body = built["body"]
    body_type = built["bodyType"]

    path = _apply_path_params(path, query, parameters)
    path = _replace_variables(path, variables)
    query = _replace_variables(query, variables)
    headers = _replace_variables(headers, variables)
    body = _replace_variables(body, variables)

    auth_type = api_definition.get("authType") or "none"
    auth_config = api_definition.get("authConfig") or {}
    headers = _merge_auth_headers(auth_type, auth_config, headers, variables)

    base_url = str(environment.get("baseUrl") or "")
    url = _build_url(base_url, path, query)
    _validate_url_allowed(url)

    timeout = max(settings.API_TEST_TIMEOUT_MS / 1000, 1)
    started = time.perf_counter()
    response_snapshot: dict[str, Any] = {}
    error_message: str | None = None
    status_code = 0
    response_text = ""
    response_json: Any = None

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            kwargs: dict[str, Any] = {"method": method, "url": url, "headers": headers}
            if method not in {"GET", "HEAD", "OPTIONS"} and body is not None:
                if body_type == "form-data" and isinstance(body, dict):
                    kwargs["files"] = {
                        key: (None, str(value)) for key, value in body.items() if value is not None
                    }
                elif body_type in {"x-www-form-urlencoded", "urlencoded"} and isinstance(body, dict):
                    kwargs["data"] = body
                elif isinstance(body, (dict, list)):
                    kwargs["json"] = body
                else:
                    kwargs["content"] = str(body)
            resp = await client.request(**kwargs)
            status_code = resp.status_code
            response_text = resp.text
            try:
                response_json = resp.json()
            except Exception:
                response_json = None
            response_snapshot = {
                "statusCode": status_code,
                "headers": dict(resp.headers),
                "body": response_json if response_json is not None else response_text,
            }
    except Exception as exc:
        error_message = str(exc)
        response_snapshot = {"statusCode": 0, "headers": {}, "body": str(exc)}

    duration_ms = int((time.perf_counter() - started) * 1000)
    return {
        "passed": error_message is None and 200 <= status_code < 400,
        "durationMs": duration_ms,
        "errorMessage": error_message,
        "requestSnapshot": {
            "method": method,
            "url": url,
            "headers": headers,
            "query": query,
            "body": body,
            "bodyType": body_type,
        },
        "responseSnapshot": response_snapshot,
        "assertionResults": [],
    }


async def execute_api_case(
    *,
    case: dict[str, Any],
    environment: dict[str, Any],
    api_definition: dict[str, Any] | None = None,
) -> dict[str, Any]:
    variables = dict(environment.get("variables") or {})
    req = case.get("request") or {}
    expected = case.get("expected") or {}
    parameters = (api_definition or {}).get("parameters") or []

    method = str(req.get("method") or (api_definition or {}).get("method") or "GET").upper()
    path = str(req.get("url") or (api_definition or {}).get("path") or "/")
    query = dict(req.get("query") or {})
    headers = dict(req.get("headers") or {})
    body = req.get("body")

    path = _apply_path_params(path, query, parameters)
    path = _replace_variables(path, variables)
    query = _replace_variables(query, variables)
    headers = _replace_variables(headers, variables)
    body = _replace_variables(body, variables)

    auth_type = (api_definition or {}).get("authType") or "none"
    auth_config = (api_definition or {}).get("authConfig") or {}
    headers = _merge_auth_headers(auth_type, auth_config, headers, variables)

    base_url = str(environment.get("baseUrl") or "")
    url = _build_url(base_url, path, query)
    _validate_url_allowed(url)

    timeout = max(settings.API_TEST_TIMEOUT_MS / 1000, 1)
    started = time.perf_counter()
    response_snapshot: dict[str, Any] = {}
    error_message: str | None = None
    status_code = 0
    response_text = ""
    response_json: Any = None

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            kwargs: dict[str, Any] = {"method": method, "url": url, "headers": headers}
            if method not in {"GET", "HEAD", "OPTIONS"} and body is not None:
                if isinstance(body, (dict, list)):
                    kwargs["json"] = body
                else:
                    kwargs["content"] = str(body)
            resp = await client.request(**kwargs)
            status_code = resp.status_code
            response_text = resp.text
            try:
                response_json = resp.json()
            except Exception:
                response_json = None
            response_snapshot = {
                "statusCode": status_code,
                "headers": dict(resp.headers),
                "body": response_json if response_json is not None else response_text,
            }
    except Exception as exc:
        error_message = str(exc)
        response_snapshot = {"statusCode": 0, "headers": {}, "body": str(exc)}

    duration_ms = int((time.perf_counter() - started) * 1000)
    expected_status = expected.get("statusCode")
    if expected_status is None:
        expected_status = expected.get("status_code")

    assertion_results = run_assertions(
        status_code=status_code,
        response_body=response_json,
        response_text=response_text,
        duration_ms=duration_ms,
        expected_status=expected_status,
        assertions=normalize_assertions(expected.get("assertions") or []),
    )
    passed = error_message is None and all(item.get("passed") for item in assertion_results)

    return {
        "caseId": case.get("id"),
        "caseName": case.get("caseName"),
        "passed": passed,
        "durationMs": duration_ms,
        "errorMessage": error_message,
        "requestSnapshot": {
            "method": method,
            "url": url,
            "headers": headers,
            "query": query,
            "body": body,
        },
        "responseSnapshot": response_snapshot,
        "assertionResults": assertion_results,
    }
