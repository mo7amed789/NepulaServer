# -*- coding: utf-8 -*-
"""Render the New download page to PNG so its layout can be reviewed.

Usage:  python tools/shot_download.py [out.png] [--playlist] [--dark]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import main as app_main  # noqa: E402


def run() -> int:
    out = next((a for a in sys.argv[1:] if not a.startswith("--")), "download-page.png")
    playlist = "--playlist" in sys.argv
    dark = "--dark" in sys.argv

    app = QApplication(sys.argv)
    window = app_main.MainWindow()
    window.resize(1180, 730)
    window.show()
    if dark:
        # Paint in dark mode without persisting the preference.
        window._dark = True
        window._apply_theme()
    window._navigate(0)  # New download
    window.downloads.url.setText("https://www.youtube.com/playlist?list=PL1234567890")
    if playlist:
        window.downloads.playlist.setChecked(True)
        window.downloads._on_playlist_changed(True)
    else:
        window.downloads.playlist.setChecked(False)
        window.downloads._on_playlist_changed(False)
    app.processEvents()
    QTimer.singleShot(500, lambda: (window.grab().save(out), app.quit()))
    app.exec()
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
