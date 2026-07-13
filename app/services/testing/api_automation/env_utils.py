"""测试环境配置归一化（前置 URL + 变量表 -> 执行时 baseUrl / variables）。"""

from __future__ import annotations

from typing import Any


def normalize_environment(env: dict[str, Any]) -> dict[str, Any]:
    data = dict(env)
    base_url = str(data.get("baseUrl") or "").strip()

    if not base_url:
        modules = list(data.get("baseUrlModules") or [])
        default_module = next((m for m in modules if m.get("isDefault")), modules[0] if modules else None)
        if default_module:
            base_url = str(default_module.get("baseUrl") or "").strip()
    data["baseUrl"] = base_url

    rows = list(data.get("variableRows") or [])
    variables = dict(data.get("variables") or {})
    if rows:
        variables = {}
        for row in rows:
            name = str(row.get("name") or "").strip()
            if not name:
                continue
            if "value" in row:
                value = row.get("value", "")
            elif row.get("followRemote", True):
                value = row.get("remoteValue", "")
            else:
                value = row.get("localValue", "")
            variables[name] = value
    data["variables"] = variables
    data["variableRows"] = rows
    return data


def resolve_runtime_environment(env: dict[str, Any], *, module: str | None = None) -> dict[str, Any]:
    normalized = normalize_environment(env)
    base_url = normalized.get("baseUrl") or ""
    if module:
        modules = normalized.get("baseUrlModules") or []
        hit = next((m for m in modules if m.get("module") == module), None)
        if hit and hit.get("baseUrl"):
            base_url = hit["baseUrl"]
    return {
        "baseUrl": base_url,
        "variables": normalized.get("variables") or {},
        "name": normalized.get("name"),
        "id": normalized.get("id"),
    }
