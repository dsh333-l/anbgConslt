"""视觉识别服务。用 Kimi 视觉模型识别洞口形状/场景/比例。

注意: 单张现场照片没有尺子或标准参照物时,不能可靠反推厘米尺寸。
这里让模型只在有明确参照物时给 suggested_width_cm/height_cm,否则返回 null。
"""
from __future__ import annotations

import base64
import json
import re
from typing import Any

from app import config
from app.llm.clients import chat


VISION_PROMPT = """你是门窗销售现场勘察助手。请看用户上传的洞口/窗户现场照片,只输出 JSON,不要 markdown。

识别目标:
1. scene: 空间场景,优先用中文,例如 厨房/客厅/卧室/阳台/卫生间/未知。
2. shape: 洞口或窗户主体形状,例如 rectangle/arched/bay/irregular/unknown。
3. estimated_aspect: 洞口主体宽高比,即 width / height。只估相对比例,没有把握则 null。
4. suggested_width_cm 和 suggested_height_cm: 只有照片中有卷尺、标尺、标准门、标准瓷砖等明确比例参照物时才给厘米估算;否则必须为 null。
5. confidence: 0 到 1。
6. observations: 2 到 4 条中文短句,描述你实际看见的关键信息。
7. needs_user_measurement: 如果缺少可靠尺度参照物,填 true。

严格要求:
- 不要凭空给 180、150 这类默认尺寸。
- 没有可靠尺度参照物时,厘米尺寸必须是 null。
- 输出必须是合法 JSON object。

JSON 字段:
{
  "scene": "厨房",
  "shape": "rectangle",
  "estimated_aspect": 1.2,
  "suggested_width_cm": null,
  "suggested_height_cm": null,
  "confidence": 0.72,
  "observations": ["..."],
  "needs_user_measurement": true
}
"""


def analyze_image_bytes(image_bytes: bytes, content_type: str) -> dict[str, Any]:
    """调用 Kimi 视觉模型,返回结构化 CV 结果。"""
    if not config.kimi_configured():
        raise RuntimeError("KIMI_API_KEY 未配置,无法进行真实视觉识别")

    data_url = _data_url(image_bytes, content_type)
    response = chat(
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": VISION_PROMPT},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ],
    )
    text = (response.choices[0].message.content or "").strip()
    result = _parse_json_object(text)
    return _normalize_result(result)


def _data_url(image_bytes: bytes, content_type: str) -> str:
    mime = content_type or "image/jpeg"
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _parse_json_object(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError(f"vision response is not JSON: {text[:200]}")
        parsed = json.loads(match.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("vision response JSON must be an object")
    return parsed


def _normalize_result(result: dict[str, Any]) -> dict[str, Any]:
    aspect = _optional_float(result.get("estimated_aspect"))
    confidence = _optional_float(result.get("confidence"))
    observations = result.get("observations")
    if not isinstance(observations, list):
        observations = []

    return {
        "shape": _safe_text(result.get("shape"), "unknown"),
        "scene": _safe_text(result.get("scene"), "未知"),
        "estimated_aspect": aspect,
        "suggested_width_cm": _optional_int(result.get("suggested_width_cm")),
        "suggested_height_cm": _optional_int(result.get("suggested_height_cm")),
        "confidence": confidence,
        "observations": [_safe_text(item, "") for item in observations if _safe_text(item, "")][:4],
        "needs_user_measurement": bool(result.get("needs_user_measurement", True)),
    }


def _safe_text(value: Any, default: str) -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return round(number, 2)


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return number
