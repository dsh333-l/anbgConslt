"""销售员讲述层。

handler 负责状态机 + 事实(规则引擎报价、推荐窗型列表、profile 等),
narrate() 把这些事实交给 LLM 包装成对话。REAL_CHAIN_STRICT=true 时,
LLM 调用失败会抛错,方便做真实链路测试;关闭 strict 才回退 fallback。
"""
from __future__ import annotations
import json
import logging
from typing import Any

from app import config
from app.llm.clients import chat
from app.llm.prompts import SALES_PERSONA, STATE_BRIEFS

log = logging.getLogger(__name__)


def narrate(brief_key: str, facts: dict[str, Any], fallback: str) -> str:
    """生成一段销售员对白。

    brief_key: STATE_BRIEFS 的键 (如 'TYPE_RECOMMEND')
    facts: 注入到 prompt 的事实字典 (尤其是规则引擎算出的价格)
    fallback: LLM 不可用时返回的兜底文本
    """
    if not config.kimi_configured():
        if config.REAL_CHAIN_STRICT:
            raise RuntimeError("KIMI_API_KEY 未配置,无法生成真实销售话术")
        return fallback

    brief = STATE_BRIEFS.get(brief_key)
    if brief is None:
        if config.REAL_CHAIN_STRICT:
            raise RuntimeError(f"未配置话术 brief: {brief_key}")
        return fallback

    facts_text = json.dumps(facts, ensure_ascii=False, indent=2)
    system = SALES_PERSONA + "\n\n" + brief.replace("{facts}", facts_text)

    try:
        r = chat(
            messages=[
                {"role": "system", "content": system},
                {
                    "role": "user",
                    "content": "[内部状态机触发,直接说话,不要解释你在做什么]",
                },
            ],
        )
        text = (r.choices[0].message.content or "").strip()
        if not text:
            return fallback
        return text
    except Exception as e:
        log.warning("LLM narrate failed, falling back: %s", e)
        if config.REAL_CHAIN_STRICT:
            raise
        return fallback
