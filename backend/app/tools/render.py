"""LLM 工具: 触发渲染。"""


def trigger_render(session_id: str, style_params: dict) -> str:
    """返回 task_id。后续由 services/render_service 调用即梦。"""
    raise NotImplementedError
