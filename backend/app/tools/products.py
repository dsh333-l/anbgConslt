"""LLM 工具: 产品规格查询。"""
from __future__ import annotations
import json
from pathlib import Path
from functools import lru_cache

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=1)
def _types() -> list[dict]:
    with (_DATA_DIR / "window_types.json").open(encoding="utf-8") as f:
        return json.load(f).get("window_types", [])


def list_window_types() -> list[dict]:
    return _types()


def recommend_sash_layouts(width_cm: int, height_cm: int) -> list[dict]:
    """Return professional sash/grid layout candidates for a measured opening."""
    aspect = width_cm / height_cm if height_cm else 1
    area_sqm = width_cm * height_cm / 10000

    if width_cm <= 120:
        options = [
            {
                "id": "single_full",
                "name": "单幅大玻璃",
                "pattern": "1 格",
                "ratio": "整幅",
                "reason": "洞口偏窄,分格越少越通透,型材占比也更低。",
                "best_for": ["小卧室", "卫生间", "窄窗洞"],
                "opening_hint": "后面优先看单扇平开或固定+小开启。",
            },
            {
                "id": "single_top_light",
                "name": "下大上小通风格",
                "pattern": "上下 2 格",
                "ratio": "上 25% / 下 75%",
                "reason": "高度够时可以保留上方通风位,下方保持完整视野。",
                "best_for": ["厨房", "卫生间", "需要持续微通风"],
                "opening_hint": "后面适合平开、上悬或内开内倒。",
            },
        ]
    elif width_cm <= 180:
        options = [
            {
                "id": "two_equal",
                "name": "左右两等分",
                "pattern": "左右 2 格",
                "ratio": "50% / 50%",
                "reason": "这个宽度做两分格最稳,视觉比例规整,加工和安装也成熟。",
                "best_for": ["卧室", "书房", "常规窗洞"],
                "opening_hint": "后面适合平开、推拉或固定+平开。",
            },
            {
                "id": "large_fixed_side_open",
                "name": "大固定 + 侧开启位",
                "pattern": "左右 2 格",
                "ratio": "65% 固定视野 / 35% 开启位",
                "reason": "兼顾大玻璃视野和日常通风,卧室降噪方案里更常用。",
                "best_for": ["主卧", "儿童房", "想要更好隔音"],
                "opening_hint": "后面优先看固定+平开组合。",
            },
        ]
    elif width_cm <= 240:
        options = [
            {
                "id": "three_balanced",
                "name": "三分格均衡版",
                "pattern": "左右中 3 格",
                "ratio": "33% / 34% / 33%",
                "reason": "宽洞口做三分格更安全,单块玻璃不过大,整体比例也更稳。",
                "best_for": ["客厅", "阳台", "宽卧室窗"],
                "opening_hint": "后面适合三联推拉或中间固定两侧开启。",
            },
            {
                "id": "center_picture_side_open",
                "name": "中间大景观 + 两侧窄扇",
                "pattern": "左右中 3 格",
                "ratio": "25% / 50% / 25%",
                "reason": "中间保留完整景观面,两侧负责通风,视觉效果更高级。",
                "best_for": ["景观窗", "主卧", "客厅"],
                "opening_hint": "后面优先看固定+平开组合。",
            },
        ]
    else:
        options = [
            {
                "id": "four_section",
                "name": "四分格加强版",
                "pattern": "4 格",
                "ratio": "25% / 25% / 25% / 25%",
                "reason": "超宽洞口需要控制单扇和单块玻璃尺寸,稳定性更好。",
                "best_for": ["大阳台", "大客厅", "超宽窗洞"],
                "opening_hint": "后面适合推拉或多扇组合。",
            },
            {
                "id": "wide_center_picture",
                "name": "大景观中轴版",
                "pattern": "中间大固定 + 两侧功能扇",
                "ratio": "20% / 60% / 20%",
                "reason": "把主视野留给中间大玻璃,两侧做开启或功能扇,展示效果更好。",
                "best_for": ["景观阳台", "大客厅", "展示型空间"],
                "opening_hint": "后面优先看固定+平开组合。",
            },
        ]

    if aspect > 1.45:
        options[0]["tag"] = "推荐: 横向宽洞口"
    elif aspect < 0.8:
        options[0]["tag"] = "推荐: 竖向高窗"
    elif area_sqm >= 3.0:
        options[0]["tag"] = "推荐: 大面积更稳"
    else:
        options[0]["tag"] = "推荐"
    return options


def get_sash_layout(layout_id: str, width_cm: int, height_cm: int) -> dict | None:
    for layout in recommend_sash_layouts(width_cm, height_cm):
        if layout.get("id") == layout_id:
            return layout
    return None


