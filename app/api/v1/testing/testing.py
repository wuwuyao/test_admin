import random
import time

from fastapi import APIRouter

from app.log import logger
from app.schemas.base import Fail, Success
from app.schemas.testing import GenerateCasesIn, ParseRequirementIn
from app.services.testing import LLMServiceError, testing_llm_service, testing_pipeline_service

router = APIRouter()


@router.post("/parse-requirement", summary="解析需求（LLM）")
async def parse_requirement(req_in: ParseRequirementIn):
    try:
        data = await testing_llm_service.parse_requirement(req_in)
        return Success(data=data)
    except LLMServiceError as exc:
        msg = str(exc) or "未知错误"
        return Fail(code=400, msg=f"解析失败: {msg}")
    except Exception as exc:
        logger.exception("parse requirement unexpected error")
        return Fail(code=500, msg=f"解析异常: {exc}")


@router.post("/generate-cases", summary="生成用例（LLM）")
async def generate_cases(req_in: GenerateCasesIn):
    try:
        items = await testing_llm_service.generate_cases(req_in)
        ts = int(time.time() * 1000)
        data = []
        for index, item in enumerate(items):
            data.append(
                {
                    "id": f"TC-{ts}-{random.randint(100, 999)}",
                    "title": item["title"],
                    "precondition": item["precondition"],
                    "steps": item["steps"],
                    "expectedResult": item["expectedResult"],
                    "type": item["type"],
                    "caseLevel": item["caseLevel"],
                    "testResult": item.get("testResult"),
                    "qualityScore": max(70, 94 - index * 3),
                }
            )
        return Success(data=data)
    except LLMServiceError as exc:
        msg = str(exc) or "未知错误"
        return Fail(code=400, msg=f"生成失败: {msg}")
    except Exception as exc:
        logger.exception("generate cases unexpected error")
        return Fail(code=500, msg=f"生成异常: {exc}")


@router.post("/generate-cases-pipeline", summary="生成用例流水线（功能拆解/规则提取/并发生成）")
async def generate_cases_pipeline(req_in: GenerateCasesIn):
    try:
        data = await testing_pipeline_service.run(req_in)
        return Success(data=data)
    except LLMServiceError as exc:
        msg = str(exc) or "未知错误"
        return Fail(code=400, msg=f"生成失败: {msg}")
    except Exception as exc:
        logger.exception("generate cases pipeline unexpected error")
        return Fail(code=500, msg=f"生成异常: {exc}")

