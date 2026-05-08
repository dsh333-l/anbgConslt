"""状态机核心。流程跳转由代码控制,LLM 不参与跳转决策。"""
from enum import Enum


class SessionState(str, Enum):
    PHOTO_UPLOAD = "PHOTO_UPLOAD"        # S1
    CONSULTATION = "CONSULTATION"        # S2
    SIZE_CONFIRM = "SIZE_CONFIRM"        # S3
    SASH_LAYOUT_RECOMMEND = "SASH_LAYOUT_RECOMMEND"  # S4
    TYPE_RECOMMEND = "TYPE_RECOMMEND"    # S5
    PREFERENCE_CHAT = "PREFERENCE_CHAT"  # S6
    RENDER = "RENDER"                    # S7
    QUOTE = "QUOTE"                      # S8
    LEAD_CAPTURE = "LEAD_CAPTURE"        # S9
    END = "END"


# 合法跳转白名单。LLM 任何输出都不能改写这个表。
TRANSITIONS: dict[SessionState, set[SessionState]] = {
    SessionState.PHOTO_UPLOAD: {SessionState.CONSULTATION},
    SessionState.CONSULTATION: {SessionState.CONSULTATION, SessionState.SIZE_CONFIRM},
    SessionState.SIZE_CONFIRM: {SessionState.SASH_LAYOUT_RECOMMEND},
    SessionState.SASH_LAYOUT_RECOMMEND: {SessionState.TYPE_RECOMMEND},
    SessionState.TYPE_RECOMMEND: {SessionState.PREFERENCE_CHAT},
    SessionState.QUOTE: {SessionState.LEAD_CAPTURE, SessionState.TYPE_RECOMMEND},
    SessionState.PREFERENCE_CHAT: {SessionState.RENDER},
    SessionState.RENDER: {SessionState.RENDER, SessionState.QUOTE, SessionState.PREFERENCE_CHAT},
    SessionState.LEAD_CAPTURE: {SessionState.END},
    SessionState.END: set(),
}


def can_transition(src: SessionState, dst: SessionState) -> bool:
    return dst in TRANSITIONS.get(src, set())
