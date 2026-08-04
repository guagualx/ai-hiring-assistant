import json
import time
from typing import Any

import httpx
from fastapi import HTTPException
from openai import APIConnectionError, APIError, OpenAI

from app.config import settings


class LLMNotConfiguredError(RuntimeError):
    pass


class LLMResponseError(RuntimeError):
    pass


def require_llm_configured() -> None:
    """FastAPI 依赖：未配置 API Key 时返回 503，前端展示配置提示。"""
    if not settings.llm_configured:
        raise HTTPException(
            status_code=503,
            detail="未配置 LLM API Key，请检查 backend/.env",
        )


def get_provider() -> "LLMProvider":
    return LLMProvider()


class LLMProvider:
    """统一 LLM 接口：OpenAI 兼容 /chat/completions，强制 JSON 对象输出。

    通过环境变量切换模型：LLM_API_KEY / LLM_BASE_URL / LLM_MODEL，
    支持 OpenAI、DeepSeek 等所有 OpenAI 兼容服务。
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else settings.llm_api_key
        self.base_url = base_url if base_url is not None else settings.llm_base_url
        self.model = model if model is not None else settings.llm_model
        if not self.api_key:
            raise LLMNotConfiguredError("未配置 LLM API Key，请检查 backend/.env")

    def chat_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=settings.llm_timeout,
        )
        last_error: Exception | None = None
        for _ in range(settings.max_llm_retries + 1):
            try:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                )
                content = response.choices[0].message.content or ""
                return self._parse_json(content)
            except (json.JSONDecodeError, APIError, APIConnectionError, httpx.HTTPError) as exc:
                status_code = getattr(exc, "status_code", None)
                if status_code is not None and status_code < 500 and status_code != 429:
                    raise  # 参数/鉴权类错误不重试
                last_error = exc
                time.sleep(1.0)
        raise LLMResponseError(
            f"LLM 调用失败（已重试 {settings.max_llm_retries} 次）：{last_error}"
        )

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        content = content.strip()
        if content.startswith("```"):
            content = content.strip("`").strip()
            if content.lower().startswith("json"):
                content = content[4:].strip()
        data = json.loads(content)
        if not isinstance(data, dict):
            raise LLMResponseError("LLM 返回内容不是 JSON 对象")
        return data
