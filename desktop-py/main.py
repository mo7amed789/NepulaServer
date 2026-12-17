# -*- coding: utf-8 -*-
"""Tanzeel / NebulaServer — full PySide6 Windows desktop application."""
from __future__ import annotations

import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu,
    QPushButton, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget,
)

import api
import components
import prefs as preferences
import server_manager
import theme
from components import SidebarNav, Toast, fade_in
from pages import DownloadPage, DownloadsPage, ImagesPage, OverviewPage, SettingsPage

NAV_ITEMS = ["↓   New download", "≡   Downloads", "▧   Images", "◷   Overview"]


def _set_windows_app_id() -> None:
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Tanzeel.MediaDownloader.Desktop")
    except Exception:
        pass


def _load_window_icon() -> QIcon:
    icon_path = server_manager.find_app_icon()
    if icon_path is not None:
        icon = QIcon(str(icon_path))
        if not icon.isNull():
            return icon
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
    return QIcon(pixmap)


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
            try:
                self.signals.failed.emit(self._on_error, str(error))
            except RuntimeError:
                pass
        else:
            try:
                self.signals.done.emit(self._on_done, result)
            except RuntimeError:
                pass


class MainWindow(QMainWindow):
    def __init__(self, start_backend: bool = True):
        super().__init__()
        self.setWindowTitle("Tanzeel — Media Downloader")
        self.resize(1180, 730)
        self.setMinimumSize(860, 600)
        self._pool = QThreadPool.globalInstance()
        self._pool.setMaxThreadCount(max(6, self._pool.maxThreadCount()))
        self._palette = theme.palette("light")
        self._tick = 0
        self._quitting = False
        self._was_ready = False
        self._cookie_prompt_checked = False
        self._cookie_poll_attempts = 0
        self._last_clipboard = ""
        self._last_queued_url = ""
        self._job_states: dict[str, str] = {}

        self.prefs = preferences.Preferences()
        self._dark = bool(self.prefs.get("dark"))
        saved_accent = str(self.prefs.get("accent") or "teal")
        self._accent = saved_accent if saved_accent in theme.ACCENTS else "teal"
        saved_scale = self.prefs.get("font_scale", "normal")
        self._font_scale = saved_scale if saved_scale in theme.FONT_SCALES else "normal"
        api.set_base_url(str(self.prefs.get("server_url") or "http://127.0.0.1:5000"))

        self.server_manager = server_manager.ServerManager()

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
        # 12.5s, keeps the client near 50 requests/minute (server limit: 100/60s).
        self._timer.setInterval(2500)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

        self._startup_timer = QTimer(self)
        self._startup_timer.setInterval(650)
        self._startup_timer.timeout.connect(self._poll_startup_ready)

        self._clipboard_timer = QTimer(self)
        self._clipboard_timer.setInterval(1200)
        self._clipboard_timer.timeout.connect(self._check_clipboard)
        self._apply_clipboard_preference()

        self._cookie_poll_timer = QTimer(self)
        self._cookie_poll_timer.setInterval(2000)
        self._cookie_poll_timer.timeout.connect(self._poll_cookie_sync)

        self._navigate(0)
        self._apply_theme()

        if start_backend and self.prefs.get("auto_start_server", True):
            self._start_backend_async()
        else:
            QTimer.singleShot(150, self._refresh_all)

    # -- construction ---------------------------------------------------------
    def _build_content(self) -> QWidget:
        self.content = QFrame()
        self.content.setObjectName("Content")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        self.downloads = DownloadPage(self.prefs)
        self.downloads.queued.connect(self._on_queued)
        self.downloads.runner = self._run_async
        self.downloads.notify.connect(self._toast)
        self.downloads.navigate_requested.connect(self._navigate_to_section)
        self.downloads.google_signin_requested.connect(self._open_google_signin)

        self.queue = DownloadsPage()
        self.queue.runner = self._run_async
        self.queue.notify.connect(self._toast)
        self.queue.retry_requested.connect(self._retry_url)

        self.images = ImagesPage()
        self.images.runner = self._run_async
        self.images.notify.connect(self._toast)

        self.overview = OverviewPage(self.server_manager)
        self.overview.runner = self._run_async
        self.overview.notify.connect(self._toast)
        self.overview.restart_server_requested.connect(self._restart_backend)

        self.settings = SettingsPage(self.prefs)
        self.settings.runner = self._run_async
        self.settings.theme_changed.connect(self._set_dark)
        self.settings.accent_changed.connect(self._set_accent)
        self.settings.font_changed.connect(self._set_font_scale)
        self.settings.pref_changed.connect(self._on_preference)
        self.settings.server_url_changed.connect(self._on_server_url_changed)
        self.settings.restart_server_requested.connect(self._restart_backend)
        self.settings.google_signin_requested.connect(self._open_google_signin)
        self.settings.notify.connect(self._toast)

        for page in (self.queue, self.images, self.overview, self.settings):
            self.stack.addWidget(page)

        # New download keeps its action bar pinned under the scrolling page so the
        # "Start download" button and the item range stay visible at any size.
        downloads_view = QWidget()
        downloads_layout = QVBoxLayout(downloads_view)
        downloads_layout.setContentsMargins(0, 0, 0, 0)
        downloads_layout.setSpacing(0)
        downloads_layout.addWidget(self.downloads, 1)
        footer = QWidget()
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(28, 2, 28, 12)
        footer_layout.addWidget(self.downloads.footer)
        downloads_layout.addWidget(footer)
        self.stack.insertWidget(0, downloads_view)
        layout.addWidget(self.stack)

        self.toast = Toast(self.content)
        return self.content

    def _build_tray(self) -> None:
        self._tray_icon_image = _load_window_icon()
        self.setWindowIcon(self._tray_icon_image)
        self.tray = QSystemTrayIcon(self._tray_icon_image, self)
        menu = QMenu()
        menu.addAction("Open Tanzeel", self._show_window)
        menu.addAction("New download", lambda: (self._show_window(), self._navigate(0)))
        menu.addAction("Open downloads", self._open_downloads)
        menu.addAction("Sign in with Google (YouTube cookies)", self._open_google_signin)
        menu.addSeparator()
        self._tray_clipboard_action = menu.addAction("Auto-download copied links")
        self._tray_clipboard_action.setCheckable(True)
        self._tray_clipboard_action.setChecked(bool(self.prefs.get("clipboard_auto_download")))
        self._tray_clipboard_action.toggled.connect(self._on_tray_clipboard_toggled)
        menu.addAction("Restart media engine", self._restart_backend)
        menu.addSeparator()
        menu.addAction("Quit", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Tanzeel — Media Downloader")
        self.tray.activated.connect(
            lambda reason: self._show_window() if reason == QSystemTrayIcon.DoubleClick else None
        )
        self.tray.show()

    # -- backend lifecycle ----------------------------------------------------
    def _start_backend_async(self) -> None:
        self.nav.set_status("●  Starting engine…")
        self.statusBar().showMessage("Launching local NebulaServer…")

        def work():
            return self.server_manager.ensure_started(api.get_base_url())

        def on_done(ok: bool) -> None:
            if ok:
                self._startup_timer.start()
                self._poll_startup_ready()
            else:
                msg = self.server_manager.last_error or "Could not start local NebulaServer."
                self.nav.set_status("●  Engine offline")
                self.statusBar().showMessage(msg)

        self._run_async(work, on_done, lambda err: self._toast(err, "danger"))

    def _poll_startup_ready(self) -> None:
        if self._quitting:
            self._startup_timer.stop()
            return
        if api.server_ready():
            self._startup_timer.stop()
            self._refresh_all()

    def _restart_backend(self) -> None:
        self._toast("Restarting local media engine…", "info")
        self._was_ready = False
        self.nav.set_status("●  Restarting engine…")

        def work():
            return self.server_manager.restart(api.get_base_url())

        def on_done(ok: bool) -> None:
            if ok:
                self._startup_timer.start()
            else:
                self._toast(self.server_manager.last_error or "Restart failed.", "danger")

        self._run_async(work, on_done, lambda err: self._toast(err, "danger"))

    def _on_server_url_changed(self, url: str) -> None:
        normalized = api.set_base_url(url)
        self.prefs["server_url"] = normalized
        self.prefs.save()
        self.settings.server_url.setText(normalized)
        self._was_ready = False
        self._toast(f"Connecting to {normalized}…", "info")
        if self.prefs.get("auto_start_server", True):
            self._start_backend_async()
        else:
            self._refresh_all()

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

    def _navigate_to_section(self, page_index: int, sub_tab: int) -> None:
        self._navigate(page_index)
        if page_index == 4:
            self.settings.show_section(sub_tab)

    def _toast(self, message: str, kind: str = "info") -> None:
        self.toast.show_message(message, kind)
        self.statusBar().showMessage(message, 4000)

    def _on_queued(self, job: dict) -> None:
        self._toast(f"Queued: {job.get('title') or job.get('url') or 'download'}", "success")
        self.queue.refresh(force=True)
        self._navigate(1)

    def _retry_url(self, url: str) -> None:
        self.downloads.url.setText(url)
        self._navigate(0)
        self._toast("Loaded link into New download.", "info")

    def _on_tray_clipboard_toggled(self, checked: bool) -> None:
        self.settings.clipboard.setChecked(checked)
        self._on_preference("clipboard_auto_download", checked)

    def _on_preference(self, key: str, value) -> None:
        self.prefs[key] = value
        if key == "start_with_windows":
            if not preferences.set_startup(bool(value)):
                self._toast("Windows startup could not be updated.", "danger")
                self.prefs[key] = preferences.startup_enabled()
        if key == "clipboard_auto_download":
            if hasattr(self, "_tray_clipboard_action"):
                self._tray_clipboard_action.blockSignals(True)
                self._tray_clipboard_action.setChecked(bool(value))
                self._tray_clipboard_action.blockSignals(False)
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

    def _set_accent(self, accent: str) -> None:
        self._accent = accent if accent in theme.ACCENTS else "teal"
        self.prefs["accent"] = self._accent
        self.prefs.save()
        self._apply_theme()

    def _set_font_scale(self, scale: str) -> None:
        self._font_scale = scale if scale in theme.FONT_SCALES else "normal"
        self.prefs["font_scale"] = self._font_scale
        self.prefs.save()
        self._apply_theme()

    def _apply_theme(self) -> None:
        self._palette = theme.palette("dark" if self._dark else "light", self._accent)
        application = QApplication.instance()
        font = application.font()
        family = theme.resolve_family()
        font_offset = theme.FONT_SCALES.get(self._font_scale, 0)
        font.setFamilies(theme.font_fallbacks(family))
        font.setPointSizeF(10 + font_offset)
        application.setFont(font)
        application.setStyleSheet(theme.qss(self._palette, family, font_offset=font_offset))
        self.nav.set_palette_tokens(self._palette)
        self.toast.set_palette_tokens(self._palette)
        self.queue.set_palette_tokens(self._palette)
        self.overview.set_palette_tokens(self._palette)
        self.settings.set_palette_tokens(self._palette)
        for widget in (
            self.downloads.fast,
            self.downloads.playlist,
            self.downloads.vocals,
            self.downloads.advanced_toggle,
            self.downloads.data_saver,
        ):
            widget.set_palette_tokens(self._palette)

    def _on_tick(self) -> None:
        self._tick += 1
        try:
            self.queue.refresh_live()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        if self._tick % 5 == 0:
            self._refresh_all()

    def _refresh_all(self) -> None:
        ready = api.server_ready()
        self.nav.set_status("●  Engine ready" if ready else "●  Engine starting…")
        if ready and not self._was_ready:
            self.statusBar().showMessage("Connected to the local media engine.")
        elif not ready:
            self.statusBar().showMessage("Waiting for the media engine to start…")
        self._was_ready = ready
        if not ready:
            return
        self.queue.refresh()
        self.overview.refresh()
        self.settings.refresh()
        self._notify_finished_jobs()
        self._check_cookies_on_ready()

    def _check_cookies_on_ready(self) -> None:
        if self._cookie_prompt_checked:
            return
        self._cookie_prompt_checked = True

        def work():
            return api.cookie_status()

        def on_done(cookies: dict) -> None:
            logged_in = bool(cookies and cookies.get("exists") and cookies.get("isLoggedIn"))
            self.downloads.set_cookie_authenticated(logged_in)
            if (
                not logged_in
                and self.isVisible()
                and self.prefs.get("prompt_google_signin", True)
            ):
                self._prompt_google_signin_dialog()

        self._run_async(work, on_done, lambda _err: None)

    def _prompt_google_signin_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Sign in with Google — YouTube Cookies")
        dlg.setModal(True)
        dlg.resize(480, 230)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Connect your Google account for YouTube")
        title.setObjectName("CardTitle")
        layout.addWidget(title)

        body = QLabel(
            "YouTube blocks unauthenticated downloads on most machines with a bot check.\n"
            "Sign in with Google once so Tanzeel can sync cookies automatically."
        )
        body.setObjectName("Muted")
        body.setWordWrap(True)
        layout.addWidget(body)

        dont_ask = QCheckBox("Don't ask again on startup")
        layout.addWidget(dont_ask)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        signin_btn = QPushButton("Sign in with Google")
        signin_btn.setObjectName("Primary")
        import_btn = QPushButton("Import cookies.txt…")
        later_btn = QPushButton("Later")
        btn_row.addWidget(signin_btn)
        btn_row.addWidget(import_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(later_btn)
        layout.addLayout(btn_row)

        choice = {"action": "later"}
        signin_btn.clicked.connect(lambda: (choice.update(action="signin"), dlg.accept()))
        import_btn.clicked.connect(lambda: (choice.update(action="import"), dlg.accept()))
        later_btn.clicked.connect(dlg.reject)

        dlg.exec()
        if dont_ask.isChecked():
            self.prefs["prompt_google_signin"] = False
            self.settings.prompt_signin_switch.setChecked(False)
            self.prefs.save()

        if choice["action"] == "signin":
            self._open_google_signin()
        elif choice["action"] == "import":
            self.settings._import_cookies()
            self._refresh_cookie_banner()

    def _open_google_signin(self) -> None:
        self._toast("Opening Google sign-in window…", "info")

        def work():
            return api.request_cookie_sync()

        def on_done(res: dict) -> None:
            msg = (res or {}).get("message") or "Sign in to Google in the opened window."
            self._toast(msg, "info")
            self._cookie_poll_attempts = 0
            self._cookie_poll_timer.start()

        self._run_async(work, on_done, lambda err: self._toast(err, "danger"))

    def _poll_cookie_sync(self) -> None:
        self._cookie_poll_attempts += 1
        if self._quitting or self._cookie_poll_attempts > 90:
            self._cookie_poll_timer.stop()
            return

        def on_done(cookies: dict) -> None:
            logged_in = bool(cookies and cookies.get("exists") and cookies.get("isLoggedIn"))
            if logged_in:
                self._cookie_poll_timer.stop()
                self.downloads.set_cookie_authenticated(True)
                self.settings.refresh()
                self._toast("YouTube cookies synced! Downloads are unlocked.", "success")
                self.tray.showMessage(
                    "Tanzeel",
                    "YouTube cookies synced! Downloads are unlocked.",
                    QSystemTrayIcon.Information,
                    4000,
                )

        self._run_async(api.cookie_status, on_done, lambda _err: None)

    def _refresh_cookie_banner(self) -> None:
        def on_done(cookies: dict) -> None:
            logged_in = bool(cookies and cookies.get("exists") and cookies.get("isLoggedIn"))
            self.downloads.set_cookie_authenticated(logged_in)

        self._run_async(api.cookie_status, on_done, lambda _err: None)

    def _notify_finished_jobs(self) -> None:
        """Raise a tray balloon when a download stops running."""
        if not self.prefs.get("notify_on_completion"):
            self._job_states = {
                row.get("id"): (row.get("status") or "").upper() for row in self.queue._rows
            }
            return
        for row in self.queue._rows:
            job_id = row.get("id")
            state = (row.get("status") or "").upper()
            previous = self._job_states.get(job_id)
            if previous and previous != state and state in ("COMPLETED", "FAILED"):
                title = row.get("title") or row.get("url") or job_id
                self.tray.showMessage(
                    "Tanzeel",
                    f"{title} — {state.title()}",
                    QSystemTrayIcon.Information,
                    4000,
                )
            self._job_states[job_id] = state

    def _open_downloads(self) -> None:
        folder = self.downloads._downloads_path()
        try:
            os.makedirs(folder, exist_ok=True)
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
        self._timer.stop()
        self._startup_timer.stop()
        self._clipboard_timer.stop()
        self._cookie_poll_timer.stop()
        self.prefs.save()
        self.server_manager.stop()
        self.tray.hide()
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
            self.tray.showMessage(
                "Tanzeel is still running",
                "Downloads continue in the background. Open it from the tray icon.",
                QSystemTrayIcon.Information,
                3000,
            )
            return
        self._timer.stop()
        self._startup_timer.stop()
        self._clipboard_timer.stop()
        self._cookie_poll_timer.stop()
        self.prefs.save()
        self.server_manager.stop()
        super().closeEvent(event)


def main() -> int:
    _set_windows_app_id()
    QApplication.setApplicationName("Tanzeel")
    application = QApplication(sys.argv)
    application.setQuitOnLastWindowClosed(False)
    application.setWindowIcon(_load_window_icon())

    family = theme.resolve_family()
    font = application.font()
    font.setFamilies(theme.font_fallbacks(family))
    font.setPointSizeF(10)
    application.setFont(font)
    application.setStyleSheet(theme.qss(theme.palette("light"), family))

    start_background = any(
        arg.lower() in ("--background", "--minimized", "--silent")
        for arg in sys.argv[1:]
    )
    window = MainWindow()
    if not start_background:
        window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
