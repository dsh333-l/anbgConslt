"""模型路由。MVP 全部走 Kimi K2.6,占位以便后续多模型分流。"""
from typing import Literal

from app import config

ModelTier = Literal["cheap", "standard", "premium"]


def resolve_model(tier: ModelTier) -> str:
    """tier -> 实际 model id。当前三档全部映射到同一模型,后续可分流。"""
    return config.KIMI_MODEL
