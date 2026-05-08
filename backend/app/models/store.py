"""会话状态存储。

MVP: 进程内 dict。
TODO: 迁移到 Redis(单实例 -> 多实例时必须切换,否则会话会丢)。
"""
from app.models.session import Session

_SESSIONS: dict[str, Session] = {}


def get(session_id: str) -> Session | None:
    return _SESSIONS.get(session_id)


def put(session: Session) -> None:
    _SESSIONS[session.session_id] = session


def delete(session_id: str) -> None:
    _SESSIONS.pop(session_id, None)
