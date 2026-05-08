"""会话生命周期 API。"""
import uuid
from fastapi import APIRouter

from app.models import store
from app.models.session import Session, UserProfile
from app.state_machine import SessionState

router = APIRouter(tags=["session"])


@router.post("/session/start")
def start_session():
    """创建新会话。返回 session_id 和初始状态。"""
    session_id = str(uuid.uuid4())
    session = Session(
        session_id=session_id,
        state=SessionState.PHOTO_UPLOAD,
        profile=UserProfile(session_id=session_id),
    )
    store.put(session)
    return {
        "session_id": session_id,
        "state": session.state.value,
        # MVP Mock 开场白,后续 S1 由前端 UI 主导,不需要 LLM 介入。
        "assistant_reply": "您好,我是安贝格门窗的销售顾问。先麻烦您拍一张洞口照片,我看完现场后按安贝格SOP帮您做需求分析。",
    }


@router.get("/session/{session_id}")
def get_session(session_id: str):
    s = store.get(session_id)
    if s is None:
        return {"error": "session_not_found"}
    return s.model_dump()
