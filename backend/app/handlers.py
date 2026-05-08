"""状态机各节点的 handler。

每个 handler 接收 (session, payload) -> (assistant_reply, next_state, ui_payload, profile_updates)。
照片上传、SOP 咨询、尺寸、留资是 UI 主导。
销售员话术由 llm.sales.narrate() 生成,失败回退 fallback 文本。
价格、产品规格永远由代码先算/查好,作为 facts 喂给 LLM,LLM 不允许编。
"""
from __future__ import annotations
from typing import Any

from app.models.session import Session
from app.state_machine import SessionState, can_transition
from app.tools.quote import compute_quote
from app.tools.products import (
    get_opening_mode,
    get_sash_layout,
    get_window_type,
    recommend_opening_modes,
    recommend_sash_layouts,
)
from app.tools.style_prompts import (
    is_easter_egg_style,
    structure_lock_instruction,
    style_render_instruction,
)
from app.skills.sop_consultation import (
    consultation_ui_payload,
    merge_consultation_answer,
    photo_profile_updates,
)
from app.llm.sales import narrate
from app.services.render_service import submit_render_task

HandlerResult = tuple[str, SessionState, dict[str, Any] | None, dict[str, Any]]


def _err(msg: str, state: SessionState) -> HandlerResult:
    return (msg, state, None, {})


