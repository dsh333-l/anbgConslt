"""安贝格销售服务 SOP 咨询 skill。

咨询不是固定问卷,而是一个轻量 agent loop:
1. 先从上传照片/CV 结果里抽取全局画像线索
2. 按 SOP 像顾问一样自然追问当前最缺的信息
3. 用户自由回答,每轮解析进全局画像
4. 信息够用后进入尺寸确认,后续选型、效果图、报价都复用这些画像
"""
from __future__ import annotations

import re
from typing import Any


QUESTION_BANK: dict[str, dict[str, Any]] = {
    "space_orientation": {
        "id": "space_orientation",
        "title": "先确认空间和朝向",
        "prompt": "这扇窗在哪个空间? 这面墙大概朝哪个方向? 可以像这样回答: 主卧,南向。",
        "placeholder": "例如: 主卧,南向 / 客厅阳台,西晒 / 儿童房,北向",
        "progress_label": "现场场景",
    },
    "environment_noise": {
        "id": "environment_noise",
        "title": "再看窗外环境",
        "prompt": "窗外是什么环境? 楼层大概几楼? 平时噪音是安静、偶尔有车声,还是比较吵?",
        "placeholder": "例如: 2 楼,小区内部马路,偶尔有车声",
        "progress_label": "外部环境",
    },
    "family_comfort": {
        "id": "family_comfort",
        "title": "最后确认使用感受",
        "prompt": "这个空间主要是谁住或使用? 除了噪音,还有没有热、冷、漏风、漏雨、安全、通风这些不舒服的地方?",
        "placeholder": "例如: 普通成人住,主要怕噪音和冬天冷,没有老人小孩",
        "progress_label": "真实需求",
    },
}

REQUIRED_SEQUENCE = ["space_orientation", "environment_noise", "family_comfort"]
LIST_FIELDS = {"pain_points", "family", "environment", "current_issues", "photo_observations"}
SINGLE_FIELDS = {"space", "orientation", "floor_level", "timeline", "budget", "outside_view"}


def photo_profile_updates(cv_result: dict[str, Any] | None, image_url: str | None) -> dict[str, Any]:
    """Turn CV output into global profile updates."""
    cv = cv_result or {}
    observations = _as_list(cv.get("observations"))
    seeded_answers = seed_answers_from_photo(cv)
    analysis = analyze_consultation(seeded_answers, cv_result=cv, scene=cv.get("scene"))

    return {
        "uploaded_image_url": image_url,
        "scene": analysis["space"],
        "window_shape": cv.get("shape"),
        "photo_insights": {
            "image_url": image_url,
            "scene": cv.get("scene"),
            "shape": cv.get("shape"),
            "estimated_aspect": cv.get("estimated_aspect"),
            "confidence": cv.get("confidence"),
            "observations": observations,
            "needs_user_measurement": cv.get("needs_user_measurement"),
        },
        "consultation_answers": seeded_answers,
        "pain_points": analysis["pain_points"],
        "environment_signals": analysis["environment"],
        "current_issues": analysis["current_issues"],
        "consultation_summary": analysis["consultation_summary"],
        "recommendation_focus": analysis["recommendation_focus"],
        "sop_checks": analysis["sop_checks"],
    }


def seed_answers_from_photo(cv_result: dict[str, Any] | None) -> dict[str, Any]:
    """Pre-fill consultation facts that can be inferred from the uploaded photo."""
    cv = cv_result or {}
    answers: dict[str, Any] = {}
    scene = _normalize_space(cv.get("scene"))
    if scene:
        answers["space"] = scene

    observations = _as_list(cv.get("observations"))
    environment = _environment_from_observations(observations)
    issues = _issues_from_observations(observations)
    if observations:
        answers["photo_observations"] = observations
    if environment:
        answers["environment"] = environment
    if issues:
        answers["current_issues"] = issues
    return answers


def consultation_ui_payload(
    answers: dict[str, Any],
    cv_result: dict[str, Any] | None = None,
    scene: str | None = None,
) -> dict[str, Any]:
    """Return one agent turn for the consultation UI."""
    turn = next_consultation_turn(answers, cv_result=cv_result, scene=scene)
    turn.update({
        "mode": "free_text",
        "sop_source": "安贝格销售服务SOP",
        "photo_context": {
            "scene": (cv_result or {}).get("scene") or scene,
            "shape": (cv_result or {}).get("shape"),
            "observations": _as_list((cv_result or {}).get("observations")),
        },
    })
    return turn


