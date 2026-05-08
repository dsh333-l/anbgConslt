"""会话与用户画像数据模型。"""
from typing import Any
from pydantic import BaseModel, Field

from app.state_machine import SessionState


class Size(BaseModel):
    width_cm: int | None = None
    height_cm: int | None = None


class LeadInfo(BaseModel):
    phone: str | None = None
    wechat: str | None = None


class UserProfile(BaseModel):
    """对应 PROJECT_SPEC.md 4.2 的用户画像 JSON。每轮对话后由 LLM 工具更新。"""

    session_id: str
    uploaded_image_url: str | None = None
    render_image_url: str | None = None
    scene: str | None = None
    window_shape: str | None = None
    photo_insights: dict[str, Any] = Field(default_factory=dict)
    size: Size = Field(default_factory=Size)
    recommended_types: list[str] = Field(default_factory=list)
    sash_layout_options: list[dict[str, Any]] = Field(default_factory=list)
    selected_sash_layout_id: str | None = None
    selected_sash_layout: str | None = None
    selected_opening_mode_id: str | None = None
    selected_opening_mode: str | None = None
    selected_type_id: str | None = None
    selected_type: str | None = None
    quoted_price: float | None = None
    budget_signal: str | None = None
    pain_points: list[str] = Field(default_factory=list)
    lifestyle: list[str] = Field(default_factory=list)
    environment_signals: list[str] = Field(default_factory=list)
    current_issues: list[str] = Field(default_factory=list)
    consultation_answers: dict[str, Any] = Field(default_factory=dict)
    consultation_summary: str | None = None
    recommendation_focus: list[str] = Field(default_factory=list)
    sop_checks: list[str] = Field(default_factory=list)
    decoration_style: str | None = None
    main_color: str | None = None
    frame_color_pref: str | None = None
    curtain_pref: str | None = None
    objection_history: list[str] = Field(default_factory=list)
    render_count: int = 0
    engagement_level: str | None = None
    lead_info: LeadInfo = Field(default_factory=LeadInfo)


class Session(BaseModel):
    session_id: str
    state: SessionState = SessionState.PHOTO_UPLOAD
    profile: UserProfile
    history: list[dict[str, Any]] = Field(default_factory=list)