def recommend_opening_modes(
    layout_id: str,
    width_cm: int,
    height_cm: int,
    pain_points: list[str] | None = None,
) -> list[dict]:
    """Return opening-mode candidates for the selected sash/grid layout."""
    pain_points = pain_points or []
    noise_or_seal = any(p in pain_points for p in ["噪音大", "漏风漏雨", "保温隔热差"])

    if layout_id in {"single_full", "single_top_light"}:
        options = [
            _opening(
                "inward_casement",
                "单扇内开",
                "内开",
                "向室内打开,密封和隔音比推拉更稳,适合窄窗洞。",
                "casement",
                ["密封好", "通风直接", "维护方便"],
                ["打开时会占一点室内空间"],
            ),
            _opening(
                "tilt_turn",
                "内开内倒",
                "内开 + 内倒微通风",
                "平时内倒微通风,需要大通风时内开,卧室和儿童房更实用。",
                "casement",
                ["微通风更安全", "雨天也能小缝换气", "隔音保温好"],
                ["五金成本比普通内开高"],
            ),
            _opening(
                "fixed_small_tilt",
                "固定玻璃 + 上悬小扇",
                "固定 + 上悬",
                "大面固定保证视野,上方小扇负责持续通风。",
                "fixed_casement",
                ["视野完整", "通风位不占空间", "适合高窗"],
                ["通风量不如整扇内开"],
            ),
        ]
    elif layout_id in {"large_fixed_side_open", "center_picture_side_open", "wide_center_picture"}:
        options = [
            _opening(
                "fixed_side_tilt_turn",
                "大固定 + 侧内开内倒",
                "固定景观位 + 侧扇内开内倒",
                "保留大玻璃视野,侧边开启扇负责通风和清洁,主卧隔音方案优先。",
                "fixed_casement",
                ["视野好", "隔音保温更稳", "微通风安全"],
                ["开启位比全开窗少"],
            ),
            _opening(
                "fixed_side_inward",
                "大固定 + 侧内开",
                "固定景观位 + 侧扇内开",
                "比内开内倒预算低一些,仍能保留大视野和较好密封。",
                "fixed_casement",
                ["性价比更好", "密封优于推拉", "视觉简洁"],
                ["没有内倒微通风"],
            ),
            _opening(
                "two_side_inward",
                "中间固定 + 两侧内开",
                "中间固定 + 左右内开",
                "两侧都能打开,通风量更足,适合宽窗洞。",
                "fixed_casement",
                ["通风更强", "中间视野完整", "清洁方便"],
                ["开启扇和五金更多,预算更高"],
            ),
        ]
    elif layout_id in {"three_balanced", "four_section"}:
        options = [
            _opening(
                "multi_sliding",
                "多扇推拉",
                "推拉",
                "不占室内空间,大宽度窗洞操作轻便,阳台和客厅常用。",
                "tri_slide",
                ["不占空间", "开启面积大", "预算较友好"],
                ["密封和抗风压弱于平开类"],
            ),
            _opening(
                "side_tilt_turns",
                "两侧内开内倒",
                "中间固定 + 两侧内开内倒",
                "把通风和密封性能做得更好,适合卧室或高楼层。",
                "fixed_casement",
                ["隔音保温好", "高楼更稳", "微通风安全"],
                ["价格高于推拉"],
            ),
            _opening(
                "balanced_inward",
                "分段内开",
                "多扇内开",
                "每个开启扇尺寸受控,通风更充分,适合对密封要求高的宽窗。",
                "casement",
                ["密封强", "通风充足", "分格规整"],
                ["打开时更占室内空间"],
            ),
        ]
    else:
        options = [
            _opening(
                "tilt_turn",
                "内开内倒",
                "内开 + 内倒微通风",
                "兼顾密封、通风和安全,大多数卧室都适用。",
                "casement",
                ["微通风安全", "隔音保温好"],
                ["五金成本较高"],
            ),
            _opening(
                "inward_casement",
                "内开",
                "内开",
                "结构简单、密封稳定,预算比内开内倒低。",
                "casement",
                ["密封好", "预算更低"],
                ["占室内开启空间"],
            ),
        ]

    if noise_or_seal:
        options = sorted(options, key=lambda item: 0 if "内倒" in item["operation"] or "内开" in item["operation"] else 1)
    if options:
        options[0]["tag"] = "推荐"
    return options


def get_opening_mode(
    opening_id: str,
    layout_id: str,
    width_cm: int,
    height_cm: int,
    pain_points: list[str] | None = None,
) -> dict | None:
    for option in recommend_opening_modes(layout_id, width_cm, height_cm, pain_points):
        if option.get("id") == opening_id:
            return option
    return None


def get_window_type(type_id: str) -> dict | None:
    for t in _types():
        if t.get("id") == type_id:
            return t
    return None


def _opening(
    option_id: str,
    name: str,
    operation: str,
    description: str,
    product_type_id: str,
    pros: list[str],
    tradeoffs: list[str],
) -> dict:
    product = get_window_type(product_type_id) or {}
    return {
        "id": option_id,
        "name": name,
        "operation": operation,
        "description": description,
        "product_type_id": product_type_id,
        "product_type_name": product.get("name", ""),
        "specs": product.get("specs", {}),
        "pros": pros,
        "tradeoffs": tradeoffs,
        "best_for": product.get("scenes", []),
    }


def get_product_specs(product_id: str) -> dict:
    t = get_window_type(product_id)
    if t is None:
        raise ValueError(f"unknown product_id: {product_id}")
    return t.get("specs", {})


def get_alternative_options(current_type: str, direction: str) -> list:
    """direction: 'cheaper' | 'premium' | 'similar'"""
    # MVP 简化: 直接返回除当前以外的全部。
    return [t for t in _types() if t.get("id") != current_type]