def merge_consultation_answer(
    current_answers: dict[str, Any],
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Merge one frontend agent answer into accumulated answers."""
    merged = dict(current_answers or {})
    if isinstance(payload.get("answers"), dict):
        for key, value in payload["answers"].items():
            _assign_answer(merged, str(key), value)
        return merged

    question_id = payload.get("question_id") or payload.get("id")
    answer = payload.get("answer")
    if answer is None:
        answer = payload.get("answer_text") or payload.get("text") or payload.get("user_input")
    if not question_id and answer:
        question_id = _infer_question_id(merged)
    if question_id:
        _assign_answer(merged, str(question_id), answer)
    return merged


def next_consultation_turn(
    answers: dict[str, Any],
    cv_result: dict[str, Any] | None = None,
    scene: str | None = None,
) -> dict[str, Any]:
    """Decide whether to continue asking or finish the SOP consultation."""
    normalized = _normalize_answers(answers, cv_result=cv_result, scene=scene)
    analysis = analyze_consultation(normalized, cv_result=cv_result, scene=scene)
    missing = [field for field in REQUIRED_SEQUENCE if not _has_answer(normalized.get(field))]

    if not missing:
        return {
            "done": True,
            "question": None,
            "answers": normalized,
            "analysis": analysis,
            "progress": _progress(normalized),
        }

    question_id = _pick_next_question(missing, normalized, analysis)
    question = dict(QUESTION_BANK[question_id])
    if question_id == "space_orientation" and normalized.get("space"):
        question["hint"] = f"照片里像是{normalized['space']},这里主要再确认一下真实空间和朝向。"
    elif question_id == "environment_noise" and analysis["environment"]:
        question["hint"] = "照片里已经有一些环境线索,这里以您的真实感受为准。"

    return {
        "done": False,
        "question": question,
        "answers": normalized,
        "analysis": analysis,
        "progress": _progress(normalized),
    }


def analyze_consultation(
    answers: dict[str, Any],
    cv_result: dict[str, Any] | None = None,
    scene: str | None = None,
) -> dict[str, Any]:
    cv = cv_result or {}
    normalized = _normalize_answers(answers, cv_result=cv_result, scene=scene)
    space = _single(normalized.get("space")) or _normalize_space(scene) or _normalize_space(cv.get("scene")) or "现场窗户"
    orientation = _single(normalized.get("orientation"))
    floor_level = normalized.get("floor_level")
    environment = _as_list(normalized.get("environment"))
    current_issues = _as_list(normalized.get("current_issues"))
    pain_points = _unique(
        _as_list(normalized.get("pain_points"))
        + _issue_to_pain_points(current_issues)
        + _environment_to_pain_points(environment)
        + _orientation_to_pain_points(orientation)
    )
    lifestyle = _unique(_as_list(normalized.get("family")))
    timeline = _single(normalized.get("timeline")) or "先了解方案"
    budget = _single(normalized.get("budget")) or "先看方案再定"

    recommendation_focus = _recommendation_focus(space, pain_points, lifestyle, environment, current_issues)
    sop_checks = _sop_checks(space, environment, current_issues, timeline, floor_level)

    return {
        "space": space,
        "orientation": orientation,
        "floor_level": floor_level,
        "pain_points": pain_points,
        "lifestyle": lifestyle,
        "environment": environment,
        "current_issues": current_issues,
        "timeline": timeline,
        "budget_signal": budget,
        "consultation_summary": _summary(
            space,
            orientation,
            floor_level,
            pain_points,
            lifestyle,
            environment,
            timeline,
            budget,
            recommendation_focus,
        ),
        "recommendation_focus": recommendation_focus,
        "sop_checks": sop_checks,
    }


def _assign_answer(answers: dict[str, Any], question_id: str, value: Any) -> None:
    if question_id in QUESTION_BANK:
        text = _text_answer(value)
        if not text:
            return
        answers[question_id] = text
        answers[f"raw_{question_id}"] = text
        parsed = _parse_freeform_answer(question_id, text)
        for key, parsed_value in parsed.items():
            _merge_fact(answers, key, parsed_value)
        return

    if question_id in LIST_FIELDS:
        answers[question_id] = _as_list(value)
    elif question_id in SINGLE_FIELDS:
        answers[question_id] = _single(value)


def _parse_freeform_answer(question_id: str, text: str) -> dict[str, Any]:
    parsed: dict[str, Any] = {}

    space = _extract_space(text)
    orientation = _extract_orientation(text)
    floor_level = _extract_floor(text)
    environment = _extract_environment(text, floor_level)
    pain_points = _extract_pain_points(text)
    family = _extract_family(text)
    current_issues = _extract_current_issues(text)
    timeline = _extract_timeline(text)
    budget = _extract_budget(text)

    if question_id == "space_orientation" and not space:
        parsed["outside_view"] = text
    if question_id == "environment_noise" and not environment:
        if any(token in text for token in ["安静", "不吵", "没噪音", "普通"]):
            environment = ["普通住宅"]
    if question_id == "family_comfort" and not family:
        if any(token in text for token in ["普通成人", "自己住", "夫妻", "没有老人", "没有小孩"]):
            family = ["普通成人"]

    if space:
        parsed["space"] = space
    if orientation:
        parsed["orientation"] = orientation
    if floor_level is not None:
        parsed["floor_level"] = floor_level
    if environment:
        parsed["environment"] = environment
    if pain_points:
        parsed["pain_points"] = pain_points
    if family:
        parsed["family"] = family
    if current_issues:
        parsed["current_issues"] = current_issues
    if timeline:
        parsed["timeline"] = timeline
    if budget:
        parsed["budget"] = budget
    return parsed


def _merge_fact(answers: dict[str, Any], key: str, value: Any) -> None:
    if key in LIST_FIELDS:
        answers[key] = _unique(_as_list(answers.get(key)) + _as_list(value))
        return
    if key == "floor_level":
        if isinstance(value, int):
            answers[key] = value
        else:
            floor_level = _extract_floor(str(value or ""))
            if floor_level is not None:
                answers[key] = floor_level
        return
    if key in SINGLE_FIELDS:
        single = _single(value)
        if single is not None:
            answers[key] = single
        return
    answers[key] = value


def _normalize_answers(
    answers: dict[str, Any],
    cv_result: dict[str, Any] | None = None,
    scene: str | None = None,
) -> dict[str, Any]:
    normalized = dict(answers or {})
    photo_answers = seed_answers_from_photo(cv_result)
    for key, value in photo_answers.items():
        if not _has_answer(normalized.get(key)):
            normalized[key] = value

    space = _normalize_space(normalized.get("space")) or _normalize_space(scene)
    if space:
        normalized["space"] = space
    orientation = _extract_orientation(_single(normalized.get("orientation")) or "")
    if orientation:
        normalized["orientation"] = orientation
    for key in LIST_FIELDS:
        if key in normalized:
            normalized[key] = _unique(_as_list(normalized.get(key)))
    return normalized


def _infer_question_id(answers: dict[str, Any]) -> str | None:
    turn = next_consultation_turn(answers)
    question = turn.get("question") or {}
    return question.get("id")


def _pick_next_question(missing: list[str], answers: dict[str, Any], analysis: dict[str, Any]) -> str:
    return missing[0]


def _progress(answers: dict[str, Any]) -> dict[str, int]:
    answered = sum(1 for field in REQUIRED_SEQUENCE if _has_answer(answers.get(field)))
    return {"answered": answered, "required": len(REQUIRED_SEQUENCE)}


def _has_answer(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) > 0
    return value is not None and value != ""


def _text_answer(value: Any) -> str:
    if isinstance(value, list):
        return "、".join(str(v) for v in value if v).strip()
    return str(value or "").strip()


def _normalize_space(value: Any) -> str | None:
    text = _single(value)
    if not text:
        return None
    if "主卧" in text:
        return "主卧"
    if "次卧" in text:
        return "次卧"
    if "儿童" in text:
        return "儿童房"
    if "阳台" in text:
        return "客厅/阳台"
    if "客厅" in text or "living" in text.lower():
        return "客厅"
    if "卧" in text or "bedroom" in text.lower():
        return "卧室"
    if "厨房" in text or "kitchen" in text.lower():
        return "厨房"
    if "卫生" in text or "浴室" in text or "bath" in text.lower():
        return "卫生间"
    if "书房" in text:
        return "书房"
    if len(text) <= 8:
        return text
    return None


def _extract_space(text: str) -> str | None:
    return _normalize_space(text)


def _extract_orientation(text: str) -> str | None:
    if not text:
        return None
    checks = [
        ("东南", "东南向"),
        ("东北", "东北向"),
        ("西南", "西南向"),
        ("西北", "西北向"),
        ("朝南", "南向"),
        ("南向", "南向"),
        ("南方", "南向"),
        ("朝北", "北向"),
        ("北向", "北向"),
        ("北方", "北向"),
        ("朝东", "东向"),
        ("东向", "东向"),
        ("东方", "东向"),
        ("朝西", "西向"),
        ("西向", "西向"),
        ("西方", "西向"),
        ("西晒", "西向"),
    ]
    for token, label in checks:
        if token in text:
            return label
    return None


def _extract_floor(text: str) -> int | None:
    match = re.search(r"(\d{1,2})\s*(?:楼|层)", text)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _extract_environment(text: str, floor_level: int | None = None) -> list[str]:
    values: list[str] = []
    if any(token in text for token in ["高架", "主干道", "临街", "马路", "道路", "车流", "车声", "车的声音"]):
        values.append("临街/噪音源")
    if any(token in text for token in ["小区", "内部道路", "内部马路", "园区", "内街"]):
        values.append("小区内部")
    if floor_level is not None and floor_level >= 8:
        values.append("高楼风大")
    if any(token in text for token in ["风大", "高层"]):
        values.append("高楼风大")
    if any(token in text for token in ["西晒", "暴晒", "太阳晒", "晒得厉害"]):
        values.append("西晒强")
    if any(token in text for token in ["潮湿", "油烟", "回潮"]):
        values.append("潮湿/油烟")
    if any(token in text for token in ["灰尘", "扬尘", "尘土"]):
        values.append("灰尘多")
    if any(token in text for token in ["公园", "绿化", "江景", "远处风景", "景观"]):
        values.append("景观面")
    if not values and any(token in text for token in ["普通住宅", "安静", "小区里"]):
        values.append("普通住宅")
    return _unique(values)


def _extract_pain_points(text: str) -> list[str]:
    values: list[str] = []
    if any(token in text for token in ["噪音", "吵", "车声", "车的声音", "睡不好", "临街", "高架"]):
        values.append("噪音大")
    if any(token in text for token in ["漏风", "漏雨", "渗水", "漏水"]):
        values.append("漏风漏雨")
    if any(token in text for token in ["热", "冷", "保温", "隔热", "结露", "起雾"]):
        values.append("保温隔热差")
    if any(token in text for token in ["西晒", "暴晒", "晒得厉害"]):
        values.append("西晒严重")
    if any(token in text for token in ["采光", "暗", "光线差"]):
        values.append("采光不好")
    if any(token in text for token in ["安全", "防盗", "防坠", "小孩爬", "护栏"]):
        values.append("不安全")
    if any(token in text for token in ["通风", "闷", "透气"]):
        values.append("通风不够")
    if any(token in text for token in ["颜值", "不好看", "高级", "装修不搭"]):
        values.append("颜值不搭")
    return _unique(values)


def _extract_family(text: str) -> list[str]:
    values: list[str] = []
    no_elder = any(token in text for token in ["没有老人", "没老人", "无老人", "没有老人小孩", "没有老人和小孩"])
    no_child = any(token in text for token in ["没有小孩", "没小孩", "无小孩", "没有孩子", "没有老人小孩", "没有老人和小孩"])
    no_pet = any(token in text for token in ["没有宠物", "没宠物", "无宠物"])
    if "老人" in text and not no_elder:
        values.append("老人")
    if any(token in text for token in ["小孩", "孩子", "儿童", "宝宝"]) and not no_child:
        values.append("小孩")
    if any(token in text for token in ["宠物", "猫", "狗"]) and not no_pet:
        values.append("宠物")
    if any(token in text for token in ["过敏", "鼻炎", "哮喘", "呼吸道"]):
        values.append("呼吸道/过敏敏感")
    if any(token in text for token in ["普通成人", "自己住", "夫妻", "大人住", "成人"]):
        values.append("普通成人")
    if not values and (no_elder or no_child or no_pet):
        values.append("普通成人")
    return _unique(values)


def _extract_current_issues(text: str) -> list[str]:
    values: list[str] = []
    if any(token in text for token in ["漏雨", "渗水", "漏水", "水渍", "霉"]):
        values.append("漏雨")
    if any(token in text for token in ["变形", "开裂", "松动"]):
        values.append("窗框变形")
    if any(token in text for token in ["起雾", "雾气", "结露"]):
        values.append("玻璃起雾")
    if any(token in text for token in ["五金", "把手", "锁坏", "锁不上"]):
        values.append("五金损坏")
    if any(token in text for token in ["开启不顺", "卡住", "推不动", "打不开"]):
        values.append("开启不顺")
    return _unique(values)


def _extract_timeline(text: str) -> str | None:
    if any(token in text for token in ["装修中", "正在装修", "施工中"]):
        return "装修中"
    if any(token in text for token in ["未装修", "准备装修", "毛坯"]):
        return "未装修"
    if any(token in text for token in ["已入住", "住着", "老房改造"]):
        return "已入住改造"
    if any(token in text for token in ["急", "马上", "尽快", "赶着"]):
        return "急着入住"
    if any(token in text for token in ["先了解", "看看方案", "不着急"]):
        return "先了解方案"
    return None


def _extract_budget(text: str) -> str | None:
    if any(token in text for token in ["性价比", "便宜", "预算有限"]):
        return "性价比优先"
    if any(token in text for token in ["中高端", "均衡", "差不多"]):
        return "中高端均衡"
    if any(token in text for token in ["高配置", "最好", "贵一点", "品质优先"]):
        return "高配置优先"
    match = re.search(r"预算\D{0,4}(\d{3,6})", text)
    if match:
        return f"预算约{match.group(1)}元"
    if any(token in text for token in ["先看方案", "还没定"]):
        return "先看方案再定"
    return None


def _environment_from_observations(observations: list[str]) -> list[str]:
    joined = " ".join(observations)
    values: list[str] = []
    if any(token in joined for token in ["临街", "道路", "车流", "噪音"]):
        values.append("临街/噪音源")
    if any(token in joined for token in ["小区", "园区", "绿化"]):
        values.append("小区内部")
    if any(token in joined for token in ["高层", "高楼", "风大"]):
        values.append("高楼风大")
    if any(token in joined for token in ["西晒", "强光", "日晒"]):
        values.append("西晒强")
    if any(token in joined for token in ["潮湿", "油烟", "厨房", "卫生间"]):
        values.append("潮湿/油烟")
    if any(token in joined for token in ["灰尘", "扬尘"]):
        values.append("灰尘多")
    return _unique(values)


def _issues_from_observations(observations: list[str]) -> list[str]:
    joined = " ".join(observations)
    values: list[str] = []
    if any(token in joined for token in ["漏雨", "渗水", "水渍", "霉"]):
        values.append("漏雨")
    if any(token in joined for token in ["变形", "开裂", "松动"]):
        values.append("窗框变形")
    if any(token in joined for token in ["起雾", "雾气", "结露"]):
        values.append("玻璃起雾")
    if any(token in joined for token in ["五金", "把手", "锁坏"]):
        values.append("五金损坏")
    if any(token in joined for token in ["开启不顺", "卡住", "推不动"]):
        values.append("开启不顺")
    return _unique(values)


def _as_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v]
    return [str(value)]


def _single(value: Any) -> str | None:
    values = _as_list(value)
    return values[0] if values else None


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            out.append(value)
    return out


def _issue_to_pain_points(issues: list[str]) -> list[str]:
    mapping = {
        "漏雨": "漏风漏雨",
        "窗框变形": "不安全",
        "玻璃起雾": "保温隔热差",
        "五金损坏": "不安全",
        "开启不顺": "通风不够",
    }
    return [mapping[i] for i in issues if i in mapping]


def _environment_to_pain_points(environment: list[str]) -> list[str]:
    mapping = {
        "临街/噪音源": "噪音大",
        "高楼风大": "不安全",
        "西晒强": "西晒严重",
        "潮湿/油烟": "漏风漏雨",
        "灰尘多": "通风不够",
    }
    return [mapping[e] for e in environment if e in mapping]


def _orientation_to_pain_points(orientation: str | None) -> list[str]:
    if orientation in {"西向", "西南向", "西北向"}:
        return ["西晒严重"]
    return []


def _recommendation_focus(
    space: str,
    pain_points: list[str],
    lifestyle: list[str],
    environment: list[str],
    current_issues: list[str],
) -> list[str]:
    focus: list[str] = []
    if "噪音大" in pain_points:
        focus.append("隔音降噪: 优先看中空/夹胶玻璃和多道密封")
    if "保温隔热差" in pain_points or "西晒严重" in pain_points:
        focus.append("隔热保温: 重点看 Low-E 玻璃、断桥结构和密封性能")
    if "漏风漏雨" in pain_points or "潮湿/油烟" in environment:
        focus.append("水密气密: 关注排水路径、胶条、框扇搭接和安装收口")
    if "不安全" in pain_points or any(v in lifestyle for v in ["老人", "小孩", "宠物"]):
        focus.append("安全防护: 加强锁点、防坠、防夹手和开启限位")
    if "通风不够" in pain_points:
        focus.append("通风效率: 校核开启扇位置、开启方向和家具遮挡")
    if "颜值不搭" in pain_points:
        focus.append("整体颜值: 窗框颜色、分格比例和软装风格一起看")
    if "儿童房" in space:
        focus.append("儿童房安全: 防坠限位、圆角细节和环保材料优先")
    if "厨房" in space or "卫生间" in space:
        focus.append("厨卫耐用: 防潮、防霉、易清洁和五金耐腐蚀优先")
    if "窗框变形" in current_issues or "五金损坏" in current_issues:
        focus.append("结构耐久: 型材壁厚、五金承重和安装垂直度要重点校核")
    return _unique(focus) or ["基础性能: 先确认密封、隔音、隔热和安全四项"]


def _sop_checks(
    space: str,
    environment: list[str],
    current_issues: list[str],
    timeline: str,
    floor_level: Any,
) -> list[str]:
    checks = [
        "洞口宽高按左/中/右、上/中/下三点测量,取最小值",
        "校核洞口深度、窗台、侧墙、顶部梁和墙体方正度",
        "确认窗帘盒、吊顶、空调、橱柜、床/书桌等是否影响开启",
    ]
    if "高楼风大" in environment or (isinstance(floor_level, int) and floor_level >= 8):
        checks.append("高楼层需复核风压、开启扇尺寸和锁点配置")
    if "漏雨" in current_issues or "潮湿/油烟" in environment:
        checks.append("重点检查外墙收口、排水坡度和旧窗渗漏位置")
    if "玻璃起雾" in current_issues:
        checks.append("核查旧玻璃密封失效原因,新方案关注中空层和密封工艺")
    if timeline in {"装修中", "急着入住"}:
        checks.append("同步确认生产周期、安装窗口和现场成品保护")
    if "厨房" in space or "卫生间" in space:
        checks.append("厨卫位置需确认防潮收边、排风和清洁维护空间")
    return checks


def _summary(
    space: str,
    orientation: str | None,
    floor_level: Any,
    pain_points: list[str],
    lifestyle: list[str],
    environment: list[str],
    timeline: str,
    budget: str,
    recommendation_focus: list[str],
) -> str:
    location_parts = [space]
    if orientation:
        location_parts.append(orientation)
    if isinstance(floor_level, int):
        location_parts.append(f"{floor_level}楼")
    pain_text = "、".join(pain_points[:4]) if pain_points else "基础性能"
    life_text = "、".join(lifestyle[:3]) if lifestyle else "日常居住"
    env_text = "、".join(environment[:3]) if environment else "普通住宅环境"
    focus_text = "；".join(recommendation_focus[:2])
    return (
        f"{'、'.join(location_parts)}场景,主要关注{pain_text}; "
        f"使用人群是{life_text}; 外部环境偏{env_text}; "
        f"阶段为{timeline},预算倾向是{budget}。后续方案优先看{focus_text}。"
    )
