# -*- coding: utf-8 -*-
"""Thin HTTP client for the local Nebula server (loopback, no pairing needed)."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5000"


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def _request(path: str, method: str = "GET", payload: dict | None = None,
             timeout: float = 30.0, raw: bool = False):
    url = BASE + path
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        body = error.read()
        message = body.decode("utf-8", "replace")[:400]
        try:
            parsed = json.loads(body)
            message = parsed.get("error", {}).get("message") or parsed.get("message") or message
        except Exception:
            pass
        raise ApiError(message, error.code) from None
    except urllib.error.URLError as error:
        raise ApiError(f"Server unreachable: {error.reason}") from None
    if raw:
        return body
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def server_ready() -> bool:
    try:
        _request("/api/system/ready", timeout=2.0)
        return True
    except ApiError:
        return False


def setup_status() -> dict:
    return _request("/api/setup/status") or {}


def server_info() -> dict:
    return _request("/api/jobs/info") or {}


def history() -> list:
    return _request("/api/jobs/history") or []


def progress(job_id: str) -> dict:
    return _request(f"/api/jobs/{urllib.parse.quote(job_id)}/progress") or {}


def preview(url: str) -> dict:
    return _request("/api/jobs/preview?" + urllib.parse.urlencode({"url": url})) or {}


def create_job(**options) -> dict:
    return _request("/api/jobs", "POST", options) or {}


def cancel(job_id: str) -> dict:
    return _request(f"/api/jobs/{urllib.parse.quote(job_id)}/cancel", "POST", {}) or {}


def delete_history(job_id: str) -> None:
    _request(f"/api/jobs/history/{urllib.parse.quote(job_id)}", "DELETE")


def clear_history() -> None:
    _request("/api/jobs/history", "DELETE")


def analyze_images(url: str) -> dict:
    return _request("/api/images/analyze", "POST", {"url": url}) or {}


def download_image(url: str, source: str | None = None) -> dict:
    payload = {"url": url}
    if source:
        payload["sourceUrl"] = source
    return _request("/api/images/download", "POST", payload, timeout=120.0) or {}


def pairing_qr_png() -> bytes | None:
    try:
        return _request("/api/dashboard/qr", raw=True, timeout=10.0)
    except ApiError:
        return None


def thumbnail(url: str) -> bytes | None:
    try:
        return _request("/api/jobs/thumbnail-proxy?" + urllib.parse.urlencode({"url": url}),
                        raw=True, timeout=20.0)
    except ApiError:
        return None


def activate_license(key: str) -> dict:
    return _request("/api/setup/license", "POST", {"licenseKey": key}) or {}


def cookie_status() -> dict:
    return _request("/api/system/cookies") or {}


def save_cookies(content: str) -> dict:
    return _request("/api/system/cookies/text", "POST", {"Content": content}) or {}


def delete_cookies() -> dict:
    return _request("/api/system/cookies", "DELETE") or {}


def request_cookie_sync() -> dict:
    return _request("/api/system/cookies/sync", "POST", {}) or {}