def handle_photo_upload(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S1 -> S2: 用真实视觉识别结果反馈,再进入 SOP 咨询问答。"""
    cv = payload.get("cv_result") or {}
    width_cm = _optional_int(cv.get("suggested_width_cm"))
    height_cm = _optional_int(cv.get("suggested_height_cm"))

    fallback = _photo_upload_fallback(cv, width_cm, height_cm)
    reply = narrate(
        "PHOTO_UPLOAD",
        facts={
            "image_url": payload.get("image_url"),
            "cv_result": cv,
            "suggested_size_cm": {"width": width_cm, "height": height_cm},
        },
        fallback=fallback,
    )

    size_update: dict[str, int] = {}
    if width_cm is not None:
        size_update["width_cm"] = width_cm
    if height_cm is not None:
        size_update["height_cm"] = height_cm

    photo_updates = photo_profile_updates(cv, payload.get("image_url"))
    ui_payload = consultation_ui_payload(
        photo_updates.get("consultation_answers") or {},
        cv_result=cv,
        scene=photo_updates.get("scene"),
    )
    ui_payload.update({
        "suggested_width_cm": width_cm,
        "suggested_height_cm": height_cm,
        "cv_result": cv,
        "image_url": payload.get("image_url"),
    })

    return (
        reply,
        SessionState.CONSULTATION,
        ui_payload,
        {"size": size_update, **photo_updates},
    )


def handle_consultation(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S2 -> S2/S3: 按安贝格 SOP 做循环式 AI 咨询问答。"""
    merged_answers = merge_consultation_answer(session.profile.consultation_answers, payload)
    turn = consultation_ui_payload(
        merged_answers,
        cv_result=session.profile.photo_insights,
        scene=session.profile.scene,
    )
    analysis = turn["analysis"]
    profile_updates = _consultation_profile_updates(turn["answers"], analysis)

    if not turn.get("done"):
        question = turn.get("question") or {}
        fallback = f"明白,我记下了。{question.get('prompt', '还有一个关键点需要确认。')}"
        reply = narrate(
            "SOP_CONSULTATION_NEXT_QUESTION",
            facts={
                "answers": turn["answers"],
                "analysis": analysis,
                "next_question": question,
                "progress": turn.get("progress"),
            },
            fallback=fallback,
        )
        turn.update({
            "suggested_width_cm": session.profile.size.width_cm,
            "suggested_height_cm": session.profile.size.height_cm,
        })
        return (
            reply,
            SessionState.CONSULTATION,
            turn,
            profile_updates,
        )

    fallback = (
        "我先按照片和您刚才说的信息做个判断:"
        f"{analysis['consultation_summary']}"
        "下一步先核对洞口宽高,后面选型和效果图都会按这个需求来。"
    )
    reply = narrate(
        "SOP_CONSULTATION_ANALYSIS",
        facts={
            "answers": turn["answers"],
            "analysis": analysis,
            "suggested_size_cm": {
                "width": session.profile.size.width_cm,
                "height": session.profile.size.height_cm,
            },
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.SIZE_CONFIRM,
        {
            "suggested_width_cm": session.profile.size.width_cm,
            "suggested_height_cm": session.profile.size.height_cm,
            "consultation": analysis,
        },
        profile_updates,
    )


def handle_size_confirm(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S3 -> S4: 用户确认尺寸后,先按洞口大小推荐窗扇分格。"""
    width_cm = int(payload.get("width_cm") or 180)
    height_cm = int(payload.get("height_cm") or 150)
    layouts = recommend_sash_layouts(width_cm, height_cm)

    fallback = (
        f"{width_cm}×{height_cm} 这个洞口,先别急着选开启方式。"
        "我先按尺寸给您排窗扇分格,这样后面平开、推拉或组合窗才不会比例失真。"
    )
    reply = narrate(
        "SASH_LAYOUT_RECOMMEND",
        facts={
            "size_cm": {"width": width_cm, "height": height_cm},
            "scene": session.profile.scene,
            "consultation_summary": session.profile.consultation_summary,
            "pain_points": session.profile.pain_points,
            "lifestyle": session.profile.lifestyle,
            "environment_signals": session.profile.environment_signals,
            "current_issues": session.profile.current_issues,
            "recommendation_focus": session.profile.recommendation_focus,
            "sop_checks": session.profile.sop_checks,
            "options": layouts,
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.SASH_LAYOUT_RECOMMEND,
        {"options": layouts, "size": {"width_cm": width_cm, "height_cm": height_cm}},
        {
            "size": {"width_cm": width_cm, "height_cm": height_cm},
            "sash_layout_options": layouts,
        },
    )


def handle_sash_layout_recommend(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S4 -> S5: 用户选定窗扇分格后,再推荐开启方式。"""
    layout_id = payload.get("layout_id")
    width_cm = session.profile.size.width_cm or int(payload.get("width_cm") or 180)
    height_cm = session.profile.size.height_cm or int(payload.get("height_cm") or 150)
    if not layout_id:
        layouts = recommend_sash_layouts(width_cm, height_cm)
        return (
            "先选一个窗扇分格,我再按这个比例推荐开启方式。",
            SessionState.SASH_LAYOUT_RECOMMEND,
            {"options": layouts, "size": {"width_cm": width_cm, "height_cm": height_cm}},
            {},
        )

    layout = get_sash_layout(str(layout_id), width_cm, height_cm)
    if layout is None:
        layouts = recommend_sash_layouts(width_cm, height_cm)
        return (
            "这个分格暂时不适合当前尺寸,换一个比例更稳。",
            SessionState.SASH_LAYOUT_RECOMMEND,
            {"options": layouts, "size": {"width_cm": width_cm, "height_cm": height_cm}},
            {},
        )

    opening_options = recommend_opening_modes(str(layout_id), width_cm, height_cm, session.profile.pain_points)
    fallback = (
        f"好,分格先按{layout['name']}。"
        "接下来选开启方式: 内开密封稳,内开内倒能微通风,固定加侧开启更兼顾视野。"
    )
    reply = narrate(
        "TYPE_RECOMMEND",
        facts={
            "size_cm": {"width": width_cm, "height": height_cm},
            "scene": session.profile.scene,
            "selected_sash_layout": layout,
            "consultation_summary": session.profile.consultation_summary,
            "pain_points": session.profile.pain_points,
            "lifestyle": session.profile.lifestyle,
            "environment_signals": session.profile.environment_signals,
            "recommendation_focus": session.profile.recommendation_focus,
            "options": opening_options,
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.TYPE_RECOMMEND,
        {
            "options": opening_options,
            "size": {"width_cm": width_cm, "height_cm": height_cm},
            "selected_sash_layout": layout,
        },
        {
            "selected_sash_layout_id": layout_id,
            "selected_sash_layout": layout["name"],
            "recommended_types": [t["name"] for t in opening_options],
        },
    )


def handle_type_recommend(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S5 -> S6: 用户选开启方式,再选风格出效果图,报价放到效果图之后。"""
    opening_id = payload.get("opening_id") or payload.get("type_id")
    layout_id = session.profile.selected_sash_layout_id or ""
    width_cm = session.profile.size.width_cm or 180
    height_cm = session.profile.size.height_cm or 150
    if not opening_id:
        options = recommend_opening_modes(layout_id, width_cm, height_cm, session.profile.pain_points)
        return (
            "您选哪种开启方式,我先按这个方案给您出效果图。",
            SessionState.TYPE_RECOMMEND,
            {"options": options, "selected_sash_layout": _selected_layout_payload(session)},
            {},
        )

    opening = get_opening_mode(str(opening_id), layout_id, width_cm, height_cm, session.profile.pain_points)
    if opening is None:
        options = recommend_opening_modes(layout_id, width_cm, height_cm, session.profile.pain_points)
        return (
            "这个开启方式暂时不适合当前分格,换一个更稳。",
            SessionState.TYPE_RECOMMEND,
            {"options": options, "selected_sash_layout": _selected_layout_payload(session)},
            {},
        )
    product_type_id = opening["product_type_id"]

    fallback = (
        f"好,分格按{session.profile.selected_sash_layout or '刚才选的比例'},开启方式按{opening['name']}。"
        "您想让效果图呈现什么风格?可以是真实家装,也可以选彩蛋风格。"
    )
    reply = narrate(
        "PREFERENCE_CHAT",
        facts={
            "selected_type": opening["product_type_name"],
            "selected_opening_mode": opening,
            "selected_sash_layout": session.profile.selected_sash_layout,
            "scene": session.profile.scene,
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.PREFERENCE_CHAT,
        {"styles": _decoration_styles(), "frame_colors": _frame_colors()},
        {
            "selected_type_id": product_type_id,
            "selected_type": opening["name"],
            "selected_opening_mode_id": opening_id,
            "selected_opening_mode": opening["name"],
        },
    )


def handle_quote(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """最后报价: 接受后进入留资,不接受可回到窗型选择。"""
    decision = payload.get("decision")  # 'accept' | 'reconsider'

    if decision == "reconsider":
        fallback = "行,那咱们换一款再看效果和价格。前面几款您再挑一个。"
        options = recommend_opening_modes(
            session.profile.selected_sash_layout_id or "",
            session.profile.size.width_cm or 180,
            session.profile.size.height_cm or 150,
            session.profile.pain_points,
        )
        reply = narrate(
            "QUOTE_RECONSIDER",
            facts={"options": options, "selected_sash_layout": session.profile.selected_sash_layout},
            fallback=fallback,
        )
        return (
            reply,
            SessionState.TYPE_RECOMMEND,
            {"options": options, "selected_sash_layout": _selected_layout_payload(session)},
            {"objection_history": session.profile.objection_history + ["price_reconsider"]},
        )

    fallback = (
        "可以。这个价格是按刚才尺寸和方案估的,最终以现场复尺为准。"
        "下一步留个电话或微信,我安排设计师免费上门量尺,把尺寸和安装条件核准。"
    )
    reply = narrate(
        "QUOTE_ACCEPT_TO_LEAD",
        facts={
            "selected_type": session.profile.selected_type,
            "quoted_price": session.profile.quoted_price,
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.LEAD_CAPTURE,
        None,
        {},
    )


def handle_preference_chat(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S5 -> S6: 用户选了效果图目标风格 + 窗框色,触发渲染。"""
    style = payload.get("decoration_style")
    frame = payload.get("frame_color_pref")
    if not style:
        return _err("先挑个效果图风格?", SessionState.PREFERENCE_CHAT)

    fallback = (
        f"好,效果图先按{style}来做,{frame or '窗框颜色'}我会一起搭进去。"
        "我现在给您渲染,大概 20 秒。"
    )
    reply = narrate(
        "RENDER_INTRO",
        facts={
            "decoration_style": style,
            "frame_color_pref": frame,
            "selected_type": session.profile.selected_type,
        },
        fallback=fallback,
    )
    task_id = submit_render_task(
        image_url=session.profile.uploaded_image_url or "",
        prompt=_render_prompt(session, style, frame),
        control={"variation": "initial", "scale": 0.45},
    )
    return (
        reply,
        SessionState.RENDER,
        {"task_id": task_id},
        {"decoration_style": style, "frame_color_pref": frame},
    )


def handle_render(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S6 -> S6 (重渲), S5 (切风格) 或最后报价。"""
    action = payload.get("action")  # 're_render' | 'switch_style' | 'continue'
    count = session.profile.render_count
    render_image_url = payload.get("render_image_url") or session.profile.render_image_url

    if action == "switch_style":
        return (
            "可以,窗型和尺寸不变,您重新选一个效果图风格,我再出一版。",
            SessionState.PREFERENCE_CHAT,
            {"styles": _decoration_styles(), "frame_colors": _frame_colors()},
            {"render_image_url": render_image_url},
        )

    if action == "re_render":
        if count >= 3:
            reply = "已经出了几版效果图,我先按这版给您算个估价。"
            quote_result = _quote_for_session(session)
            if quote_result is None:
                return _err("这款暂时没法报价,要不换一款?", SessionState.RENDER)
            return (
                reply,
                SessionState.QUOTE,
                {"quote": quote_result, "render_image_url": render_image_url},
                {
                    "render_count": count + 1,
                    "quoted_price": quote_result["price"],
                    "render_image_url": render_image_url,
                },
            )

        reply = "好的,我按原来的窗洞结构再出一版,只调整软装、光线和细节。"
        task_id = submit_render_task(
            image_url=session.profile.uploaded_image_url or "",
            prompt=_render_prompt(
                session,
                session.profile.decoration_style,
                session.profile.frame_color_pref,
                variation=count + 1,
            ),
            control={"variation": count + 1, "seed": -1, "scale": 0.45},
        )
        return (
            reply,
            SessionState.RENDER,
            {"task_id": task_id},
            {"render_count": count + 1},
        )

    quote_result = _quote_for_session(session)
    if quote_result is None:
        return _err("这款暂时没法报价,要不换一款?", SessionState.RENDER)

    fallback = (
        f"这版效果可以的话,我按 {quote_result['type_name']} 和您填的尺寸先报个估价:"
        f"¥{quote_result['price']:.0f}。"
        "这个含玻璃、五金和型材,异形加工和上门安装另算。"
    )
    reply = narrate(
        "QUOTE",
        facts={
            "type_name": quote_result["type_name"],
            "price": quote_result["price"],
            "size_cm": {
                "width": session.profile.size.width_cm,
                "height": session.profile.size.height_cm,
            },
            "area_sqm": quote_result["breakdown"]["area_sqm"],
            "includes": ["玻璃", "五金", "型材"],
            "excludes": ["异形加工", "上门安装"],
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.QUOTE,
        {"quote": quote_result, "render_image_url": render_image_url},
        {"quoted_price": quote_result["price"], "render_image_url": render_image_url},
    )


def handle_lead_capture(session: Session, payload: dict[str, Any]) -> HandlerResult:
    """S8 -> END: 提交留资。"""
    phone = payload.get("phone")
    wechat = payload.get("wechat")
    if not phone and not wechat:
        return _err("电话或微信留一个就行。", SessionState.LEAD_CAPTURE)
    # TODO: 写 SQLite。
    fallback = (
        "收到,联系方式我记下了。设计师会在24小时内联系您,"
        "上门复尺时会把洞口尺寸、安装条件和最终方案一起核准。"
    )
    reply = narrate(
        "LEAD_DONE",
        facts={
            "contact": "phone" if phone else "wechat",
            "service_items": ["24小时内联系", "上门复尺", "安装条件核准", "最终方案确认"],
        },
        fallback=fallback,
    )
    return (
        reply,
        SessionState.END,
        None,
        {
            "lead_info": {
                "phone": phone,
                "wechat": wechat,
            }
        },
    )


def _consultation_profile_updates(answers: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    return {
        "consultation_answers": answers,
        "consultation_summary": analysis["consultation_summary"],
        "pain_points": analysis["pain_points"],
        "lifestyle": analysis["lifestyle"],
        "environment_signals": analysis["environment"],
        "current_issues": analysis["current_issues"],
        "budget_signal": analysis["budget_signal"],
        "recommendation_focus": analysis["recommendation_focus"],
        "sop_checks": analysis["sop_checks"],
        "scene": analysis["space"],
    }


HANDLERS = {
    SessionState.PHOTO_UPLOAD: handle_photo_upload,
    SessionState.CONSULTATION: handle_consultation,
    SessionState.SIZE_CONFIRM: handle_size_confirm,
    SessionState.SASH_LAYOUT_RECOMMEND: handle_sash_layout_recommend,
    SessionState.TYPE_RECOMMEND: handle_type_recommend,
    SessionState.QUOTE: handle_quote,
    SessionState.PREFERENCE_CHAT: handle_preference_chat,
    SessionState.RENDER: handle_render,
    SessionState.LEAD_CAPTURE: handle_lead_capture,
}


def dispatch(session: Session, payload: dict[str, Any]) -> HandlerResult:
    handler = HANDLERS.get(session.state)
    if handler is None:
        return _err("流程已结束。", SessionState.END)
    reply, next_state, ui_payload, profile_updates = handler(session, payload or {})
    if next_state != session.state and not can_transition(session.state, next_state):
        return _err(f"非法状态跳转 {session.state} -> {next_state}", session.state)
    return reply, next_state, ui_payload, profile_updates


def _photo_upload_fallback(cv: dict[str, Any], width_cm: int | None, height_cm: int | None) -> str:
    scene = cv.get("scene") or "现场"
    shape = cv.get("shape") or "洞口"
    observations = cv.get("observations") or []
    observed = ""
    if isinstance(observations, list) and observations:
        observed = "我看到" + "、".join(str(item) for item in observations[:2]) + "。"

    if width_cm and height_cm:
        return (
            f"照片我看到了,像是{scene}的{shape}。{observed}"
            f"图里有可参考的尺度,我先估宽 {width_cm} 厘米、高 {height_cm} 厘米。"
            "先不急着报价,我按安贝格SOP像顾问一样补问几个关键点,把使用场景和痛点判断清楚。"
        )
    return (
        f"照片我看到了,像是{scene}的{shape}。{observed}"
        "照片里没有可靠尺度参照,我不直接估厘米数。"
        "先按安贝格SOP像顾问一样补问几个关键点,后面再请您填真实洞口尺寸。"
    )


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


def _quote_for_session(session: Session) -> dict | None:
    type_id = session.profile.selected_type_id
    width_cm = session.profile.size.width_cm
    height_cm = session.profile.size.height_cm
    if not type_id or not width_cm or not height_cm:
        return None
    quote = compute_quote(type_id, width_cm, height_cm)
    if quote and session.profile.selected_type:
        quote["type_name"] = session.profile.selected_type
        quote["opening_mode"] = session.profile.selected_opening_mode
        quote["sash_layout"] = session.profile.selected_sash_layout
    return quote


def _selected_layout_payload(session: Session) -> dict[str, Any] | None:
    layout_id = session.profile.selected_sash_layout_id
    width_cm = session.profile.size.width_cm
    height_cm = session.profile.size.height_cm
    if not layout_id or not width_cm or not height_cm:
        return None
    return get_sash_layout(layout_id, width_cm, height_cm)


def _render_prompt(
    session: Session,
    style: str | None,
    frame: str | None,
    variation: int | None = None,
) -> str:
    creative_mode = is_easter_egg_style(style)
    variation_text = ""
    if variation:
        if creative_mode:
            variation_text = "换一版更有想象力的彩蛋视觉、窗外景观、主题道具和光影氛围,"
        else:
            variation_text = "换一版更高级的软装搭配、自然光线和轻微不同的陈设细节,"

    return (
        "基于用户上传的室内洞口现场照片生成高端门窗安装效果图,"
        f"{structure_lock_instruction(selected_type=session.profile.selected_type, window_shape=session.profile.window_shape, scene=session.profile.scene, size=session.profile.size)}"
        f"窗扇分格采用{session.profile.selected_sash_layout or '按洞口比例推荐的分格'},"
        f"开启方式采用{session.profile.selected_opening_mode or session.profile.selected_type or '按分格推荐的开启方式'},"
        f"窗框颜色为{frame or '与家装协调的中性色'},窗体比例准确,边缘严丝合缝,玻璃通透,"
        f"{style_render_instruction(style)}"
        "真实摄影质感,室内自然光,高清,高级但可信,"
        f"{variation_text}"
        "最终效果既突出新门窗,也让整体家居氛围更高级、更容易打动客户。"
    )


# --- 偏好选项静态库,后续可挪到 data/。---
def _decoration_styles() -> list[dict[str, str]]:
    return [
        {
            "id": "modern",
            "name": "现代简约",
            "group": "home",
            "description": "干净明亮",
            "image": "https://placehold.co/400x300/EDEBE0/1F1E1B?text=Modern",
        },
        {
            "id": "japandi",
            "name": "原木日系",
            "group": "home",
            "description": "温润自然",
            "image": "https://placehold.co/400x300/EDEBE0/1F1E1B?text=Japandi",
        },
        {
            "id": "luxury",
            "name": "轻奢",
            "group": "home",
            "description": "质感精致",
            "image": "https://placehold.co/400x300/EDEBE0/1F1E1B?text=Luxury",
        },
        {
            "id": "chinese",
            "name": "新中式",
            "group": "home",
            "description": "东方雅致",
            "image": "https://placehold.co/400x300/EDEBE0/1F1E1B?text=Chinese",
        },
        {
            "id": "american",
            "name": "美式",
            "group": "home",
            "description": "舒适大气",
            "image": "https://placehold.co/400x300/EDEBE0/1F1E1B?text=American",
        },
        {
            "id": "cyberpunk",
            "name": "赛博朋克",
            "group": "easter_egg",
            "description": "霓虹未来感",
            "image": "https://placehold.co/400x300/111827/22D3EE?text=Cyberpunk",
        },
        {
            "id": "sci_fi",
            "name": "科幻星舰",
            "group": "easter_egg",
            "description": "太空舱氛围",
            "image": "https://placehold.co/400x300/0F172A/C4B5FD?text=Sci-Fi",
        },
        {
            "id": "magic",
            "name": "魔法森林",
            "group": "easter_egg",
            "description": "奇幻发光感",
            "image": "https://placehold.co/400x300/153F2E/B7F7C1?text=Magic",
        },
    ]


def _frame_colors() -> list[dict[str, str]]:
    return [
        {"id": "matte_black", "name": "哑黑", "swatch": "#1F1E1B"},
        {"id": "deep_grey", "name": "深灰", "swatch": "#4A4A48"},
        {"id": "white", "name": "白色", "swatch": "#F5F4ED"},
        {"id": "champagne", "name": "香槟金", "swatch": "#C9A675"},
    ]
