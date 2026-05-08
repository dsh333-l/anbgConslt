"""集中读取环境变量。所有外部 API key 在这里出口,业务代码只 import 这里。"""
from __future__ import annotations
import os
from pathlib import Path
from dotenv import load_dotenv

# 从 backend/.env 加载 (优先级低于 shell 已 export 的值)
_BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(_BACKEND_DIR / ".env")

# Kimi (Moonshot)。K2 系列同一模型同时支持文字 + 视觉,不再分两个 model id。
KIMI_API_KEY = os.getenv("KIMI_API_KEY", "")
KIMI_BASE_URL = os.getenv("KIMI_BASE_URL", "https://api.moonshot.ai/v1")
KIMI_MODEL = os.getenv("KIMI_MODEL", "kimi-k2.6")

# 即梦 (火山引擎)
VOLC_ACCESS_KEY = os.getenv("VOLC_ACCESS_KEY", "")
VOLC_SECRET_KEY = os.getenv("VOLC_SECRET_KEY", "")
VOLC_REGION = os.getenv("VOLC_REGION", "cn-north-1")
JIMENG_MODEL_VERSION = os.getenv("JIMENG_MODEL_VERSION", "")
JIMENG_ENDPOINT = os.getenv("JIMENG_ENDPOINT", "https://visual.volcengineapi.com")
JIMENG_API_PATH = os.getenv("JIMENG_API_PATH", "/")
JIMENG_REQ_KEY = os.getenv("JIMENG_REQ_KEY", JIMENG_MODEL_VERSION or "jimeng_t2i_v40")
JIMENG_WIDTH = int(os.getenv("JIMENG_WIDTH", "1328"))
JIMENG_HEIGHT = int(os.getenv("JIMENG_HEIGHT", "1328"))
JIMENG_SCALE = float(os.getenv("JIMENG_SCALE", "0.7"))

# DO Spaces
DO_SPACES_KEY = os.getenv("DO_SPACES_KEY", "")
DO_SPACES_SECRET = os.getenv("DO_SPACES_SECRET", "")
DO_SPACES_BUCKET = os.getenv("DO_SPACES_BUCKET", "anbg-consult-images")
DO_SPACES_REGION = os.getenv("DO_SPACES_REGION", "nyc3")
DO_SPACES_ENDPOINT = os.getenv("DO_SPACES_ENDPOINT", "https://nyc3.digitaloceanspaces.com")

# App
APP_ENV = os.getenv("APP_ENV", "development")
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "3600"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", str(_BACKEND_DIR / "uploads"))
APP_PUBLIC_BASE_URL = os.getenv("APP_PUBLIC_BASE_URL", "")
REAL_CHAIN_STRICT = os.getenv("REAL_CHAIN_STRICT", "true").lower() in {"1", "true", "yes", "on"}


def kimi_configured() -> bool:
    return bool(KIMI_API_KEY)


def jimeng_configured() -> bool:
    return bool(VOLC_ACCESS_KEY and VOLC_SECRET_KEY)
