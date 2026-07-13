import asyncio
import json
import re
import time
from typing import Any

import httpx

from app.log import logger
from app.schemas.testing import GenerateCasesIn, ParseRequirementIn
from app.settings import settings


class LLMServiceError(Exception):
    pass


class TestingLLMService:
    def __init__(self) -> None:
        self.base_url = settings.LLM_BASE_URL.rstrip("/")
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.provider_base_urls = {
            "openai": settings.OPENAI_BASE_URL.rstrip("/"),
            "qwen": settings.QWEN_BASE_URL.rstrip("/"),
            "gemini": settings.GEMINI_BASE_URL.rstrip("/"),
            "deepseek": settings.DEEPSEEK_BASE_URL.rstrip("/"),
        }
        self.provider_api_keys = {
            "openai": settings.OPENAI_API_KEY,
            "qwen": settings.QWEN_API_KEY,
            "gemini": settings.GEMINI_API_KEY,
            "deepseek": settings.DEEPSEEK_API_KEY,
        }
        self.timeout = max(settings.LLM_TIMEOUT_MS / 1000, 3)
        self.retry_max_attempts = max(settings.LLM_RETRY_MAX_ATTEMPTS, 1)
        self.retry_base_delay_seconds = max(settings.LLM_RETRY_BASE_DELAY_MS, 100) / 1000
        self.min_request_interval_seconds = max(settings.LLM_MIN_REQUEST_INTERVAL_MS, 0) / 1000
        self._throttle_lock = asyncio.Lock()
        self._last_request_monotonic = 0.0

    async def parse_requirement(self, payload: ParseRequirementIn) -> dict[str, list[str]]:
        prompt = (
            "请拆解核心功能点：只保留用户可感知功能，不包含系统实现（如同步、生命周期、追溯），不扩展需求外内容，每个功能点必须可被用户直接理解，数量控制在3-4个；仅输出JSON且不含解释，格式为"
            '{"functionPoints": string[], "businessRules": [], "riskPoints": []}'
        )
        user_text = (
            "需求：\n"
            f"需求标题：{payload.title}\n"
            f"所属模块：{payload.module}\n"
            f"需求文档：{payload.content}\n"
        )
        content = await self._chat(prompt, user_text)
        data = self._extract_json(content)
        return {
            "functionPoints": self._normalize_list(data.get("functionPoints")),
            "businessRules": self._normalize_list(data.get("businessRules")),
            "riskPoints": self._normalize_list(data.get("riskPoints")),
        }

    async def generate_cases(self, payload: GenerateCasesIn) -> list[dict[str, Any]]:
        case_types = payload.types or ["functional", "exception", "boundary", "permission"]
        function_point_lines = [line.strip("- ").strip() for line in str(payload.function_points or "").splitlines() if line.strip()]
        function_points_text = "\n".join([f"{idx + 1}. {point}" for idx, point in enumerate(function_point_lines)]) or "（未提供，需先自行拆解）"
        prompt = (
            "你是资深测试专家，请基于输入需求与功能点生成高质量测试用例并覆盖功能/异常/边界/风控，要求去重、步骤可执行、预期可验证、优先级按P1(核心高风险)/P2(异常)/P3(边界次要)，并确保至少覆盖正常流程2条、异常场景、关键字段边界、状态流转与3条风控；仅输出JSON数组且不含解释，字段必须完整且严格为{id,type,title,precondition,steps,expected,priority}，其中id从TC_001递增，type只能为功能/异常/边界/风控，steps必须为数组。"
        )
        user_text = (
            f"需求ID：{payload.requirement_id}\n"
            f"需求标题：{payload.title}\n"
            f"模块：{payload.module}\n"
            f"需求内容：{payload.content}\n"
            f"功能点（已拆解）：\n{function_points_text}\n"
            f"业务规则：{payload.business_rules}\n"
            f"风险点：{payload.risk_points}\n"
            f"模板：{payload.template_id}\n"
            f"去重：{payload.dedup}\n"
            f"生成数量：{payload.case_count if payload.case_count else '不限制'}\n"
            f"覆盖类型：{','.join(case_types)}\n"
            f"是否基于反馈：{payload.from_feedback}\n"
        )
        selected_model = (payload.model or "").strip()
        logger.info(
            "生成用例 Prompt策略（单段 generate_cases）: %s",
            json.dumps(
                {
                    "templateId": payload.template_id,
                    "systemPrompt": prompt,
                    "userPromptPreview": user_text[:800] + ("…" if len(user_text) > 800 else ""),
                },
                ensure_ascii=False,
            ),
        )
        content = await self._chat(prompt, user_text, model=selected_model or None)
        raw_items = self._extract_json(content)
        if not isinstance(raw_items, list):
            raise LLMServiceError("LLM 返回格式错误，期望数组")
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_items):
            if not isinstance(item, dict):
                continue
            raw_type = str(item.get("type") or "").strip().lower()
            type_map = {
                "功能": "functional",
                "functional": "functional",
                "异常": "exception",
                "exception": "exception",
                "边界": "boundary",
                "boundary": "boundary",
                "权限/安全": "permission",
                "权限": "permission",
                "风控": "permission",
                "permission": "permission",
            }
            case_type = type_map.get(raw_type, case_types[idx % len(case_types)])
            steps_value = item.get("steps")
            if isinstance(steps_value, list):
                steps_text = "\n".join([f"{i + 1}. {str(step).strip()}" for i, step in enumerate(steps_value) if str(step).strip()])
            else:
                steps_text = str(steps_value or "").strip()
            if not steps_text:
                steps_text = "1. 准备测试数据\n2. 执行步骤"
            normalized.append(
                {
                    "title": str(item.get("title") or item.get("caseName") or f"{payload.title} - {case_type} - {idx + 1}").strip(),
                    "precondition": str(item.get("precondition") or "系统服务正常，测试账号可用").strip(),
                    "steps": steps_text,
                    "expectedResult": str(item.get("expectedResult") or item.get("expected") or "结果符合预期").strip(),
                    "type": case_type,
                    "caseLevel": str(item.get("caseLevel") or item.get("priority") or "P1").strip().upper(),
                    "testResult": item.get("testResult"),
                }
            )
        if payload.case_count:
            return normalized[: payload.case_count]
        return normalized

    async def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        *,
        transcript: list[dict[str, str]] | None = None,
        transcript_step: str = "llm",
    ) -> Any:
        if transcript is not None:
            transcript.append(
                {
                    "step": transcript_step,
                    "model": (model or self.model or "").strip(),
                    "system": system_prompt,
                    "user": user_prompt,
                }
            )
        content = await self._chat(system_prompt, user_prompt, model=model)
        try:
            return self._extract_json(content)
        except LLMServiceError:
            raise
        except json.JSONDecodeError as exc:
            raise LLMServiceError(
                f"LLM 返回 JSON 格式错误: {exc.msg} (line {exc.lineno}, column {exc.colno})"
            ) from exc

    async def _chat(self, system_prompt: str, user_prompt: str, model: str | None = None) -> str:
        final_model = model or self.model
        provider, base_url, api_key = self._resolve_endpoint(final_model)
        if not api_key:
            raise LLMServiceError(f"LLM_API_KEY 未配置 (provider={provider}, model={final_model})")
        url = f"{base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": final_model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        logger.info(
            "LLM 请求 | provider=%s | model=%s | url=%s | system_len=%s | user_len=%s",
            provider,
            final_model,
            url,
            len(system_prompt),
            len(user_prompt),
        )
        if settings.LLM_LOG_PROMPTS:
            logger.info("LLM --- system ---\n%s", system_prompt)
            logger.info("LLM --- user ---\n%s", user_prompt)
        for attempt in range(1, self.retry_max_attempts + 1):
            try:
                await self._throttle_if_needed()
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                body = resp.json()
                return body["choices"][0]["message"]["content"]
            except httpx.TimeoutException as exc:
                logger.warning(f"LLM timeout: model={final_model}, url={url}, error={exc!r}")
                raise LLMServiceError(
                    f"LLM 请求超时 (model={final_model}, url={url})，请检查网络或调大 LLM_TIMEOUT_MS"
                ) from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                detail = ""
                try:
                    detail = exc.response.text[:1000]
                except Exception:
                    detail = ""
                if status_code == 429 and attempt < self.retry_max_attempts:
                    retry_after = self._parse_retry_after_seconds(exc.response.headers.get("Retry-After"))
                    delay = max(self.retry_base_delay_seconds * (2 ** (attempt - 1)), retry_after)
                    logger.warning(
                        f"LLM 429 retrying: attempt={attempt}/{self.retry_max_attempts}, "
                        f"delay={delay:.2f}s, provider={provider}, model={final_model}, url={url}, "
                        f"retry_after={exc.response.headers.get('Retry-After')}, detail={detail}"
                    )
                    await asyncio.sleep(delay)
                    continue
                logger.warning(
                    f"LLM bad status: status={status_code}, provider={provider}, model={final_model}, "
                    f"url={url}, retry_after={exc.response.headers.get('Retry-After')}, detail={detail}"
                )
                raise LLMServiceError(
                    f"LLM 接口返回异常状态: {status_code} (provider={provider}, model={final_model}, url={url})；"
                    "该模型可能已触发限流/配额上限，请稍后重试或切换模型/API Key"
                ) from exc
            except httpx.HTTPError as exc:
                logger.warning(f"LLM http error: provider={provider}, model={final_model}, url={url}, error={exc!r}")
                raise LLMServiceError(
                    f"LLM 网络请求失败 (provider={provider}, model={final_model}, url={url})，请检查 LLM_BASE_URL 与网络连通性"
                ) from exc
            except KeyError as exc:
                logger.warning(f"LLM response missing expected fields: provider={provider}, model={final_model}, url={url}")
                raise LLMServiceError(
                    f"LLM 响应格式异常，缺少 choices/message/content (provider={provider}, model={final_model}, url={url})"
                ) from exc
            except Exception as exc:
                logger.exception("LLM 调用失败")
                raise LLMServiceError(
                    f"{str(exc) or exc.__class__.__name__} (provider={provider}, model={final_model}, url={url})"
                ) from exc
        raise LLMServiceError(f"LLM 请求失败 (provider={provider}, model={final_model}, url={url})")

    async def _throttle_if_needed(self) -> None:
        if self.min_request_interval_seconds <= 0:
            return
        async with self._throttle_lock:
            now = time.monotonic()
            elapsed = now - self._last_request_monotonic
            wait_seconds = self.min_request_interval_seconds - elapsed
            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)
            self._last_request_monotonic = time.monotonic()

    @staticmethod
    def _parse_retry_after_seconds(retry_after: str | None) -> float:
        if not retry_after:
            return 0.0
        try:
            return max(float(retry_after), 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _extract_json(self, content: str) -> Any:
        raw = content.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?", "", raw).strip()
            raw = re.sub(r"```$", "", raw).strip()
        raw = raw.replace("“", '"').replace("”", '"')
        try:
            return json.loads(raw)
        except json.JSONDecodeError as first_error:
            match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", raw)
            if not match:
                raise LLMServiceError("LLM 返回中未找到 JSON")
            candidate = match.group(1)
            candidates = [
                candidate,
                re.sub(r",\s*([}\]])", r"\1", candidate),
                re.sub(r"([}\]])\s*([{[])", r"\1,\2", candidate),
                re.sub(r"([}\]])\s*([{[])", r"\1,\2", re.sub(r",\s*([}\]])", r"\1", candidate)),
            ]
            last_error: json.JSONDecodeError | None = None
            for item in candidates:
                try:
                    return json.loads(item)
                except json.JSONDecodeError as item_error:
                    last_error = item_error
            exc = last_error or first_error
            if exc:
                raise LLMServiceError(
                    f"LLM 返回 JSON 格式错误: {exc.msg} (line {exc.lineno}, column {exc.colno})"
                ) from first_error

    @staticmethod
    def _normalize_list(value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()]

    def _resolve_endpoint(self, model: str) -> tuple[str, str, str]:
        provider = self._provider_from_model(model)
        provider_base = (self.provider_base_urls.get(provider) or "").strip()
        provider_key = (self.provider_api_keys.get(provider) or "").strip()
        fallback_base = (self.base_url or "").strip()
        fallback_key = (self.api_key or "").strip()
        # When any provider-specific key is configured, do not cross-fallback to generic key.
        # This avoids "selected gemini model but used qwen/openai key" kind of mismatch.
        has_any_provider_key = any((v or "").strip() for v in self.provider_api_keys.values())
        base_url = provider_base or fallback_base
        if has_any_provider_key:
            api_key = provider_key
        else:
            api_key = provider_key or fallback_key
        if not base_url:
            raise LLMServiceError(f"LLM_BASE_URL 未配置 (provider={provider}, model={model})")
        return provider, base_url.rstrip("/"), api_key

    @staticmethod
    def _provider_from_model(model: str) -> str:
        lower = (model or "").strip().lower()
        if lower.startswith("gemini"):
            return "gemini"
        if lower.startswith("qwen"):
            return "qwen"
        if lower.startswith("deepseek"):
            return "deepseek"
        return "openai"


testing_llm_service = TestingLLMService()
