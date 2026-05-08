"""对话 API: 状态机驱动器。

不接 LLM。每个状态由 handlers.py 中的 handler 处理,返回:
- assistant_reply: 销售员话术 (Mock)
- next_state: 下一状态
- ui_payload: 给前端渲染卡片的结构化数据
- profile_updates: 写入 UserProfile 的字段
"""
from __future__ import annotations
from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.models import store
from app.handlers import dispatch
from app.state_machine import SessionState

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    session_id: str
    current_state: str
    user_input: str | None = None
    payload: dict[str, Any] | None = None


@router.post("/chat/message")
def chat_message(req: ChatRequest):
    session = store.get(req.session_id)
    if session is None:
        raise HTTPException(404, "session_not_found")

    try:
        current = SessionState(req.current_state)
    except ValueError:
        raise HTTPException(400, f"invalid state {req.current_state}")
    if session.state != current:
        # 前端发的状态和服务端不一致,以服务端为准。
        pass

    payload = dict(req.payload or {})
    if req.user_input is not None:
        payload.setdefault("user_input", req.user_input)

    reply, next_state, ui_payload, profile_updates = dispatch(session, payload)

    # 写入 profile。Pydantic 模型的部分字段可能是嵌套对象,这里用 model_dump + 浅合并。
    if profile_updates:
        existing = session.profile.model_dump()
        for k, v in profile_updates.items():
            if isinstance(v, dict) and isinstance(existing.get(k), dict):
                existing[k].update(v)
            else:
                existing[k] = v
        session.profile = session.profile.__class__(**existing)

    session.state = next_state
    session.history.append({
        "role": "user", "input": req.user_input, "payload": req.payload,
    })
    session.history.append({"role": "assistant", "reply": reply, "ui_payload": ui_payload})
    store.put(session)

    return {
        "assistant_reply": reply,
        "next_state": next_state.value,
        "ui_payload": ui_payload,
        "profile_updates": profile_updates,
    }
