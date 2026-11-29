# -*- coding: utf-8 -*-
"""All five desktop pages for Tanzeel (PySide6 Windows app)."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import webbrowser

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import api
import theme
from components import SegmentedTabs
from widgets import Badge, Card, ProgressBarDelegate, StatCard, StatusPillDelegate, Switch, row

FORMATS = ["mp4", "mp3"]
QUALITIES = ["best", "2160", "1440", "1080", "720", "480", "360"]
BITRATES = ["320", "256", "192", "128", "96", "64"]


def _open_path(path: str) -> None:
    if not path:
        return
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", path])


def _fmt_bytes(value: float | int | None) -> str:
    if not value or value < 0:
        return "—"
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return "—"


def _fmt_speed(value: float | int | None) -> str:
    if not value or value < 0:
        return "—"
    return _fmt_bytes(value) + "/s"


def _fmt_eta(seconds: float | int | None) -> str:
    if seconds is None or seconds < 0:
        return "—"
    seconds = int(seconds)
    if seconds >= 3600:
        return f"{seconds // 3600}h {seconds % 3600 // 60}m"
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds}s"


def _unique_target_path(directory: str, filename: str) -> str:
    base, ext = os.path.splitext(filename or "image.bin")
    candidate = os.path.join(directory, f"{base}{ext}")
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(directory, f"{base}_{counter}{ext}")
        counter += 1
    return candidate


class Page(QScrollArea):
    """Scrollable page shell with a heading and card stack."""

    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        self.setWidget(holder)
        self.layout_ = QVBoxLayout(holder)
        self.layout_.setContentsMargins(28, 12, 28, 10)
        self.layout_.setSpacing(9)
        breadcrumb = QLabel("Workspace / " + title)
        breadcrumb.setObjectName("Breadcrumb")
        heading = QLabel(title)
        heading.setObjectName("PageTitle")
        sub = QLabel(subtitle)
        sub.setObjectName("PageSubtitle")
        sub.setWordWrap(True)
        self.layout_.addWidget(breadcrumb)
        self.layout_.addWidget(heading)
        self.layout_.addWidget(sub)
        self.layout_.addSpacing(2)

    def add(self, widget: QWidget) -> QWidget:
        self.layout_.addWidget(widget)
        return widget

    def add_layout(self, layout) -> None:
        self.layout_.addLayout(layout)

    def finish(self) -> None:
        self.layout_.addStretch(1)


class DownloadPage(Page):
    queued = Signal(dict)
    notify = Signal(str, str)
    navigate_requested = Signal(int, int)  # (page_index, sub_tab_index)
    google_signin_requested = Signal()

    def __init__(self, preferences: dict | None = None, parent: QWidget | None = None):
        super().__init__("New download", "Save video and audio to your computer.", parent)
        self.runner = None
        self._prefs = preferences if preferences is not None else {}
        self._preview_meta: dict = {}
        self._preview_seq = 0
        self._cookie_banner_dismissed = False
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(650)
        self._preview_timer.timeout.connect(self._load_preview)

        self.cookie_banner = Card("Sign in with Google for YouTube cookies")
        cookie_msg = QLabel(
            "YouTube blocks unauthenticated downloads on most machines. Sign in once with Google to sync cookies automatically."
        )
        cookie_msg.setObjectName("Muted")
        cookie_msg.setWordWrap(True)
        self.cookie_banner.add(cookie_msg)
        signin_btn = QPushButton("Sign in with Google")
        signin_btn.setObjectName("Primary")
        signin_btn.clicked.connect(self.google_signin_requested.emit)
        dismiss_btn = QPushButton("Later")
        dismiss_btn.clicked.connect(self._dismiss_cookie_banner)
        self.cookie_banner.add_layout(row(signin_btn, dismiss_btn, 1))
        self.cookie_banner.setVisible(False)
        self.add(self.cookie_banner)

        source = Card("Add your link")
        self.url = QLineEdit()
        self.url.setPlaceholderText("Paste a video, audio, or playlist link…")
        self.url.setClearButtonEnabled(True)
        self.url.textChanged.connect(self._on_url_changed)
        source.add(self.url)

        paste = QPushButton("Paste link")
        paste.clicked.connect(self._paste)
        info = QPushButton("Get media info")
        info.clicked.connect(self._load_preview)
        source.add_layout(row(paste, info, 1))

        self.thumbnail = QLabel("Media preview")
        self.thumbnail.setFixedSize(168, 94)
        self.thumbnail.setAlignment(Qt.AlignCenter)
        self.thumbnail.setObjectName("Muted")
        self.preview_title = QLabel("Paste a link to load its title and thumbnail.")
        self.preview_title.setWordWrap(True)
        self.preview_title.setObjectName("Muted")
        self.preview_meta_label = QLabel("")
        self.preview_meta_label.setWordWrap(True)
        self.preview_meta_label.setObjectName("Muted")
        preview_box = QHBoxLayout()
        preview_box.setSpacing(14)
        preview_box.addWidget(self.thumbnail)
        meta_box = QVBoxLayout()
        meta_box.setSpacing(6)
        meta_box.addWidget(self.preview_title)
        meta_box.addWidget(self.preview_meta_label)
        meta_box.addStretch(1)
        preview_box.addLayout(meta_box, 1)
        source.add_layout(preview_box)
        self.add(source)

        options = Card("Options")
        self.format = QComboBox()
        self.format.addItems(FORMATS)
        if self._prefs.get("default_format") in FORMATS:
            self.format.setCurrentText(self._prefs["default_format"])
        self.quality = QComboBox()
        self.quality.addItems(QUALITIES)
        if self._prefs.get("default_quality") in QUALITIES:
            self.quality.setCurrentText(self._prefs["default_quality"])
        self.bitrate = QComboBox()
        self.bitrate.addItems(BITRATES)
        if self._prefs.get("default_audio_bitrate") in BITRATES:
            self.bitrate.setCurrentText(self._prefs["default_audio_bitrate"])
        # Captions sit above equal-width controls (Apple form style) instead of
        # three full-width label rows, which keeps the card above the fold.
        options.add_layout(row(
            self._field("Format", self.format),
            self._field("Video quality", self.quality),
            self._field("Audio bitrate (kbps)", self.bitrate),
            1))

        self.fast = Switch("Fast processing")
        self.fast.setChecked(True)
        self.playlist = Switch("Download playlist")
        self.vocals = Switch("Extract vocals")
        options.add_layout(row(self.fast, self.playlist, self.vocals, 1))

        # Download range: the first and last playlist item to fetch. Kept
        # visible in the card (the old row was easy to miss) and enabled by the
        # playlist switch; playlist links turn it on automatically.
        self.range_label = QLabel("Download items")
        self.range_label.setObjectName("FieldCaption")
        self.first_item = QSpinBox()
        self.first_item.setRange(1, 100000)
        self.first_item.setValue(1)
        self.first_item.setFixedWidth(104)
        self.first_item.setPrefix("from  ")
        self.last_item = QSpinBox()
        self.last_item.setRange(0, 100000)
        self.last_item.setValue(0)
        self.last_item.setFixedWidth(104)
        self.last_item.setSpecialValueText("to  all")
        self.range_hint = QLabel("Turn on “Download playlist” to download only a part of a playlist.")
        self.range_hint.setObjectName("Muted")
        self.range_hint.setWordWrap(True)
        options.add_layout(row(self.range_label, self.first_item, self.last_item, self.range_hint, 1))
        self.first_item.setEnabled(False)
        self.last_item.setEnabled(False)
        self.playlist.checkedChanged = self._on_playlist_changed

        self.advanced_toggle = Switch("Advanced options (trim, speed limit, proxy)")
        self.advanced_toggle.checkedChanged = self._on_advanced_changed
        open_downloads = QPushButton("Open downloads", clicked=lambda: _open_path(self._downloads_path()))
        options.add_layout(row(self.advanced_toggle, open_downloads, 1))

        self.advanced_panel = QWidget()
        advanced = QVBoxLayout(self.advanced_panel)
        advanced.setContentsMargins(0, 0, 0, 0)
        advanced.setSpacing(8)
        self.clip_start = QLineEdit()
        self.clip_start.setPlaceholderText("Clip start, e.g. 00:30")
        self.clip_end = QLineEdit()
        self.clip_end.setPlaceholderText("Clip end, e.g. 02:00")
        advanced.addLayout(row(self.clip_start, self.clip_end, 1))
        self.speed_limit = QSpinBox()
        self.speed_limit.setRange(0, 1000000)
        self.speed_limit.setSingleStep(500)
        self.speed_limit.setSpecialValueText("unlimited")
        self.speed_limit.setSuffix(" KB/s")
        advanced.addLayout(row(QLabel("Speed limit"), self.speed_limit, 1))
        self.proxy = QLineEdit()
        self.proxy.setPlaceholderText("Optional proxy URL, e.g. http://user:pass@host:8080")
        advanced.addWidget(self.proxy)
        self.data_saver = Switch("Data saver (lower quality, smaller files)")
        self.data_saver.checkedChanged = lambda _: self._sync_summary()
        advanced.addWidget(self.data_saver)
        self.advanced_panel.setVisible(False)
        options.add(self.advanced_panel)
        self.add(options)

        summary = Card()
        self.summary_format = QLabel("Format  mp4")
        self.summary_quality = QLabel("Quality  best")
        self.summary_mode = QLabel("Mode  Single item · Fast processing")
        for label in (self.summary_format, self.summary_quality, self.summary_mode):
            label.setObjectName("Muted")
        self.start_button = QPushButton("Start download")
        self.start_button.setObjectName("Primary")
        self.start_button.clicked.connect(lambda: self._submit(False))
        self.queue_button = QPushButton("Add to queue")
        self.queue_button.clicked.connect(lambda: self._submit(True))
        summary.add_layout(row(self.summary_format, self.summary_quality, self.summary_mode,
                               self.start_button, self.queue_button, 1))
        # Pinned under the page by main.py, so "Start download" never hides below
        # the fold the way it used to.
        self.footer = summary

        for signal in (
            self.format.currentTextChanged,
            self.quality.currentTextChanged,
            self.bitrate.currentTextChanged,
        ):
            signal.connect(self._sync_summary)
        self.fast.checkedChanged = lambda _: self._sync_summary()
        self.vocals.checkedChanged = lambda _: self._sync_summary()
        self._sync_summary()
        self.finish()

    # -- helpers --------------------------------------------------------------
    def _dismiss_cookie_banner(self) -> None:
        self._cookie_banner_dismissed = True
        self.cookie_banner.setVisible(False)

    def set_cookie_authenticated(self, authenticated: bool) -> None:
        if authenticated:
            self.cookie_banner.setVisible(False)
        elif not self._cookie_banner_dismissed:
            self.cookie_banner.setVisible(True)

    def _downloads_path(self) -> str:
        try:
            dash = api.dashboard()
            folder = (dash.get("storage") or {}).get("downloadsFolder")
            if folder:
                return folder
        except api.ApiError:
            pass
        return os.path.join(os.environ.get("ProgramData", "C:\\ProgramData"), "Tanzeel", "Downloads")

    @staticmethod
    def _field(text: str, widget: QWidget) -> QVBoxLayout:
        """Apple-style form field: a small caption above the control."""
        caption = QLabel(text)
        caption.setObjectName("FieldCaption")
        widget.setMinimumWidth(120)
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(caption)
        box.addWidget(widget)
        return box

    def _sync_summary(self) -> None:
        audio = self.format.currentText() == "mp3"
        self.quality.setEnabled(not audio)
        self.bitrate.setEnabled(audio)
        self.summary_format.setText("Format  " + self.format.currentText())
        self.summary_quality.setText(
            ("Bitrate  " if audio else "Quality  ")
            + (self.bitrate.currentText() + " kbps" if audio else self.quality.currentText())
        )
        modes = ["Playlist" if self.playlist.isChecked() else "Single item"]
        if self.fast.isChecked():
            modes.append("Fast processing")
        if self.vocals.isChecked():
            modes.append("Extract vocals")
        if self.data_saver.isChecked():
            modes.append("Data saver")
        self.summary_mode.setText("Mode  " + " · ".join(modes))

    def _on_playlist_changed(self, checked: bool) -> None:
        self.first_item.setEnabled(checked)
        self.last_item.setEnabled(checked)
        self.range_hint.setText(
            "Only the items between “from” and “to” are downloaded." if checked
            else "Turn on “Download playlist” to download only a part of a playlist.")
        self._sync_summary()

    def _on_advanced_changed(self, checked: bool) -> None:
        self.advanced_panel.setVisible(checked)

    @staticmethod
    def _looks_like_playlist(url: str) -> bool:
        lowered = url.lower()
        return any(token in lowered for token in
                   ("list=", "/playlist", "/sets/", "/albums/", "/@"))

    def _on_url_changed(self) -> None:
        self._preview_timer.stop()
        text = self.url.text().strip()
        if text and not self.playlist.isChecked() and self._looks_like_playlist(text):
            self.playlist.setChecked(True)
            self._on_playlist_changed(True)
        if text:
            self._preview_timer.start()
        else:
            self.preview_title.setText("Paste a link to load its title and thumbnail.")
            self.preview_meta_label.setText("")
            self.thumbnail.setPixmap(QPixmap())
            self.thumbnail.setText("Media preview")

    def _paste(self) -> None:
        text = QApplication.clipboard().text().strip()
        if text:
            self.url.setText(text)

    def _load_preview(self) -> None:
        url = self.url.text().strip()
        if not url:
            return
        self._preview_seq += 1
        seq = self._preview_seq
        proxy = self.proxy.text().strip() or None
        if self.runner:
            self.preview_title.setText("Loading link information…")
            self.preview_meta_label.setText("")

            def work():
                data = api.preview(url, proxy=proxy)
                thumb_url = (data or {}).get("thumbnailUrl")
                thumb_bytes = api.thumbnail(thumb_url, proxy=proxy) if thumb_url else None
                return data, thumb_bytes

            self.runner(
                work,
                lambda result: self._apply_preview(seq, result[0], result[1]),
                lambda message: self.preview_title.setText(message) if seq == self._preview_seq else None,
            )
            return
        try:
            data = api.preview(url, proxy=proxy)
            thumb_url = (data or {}).get("thumbnailUrl")
            thumb_bytes = api.thumbnail(thumb_url, proxy=proxy) if thumb_url else None
        except api.ApiError as error:
            self.preview_title.setText(str(error))
            return
        self._apply_preview(seq, data, thumb_bytes)

    def _apply_preview(self, seq: int, data: dict, thumb_bytes: bytes | None) -> None:
        if seq != self._preview_seq or not data:
            return
        self._preview_meta = data
        title = data.get("title") or "No title returned for this link."
        self.preview_title.setText(title)

        avail = data.get("availableQualities") or []
        if avail:
            current = self.quality.currentText()
            merged = ["best"] + [str(q) for q in avail if str(q) != "best"]
            for q in QUALITIES:
                if q not in merged:
                    merged.append(q)
            self.quality.blockSignals(True)
            self.quality.clear()
            self.quality.addItems(merged)
            if current in merged:
                self.quality.setCurrentText(current)
            self.quality.blockSignals(False)
            self.preview_meta_label.setText("Detected qualities: " + ", ".join(str(q) for q in avail[:8]))
        else:
            self.preview_meta_label.setText("")

        if thumb_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(thumb_bytes):
                self.thumbnail.setPixmap(
                    pixmap.scaled(self.thumbnail.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                self.thumbnail.setText("")
                return
        self.thumbnail.setPixmap(QPixmap())
        self.thumbnail.setText("No preview image")

    def _build_options(self, url: str, allow_duplicate: bool = False) -> dict:
        return {
            "Url": url,
            "Format": self.format.currentText(),
            "Quality": self.quality.currentText(),
            "AudioQuality": self.bitrate.currentText(),
            "FastMode": self.fast.isChecked(),
            "IsPlaylist": self.playlist.isChecked(),
            "ExtractVocals": self.vocals.isChecked(),
            "PlaylistStart": self.first_item.value() if self.playlist.isChecked() else 1,
            "PlaylistEnd": self.last_item.value() if self.playlist.isChecked() else 0,
            "SegmentStart": self.clip_start.text().strip() or None,
            "SegmentEnd": self.clip_end.text().strip() or None,
            "Proxy": self.proxy.text().strip() or None,
            "MaxSpeedBytes": self.speed_limit.value() * 1024 if self.speed_limit.value() else 0,
            "DataSaverMode": self.data_saver.isChecked(),
            "AllowDuplicate": allow_duplicate,
        }

    def _submit(self, queue_only: bool, allow_duplicate: bool = False) -> None:
        url = self.url.text().strip()
        if not url:
            QMessageBox.information(self, "Tanzeel", "Paste a media link first.")
            return
        if self.playlist.isChecked() and self.last_item.value() > 0 \
                and self.first_item.value() > self.last_item.value():
            QMessageBox.warning(self, "Tanzeel",
                                "The “from” item must not be after the “to” item.")
            return

        options = self._build_options(url, allow_duplicate=allow_duplicate)
        self.start_button.setEnabled(False)
        self.queue_button.setEnabled(False)

        def on_done(job: dict) -> None:
            self.start_button.setEnabled(True)
            self.queue_button.setEnabled(True)
            self.queued.emit(job or {})
            self.url.clear()
            self.preview_title.setText(
                "Queued. Paste another link or open Downloads."
                if queue_only
                else f"Downloading: {(job or {}).get('title') or url}"
            )
            self.preview_meta_label.setText("")
            self.thumbnail.setPixmap(QPixmap())
            self.thumbnail.setText("Media preview")

        def on_error(error: api.ApiError | str) -> None:
            self.start_button.setEnabled(True)
            self.queue_button.setEnabled(True)
            if isinstance(error, api.ApiError):
                code_lower = error.code.lower()
                if error.status == 409 or "duplicate" in code_lower:
                    answer = QMessageBox.question(
                        self,
                        "Duplicate download",
                        f"{error}\n\nDownload it again anyway?",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No,
                    )
                    if answer == QMessageBox.Yes:
                        self._submit(queue_only, allow_duplicate=True)
                    return
                if error.status == 403 or "license" in code_lower:
                    box = QMessageBox(self)
                    box.setIcon(QMessageBox.Warning)
                    box.setWindowTitle("License activation required")
                    box.setText(str(error))
                    if error.fix:
                        box.setInformativeText(error.fix)
                    open_settings = box.addButton("Open License Settings", QMessageBox.AcceptRole)
                    box.addButton(QMessageBox.Close)
                    box.exec()
                    if box.clickedButton() == open_settings:
                        self.navigate_requested.emit(4, 3)
                    return
                err_text = f"{error.code} {error} {error.fix}".lower()
                if "bot" in err_text or "cookie" in err_text or "authenticationrequired" in err_text:
                    answer = QMessageBox.question(
                        self,
                        "Google Sign-In Required",
                        f"{error}\n\nOpen Google Sign-In now to sync YouTube cookies?",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.Yes,
                    )
                    if answer == QMessageBox.Yes:
                        self.google_signin_requested.emit()
                    return
                self.notify.emit(str(error), "danger")
                return
            self.notify.emit(str(error), "danger")

        if self.runner:
            def work():
                try:
                    return api.create_job(**options)
                except api.ApiError as err:
                    return err

            def handle(res):
                if isinstance(res, api.ApiError):
                    on_error(res)
                else:
                    on_done(res)

            self.runner(work, handle, on_error)
            return

        try:
            job = api.create_job(**options)
        except api.ApiError as error:
            on_error(error)
        else:
            on_done(job)


class DownloadsPage(Page):
    notify = Signal(str, str)
    retry_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Downloads", "Your queue, progress, and saved media in one place.", parent)
        self._rows: list[dict] = []
        self._selected_id: str | None = None
        self.runner = None

        toolbar = Card()
        self.filter = QComboBox()
        self.filter.addItems(["All downloads", "Active", "Completed", "Failed / canceled"])
        self.filter.currentIndexChanged.connect(lambda: self.refresh(force=True))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title or URL…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda: self.refresh(force=True))
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(lambda: self.refresh(force=True))
        clear = QPushButton("Delete history")
        clear.setObjectName("Danger")
        clear.clicked.connect(self._clear_history)
        toolbar.add_layout(row(self.filter, self.search, refresh, clear))
        self.add(toolbar)

        self.summary = QLabel("No downloads yet")
        self.summary.setObjectName("CardTitle")
        self.add(self.summary)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["MEDIA", "STATUS", "PROGRESS", "SPEED", "ETA", "ADDED"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSortingEnabled(False)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.table.doubleClicked.connect(lambda _: self._open_selected(False))
        self.table.setItemDelegateForColumn(1, StatusPillDelegate(self.table))
        self.table.setItemDelegateForColumn(2, ProgressBarDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for column in range(1, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.setMinimumHeight(150)
        self.table.itemSelectionChanged.connect(self._on_selection)
        self.add(self.table)

        actions = Card("Selected download")
        self.detail = QLabel("Select a download to see its details.")
        self.detail.setObjectName("Muted")
        self.detail.setWordWrap(True)
        actions.add(self.detail)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._cancel)
        self.open_button = QPushButton("Open file")
        self.open_button.clicked.connect(lambda: self._open_selected(False))
        self.folder_button = QPushButton("Show in folder")
        self.folder_button.clicked.connect(lambda: self._open_selected(True))
        self.save_button = QPushButton("Save a copy…")
        self.save_button.clicked.connect(self._save_copy)
        self.archive_button = QPushButton("Save playlist ZIP…")
        self.archive_button.clicked.connect(self._save_playlist_zip)
        self.retry_button = QPushButton("Retry")
        self.retry_button.clicked.connect(self._retry_selected)
        self.remove_button = QPushButton("Remove")
        self.remove_button.setObjectName("Danger")
        self.remove_button.clicked.connect(self._remove_selected)

        actions.add_layout(
            row(
                self.open_button,
                self.folder_button,
                self.save_button,
                self.archive_button,
                self.retry_button,
                self.cancel_button,
                self.remove_button,
                1,
            )
        )
        for button in (
            self.cancel_button,
            self.open_button,
            self.folder_button,
            self.save_button,
            self.archive_button,
            self.retry_button,
            self.remove_button,
        ):
            button.setEnabled(False)
        self.add(actions)
        self.finish()
        self.set_palette_tokens(theme.LIGHT)

    def set_palette_tokens(self, palette: dict) -> None:
        self.table.itemDelegateForColumn(1).palette_tokens = palette
        self.table.itemDelegateForColumn(2).palette_tokens = palette

    def _selected_snapshot(self) -> dict | None:
        if not self._selected_id:
            return None
        return next((item for item in self._rows if item.get("id") == self._selected_id), None)

    def _show_context_menu(self, pos) -> None:
        row_idx = self.table.rowAt(pos.y())
        if row_idx >= 0:
            self.table.selectRow(row_idx)
        snapshot = self._selected_snapshot()
        if not snapshot:
            return
        menu = QMenu(self)
        if snapshot.get("outputPath"):
            menu.addAction("Open file", lambda: self._open_selected(False))
            menu.addAction("Show in folder", lambda: self._open_selected(True))
            menu.addAction("Save a copy…", self._save_copy)
        if snapshot.get("url"):
            menu.addAction("Copy URL", lambda: self._copy_url(snapshot["url"]))
        state = (snapshot.get("status") or "").upper()
        if state in ("FAILED", "CANCELED"):
            menu.addAction("Retry download", self._retry_selected)
        if state in ("DOWNLOADING", "PROCESSING", "RETRYING", "QUEUED"):
            menu.addAction("Cancel", self._cancel)
        else:
            menu.addSeparator()
            menu.addAction("Remove from history", self._remove_selected)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _copy_url(self, url: str) -> None:
        QApplication.clipboard().setText(url)
        self.notify.emit("URL copied to clipboard.", "info")

    # -- data -----------------------------------------------------------------
    def refresh(self, force: bool = False) -> None:
        try:
            history = api.history()
        except api.ApiError as error:
            self.summary.setText(str(error))
            return
        selected = self.filter.currentText()
        query = self.search.text().strip().lower()
        rows = []
        for snapshot in history:
            state = (snapshot.get("status") or "").upper()
            if selected == "Active" and state not in ("QUEUED", "DOWNLOADING", "PROCESSING", "RETRYING"):
                continue
            if selected == "Completed" and state != "COMPLETED":
                continue
            if selected == "Failed / canceled" and state not in ("FAILED", "CANCELED"):
                continue
            title = snapshot.get("title") or snapshot.get("url") or snapshot.get("id")
            if query and query not in f"{title} {snapshot.get('url', '')}".lower():
                continue
            rows.append(snapshot)
        rows.sort(key=lambda item: item.get("createdAt") or "", reverse=True)
        self._rows = rows

        self.table.setRowCount(len(rows))
        for index, snapshot in enumerate(rows):
            state = (snapshot.get("status") or "").upper()
            progress = snapshot.get("progress") or 0
            title = snapshot.get("title") or snapshot.get("url") or snapshot.get("id")
            self.table.setItem(index, 0, QTableWidgetItem(title))
            status_item = QTableWidgetItem(state)
            status_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(index, 1, status_item)
            prog_item = QTableWidgetItem()
            prog_item.setData(Qt.UserRole, float(progress))
            self.table.setItem(index, 2, prog_item)
            self.table.setItem(index, 3, QTableWidgetItem("—"))
            self.table.setItem(index, 4, QTableWidgetItem("—"))
            created = (snapshot.get("createdAt") or "").replace("T", " ")[:16]
            self.table.setItem(index, 5, QTableWidgetItem(created))

        completed = sum(1 for item in history if (item.get("status") or "").upper() == "COMPLETED")
        active = sum(
            1 for item in history if (item.get("status") or "").upper() in ("DOWNLOADING", "PROCESSING", "RETRYING")
        )
        queued = sum(1 for item in history if (item.get("status") or "").upper() == "QUEUED")
        self.summary.setText(
            f"{len(history)} downloads · {active} active · {queued} queued · {completed} completed"
        )
        self.table.setFixedHeight(max(150, min(460, len(rows) * 48 + 44)))
        if self._selected_id:
            for index, snapshot in enumerate(rows):
                if snapshot.get("id") == self._selected_id:
                    self.table.selectRow(index)
                    break

    def refresh_live(self) -> None:
        """Update one active row per tick to respect server rate limits."""
        active = [
            index
            for index, snapshot in enumerate(self._rows)
            if (snapshot.get("status") or "").upper() in ("DOWNLOADING", "PROCESSING", "RETRYING")
        ]
        if not active:
            return
        self._live_cursor = getattr(self, "_live_cursor", 0) % len(active)
        index = active[self._live_cursor]
        self._live_cursor += 1
        snapshot = self._rows[index]
        try:
            live = api.progress(snapshot.get("id"))
        except api.ApiError:
            return
        pct = float(live.get("percent") or 0)
        snapshot["progress"] = pct
        prog_item = self.table.item(index, 2)
        if prog_item is not None:
            prog_item.setData(Qt.UserRole, pct)
        self.table.item(index, 3).setText(_fmt_speed(live.get("speedBytesPerSecond")))
        self.table.item(index, 4).setText(_fmt_eta(live.get("etaSeconds")))
        if snapshot.get("id") == self._selected_id:
            self._update_detail_text(snapshot, live)

    def _update_detail_text(self, snapshot: dict, live: dict | None = None) -> None:
        pct = live.get("percent") if live else (snapshot.get("progress") or 0)
        lines = [
            str(snapshot.get("title") or snapshot.get("url")),
            "",
            f"Status    {snapshot.get('status')}",
            f"Progress  {float(pct):.0f}%",
            f"URL       {snapshot.get('url') or '—'}",
            f"Saved to  {snapshot.get('outputPath') or '—'}",
        ]
        if snapshot.get("errorMessage"):
            lines.append(f"Error     {snapshot.get('errorMessage')}")
        self.detail.setText("\n".join(lines))

    def _on_selection(self) -> None:
        row_index = self.table.currentRow()
        if row_index < 0 or row_index >= len(self._rows):
            self._selected_id = None
            self.detail.setText("Select a download to see its details.")
            for button in (
                self.cancel_button,
                self.open_button,
                self.folder_button,
                self.save_button,
                self.archive_button,
                self.retry_button,
                self.remove_button,
            ):
                button.setEnabled(False)
            return
        snapshot = self._rows[row_index]
        self._selected_id = snapshot.get("id")
        state = (snapshot.get("status") or "").upper()
        is_active = state in ("DOWNLOADING", "PROCESSING", "RETRYING", "QUEUED")
        out_path = snapshot.get("outputPath") or ""
        has_output = bool(out_path)
        is_dir = bool(out_path and os.path.isdir(out_path))

        self.cancel_button.setEnabled(is_active)
        self.open_button.setEnabled(has_output)
        self.folder_button.setEnabled(has_output)
        self.save_button.setEnabled(has_output and not is_dir)
        self.archive_button.setEnabled(state == "COMPLETED" and (is_dir or bool(snapshot.get("isPlaylist"))))
        self.retry_button.setEnabled(state in ("FAILED", "CANCELED") and bool(snapshot.get("url")))
        self.remove_button.setEnabled(state in ("COMPLETED", "FAILED", "CANCELED"))
        self._update_detail_text(snapshot)

    def _cancel(self) -> None:
        if not self._selected_id:
            return
        try:
            api.cancel(self._selected_id)
            self.notify.emit("Download canceled.", "warning")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
        self.refresh(force=True)

    def _remove_selected(self) -> None:
        if not self._selected_id:
            return
        try:
            api.delete_history(self._selected_id)
            self._selected_id = None
            self.notify.emit("Removed from history.", "info")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
        self.refresh(force=True)

    def _retry_selected(self) -> None:
        snapshot = self._selected_snapshot()
        if not snapshot or not snapshot.get("url"):
            return
        self.retry_requested.emit(snapshot["url"])

    def _open_selected(self, folder: bool) -> None:
        snapshot = self._selected_snapshot()
        path = snapshot.get("outputPath") if snapshot else None
        if not path:
            QMessageBox.information(self, "Tanzeel", "This download has no saved file yet.")
            return
        if folder:
            target = path if os.path.isdir(path) else os.path.dirname(path)
            _open_path(target)
        else:
            _open_path(path)

    def _save_copy(self) -> None:
        snapshot = self._selected_snapshot()
        path = snapshot.get("outputPath") if snapshot else None
        if not path or not os.path.exists(path) or os.path.isdir(path):
            QMessageBox.information(self, "Tanzeel", "This download has no single saved file yet.")
            return
        target, _ = QFileDialog.getSaveFileName(self, "Save a copy", os.path.basename(path))
        if target:
            shutil.copy2(path, target)
            self.notify.emit("Saved copy.", "success")

    def _save_playlist_zip(self) -> None:
        if not self._selected_id:
            return
        target, _ = QFileDialog.getSaveFileName(
            self, "Save playlist archive", f"playlist_{self._selected_id[:8]}.zip", "ZIP archives (*.zip)"
        )
        if not target:
            return

        def work():
            data, _ = api.download_job_archive(self._selected_id)
            with open(target, "wb") as fh:
                fh.write(data)
            return target

        if self.runner:
            self.notify.emit("Packaging playlist ZIP…", "info")
            self.runner(
                work,
                lambda saved: self.notify.emit(f"Saved archive to {os.path.basename(saved)}", "success"),
                lambda err: self.notify.emit(str(err), "danger"),
            )
        else:
            try:
                saved = work()
                self.notify.emit(f"Saved archive to {os.path.basename(saved)}", "success")
            except api.ApiError as error:
                self.notify.emit(str(error), "danger")

    def _clear_history(self) -> None:
        if (
            QMessageBox.question(
                self,
                "Delete history",
                "Remove completed, failed and canceled downloads from history?",
            )
            != QMessageBox.Yes
        ):
            return
        try:
            api.clear_history()
            self.notify.emit("History cleared.", "success")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
        self.refresh(force=True)


class ImagesPage(Page):
    notify = Signal(str, str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Images", "Find images on a page and save the ones you want.", parent)
        self.runner = None
        self._source = ""
        self._scan_seq = 0

        source = Card("Find images")
        self.url = QLineEdit()
        self.url.setPlaceholderText("Page URL to scan for images…")
        self.url.setClearButtonEnabled(True)
        source.add(self.url)

        self.analyze_btn = QPushButton("Analyze page")
        self.analyze_btn.setObjectName("Primary")
        self.analyze_btn.clicked.connect(self._analyze)
        select_all = QPushButton("Select all")
        select_all.clicked.connect(self._select_all)
        clear_sel = QPushButton("Clear selection")
        clear_sel.clicked.connect(lambda: self.gallery.clearSelection())
        self.save_btn = QPushButton("Save selected…")
        self.save_btn.clicked.connect(self._save_selected)
        source.add_layout(row(self.analyze_btn, select_all, clear_sel, self.save_btn, 1))

        self.status = QLabel("Images are saved at their original resolution.")
        self.status.setObjectName("Muted")
        source.add(self.status)
        self.add(source)

        splitter = QSplitter(Qt.Horizontal)
        self.gallery = QListWidget()
        self.gallery.setViewMode(QListWidget.IconMode)
        self.gallery.setIconSize(QSize(150, 150))
        self.gallery.setResizeMode(QListWidget.Adjust)
        self.gallery.setSpacing(10)
        self.gallery.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.gallery.itemSelectionChanged.connect(self._on_gallery_selection)
        self.gallery.itemDoubleClicked.connect(lambda _: self._open_focused_url())
        self.gallery.setMinimumHeight(360)

        preview_card = Card("Selected image")
        self.preview_img = QLabel("Select an image to preview")
        self.preview_img.setAlignment(Qt.AlignCenter)
        self.preview_img.setMinimumSize(240, 220)
        self.preview_img.setObjectName("Muted")
        preview_card.add(self.preview_img)

        self.preview_meta = QLabel("Click any thumbnail to inspect its details.")
        self.preview_meta.setObjectName("Muted")
        self.preview_meta.setWordWrap(True)
        preview_card.add(self.preview_meta)
        open_url_btn = QPushButton("Open in browser")
        open_url_btn.clicked.connect(self._open_focused_url)
        preview_card.add_layout(row(open_url_btn, 1))

        splitter.addWidget(self.gallery)
        splitter.addWidget(preview_card)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        self.add(splitter)
        self.finish()

    def _select_all(self) -> None:
        self.gallery.selectAll()

    def _analyze(self) -> None:
        url = self.url.text().strip()
        if not url:
            return
        self._scan_seq += 1
        seq = self._scan_seq
        self.analyze_btn.setEnabled(False)
        self.status.setText("Scanning the page…")
        if self.runner:
            self.runner(
                lambda: api.analyze_images(url),
                lambda result: self._apply_analysis(seq, url, result),
                lambda message: self._on_scan_error(seq, message),
            )
            return
        try:
            result = api.analyze_images(url)
        except api.ApiError as error:
            self._on_scan_error(seq, str(error))
            return
        self._apply_analysis(seq, url, result)

    def _on_scan_error(self, seq: int, message: str) -> None:
        if seq != self._scan_seq:
            return
        self.analyze_btn.setEnabled(True)
        self.status.setText(message)

    def _apply_analysis(self, seq: int, url: str, result: dict) -> None:
        if seq != self._scan_seq:
            return
        self.analyze_btn.setEnabled(True)
        candidates = (result or {}).get("images") or (result or {}).get("candidates") or []
        self._source = url
        self.gallery.clear()
        self.preview_img.setPixmap(QPixmap())
        self.preview_img.setText("Select an image to preview")

        for idx, candidate in enumerate(candidates):
            image_url = candidate.get("url") if isinstance(candidate, dict) else str(candidate)
            name = os.path.basename(image_url.split("?")[0]) or f"image_{idx + 1}"
            item = QListWidgetItem(name[:26])
            item.setData(Qt.UserRole, candidate if isinstance(candidate, dict) else {"url": image_url})
            item.setToolTip(image_url)
            self.gallery.addItem(item)
            if self.runner:
                self.runner(
                    lambda u=image_url: api.thumbnail(u),
                    lambda payload, it=item, s=seq: self._set_item_thumb(s, it, payload),
                    lambda _err: None,
                )

        self.status.setText(f"{len(candidates)} images found.")

    def _set_item_thumb(self, seq: int, item: QListWidgetItem, payload: bytes | None) -> None:
        if seq != self._scan_seq or not payload:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(payload):
            item.setIcon(QIcon(pixmap.scaled(150, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)))

    def _on_gallery_selection(self) -> None:
        items = self.gallery.selectedItems()
        if not items:
            self.preview_meta.setText("Click any thumbnail to inspect its details.")
            self.preview_img.setPixmap(QPixmap())
            self.preview_img.setText("Select an image to preview")
            return
        data = items[-1].data(Qt.UserRole) or {}
        img_url = data.get("url") or ""
        dims = (
            f"{data.get('width')} × {data.get('height')}"
            if data.get("width") and data.get("height")
            else "Original"
        )
        mime = data.get("mimeType") or "Image"
        self.preview_meta.setText(f"Selected: {len(items)}\nResolution: {dims}\nType: {mime}\n\n{img_url}")
        if self.runner and img_url:
            self.preview_img.setText("Loading preview…")
            self.runner(
                lambda: api.thumbnail(img_url),
                lambda payload, u=img_url: self._set_large_preview(u, payload),
                lambda _err: self.preview_img.setText("Preview unavailable"),
            )

    def _set_large_preview(self, img_url: str, payload: bytes | None) -> None:
        items = self.gallery.selectedItems()
        if not items or (items[-1].data(Qt.UserRole) or {}).get("url") != img_url:
            return
        if payload:
            pix = QPixmap()
            if pix.loadFromData(payload):
                self.preview_img.setPixmap(pix.scaled(320, 260, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.preview_img.setText("")
                return
        self.preview_img.setPixmap(QPixmap())
        self.preview_img.setText("Preview unavailable")

    def _open_focused_url(self) -> None:
        item = self.gallery.currentItem()
        if item:
            data = item.data(Qt.UserRole) or {}
            url = data.get("url")
            if url:
                webbrowser.open(url)

    def _save_selected(self) -> None:
        items = self.gallery.selectedItems()
        if not items:
            self.status.setText("Select one or more images first.")
            return
        target = QFileDialog.getExistingDirectory(self, "Choose where to save the selected images")
        if not target:
            return

        urls = [(item.data(Qt.UserRole) or {}).get("url") for item in items]
        urls = [u for u in urls if u]
        source = self._source
        self.save_btn.setEnabled(False)
        self.status.setText(f"Saving {len(urls)} image(s)…")

        def work():
            saved = 0
            errors: list[str] = []
            for img_url in urls:
                try:
                    data, filename = api.download_image(img_url, source)
                    out_path = _unique_target_path(target, filename)
                    with open(out_path, "wb") as handle:
                        handle.write(data)
                    saved += 1
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            return saved, errors

        def on_done(res):
            self.save_btn.setEnabled(True)
            saved, errors = res
            if errors:
                self.status.setText(f"Saved {saved}/{len(urls)} images ({len(errors)} failed: {errors[0]})")
                self.notify.emit(f"Saved {saved} images; {len(errors)} failed.", "warning")
            else:
                self.status.setText(f"Saved {saved} images to {target}")
                self.notify.emit(f"Saved {saved} images.", "success")

        def on_err(msg: str):
            self.save_btn.setEnabled(True)
            self.status.setText(msg)
            self.notify.emit(msg, "danger")

        if self.runner:
            self.runner(work, on_done, on_err)
        else:
            on_done(work())


class ServerLogsDialog(QDialog):
    """Live viewer for managed backend console output."""

    def __init__(self, manager, parent: QWidget | None = None):
        super().__init__(parent)
        self._manager = manager
        self.setWindowTitle("NebulaServer Logs")
        self.resize(820, 500)
        layout = QVBoxLayout(self)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        layout.addWidget(self.text, 1)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._reload)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addLayout(row(1, refresh_btn, close_btn))
        self._reload()

    def _reload(self) -> None:
        logs = self._manager.recent_logs() if self._manager else ""
        self.text.setPlainText(logs or "(No managed backend stdout/stderr captured — server may be running externally.)")
        bar = self.text.verticalScrollBar()
        bar.setValue(bar.maximum())


class OverviewPage(Page):
    restart_server_requested = Signal()
    notify = Signal(str, str)

    def __init__(self, server_manager=None, parent: QWidget | None = None):
        super().__init__("Overview", "Keep an eye on your media engine and connected devices.", parent)
        self._server_manager = server_manager
        self.runner = None

        self.active = StatCard("Active downloads")
        self.queued = StatCard("Queued")
        self.completed = StatCard("Completed")
        self.free_space = StatCard("Free disk space")
        stats = QHBoxLayout()
        stats.setSpacing(10)
        for card in (self.active, self.queued, self.completed, self.free_space):
            stats.addWidget(card, 1)
        self.add_layout(stats)

        engine = Card("Media engine & runtime")
        badges = QHBoxLayout()
        badges.setSpacing(8)
        self.server_badge = Badge("Server: Checking…", "info")
        self.python_badge = Badge("Python: Checking…", "muted")
        self.ffmpeg_badge = Badge("FFmpeg: Checking…", "muted")
        for b in (self.server_badge, self.python_badge, self.ffmpeg_badge):
            badges.addWidget(b)
        badges.addStretch(1)
        engine.add_layout(badges)

        self.engine_info = QLabel("Checking media engine…")
        self.engine_info.setObjectName("Muted")
        self.engine_info.setWordWrap(True)
        engine.add(self.engine_info)

        web_btn = QPushButton("Open web dashboard")
        web_btn.clicked.connect(lambda: webbrowser.open(api.get_base_url() + "/app"))
        logs_btn = QPushButton("View server logs")
        logs_btn.clicked.connect(self._show_logs)
        restart_btn = QPushButton("Restart local engine")
        restart_btn.clicked.connect(self.restart_server_requested.emit)
        engine.add_layout(row(web_btn, logs_btn, restart_btn, 1))
        self.add(engine)

        connect = Card("Connect your phone")
        connect.add(QLabel("Use the Tanzeel Android app on the same Wi-Fi network. Scan this pairing code."))
        self.qr = QLabel()
        self.qr.setFixedSize(220, 220)
        self.qr.setAlignment(Qt.AlignCenter)
        connect.add(self.qr)
        self.network_info = QLabel("Checking network…")
        self.network_info.setObjectName("Muted")
        self.network_info.setWordWrap(True)
        connect.add(self.network_info)
        self.devices_info = QLabel("No connected devices.")
        self.devices_info.setObjectName("Muted")
        self.devices_info.setWordWrap(True)
        connect.add(self.devices_info)
        show = QPushButton("Refresh pairing code")
        show.clicked.connect(self._load_qr)
        connect.add_layout(row(show, 1))
        self.add(connect)
        self.finish()

    def set_palette_tokens(self, palette: dict) -> None:
        for b in (self.server_badge, self.python_badge, self.ffmpeg_badge):
            b.set_palette_tokens(palette)

    def _show_logs(self) -> None:
        dlg = ServerLogsDialog(self._server_manager, self)
        dlg.exec()

    def refresh(self) -> None:
        try:
            dash = api.dashboard()
        except api.ApiError:
            dash = {}
        try:
            info = api.server_info()
        except api.ApiError as error:
            self.server_badge.set_status("Server: Offline", "danger")
            self.python_badge.set_status("Python: —", "muted")
            self.ffmpeg_badge.set_status("FFmpeg: —", "muted")
            self.engine_info.setText(str(error))
            return

        if self.qr.pixmap().isNull():
            self._load_qr()

        server = info.get("server") or {}
        runtime = dash.get("runtime") or {}
        storage = dash.get("storage") or {}
        perf = dash.get("performance") or {}
        network = dash.get("network") or {}
        srv_dash = dash.get("server") or {}
        devices = dash.get("devices") or []

        try:
            history = api.history()
        except api.ApiError:
            history = []

        states = [(item.get("status") or "").upper() for item in history]
        self.active.set_value(str(sum(1 for s in states if s in ("DOWNLOADING", "PROCESSING", "RETRYING"))))
        self.queued.set_value(str(sum(1 for s in states if s == "QUEUED")))
        self.completed.set_value(str(sum(1 for s in states if s == "COMPLETED")))
        free_bytes = storage.get("freeSpaceBytes")
        self.free_space.set_value(f"{free_bytes / 1073741824:.1f} GB" if free_bytes else "—")

        managed = self._server_manager.is_managed_running() if self._server_manager else False
        self.server_badge.set_status(
            "Server: Online (Embedded)" if managed else "Server: Online",
            "success",
        )
        py_ready = bool(runtime.get("pythonReady", server.get("isPythonReady")))
        ff_ready = bool(runtime.get("ffmpegReady", True))
        self.python_badge.set_status(
            f"Python: {'Ready' if py_ready else 'Unavailable'}",
            "success" if py_ready else "warning",
        )
        self.ffmpeg_badge.set_status(
            f"FFmpeg: {'Ready' if ff_ready else 'Missing'}",
            "success" if ff_ready else "danger",
        )

        uptime = str(srv_dash.get("uptime") or "—").split(".")[0]
        cpu = perf.get("cpuUsage")
        mem = perf.get("memoryUsageMb")
        perf_str = (
            f"CPU {cpu:.1f}% · Memory {mem:.0f} MB · Uptime {uptime}"
            if cpu is not None and mem is not None
            else f"Uptime {uptime}"
        )
        self.engine_info.setText(
            f"Version {server.get('version') or '—'} · Port {server.get('port') or 5000} · "
            f"Local IP {server.get('localIp') or '—'} · Device {str(server.get('deviceId') or '—')[:8]}\n"
            f"{perf_str}"
        )
        local_url = network.get("localUrl") or f"http://{server.get('localIp') or '127.0.0.1'}:{server.get('port') or 5000}"
        self.network_info.setText(f"Local address: {local_url}")
        if devices:
            lines = [
                f"• {d.get('deviceName') or 'Device'} ({d.get('platform') or 'Mobile'}) — "
                f"{'Online' if d.get('isOnline') else 'Offline'}"
                for d in devices
            ]
            self.devices_info.setText("Connected devices:\n" + "\n".join(lines))
        else:
            self.devices_info.setText("No connected mobile devices yet.")

    def _load_qr(self) -> None:
        if self.runner:
            self.runner(
                api.pairing_qr_png,
                self._apply_qr,
                lambda _err: self.network_info.setText("Pairing code unavailable while the server is starting."),
            )
            return
        self._apply_qr(api.pairing_qr_png())

    def _apply_qr(self, payload: bytes | None) -> None:
        if not payload:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(payload):
            self.qr.setPixmap(pixmap.scaled(self.qr.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))


class SettingsPage(Page):
    """Settings covering Appearance, Behaviour, Files & Server, Licensing, YouTube."""

    theme_changed = Signal(bool)
    font_changed = Signal(str)
    pref_changed = Signal(str, object)
    server_url_changed = Signal(str)
    restart_server_requested = Signal()
    google_signin_requested = Signal()
    notify = Signal(str, str)

    def __init__(self, preferences: dict | None = None, parent: QWidget | None = None):
        super().__init__("Settings", "Make Tanzeel work the way you do.", parent)
        self.runner = None
        self._prefs = preferences if preferences is not None else {}

        self.tabs = SegmentedTabs(["Appearance", "Behaviour", "Files && Server", "Licensing", "YouTube"])
        self.tabs.changed.connect(self._show_section)
        self.add(self.tabs)

        # -- appearance -------------------------------------------------------
        appearance = Card("Appearance")
        self.dark = Switch("Use dark mode")
        self.dark.setChecked(bool(self._prefs.get("dark")))
        self.dark.checkedChanged = self.theme_changed.emit
        appearance.add(self.dark)

        font_row = QHBoxLayout()
        font_label = QLabel("Font size")
        font_label.setFixedWidth(200)
        font_row.addWidget(font_label)
        self.font_size = QComboBox()
        for key, label in theme.FONT_SCALE_LABELS.items():
            self.font_size.addItem(label, key)
        saved_scale = self._prefs.get("font_scale", "normal")
        idx = self.font_size.findData(saved_scale)
        if idx >= 0:
            self.font_size.setCurrentIndex(idx)
        self.font_size.currentIndexChanged.connect(
            lambda _: self.font_changed.emit(self.font_size.currentData())
        )
        font_row.addWidget(self.font_size)
        font_row.addStretch(1)
        appearance.add_layout(font_row)
        self.appearance_card = appearance
        self.add(appearance)

        # -- behaviour --------------------------------------------------------
        behaviour = Card("Desktop behaviour")
        self.tray = self._switch(
            "Keep running in the system tray when I close the window",
            "close_to_tray",
            behaviour,
        )
        self.notify_switch = self._switch(
            "Notify me when a download finishes or fails",
            "notify_on_completion",
            behaviour,
        )
        self.clipboard = self._switch(
            "Download copied media links automatically (clipboard monitoring)",
            "clipboard_auto_download",
            behaviour,
        )
        self.startup = self._switch(
            "Start in the background when Windows starts",
            "start_with_windows",
            behaviour,
        )
        self.auto_server = self._switch(
            "Start local NebulaServer automatically with this app",
            "auto_start_server",
            behaviour,
        )
        self.behaviour_card = behaviour
        self.add(behaviour)

        # -- files & server ---------------------------------------------------
        files = Card("Files & backend server")
        self.folder_label = QLabel("—")
        self.folder_label.setObjectName("Muted")
        self.folder_label.setWordWrap(True)
        files.add(self.folder_label)
        open_downloads = QPushButton("Open downloads")
        open_downloads.clicked.connect(lambda: _open_path(self.folder_label.text()))
        open_logs = QPushButton("Open logs")
        open_logs.clicked.connect(lambda: _open_path(self._logs_path()))
        open_web = QPushButton("Open web dashboard")
        open_web.clicked.connect(lambda: webbrowser.open(api.get_base_url() + "/app"))
        restart_srv = QPushButton("Restart local engine")
        restart_srv.clicked.connect(self.restart_server_requested.emit)
        files.add_layout(row(open_downloads, open_logs, open_web, restart_srv, 1))

        files.add(QLabel("Server address"))
        self.server_url = QLineEdit()
        self.server_url.setText(str(self._prefs.get("server_url") or api.get_base_url()))
        self.server_url.setPlaceholderText("http://127.0.0.1:5000")
        apply_srv = QPushButton("Save & connect")
        apply_srv.setObjectName("Primary")
        apply_srv.clicked.connect(self._apply_server_url)
        files.add_layout(row(self.server_url, apply_srv))
        self.files_card = files
        self.add(files)

        # -- licensing --------------------------------------------------------
        licence = Card("License & Activation")
        self.license_badge = Badge("Checking…", "info")
        licence.add(self.license_badge)
        self.license_detail = QLabel("—")
        self.license_detail.setObjectName("Muted")
        self.license_detail.setWordWrap(True)
        licence.add(self.license_detail)

        copy_hash_btn = QPushButton("Copy machine hash")
        copy_hash_btn.clicked.connect(self._copy_machine_hash)
        licence.add_layout(row(copy_hash_btn, 1))

        licence.add(QLabel("Licensing server URL"))
        self.licensing_url = QLineEdit()
        self.licensing_url.setPlaceholderText("https://localhost:7087 or http://localhost:5244")
        save_lic_url = QPushButton("Save & Test URL")
        save_lic_url.clicked.connect(lambda: self._save_licensing_url(force=False))
        force_lic_url = QPushButton("Force Save")
        force_lic_url.clicked.connect(lambda: self._save_licensing_url(force=True))
        licence.add_layout(row(self.licensing_url, save_lic_url, force_lic_url))

        licence.add(QLabel("License key"))
        key_row = QHBoxLayout()
        self.license_key = QLineEdit()
        self.license_key.setPlaceholderText("NBL-XXXX-XXXX-XXXX-XXXX")
        self.license_key.setMaximumWidth(320)
        activate = QPushButton("Activate license")
        activate.setObjectName("Primary")
        activate.clicked.connect(self._activate)
        verify = QPushButton("Refresh status")
        verify.clicked.connect(self.refresh)
        key_row.addWidget(self.license_key)
        key_row.addWidget(activate)
        key_row.addWidget(verify)
        key_row.addStretch(1)
        licence.add_layout(key_row)
        self.license_card = licence
        self.add(licence)
        self._machine_hash = ""

        # -- youtube ----------------------------------------------------------
        youtube = Card("YouTube & Authentication")
        youtube.add(QLabel("Sign in once with Google so downloads use your cookies and avoid bot checks."))
        self.cookie_status = QLabel("Checking YouTube cookies…")
        self.cookie_status.setObjectName("Muted")
        self.cookie_status.setWordWrap(True)
        youtube.add(self.cookie_status)
        self.prompt_signin_switch = self._switch(
            "Ask for Google sign-in at startup when YouTube cookies are missing",
            "prompt_google_signin",
            youtube,
        )
        sync_button = QPushButton("Sign in with Google")
        sync_button.setObjectName("Primary")
        sync_button.clicked.connect(self.google_signin_requested.emit)
        import_button = QPushButton("Import cookies.txt…")
        import_button.clicked.connect(self._import_cookies)
        paste_button = QPushButton("Paste cookies text…")
        paste_button.clicked.connect(self._paste_cookies_dialog)
        clear_button = QPushButton("Clear cookies")
        clear_button.setObjectName("Danger")
        clear_button.clicked.connect(self._clear_cookies)
        youtube.add_layout(row(sync_button, import_button, paste_button, clear_button, 1))
        self.youtube_card = youtube
        self.add(youtube)

        self.finish()
        self._show_section(0)

    def show_section(self, index: int) -> None:
        self.tabs.set_index(index, emit=False, animate=False)
        self._show_section(index)

    # -- helpers --------------------------------------------------------------
    def _switch(self, text: str, key: str, card: Card) -> Switch:
        switch = Switch(text)
        switch.setChecked(bool(self._prefs.get(key)))
        switch.checkedChanged = lambda value: self._on_pref(key, value)
        card.add(switch)
        return switch

    def _on_pref(self, key: str, value: bool) -> None:
        self._prefs[key] = value
        self.pref_changed.emit(key, value)

    @staticmethod
    def _logs_path() -> str:
        return os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Tanzeel", "Logs")

    def _show_section(self, index: int) -> None:
        cards = (
            self.appearance_card,
            self.behaviour_card,
            self.files_card,
            self.license_card,
            self.youtube_card,
        )
        for position, card in enumerate(cards):
            card.setVisible(position == index)

    def _apply_server_url(self) -> None:
        url = self.server_url.text().strip()
        if not url:
            return
        self.server_url_changed.emit(url)

    def _copy_machine_hash(self) -> None:
        if self._machine_hash:
            QApplication.clipboard().setText(self._machine_hash)
            self.notify.emit("Machine hash copied to clipboard.", "info")

    # -- actions --------------------------------------------------------------
    def _save_licensing_url(self, force: bool = False) -> None:
        url = self.licensing_url.text().strip()

        def work():
            return api.set_licensing_url(url, force=force)

        def on_done(res: dict):
            if res.get("saved"):
                self.licensing_url.setText(res.get("baseUrl") or url)
                msg = "Licensing URL verified and saved." if res.get("reachable") else "Licensing URL saved (offline)."
                self.notify.emit(msg, "success" if res.get("reachable") else "warning")
            else:
                self.notify.emit(res.get("detail") or "Could not reach licensing server.", "danger")
            self.refresh()

        if self.runner:
            self.runner(work, on_done, lambda msg: self.notify.emit(msg, "danger"))
        else:
            try:
                on_done(work())
            except api.ApiError as error:
                self.notify.emit(str(error), "danger")

    def _activate(self) -> None:
        key = self.license_key.text().strip()
        if not key:
            self.notify.emit("Enter a licence key first.", "warning")
            return
        if self.runner:
            self.runner(
                lambda: api.activate_license(key),
                lambda result: self._activated(result),
                lambda message: self.notify.emit(message, "danger"),
            )
            return
        try:
            result = api.activate_license(key)
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
            return
        self._activated(result)

    def _activated(self, result: dict) -> None:
        if result and result.get("success"):
            self.notify.emit(result.get("message") or "License activated.", "success")
            self.license_key.clear()
        else:
            self.notify.emit((result or {}).get("message") or "License was rejected.", "danger")
        self.refresh()

    def _import_cookies(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select cookies.txt", "", "Cookie files (*.txt);;All files (*.*)"
        )
        if not path:
            return
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                content = handle.read()
            api.save_cookies(content)
            self.notify.emit("YouTube cookies imported.", "success")
        except (OSError, api.ApiError) as error:
            self.notify.emit(str(error), "danger")
        self.refresh()

    def _paste_cookies_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Paste Netscape cookies.txt")
        dlg.resize(560, 360)
        layout = QVBoxLayout(dlg)
        layout.addWidget(QLabel("Paste Netscape-format YouTube cookies below:"))
        editor = QPlainTextEdit()
        layout.addWidget(editor, 1)
        save_btn = QPushButton("Save cookies")
        save_btn.setObjectName("Primary")
        cancel_btn = QPushButton("Cancel")
        save_btn.clicked.connect(dlg.accept)
        cancel_btn.clicked.connect(dlg.reject)
        layout.addLayout(row(1, cancel_btn, save_btn))
        if dlg.exec() == QDialog.Accepted:
            text = editor.toPlainText().strip()
            if text:
                try:
                    api.save_cookies(text)
                    self.notify.emit("YouTube cookies saved.", "success")
                except api.ApiError as error:
                    self.notify.emit(str(error), "danger")
                self.refresh()

    def _request_sync(self) -> None:
        try:
            res = api.request_cookie_sync()
            self.notify.emit(res.get("message") or "Sign-in window opened.", "info")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")

    def _clear_cookies(self) -> None:
        try:
            api.delete_cookies()
            self.notify.emit("YouTube cookies cleared.", "warning")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
        self.refresh()

    # -- state ----------------------------------------------------------------
    def set_palette_tokens(self, palette: dict) -> None:
        self.license_badge.set_palette_tokens(palette)
        self.tabs.set_palette_tokens(palette)
        for widget in (
            self.dark,
            self.tray,
            self.notify_switch,
            self.clipboard,
            self.startup,
            self.auto_server,
            self.prompt_signin_switch,
        ):
            widget.set_palette_tokens(palette)

    def refresh(self) -> None:
        try:
            status = api.setup_status()
        except api.ApiError as error:
            self.license_badge.set_status("Server offline", "danger")
            self.license_detail.setText(str(error))
        else:
            licensed = bool(status.get("isLicensed"))
            self.license_badge.set_status(
                "Activated" if licensed else "Not activated",
                "success" if licensed else "danger",
            )
            configured = status.get("licensingConfigured")
            self._machine_hash = str(status.get("machineHash") or "")
            base_url = status.get("licensingBaseUrl") or ""
            if base_url and not self.licensing_url.hasFocus():
                self.licensing_url.setText(base_url)
            self.license_detail.setText(
                "Machine hash  "
                + (self._machine_hash or "—")
                + "\n"
                + "Licensing server  "
                + (base_url if configured else "not configured (set URL below)")
                + "\n"
                + "Local IP  "
                + str(status.get("localIp") or "—")
                + " : "
                + str(status.get("port") or 5000)
            )
            downloads = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Tanzeel", "Downloads")
            try:
                dash = api.dashboard()
                downloads = (dash.get("storage") or {}).get("downloadsFolder") or downloads
            except api.ApiError:
                pass
            self.folder_label.setText(downloads)

        try:
            cookies = api.cookie_status()
        except api.ApiError:
            self.cookie_status.setText("Cookie status unavailable while the server is offline.")
        else:
            if cookies.get("exists"):
                state = "signed in" if cookies.get("isLoggedIn") else "not signed in"
                self.cookie_status.setText(
                    f"{cookies.get('count') or 0} cookies · {state} · "
                    f"{str(cookies.get('lastModified') or '')[:19].replace('T', ' ')}"
                )
            else:
                self.cookie_status.setText(
                    "No cookies saved yet. Import cookies.txt or use the sign-in window."
                )
