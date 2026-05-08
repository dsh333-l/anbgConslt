"""FastAPI 应用入口。Phase 1 MVP - 仅暴露最小 hello world 路由。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import session, chat, upload, render, lead

app = FastAPI(title="anbg-consult-backend", version="0.1.0")

# MVP 阶段允许任意来源,部署后再收紧到前端域名。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(session.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(upload.router, prefix="/api")
app.include_router(render.router, prefix="/api")
app.include_router(lead.router, prefix="/api")
Path(config.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")


@app.get("/")
def root():
    return {"service": "anbg-consult-backend", "status": "ok"}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/diag/env")
def diag_env():
    """诊断: 显示外部服务的配置状态(不暴露 key 本身)。"""
    return {
        "app_env": config.APP_ENV,
        "kimi": {
            "configured": config.kimi_configured(),
            "base_url": config.KIMI_BASE_URL,
            "model": config.KIMI_MODEL,
        },
        "jimeng": {
            "configured": config.jimeng_configured(),
            "region": config.VOLC_REGION,
            "endpoint": config.JIMENG_ENDPOINT,
            "req_key": config.JIMENG_REQ_KEY,
        },
        "do_spaces": {
            "configured": bool(config.DO_SPACES_KEY and config.DO_SPACES_SECRET),
            "bucket": config.DO_SPACES_BUCKET,
            "region": config.DO_SPACES_REGION,
        },
    }
