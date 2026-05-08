"""LLM 客户端封装。

PROJECT_SPEC §6.2: 即使现在只用 Kimi(K2 系列),也通过统一接口调用,
后续切模型/路由时只改 router.py 的映射表,不改业务代码。

Kimi 兼容 OpenAI 协议,直接用 openai SDK + base_url 切换。
K2.6 同一 model id 同时支持文字和视觉(image_url 多模态消息)。
"""
from __future__ import annotations
from typing import Any, Literal
from functools import lru_cache

from openai import OpenAI

from app import config
from app.llm.router import resolve_model

ModelTier = Literal["cheap", "standard", "premium"]


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    if not config.kimi_configured():
        raise RuntimeError(
            "KIMI_API_KEY 未配置。在 backend/.env 里填 KIMI_API_KEY=sk-xxx 或导出环境变量。"
        )
    return OpenAI(api_key=config.KIMI_API_KEY, base_url=config.KIMI_BASE_URL)


def chat(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    model_tier: ModelTier = "standard",
    temperature: float = 1.0,  # K2.6 仅接受 1。后续切回 moonshot-v1-* 时改 0.6。
) -> Any:
    """统一 chat 入口。返回 OpenAI 风格的 ChatCompletion 对象(.choices[0].message)。"""
    model = resolve_model(model_tier)
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"
    return _client().chat.completions.create(**kwargs)
