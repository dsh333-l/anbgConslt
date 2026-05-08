"""LLM 工具: 报价。基于规则引擎(pricing_rules.json)。

§2.3 铁律: 价格、产品规格必须走规则引擎,绝不能 LLM 编。
"""
from __future__ import annotations
import json
from pathlib import Path
from functools import lru_cache

from app.tools.products import get_window_type

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=1)
def _pricing() -> dict:
    with (_DATA_DIR / "pricing_rules.json").open(encoding="utf-8") as f:
        return json.load(f)


def compute_quote(window_type_id: str, width_cm: int, height_cm: int) -> dict | None:
    """根据窗型 ID 和尺寸计算报价。返回 None 表示无此窗型。

    返回:
        {
          "type_id": str, "type_name": str,
          "price": float, "min_total": float,
          "breakdown": {area_sqm, base_per_sqm, computed},
          "valid_until": "现场实测后调整",
        }
    """
    wt = get_window_type(window_type_id)
    if wt is None:
        return None
    rule = _find_rule(window_type_id)
    if rule is None:
        return None

    area_sqm = (width_cm * height_cm) / 10_000
    computed = area_sqm * rule["base_per_sqm"]
    price = max(computed, rule["min_total"])
    return {
        "type_id": window_type_id,
        "type_name": wt["name"],
        "price": round(price, 2),
        "min_total": rule["min_total"],
        "breakdown": {
            "area_sqm": round(area_sqm, 2),
            "base_per_sqm": rule["base_per_sqm"],
            "computed": round(computed, 2),
        },
        "valid_until": "现场实测后调整",
    }


# 兼容旧签名(LLM tool calling)
def get_quote(window_type: str, width_cm: int, height_cm: int) -> dict | None:
    return compute_quote(window_type, width_cm, height_cm)


def _find_rule(window_type_id: str) -> dict | None:
    for r in _pricing().get("rules", []):
        if r.get("window_type") == window_type_id:
            return r
    return None
