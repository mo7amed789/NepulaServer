# -*- coding: utf-8 -*-
"""Render every desktop page to PNG for visual review.

Run: python desktop-py/tools/render_pages.py <output-dir>

Unlike a plain screenshot this runs on the real Windows Qt platform (the
headless `offscreen` plugin has no font database on this machine and would
render every glyph as a box). Fixture jobs are injected into the queue so the
table, status pills and progress bars can be inspected without downloading
anything.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import api
import theme
import main as app_main

FIXTURES = [
    {"id": "job-completed", "title": "How the media engine works", "url": "https://example.com/a",
     "status": "COMPLETED", "progress": 100.0, "outputPath": r"C:\Users\Public\Videos\a.mp4",
     "createdAt": (datetime.now() - timedelta(minutes=42)).isoformat()},
    {"id": "job-downloading", "title": "Arabic calligraphy timelapse", "url": "https://example.com/b",
     "status": "DOWNLOADING", "progress": 62.0, "outputPath": "",
     "createdAt": (datetime.now() - timedelta(minutes=12)).isoformat()},
    {"id": "job-queued", "title": "Weekly playlist — 14 items", "url": "https://example.com/c",
     "status": "QUEUED", "progress": 0.0, "outputPath": "",
     "createdAt": (datetime.now() - timedelta(minutes=4)).isoformat()},
    {"id": "job-failed", "title": "Private members-only video", "url": "https://example.com/d",
     "status": "FAILED", "progress": 0.0, "outputPath": "",
     "createdAt": (datetime.now() - timedelta(minutes=90)).isoformat()},
]

LIVE = {
    "job-downloading": {"percent": 62, "speedBytesPerSecond": 3.4 * 1024 * 1024, "etaSeconds": 51},
}


def main() -> int:
    output = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "renders")
    os.makedirs(output, exist_ok=True)

    application = QApplication(sys.argv[:1])
    family = theme.resolve_family()
    font = application.font()
    font.setFamilies([family, "Segoe UI", "Tahoma"])
    application.setFont(font)
    application.setStyleSheet(theme.qss(theme.LIGHT, family))

    api.history = lambda: FIXTURES
    api.progress = lambda job_id: LIVE.get(job_id, {})
    api.server_ready = lambda: True
    api.cookie_status = lambda: {"exists": True, "isLoggedIn": True, "count": 42, "lastModified": "2026-11-29T22:00:00"}
    api.server_info = lambda: {"success": True, "server": {
        "isServerRunning": True, "version": "1.0.0", "port": 5000,
        "localIp": "192.168.1.24", "deviceId": "f8e02d3f-564d"}}
    api.dashboard = lambda: {
        "server": {"version": "1.0.0", "uptime": "01:14:22"},
        "runtime": {"pythonReady": True, "ffmpegReady": True},
        "storage": {"freeSpaceBytes": 248 * 1024 ** 3},
        "performance": {"cpuUsage": 4.2, "memoryUsageMb": 142.0},
        "network": {"localUrl": "http://192.168.1.24:5000"},
        "devices": [{"deviceName": "Pixel 9", "platform": "Android", "isOnline": True}],
    }
    api.setup_status = lambda: {
        "isLicensed": True, "licensingConfigured": True,
        "licensingBaseUrl": "https://localhost:7087",
        "machineHash": "5858E8025E0F82E1D1F225BCEAAA217023E7A566B707085CFBEADE7F995C1FC5",
        "localIp": "192.168.1.24", "port": 5000}

    window = app_main.MainWindow(start_backend=False)
    window.resize(1180, 730)
    window.show()
    application.processEvents()

    for index, name in enumerate(["new-download", "downloads", "images", "overview", "settings"]):
        window._navigate(index)
        QTest.qWait(240)
        window._refresh_all()
        application.processEvents()
        window.queue.refresh_live()
        QTest.qWait(50)
        window.grab().save(os.path.join(output, f"{name}-1180.png"))

    window._set_dark(True)
    application.processEvents()
    window._navigate(1)
    window.queue.refresh(force=True)
    QTest.qWait(240)
    window.queue.refresh_live()
    QTest.qWait(50)
    window.grab().save(os.path.join(output, "downloads-dark-1180.png"))

    window.resize(960, 640)
    application.processEvents()
    window._set_dark(False)
    window._navigate(0)
    QTest.qWait(240)
    window.grab().save(os.path.join(output, "new-download-960.png"))

    print("Renders: " + output)
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
