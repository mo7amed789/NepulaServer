# -*- coding: utf-8 -*-
"""Smoke-test the desktop client: build every page offline and grab a PNG each.

Usage:  python tools/smoke_pages.py [outdir]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import main as app_main  # noqa: E402

NAMES = ["new-download", "downloads", "images", "overview", "settings"]


def run() -> int:
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(outdir, exist_ok=True)
    app = QApplication(sys.argv)
    window = app_main.MainWindow()
    window.resize(1180, 730)
    window.show()
    failures: list[str] = []

    def step(index: int = 0) -> None:
        if index >= len(NAMES):
            app.quit()
            return
        try:
            window._navigate(index)
            app.processEvents()
            path = os.path.join(outdir, f"smoke-{NAMES[index]}.png")
            window.grab().save(path)
            print("ok", NAMES[index], path)
        except Exception as error:  # noqa: BLE001 - report, keep going
            failures.append(f"{NAMES[index]}: {error}")
            print("FAIL", NAMES[index], error)
        # The page fade takes 180 ms; wait well past it before the next grab.
        QTimer.singleShot(1500, lambda: step(index + 1))

    QTimer.singleShot(400, step)
    app.exec()
    if failures:
        print("failures:", *failures, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
