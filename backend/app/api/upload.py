"""图片上传 API。

接收真实 multipart 图片并保存到本地 uploads 目录,返回可访问 URL 和 Kimi 视觉识别结果。
TODO: 上传到 DO Spaces。
"""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Request, UploadFile

from app import config
from app.services.cv_service import analyze_image_bytes

router = APIRouter(tags=["upload"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
CONTENT_TYPE_SUFFIX = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
}
HEIC_SUFFIXES = {".heic", ".heif"}
_CV_TASKS: dict[str, dict[str, Any]] = {}


@router.post("/upload/image")
async def upload_image(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    suffix = _safe_suffix(file)
    filename = f"{uuid.uuid4().hex}{suffix}"
    upload_dir = Path(config.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / filename

    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "image_too_large")
                out.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(500, "upload_failed") from exc
    finally:
        await file.close()

    public_filename = filename
    analysis_target = target
    analysis_content_type = _image_content_type(file.content_type, suffix)
    if suffix in HEIC_SUFFIXES:
        try:
            analysis_target = _convert_heic_to_jpeg(target)
        except Exception as exc:
            target.unlink(missing_ok=True)
            raise HTTPException(415, f"heic_convert_failed: {exc}") from exc
        public_filename = analysis_target.name
        analysis_content_type = "image/jpeg"
        target.unlink(missing_ok=True)

    task_id = uuid.uuid4().hex
    _CV_TASKS[task_id] = {"status": "pending", "cv_result": None, "message": None}
    background_tasks.add_task(_run_cv_task, task_id, analysis_target, analysis_content_type)

    return {
        "image_url": _public_upload_url(request, public_filename),
        "cv_task_id": task_id,
        "cv_status": "pending",
        "cv_result": None,
    }


@router.get("/upload/status/{task_id}")
def upload_status(task_id: str):
    task = _CV_TASKS.get(task_id)
    if task is None:
        raise HTTPException(404, "cv_task_not_found")
    return task


def _run_cv_task(task_id: str, image_path: Path, content_type: str) -> None:
    try:
        cv_result = analyze_image_bytes(image_path.read_bytes(), content_type)
    except Exception as exc:
        if config.REAL_CHAIN_STRICT:
            _CV_TASKS[task_id] = {
                "status": "failed",
                "cv_result": None,
                "message": f"vision_analysis_failed: {exc}",
            }
            return
        cv_result = {
            "shape": "unknown",
            "scene": "未知",
            "estimated_aspect": None,
            "suggested_width_cm": None,
            "suggested_height_cm": None,
            "confidence": 0,
            "observations": [],
            "needs_user_measurement": True,
        }

    _CV_TASKS[task_id] = {"status": "done", "cv_result": cv_result, "message": None}


def _safe_suffix(file: UploadFile) -> str:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix in ALLOWED_SUFFIXES:
        return suffix
    suffix = CONTENT_TYPE_SUFFIX.get((file.content_type or "").lower())
    if suffix:
        return suffix
    raise HTTPException(415, "unsupported_image_type")


def _public_upload_url(request: Request, filename: str) -> str:
    base = config.APP_PUBLIC_BASE_URL.rstrip("/") or str(request.base_url).rstrip("/")
    return f"{base}/uploads/{filename}"


def _content_type_from_suffix(suffix: str) -> str:
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".heic": "image/heic",
        ".heif": "image/heif",
    }.get(suffix, "image/jpeg")


def _image_content_type(content_type: str | None, suffix: str) -> str:
    value = (content_type or "").lower()
    if value.startswith("image/"):
        return value
    return _content_type_from_suffix(suffix)


def _convert_heic_to_jpeg(source: Path) -> Path:
    """Convert iPhone HEIC/HEIF uploads to JPEG for model/render compatibility."""
    target = source.with_suffix(".jpg")

    pillow_error = _convert_heic_with_pillow(source, target)
    if pillow_error is None:
        return target

    sips_error = _convert_heic_with_sips(source, target)
    if sips_error is None:
        return target

    raise RuntimeError(
        f"HEIC 转 JPEG 失败; pillow-heif: {pillow_error}; sips: {sips_error}"
    )


def _convert_heic_with_pillow(source: Path, target: Path) -> str | None:
    try:
        from PIL import Image
        import pillow_heif
    except Exception as exc:
        return str(exc)

    try:
        pillow_heif.register_heif_opener()
        target.unlink(missing_ok=True)
        with Image.open(source) as image:
            if image.mode != "RGB":
                image = image.convert("RGB")
            image.save(target, format="JPEG", quality=92)
    except Exception as exc:
        target.unlink(missing_ok=True)
        return str(exc)

    if not target.exists() or target.stat().st_size == 0:
        target.unlink(missing_ok=True)
        return "empty converted file"
    return None


def _convert_heic_with_sips(source: Path, target: Path) -> str | None:
    """macOS fallback for local dev when pillow-heif is not installed."""
    sips = shutil.which("sips")
    if not sips:
        return "系统缺少 sips,无法转换 HEIC"

    target.unlink(missing_ok=True)
    completed = subprocess.run(
        [sips, "-s", "format", "jpeg", str(source), "--out", str(target)],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0 or not target.exists() or target.stat().st_size == 0:
        target.unlink(missing_ok=True)
        detail = (completed.stderr or completed.stdout or "sips conversion failed").strip()
        return detail[:300]
    return None
