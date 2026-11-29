# -*- coding: utf-8 -*-
"""HTTP client for the NebulaServer REST API (loopback & LAN)."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5000"


def get_base_url() -> str:
    return BASE


def set_base_url(url: str) -> str:
    global BASE
    cleaned = (url or "").strip().rstrip("/")
    if not cleaned:
        cleaned = "http://127.0.0.1:5000"
    if not cleaned.startswith(("http://", "https://")):
        cleaned = "http://" + cleaned
    BASE = cleaned
    return BASE


class ApiError(RuntimeError):
    """Structured error surfaced from ErrorCatalog or transport failures."""

    def __init__(
        self,
        message: str,
        status: int = 0,
        code: str = "",
        fix: str = "",
        details: str = "",
        payload: dict | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.fix = fix
        self.details = details
        self.payload = payload or {}

    def full_message(self) -> str:
        parts = [str(self)]
        if self.fix:
            parts.append(self.fix)
        return "\n\n".join(parts)


def _parse_error_body(body: bytes, status: int) -> ApiError:
    raw_text = body.decode("utf-8", "replace")[:600]
    try:
        parsed = json.loads(body)
    except Exception:
        return ApiError(raw_text or f"HTTP {status}", status=status)

    if not isinstance(parsed, dict):
        return ApiError(raw_text or f"HTTP {status}", status=status)

    err = parsed.get("error")
    if isinstance(err, dict):
        message = err.get("message") or parsed.get("message") or raw_text
        return ApiError(
            message=str(message),
            status=status,
            code=str(err.get("code") or parsed.get("code") or ""),
            fix=str(err.get("fix") or ""),
            details=str(err.get("details") or ""),
            payload=parsed,
        )

    message = parsed.get("message") or (err if isinstance(err, str) else None) or parsed.get("title") or raw_text
    return ApiError(
        message=str(message),
        status=status,
        code=str(parsed.get("code") or ""),
        payload=parsed,
    )


def _extract_filename(headers, fallback_url: str = "", content_type: str = "") -> str:
    disposition = headers.get("Content-Disposition") if headers else ""
    if disposition:
        # RFC 5987 filename*=UTF-8''...
        match_ext = re.search(r"filename\*\s*=\s*UTF-8''([^;]+)", disposition, re.IGNORECASE)
        if match_ext:
            name = urllib.parse.unquote(match_ext.group(1).strip().strip('"'))
            if name:
                return os.path.basename(name)
        match_plain = re.search(r'filename\s*=\s*"([^"]+)"|filename\s*=\s*([^;\s]+)', disposition, re.IGNORECASE)
        if match_plain:
            name = (match_plain.group(1) or match_plain.group(2) or "").strip()
            if name:
                return os.path.basename(name)

    if fallback_url:
        parsed_path = urllib.parse.urlparse(fallback_url).path
        base = os.path.basename(parsed_path)
        if base and "." in base:
            return base

    ext = mimetypes.guess_extension((content_type or "").split(";")[0].strip()) or ".bin"
    return f"download{ext}"


def _request_raw(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    timeout: float = 30.0,
) -> tuple[bytes, dict, str]:
    url = BASE + path
    data = None
    headers = {"Accept": "application/json, */*"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            resp_headers = dict(response.headers.items())
            content_type = response.headers.get("Content-Type", "")
            return body, resp_headers, content_type
    except urllib.error.HTTPError as error:
        raise _parse_error_body(error.read(), error.code) from None
    except urllib.error.URLError as error:
        raise ApiError(f"Server unreachable: {error.reason}") from None


def _request(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    timeout: float = 30.0,
    raw: bool = False,
):
    body, _, _ = _request_raw(path, method=method, payload=payload, timeout=timeout)
    if raw:
        return body
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


# -- Health & Telemetry -------------------------------------------------------

def server_ready() -> bool:
    try:
        _request("/api/system/ready", timeout=1.5)
        return True
    except ApiError:
        return False


def dashboard() -> dict:
    return _request("/api/dashboardapp", timeout=5.0) or {}


def setup_status() -> dict:
    return _request("/api/setup/status") or {}


def recovery_status() -> dict:
    return _request("/api/system/recovery") or {}


def server_info() -> dict:
    return _request("/api/jobs/info") or {}


# -- Jobs & Downloads ---------------------------------------------------------

def history() -> list:
    return _request("/api/jobs/history") or []


def job_status(job_id: str) -> dict:
    return _request(f"/api/jobs/{urllib.parse.quote(job_id)}") or {}


def progress(job_id: str) -> dict:
    return _request(f"/api/jobs/{urllib.parse.quote(job_id)}/progress") or {}


def preview(url: str, proxy: str | None = None) -> dict:
    params = {"url": url}
    if proxy:
        params["proxy"] = proxy
    return _request("/api/jobs/preview?" + urllib.parse.urlencode(params), timeout=45.0) or {}


def create_job(**options) -> dict:
    return _request("/api/jobs", "POST", options) or {}


def cancel(job_id: str) -> dict:
    return _request(f"/api/jobs/{urllib.parse.quote(job_id)}/cancel", "POST", {}) or {}


def delete_history(job_id: str) -> None:
    _request(f"/api/jobs/history/{urllib.parse.quote(job_id)}", "DELETE")


def clear_history() -> None:
    _request("/api/jobs/history", "DELETE")


def download_job_archive(job_id: str) -> tuple[bytes, str]:
    body, headers, ctype = _request_raw(
        f"/api/jobs/{urllib.parse.quote(job_id)}/download?archive=true",
        timeout=180.0,
    )
    filename = _extract_filename(headers, f"{job_id}.zip", ctype)
    return body, filename


# -- Images -------------------------------------------------------------------

def analyze_images(url: str) -> dict:
    return _request("/api/images/analyze", "POST", {"url": url}, timeout=60.0) or {}


def download_image(url: str, source: str | None = None) -> tuple[bytes, str]:
    """Download an image through the server and return (bytes, filename)."""
    payload = {"url": url}
    if source:
        payload["sourceUrl"] = source
    body, headers, ctype = _request_raw("/api/images/download", "POST", payload, timeout=120.0)
    filename = _extract_filename(headers, url, ctype)
    return body, filename


def thumbnail(url: str, proxy: str | None = None) -> bytes | None:
    params = {"url": url}
    if proxy:
        params["proxy"] = proxy
    try:
        return _request("/api/jobs/thumbnail-proxy?" + urllib.parse.urlencode(params), raw=True, timeout=20.0)
    except ApiError:
        return None


# -- Pairing, Licensing & Cookies ---------------------------------------------

def pairing_qr_png() -> bytes | None:
    try:
        return _request("/api/dashboard/qr", raw=True, timeout=10.0)
    except ApiError:
        return None


def get_licensing_url() -> dict:
    return _request("/api/setup/licensing") or {}


def set_licensing_url(base_url: str, force: bool = False) -> dict:
    return _request("/api/setup/licensing", "POST", {"baseUrl": base_url, "force": force}, timeout=20.0) or {}


def activate_license(key: str) -> dict:
    return _request("/api/setup/license", "POST", {"licenseKey": key}, timeout=25.0) or {}


def cookie_status() -> dict:
    return _request("/api/system/cookies") or {}


def save_cookies(content: str) -> dict:
    return _request("/api/system/cookies/text", "POST", {"Content": content}) or {}


def delete_cookies() -> dict:
    return _request("/api/system/cookies", "DELETE") or {}


def request_cookie_sync() -> dict:
    return _request("/api/system/cookies/sync", "POST", {}) or {}
