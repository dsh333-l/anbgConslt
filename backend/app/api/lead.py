"""留资 API。MVP 写 SQLite(后续 Postgres)。当前先返回 Mock。"""
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["lead"])


class LeadSubmitRequest(BaseModel):
    session_id: str
    phone: str | None = None
    wechat: str | None = None


@router.post("/lead/submit")
def submit_lead(req: LeadSubmitRequest):
    # TODO: 接入 tools/lead.py 写入 SQLite
    return {"ok": True}
