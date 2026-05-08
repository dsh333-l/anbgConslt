"""渲染任务 API。真实接入即梦(火山引擎)异步图生图任务。"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models import store
from app.services.render_service import RenderServiceError, query_render_task, submit_render_task
from app.tools.style_prompts import structure_lock_instruction, style_render_instruction

router = APIRouter(tags=["render"])


class RenderStartRequest(BaseModel):
    session_id: str
    style_params: dict


@router.post("/render/start")
def render_start(req: RenderStartRequest):
    session = store.get(req.session_id)
    if session is None:
        raise HTTPException(404, "session_not_found")
    try:
        task_id = submit_render_task(
            image_url=session.profile.uploaded_image_url or "",
            prompt=req.style_params.get("prompt") or _prompt_from_style(session, req.style_params),
            control={"scale": 0.45, **req.style_params},
        )
    except RenderServiceError as exc:
        raise HTTPException(502, str(exc)) from exc
    return {"task_id": task_id}


@router.get("/render/status/{task_id}")
def render_status(task_id: str):
    try:
        return query_render_task(task_id)
    except RenderServiceError as exc:
        raise HTTPException(502, str(exc)) from exc


def _prompt_from_style(session, style_params: dict) -> str:
    style = style_params.get("decoration_style") or session.profile.decoration_style or "现代简约"
    frame = style_params.get("frame_color_pref") or session.profile.frame_color_pref or "深灰"
    return (
        "基于用户上传的洞口现场照片做高端门窗安装和室内软装升级效果图,"
        f"{structure_lock_instruction(selected_type=session.profile.selected_type, window_shape=session.profile.window_shape, scene=session.profile.scene, size=session.profile.size)}"
        f"窗扇分格采用{session.profile.selected_sash_layout or '按洞口比例推荐的分格'},"
        f"开启方式采用{session.profile.selected_opening_mode or session.profile.selected_type or '按分格推荐的开启方式'},"
        f"窗框颜色{frame},"
        f"{style_render_instruction(style)}"
        "真实摄影质感,高清,玻璃通透,型材边缘贴合洞口。"
    )
