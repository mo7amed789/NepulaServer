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
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QMainWindow, QMenu, QStackedWidget, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

import api
import components
import prefs as preferences
import theme
from components import SidebarNav, Toast, fade_in
from pages import DownloadPage, DownloadsPage, ImagesPage, OverviewPage, SettingsPage

NAV_ITEMS = ["↓   New download", "≡   Downloads", "▧   Images", "◷   Overview"]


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
        self.setMinimumSize(860, 600)
        self._pool = QThreadPool.globalInstance()
        self._dark = False
        self._font_scale = "normal"
        self._palette = theme.palette("light")
        self._tick = 0
        self._quitting = False
        self._last_clipboard = ""
        self._last_queued_url = ""
        self._job_states: dict[str, str] = {}
        self.prefs = preferences.Preferences()
        self._dark = bool(self.prefs.get("dark"))

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.nav = SidebarNav(NAV_ITEMS, ["⚙   Settings"])
        self.nav.setFixedWidth(components.NAV_FULL_WIDTH)
        self.nav.changed.connect(self._navigate)
        layout.addWidget(self.nav)
        layout.addWidget(self._build_content(), 1)

        self.statusBar().showMessage("Starting media engine…")
        self._build_tray()

        self._timer = QTimer(self)
        # 2.5s live ticks with one progress call each, plus a full refresh every
        # 12.5s, keeps the client near 50 requests/minute: the server's limiter
        # allows 100 per 60s for loopback traffic.
        self._timer.setInterval(2500)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        self._clipboard_timer = QTimer(self)
        self._clipboard_timer.setInterval(1200)
        self._clipboard_timer.timeout.connect(self._check_clipboard)
        self._apply_clipboard_preference()

        self._navigate(0)
        self._apply_theme()
        QTimer.singleShot(200, self._refresh_all)

    # -- construction ---------------------------------------------------------
    def _build_content(self) -> QWidget:
        self.content = QFrame()
        self.content.setObjectName("Content")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.downloads = DownloadPage()
        self.downloads.queued.connect(self._on_queued)
        self.downloads.runner = self._run_async
        self.downloads.notify.connect(self._toast)
        self.queue = DownloadsPage()
        self.queue.notify.connect(self._toast)
        self.images = ImagesPage()
        self.images.runner = self._run_async
        self.images.notify.connect(self._toast)
        self.overview = OverviewPage()
        self.settings = SettingsPage(self.prefs)
        self.settings.runner = self._run_async
        self.settings.theme_changed.connect(self._set_dark)
        self.settings.font_changed.connect(self._set_font_scale)
        self.settings.pref_changed.connect(self._on_preference)
        self.settings.notify.connect(self._toast)
        for page in (self.downloads, self.queue, self.images, self.overview, self.settings):
            self.stack.addWidget(page)
        layout.addWidget(self.stack)

        self.toast = Toast(self.content)
        return self.content

    def _build_tray(self) -> None:
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(theme.palette("light")["accent"]))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(4, 4, 56, 56, 14, 14)
        painter.setPen(QColor("#FFFFFF"))
        font = painter.font()
        font.setPointSize(26)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignCenter, "↓")
        painter.end()

        self._tray_icon_image = QIcon(pixmap)
        self.setWindowIcon(self._tray_icon_image)
        self.tray = QSystemTrayIcon(self._tray_icon_image, self)
        menu = QMenu()
        menu.addAction("Open Tanzeel", self._show_window)
        menu.addAction("Open downloads", lambda: self._open_downloads())
        menu.addSeparator()
        menu.addAction("Quit", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Tanzeel — Media Downloader")
        self.tray.activated.connect(
            lambda reason: self._show_window() if reason == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    # -- behaviour ------------------------------------------------------------
    def _run_async(self, work, on_done, on_error) -> None:
        task = Task(work, on_done, on_error)
        task.signals.setParent(self)
        self._pool.start(task)

    def _navigate(self, index: int) -> None:
        changed = self.stack.currentIndex() != index
        self.stack.setCurrentIndex(index)
        self.nav.set_index(index, animate=self.isVisible())
        if changed:
            fade_in(self.stack.currentWidget())

    def _toast(self, message: str, kind: str = "info") -> None:
        self.toast.show_message(message, kind)
        self.statusBar().showMessage(message, 4000)

    def _on_queued(self, job: dict) -> None:
        self._toast(f"Queued: {job.get('title') or job.get('url') or 'download'}", "success")
        self.queue.refresh(force=True)
        self._navigate(1)

    def _on_preference(self, key: str, value: bool) -> None:
        self.prefs[key] = value
        if key == "start_with_windows":
            if not preferences.set_startup(value):
                self._toast("Windows startup could not be updated.", "danger")
                self.prefs[key] = preferences.startup_enabled()
        if key == "clipboard_auto_download":
            self._apply_clipboard_preference()
        self.prefs.save()

    def _apply_clipboard_preference(self) -> None:
        if self.prefs.get("clipboard_auto_download"):
            self._last_clipboard = QApplication.clipboard().text().strip()
            self._clipboard_timer.start()
        else:
            self._clipboard_timer.stop()

    def _check_clipboard(self) -> None:
        if self._quitting or not self.prefs.get("clipboard_auto_download"):
            return
        text = QApplication.clipboard().text().strip()
        if not text or text == self._last_clipboard:
            return
        self._last_clipboard = text
        if not (text.startswith("http://") or text.startswith("https://")):
            return
        # Copying the same link twice must not raise a duplicate warning each time.
        if text == self._last_queued_url:
            return
        try:
            job = api.create_job(Url=text)
        except api.ApiError as error:
            self._last_queued_url = text
            self._toast(f"Clipboard download skipped: {error}", "warning")
            return
        self._last_queued_url = text
        self._toast(f"Clipboard download queued: {job.get('title') or text}", "success")
        self.queue.refresh(force=True)

    def _set_dark(self, dark: bool) -> None:
        self._dark = dark
        self.prefs["dark"] = dark
        self.prefs.save()
        self._apply_theme()

    def _set_font_scale(self, scale: str) -> None:
        self._font_scale = scale if scale in theme.FONT_SCALES else "normal"
        self._apply_theme()

    def _apply_theme(self) -> None:
        self._palette = theme.palette("dark" if self._dark else "light")
        application = QApplication.instance()
        font = application.font()
        family = theme.resolve_family()
        font.setFamilies([family, "Segoe UI", "Tahoma"])
        font.setPointSizeF(10 + theme.FONT_SCALES.get(self._font_scale, 0))
        application.setFont(font)
        application.setStyleSheet(theme.qss(self._palette))
        self.nav.set_palette_tokens(self._palette)
        self.toast.set_palette_tokens(self._palette)
        self.queue.set_palette_tokens(self._palette)
        self.settings.set_palette_tokens(self._palette)
        for widget in (self.downloads.fast, self.downloads.playlist, self.downloads.vocals):
            widget.set_palette_tokens(self._palette)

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
        self.nav.set_status("●  Engine ready" if ready else "●  Engine starting…")
        self.statusBar().showMessage("Connected to the local media engine." if ready
                                     else "Waiting for the media engine to start…")
        if not ready:
            return
        self.queue.refresh()
        self.overview.refresh()
        self.settings.refresh()
        self._notify_finished_jobs()

    def _notify_finished_jobs(self) -> None:
        """Raise a tray balloon when a download stops running."""
        if not self.prefs.get("notify_on_completion"):
            self._job_states = {row.get("id"): (row.get("status") or "").upper()
                                for row in self.queue._rows}
            return
        for row in self.queue._rows:
            job_id = row.get("id")
            state = (row.get("status") or "").upper()
            previous = self._job_states.get(job_id)
            if previous and previous != state and state in ("COMPLETED", "FAILED"):
                title = row.get("title") or row.get("url") or job_id
                self.tray.showMessage("Tanzeel", f"{title} — {state.title()}",
                                      QSystemTrayIcon.Information, 4000)
            self._job_states[job_id] = state

    def _open_downloads(self) -> None:
        folder = self.settings.folder_label.text()
        try:
            os.startfile(folder)  # noqa: S606
        except OSError:
            pass

    def _show_window(self) -> None:
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.activateWindow()
        self.raise_()

    def _quit(self) -> None:
        self._quitting = True
        self.close()
        QApplication.instance().quit()

    # -- window ---------------------------------------------------------------
    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        collapsed = self.width() < components.NAV_COLLAPSE_WIDTH
        self.nav.set_collapsed(collapsed)
        self.nav.setFixedWidth(components.NAV_RAIL_WIDTH if collapsed else components.NAV_FULL_WIDTH)
        if getattr(self, "toast", None) and self.toast.isVisible():
            self.toast.move(max(12, (self.content.width() - self.toast.width()) // 2), 16)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.modifiers() & Qt.ControlModifier and Qt.Key_1 <= event.key() <= Qt.Key_5:
            self._navigate(event.key() - Qt.Key_1)
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._quitting and self.prefs.get("close_to_tray"):
            event.ignore()
            self.hide()
            self.tray.showMessage("Tanzeel is still running",
                                  "Downloads continue in the background. Open it from the tray icon.",
                                  QSystemTrayIcon.Information, 3000)
            return
        self._timer.stop()
        self._clipboard_timer.stop()
        self.prefs.save()
        super().closeEvent(event)


def main() -> int:
    QApplication.setApplicationName("Tanzeel")
    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    family = theme.resolve_family()
    font = application.font()
    font.setFamilies([family, "Segoe UI", "Tahoma"])
    font.setPointSizeF(10)
    application.setFont(font)
    application.setStyleSheet(theme.qss(theme.palette("light")))

    window = MainWindow()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
