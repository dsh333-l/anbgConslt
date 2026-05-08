"""即梦(火山引擎)图片渲染服务。

使用火山引擎 CV 异步接口:
- CVSync2AsyncSubmitTask 提交任务
- CVSync2AsyncGetResult 查询任务

本地开发时 /uploads 图片不是公网 URL,所以会转为 binary_data_base64 传给即梦。
线上如果 image_url 是公网地址,会直接传 image_urls。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

from app import config
from app.tools.style_prompts import structure_negative_prompt

SERVICE = "cv"
VERSION = "2022-08-31"
SUBMIT_ACTION = "CVSync2AsyncSubmitTask"
QUERY_ACTION = "CVSync2AsyncGetResult"


class RenderServiceError(RuntimeError):
    pass


def submit_render_task(image_url: str, prompt: str, control: dict[str, Any] | None = None) -> str:
    """提交即梦渲染任务,返回 provider task_id。"""
    if not config.jimeng_configured():
        raise RenderServiceError("VOLC_ACCESS_KEY/VOLC_SECRET_KEY 未配置,无法调用即梦渲染")
    if not image_url:
        raise RenderServiceError("缺少用户原图,无法进行图生图渲染")

    control = control or {}
    body: dict[str, Any] = {
        "req_key": control.get("req_key") or config.JIMENG_REQ_KEY,
        "prompt": prompt,
        "negative_prompt": control.get("negative_prompt") or _negative_prompt(),
        "seed": int(control.get("seed", -1)),
        "scale": float(control.get("scale", config.JIMENG_SCALE)),
        "return_url": True,
        "force_single": True,
        "width": int(control.get("width", config.JIMENG_WIDTH)),
        "height": int(control.get("height", config.JIMENG_HEIGHT)),
        "logo_info": {"add_logo": False},
    }
    body.update(_image_input(image_url))

    response = _volc_post(SUBMIT_ACTION, body)
    task_id = (response.get("data") or {}).get("task_id")
    if not task_id:
        raise RenderServiceError(f"即梦提交任务未返回 task_id: {response}")
    return str(task_id)


def query_render_task(task_id: str) -> dict[str, Any]:
    """查询即梦任务,返回前端使用的 {status, image_url?}。"""
    if not config.jimeng_configured():
        raise RenderServiceError("VOLC_ACCESS_KEY/VOLC_SECRET_KEY 未配置,无法查询即梦任务")

    body = {
        "req_key": config.JIMENG_REQ_KEY,
        "task_id": task_id,
        "req_json": json.dumps({"return_url": True, "logo_info": {"add_logo": False}}, ensure_ascii=False),
    }
    response = _volc_post(QUERY_ACTION, body)
    data = response.get("data") or {}
    provider_status = str(data.get("status") or "").lower()

    if provider_status in {"done", "success", "succeeded"}:
        image_url = _first_image_url(data)
        if not image_url:
            raise RenderServiceError(f"即梦任务完成但未返回图片 URL: {response}")
        return {"status": "done", "image_url": image_url, "raw_status": provider_status}

    if provider_status in {"failed", "fail", "error"}:
        return {
            "status": "failed",
            "message": data.get("message") or response.get("message") or "render_failed",
            "raw_status": provider_status,
        }

    return {"status": "pending", "raw_status": provider_status or "pending"}


def _volc_post(action: str, body: dict[str, Any]) -> dict[str, Any]:
    payload = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    endpoint = config.JIMENG_ENDPOINT.rstrip("/")
    path = config.JIMENG_API_PATH or "/"
    if not path.startswith("/"):
        path = f"/{path}"

    query = {"Action": action, "Version": VERSION}
    query_string = urlencode(sorted(query.items()))
    url = f"{endpoint}{path}?{query_string}"
    headers = _signed_headers("POST", path, query, payload)
    request = Request(url, data=payload, headers=headers, method="POST")

    try:
        with urlopen(request, timeout=120) as resp:
            text = resp.read().decode("utf-8")
    except HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        raise RenderServiceError(f"即梦 HTTP {exc.code}: {body_text}") from exc
    except URLError as exc:
        raise RenderServiceError(f"即梦网络请求失败: {exc.reason}") from exc

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RenderServiceError(f"即梦返回非 JSON: {text[:300]}") from exc

    code = data.get("code")
    status = data.get("status")
    if code not in (None, 10000, "10000") or status not in (None, 10000, "10000"):
        raise RenderServiceError(f"即梦接口错误: {data}")
    return data


def _signed_headers(method: str, path: str, query: dict[str, str], payload: bytes) -> dict[str, str]:
    host = urlparse(config.JIMENG_ENDPOINT).netloc
    payload_hash = hashlib.sha256(payload).hexdigest()
    now = datetime.now(timezone.utc)
    x_date = now.strftime("%Y%m%dT%H%M%SZ")
    short_date = now.strftime("%Y%m%d")
    content_type = "application/json"

    canonical_query = _canonical_query(query)
    canonical_headers = (
        f"content-type:{content_type}\n"
        f"host:{host}\n"
        f"x-content-sha256:{payload_hash}\n"
        f"x-date:{x_date}\n"
    )
    signed_headers = "content-type;host;x-content-sha256;x-date"
    canonical_request = "\n".join(
        [method, path, canonical_query, canonical_headers, signed_headers, payload_hash]
    )

    credential_scope = f"{short_date}/{config.VOLC_REGION}/{SERVICE}/request"
    string_to_sign = "\n".join(
        [
            "HMAC-SHA256",
            x_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )
    signature = hmac.new(
        _signing_key(short_date), string_to_sign.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    authorization = (
        f"HMAC-SHA256 Credential={config.VOLC_ACCESS_KEY}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return {
        "Content-Type": content_type,
        "Host": host,
        "X-Content-Sha256": payload_hash,
        "X-Date": x_date,
        "Authorization": authorization,
    }


def _signing_key(short_date: str) -> bytes:
    k_date = _hmac(config.VOLC_SECRET_KEY.encode("utf-8"), short_date)
    k_region = _hmac(k_date, config.VOLC_REGION)
    k_service = _hmac(k_region, SERVICE)
    return _hmac(k_service, "request")


def _hmac(key: bytes, message: str) -> bytes:
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def _canonical_query(query: dict[str, str]) -> str:
    return "&".join(
        f"{quote(str(k), safe='-_.~')}={quote(str(v), safe='-_.~')}"
        for k, v in sorted(query.items())
    )


def _image_input(image_url: str) -> dict[str, Any]:
    if _is_public_http_url(image_url):
        return {"image_urls": [image_url]}

    image_bytes = _read_image_bytes(image_url)
    return {"binary_data_base64": [base64.b64encode(image_bytes).decode("ascii")]}


def _read_image_bytes(image_url: str) -> bytes:
    local_path = _local_upload_path(image_url)
    if local_path and local_path.exists():
        return local_path.read_bytes()

    try:
        with urlopen(image_url, timeout=30) as resp:
            return resp.read()
    except Exception as exc:
        raise RenderServiceError(f"读取渲染原图失败: {image_url}") from exc


def _local_upload_path(image_url: str) -> Path | None:
    parsed = urlparse(image_url)
    if not parsed.path.startswith("/uploads/"):
        return None
    filename = Path(parsed.path).name
    return Path(config.UPLOAD_DIR) / filename


def _is_public_http_url(image_url: str) -> bool:
    parsed = urlparse(image_url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = parsed.hostname or ""
    return host not in {"127.0.0.1", "localhost", "0.0.0.0", "testserver"}


def _first_image_url(data: dict[str, Any]) -> str | None:
    image_urls = data.get("image_urls")
    if isinstance(image_urls, list) and image_urls:
        return str(image_urls[0])

    resp_data = data.get("resp_data")
    if isinstance(resp_data, str) and resp_data:
        try:
            nested = json.loads(resp_data)
        except json.JSONDecodeError:
            nested = {}
        for key in ("image_urls", "urls", "result_urls"):
            values = nested.get(key)
            if isinstance(values, list) and values:
                return str(values[0])
        for key in ("image_url", "url"):
            value = nested.get(key)
            if value:
                return str(value)
    return None


def _negative_prompt() -> str:
    return (
        f"{structure_negative_prompt()},"
        "不要低清晰度,不要水印,不要文字,不要廉价塑料感,不要杂乱堆物,不要脏污破损"
    )
