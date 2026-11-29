# -*- coding: utf-8 -*-
"""Nebula desktop client — PySide6, pharmacy design language.

Run with:  python desktop-py/main.py
The client drives the local Nebula server over loopback HTTP, so it needs the
server running (start NebulaServer.exe or `dotnet run` first).
"""
from __future__ import annotations

import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton, QStackedWidget,
    QStyle, QSystemTrayIcon, QVBoxLayout, QWidget,
)

import api
import theme
from pages import DownloadPage, DownloadsPage, ImagesPage, OverviewPage, SettingsPage


class TaskSignals(QObject):
    done = Signal(object, object)
    failed = Signal(object, str)


class Task(QRunnable):
    """Runs a callable off the UI thread and hands the result back safely."""

    def __init__(self, work, on_done, on_error):
        super().__init__()
        self.signals = TaskSignals()
        self._work, self._on_done, self._on_error = work, on_done, on_error
        self.signals.done.connect(lambda callback, result: callback(result))
        self.signals.failed.connect(lambda callback, message: callback(message))

    def run(self) -> None:
        try:
            result = self._work()
        except Exception as error:  # noqa: BLE001 - surfaced in the UI
            self.signals.failed.emit(self._on_error, str(error))
        else:
            self.signals.done.emit(self._on_done, result)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tanzeel — Media Downloader")
        self.resize(1180, 730)
        self.setMinimumSize(960, 640)
        self._pool = QThreadPool.globalInstance()
        self._palette = theme.LIGHT
        self._dark = False
        self._tick = 0

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_content(), 1)

        self._status = QLabel("Starting media engine…")
        self.statusBar().addWidget(self._status)

        self._timer = QTimer(self)
        # 2.5s live ticks with one progress call each, plus a full refresh every
        # 12.5s, keeps the client near 50 requests/minute: the server's limiter
        # allows 100 per 60s for loopback traffic.
        self._timer.setInterval(2500)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()
        self._navigate(0)
        QTimer.singleShot(200, self._refresh_all)

    # -- construction ---------------------------------------------------------
    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        column = QVBoxLayout(sidebar)
        column.setContentsMargins(20, 26, 16, 18)
        column.setSpacing(6)

        brand = QLabel("↓  Tanzeel")
        brand.setObjectName("Brand")
        sub = QLabel("Media Downloader")
        sub.setObjectName("BrandSub")
        section = QLabel("WORKSPACE")
        section.setObjectName("BrandSection")
        column.addWidget(brand)
        column.addWidget(sub)
        column.addSpacing(18)
        column.addWidget(section)
        column.addSpacing(6)

        self._nav_buttons: list[QPushButton] = []
        entries = [
            ("↓   New download", "New download"),
            ("≡   Downloads", "Downloads"),
            ("▧   Images", "Images"),
            ("◷   Overview", "Overview"),
            ("⚙   Settings", "Settings"),
        ]
        for index, (label, _page) in enumerate(entries):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _checked=True, i=index: self._navigate(i))
            column.addWidget(button)
            self._nav_buttons.append(button)
        column.addStretch(1)

        hint = QLabel("Ctrl+1…5  jump between pages")
        hint.setObjectName("BrandSub")
        self.sidebar_status = QLabel("●  Engine starting")
        self.sidebar_status.setObjectName("BrandSub")
        column.addWidget(hint)
        column.addWidget(self.sidebar_status)
        return sidebar

    def _build_content(self) -> QWidget:
        content = QFrame()
        content.setObjectName("Content")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.downloads = DownloadPage()
        self.downloads.queued.connect(self._on_queued)
        self.downloads.runner = self._run_async
        self.queue = DownloadsPage()
        self.images = ImagesPage()
        self.images.runner = self._run_async
        self.overview = OverviewPage()
        self.settings = SettingsPage()
        self.settings.theme_changed.connect(self._set_dark)
        for page in (self.downloads, self.queue, self.images, self.overview, self.settings):
            self.stack.addWidget(page)
        layout.addWidget(self.stack)
        return content

    # -- behaviour ------------------------------------------------------------
    def _run_async(self, work, on_done, on_error) -> None:
        task = Task(work, on_done, on_error)
        task.signals.setParent(self)
        self._pool.start(task)

    def _navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for position, button in enumerate(self._nav_buttons):
            button.setChecked(position == index)

    def _on_queued(self, job: dict) -> None:
        self._status.setText(f"Queued: {job.get('title') or job.get('url') or 'download'}")
        self.queue.refresh(force=True)
        self._navigate(1)

    def _set_dark(self, dark: bool) -> None:
        self._dark = dark
        self._palette = theme.DARK if dark else theme.LIGHT
        QApplication.instance().setStyleSheet(theme.qss(self._palette))
        for widget in (self.downloads.fast, self.downloads.playlist, self.downloads.vocals,
                       self.settings.dark, self.settings.tray):
            widget.set_palette_tokens(self._palette)
        self.queue.set_palette_tokens(self._palette)
        self.settings.license_badge.set_palette_tokens(self._palette)

    def _on_tick(self) -> None:
        self._tick += 1
        try:
            self.queue.refresh_live()
        except Exception:  # noqa: BLE001 - a live read must never break the loop
            traceback.print_exc()
        if self._tick % 5 == 0:
            self._refresh_all()

    def _refresh_all(self) -> None:
        ready = api.server_ready()
        self.sidebar_status.setText("●  Engine ready" if ready else "●  Engine starting…")
        self._status.setText("Connected to the local media engine." if ready
                             else "Waiting for the media engine to start…")
        if not ready:
            return
        self.queue.refresh()
        self.overview.refresh()
        self.settings.refresh()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.modifiers() & Qt.ControlModifier and Qt.Key_1 <= event.key() <= Qt.Key_5:
            self._navigate(event.key() - Qt.Key_1)
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().closeEvent(event)


def main() -> int:
    QApplication.setApplicationName("Tanzeel")
    application = QApplication(sys.argv)
    family = theme.resolve_family()
    font = application.font()
    font.setFamilies([family, "Segoe UI", "Tahoma"])
    font.setPointSizeF(10)
    application.setFont(font)
    application.setStyleSheet(theme.qss(theme.LIGHT, family))

    window = MainWindow()
    icon = QIcon.fromTheme("download")
    if icon.isNull():
        icon = application.style().standardIcon(QStyle.SP_ArrowDown)
    window.setWindowIcon(icon)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
