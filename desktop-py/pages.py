# -*- coding: utf-8 -*-
"""The five desktop pages, styled with the pharmacy theme."""
from __future__ import annotations

import os
import subprocess
import sys

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import api
import theme
from components import SegmentedTabs
from widgets import Badge, Card, StatCard, StatusPillDelegate, Switch, row

FORMATS = ["mp4", "mp3"]
QUALITIES = ["best", "2160", "1440", "1080", "720", "480", "360"]
BITRATES = ["320", "256", "192", "128", "96", "64"]


def _open_path(path: str) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", path])


def _fmt_bytes(value: float | int | None) -> str:
    if not value:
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


class Page(QScrollArea):
    """Scrollable page shell with a heading and card stack."""

    def __init__(self, title: str, subtitle: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        holder = QWidget()
        self.setWidget(holder)
        self.layout_ = QVBoxLayout(holder)
        self.layout_.setContentsMargins(32, 24, 32, 24)
        self.layout_.setSpacing(14)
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
        self.layout_.addSpacing(6)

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

    def __init__(self, parent: QWidget | None = None):
        super().__init__("New download", "Save video and audio to your computer.", parent)
        self.runner = None
        self._preview_meta: dict = {}
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(700)
        self._preview_timer.timeout.connect(self._load_preview)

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
        self.thumbnail.setFixedSize(260, 146)
        self.thumbnail.setAlignment(Qt.AlignCenter)
        self.thumbnail.setObjectName("Muted")
        self.preview_title = QLabel("Paste a link to load its title and thumbnail.")
        self.preview_title.setWordWrap(True)
        self.preview_title.setObjectName("Muted")
        preview_box = QHBoxLayout()
        preview_box.setSpacing(14)
        preview_box.addWidget(self.thumbnail)
        meta_box = QVBoxLayout()
        meta_box.setSpacing(4)
        meta_box.addWidget(self.preview_title)
        meta_box.addStretch(1)
        preview_box.addLayout(meta_box, 1)
        source.add_layout(preview_box)
        self.add(source)

        options = Card("Options")
        self.format = QComboBox()
        self.format.addItems(FORMATS)
        self.quality = QComboBox()
        self.quality.addItems(QUALITIES)
        self.bitrate = QComboBox()
        self.bitrate.addItems(BITRATES)
        options.add_layout(self._labelled("Format", self.format))
        options.add_layout(self._labelled("Video quality", self.quality))
        options.add_layout(self._labelled("Audio bitrate (kbps)", self.bitrate))

        self.fast = Switch("Fast processing")
        self.fast.setChecked(True)
        self.playlist = Switch("Download playlist")
        self.vocals = Switch("Extract vocals")
        for widget in (self.fast, self.playlist, self.vocals):
            options.add(widget)

        # Playlist range (enabled only for playlists), like the WinForms client.
        self.first_item = QSpinBox()
        self.first_item.setRange(1, 100000)
        self.last_item = QSpinBox()
        self.last_item.setRange(0, 100000)
        self.last_item.setSpecialValueText("all")
        range_row = row(QLabel("Playlist range"), self.first_item, QLabel("to"), self.last_item, 1)
        options.add_layout(range_row)
        self.first_item.setEnabled(False)
        self.last_item.setEnabled(False)
        self.playlist.checkedChanged = self._on_playlist_changed

        # Advanced: trim, speed limit, proxy, data saver.
        self.advanced_toggle = Switch("Advanced options (trim, speed limit, proxy)")
        self.advanced_toggle.checkedChanged = self._on_advanced_changed
        options.add(self.advanced_toggle)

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
        advanced.addWidget(self.data_saver)
        self.advanced_panel.setVisible(False)
        options.add(self.advanced_panel)
        options.add_layout(row(QPushButton("Open downloads", clicked=lambda: _open_path(self._downloads_path())), 1))
        self.add(options)

        summary = Card("Summary")
        self.summary_format = QLabel("Format  mp4")
        self.summary_quality = QLabel("Quality  720")
        self.summary_size = QLabel("Estimated size  —")
        for label in (self.summary_format, self.summary_quality, self.summary_size):
            label.setObjectName("Muted")
            summary.add(label)
        self.start_button = QPushButton("Start download")
        self.start_button.setObjectName("Primary")
        self.start_button.clicked.connect(lambda: self._submit(False))
        queue_button = QPushButton("Add to queue")
        queue_button.clicked.connect(lambda: self._submit(True))
        summary.add_layout(row(self.start_button, queue_button, 1))
        self.add(summary)
        self.format.currentTextChanged.connect(self._sync_summary)
        self.quality.currentTextChanged.connect(self._sync_summary)
        self.bitrate.currentTextChanged.connect(self._sync_summary)
        self._sync_summary()
        self.finish()

    # -- helpers --------------------------------------------------------------
    def _downloads_path(self) -> str:
        try:
            status = api.setup_status()
            if status.get("downloadsPath"):
                return status["downloadsPath"]
        except api.ApiError:
            pass
        return os.path.join(os.environ.get("ProgramData", "C:\\ProgramData"), "Tanzeel", "Downloads")

    @staticmethod
    def _labelled(text: str, widget: QWidget) -> QHBoxLayout:
        label = QLabel(text)
        label.setFixedWidth(200)
        widget.setMaximumWidth(240)
        return row(label, widget, 1)

    def _sync_summary(self) -> None:
        audio = self.format.currentText() == "mp3"
        self.quality.setEnabled(not audio)
        self.bitrate.setEnabled(audio)
        self.summary_format.setText("Format  " + self.format.currentText())
        self.summary_quality.setText(("Bitrate  " if audio else "Quality  ") +
                                     (self.bitrate.currentText() + " kbps" if audio else self.quality.currentText()))

    def _on_playlist_changed(self, checked: bool) -> None:
        self.first_item.setEnabled(checked)
        self.last_item.setEnabled(checked)

    def _on_advanced_changed(self, checked: bool) -> None:
        self.advanced_panel.setVisible(checked)

    def _on_url_changed(self) -> None:
        self._preview_timer.stop()
        if self.url.text().strip():
            self._preview_timer.start()

    def _paste(self) -> None:
        from PySide6.QtWidgets import QApplication
        text = QApplication.clipboard().text().strip()
        if text:
            self.url.setText(text)

    def _load_preview(self) -> None:
        url = self.url.text().strip()
        if not url:
            return
        if self.runner:
            self.preview_title.setText("Loading link information…")
            self.runner(lambda: api.preview(url), lambda data: self._apply_preview(url, data),
                        lambda message: self.preview_title.setText(message))
            return
        try:
            data = api.preview(url)
        except api.ApiError as error:
            self.preview_title.setText(str(error))
            return
        self._apply_preview(url, data)

    def _apply_preview(self, url: str, data: dict) -> None:
        if not data:
            return
        self._preview_meta = data
        title = data.get("title") or "No title returned for this link."
        self.preview_title.setText(title)
        thumbnail_url = data.get("thumbnailUrl")
        if thumbnail_url:
            payload = api.thumbnail(thumbnail_url)
            if payload:
                pixmap = QPixmap()
                if pixmap.loadFromData(payload):
                    self.thumbnail.setPixmap(pixmap.scaled(self.thumbnail.size(), Qt.KeepAspectRatio,
                                                           Qt.SmoothTransformation))
                    self.thumbnail.setText("")

    def _submit(self, queue_only: bool) -> None:
        url = self.url.text().strip()
        if not url:
            QMessageBox.information(self, "Tanzeel", "Paste a media link first.")
            return
        audio = self.format.currentText() == "mp3"
        options = {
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
        }
        try:
            self.start_button.setEnabled(False)
            job = api.create_job(**options)
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
            return
        finally:
            self.start_button.setEnabled(True)
        self.queued.emit(job or {})
        self.url.clear()
        self.preview_title.setText("Queued. Paste another link or open Downloads." if queue_only
                                   else f"Downloading: {job.get('title') or url}")
        self.thumbnail.setPixmap(QPixmap())
        self.thumbnail.setText("Media preview")


class DownloadsPage(Page):
    notify = Signal(str, str)
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Downloads", "Your queue, progress, and saved media in one place.", parent)
        self._rows: list[dict] = []
        self._selected_id: str | None = None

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
        self.table.setItemDelegateForColumn(1, StatusPillDelegate(self.table))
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
        actions.add_layout(row(self.cancel_button, self.open_button, self.folder_button, self.save_button, 1))
        for button in (self.cancel_button, self.open_button, self.folder_button, self.save_button):
            button.setEnabled(False)
        self.add(actions)
        self.finish()
        self.set_palette_tokens(theme.LIGHT)

    def set_palette_tokens(self, palette: dict) -> None:
        self.table.itemDelegateForColumn(1).palette_tokens = palette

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
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(progress))
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            holder = QWidget()
            holder.setStyleSheet("background: transparent;")
            holder_layout = QHBoxLayout(holder)
            holder_layout.setContentsMargins(10, 0, 10, 0)
            holder_layout.addWidget(bar)
            self.table.setCellWidget(index, 2, holder)
            self.table.setItem(index, 3, QTableWidgetItem("—"))
            self.table.setItem(index, 4, QTableWidgetItem("—"))
            created = (snapshot.get("createdAt") or "").replace("T", " ")[:16]
            self.table.setItem(index, 5, QTableWidgetItem(created))

        completed = sum(1 for item in history if (item.get("status") or "").upper() == "COMPLETED")
        active = sum(1 for item in history if (item.get("status") or "").upper() in
                     ("DOWNLOADING", "PROCESSING", "RETRYING"))
        queued = sum(1 for item in history if (item.get("status") or "").upper() == "QUEUED")
        self.summary.setText(f"{len(history)} downloads · {active} active · "
                             f"{queued} queued · {completed} completed")
        # Keep the table exactly as tall as its rows so the card never shows a
        # dead band under the last download.
        self.table.setFixedHeight(max(150, min(460, len(rows) * 48 + 44)))
        if self._selected_id:
            for index, snapshot in enumerate(rows):
                if snapshot.get("id") == self._selected_id:
                    self.table.selectRow(index)
                    break

    def refresh_live(self) -> None:
        """Update one active row per call.

        The server rate-limits loopback traffic (100 requests / 60s by default),
        so polling every active job on every tick would trip a 429. Round-robin
        keeps the request budget flat no matter how long the queue is.
        """
        active = [index for index, snapshot in enumerate(self._rows)
                  if (snapshot.get("status") or "").upper() in ("DOWNLOADING", "PROCESSING", "RETRYING")]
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
        holder = self.table.cellWidget(index, 2)
        if holder and holder.layout().count():
            bar = holder.layout().itemAt(0).widget()
            if isinstance(bar, QProgressBar):
                bar.setValue(int(live.get("percent") or 0))
        self.table.item(index, 3).setText(_fmt_speed(live.get("speedBytesPerSecond")))
        self.table.item(index, 4).setText(_fmt_eta(live.get("etaSeconds")))

    def _on_selection(self) -> None:
        row_index = self.table.currentRow()
        if row_index < 0 or row_index >= len(self._rows):
            self._selected_id = None
            self.detail.setText("Select a download to see its details.")
            for button in (self.cancel_button, self.open_button, self.folder_button, self.save_button):
                button.setEnabled(False)
            return
        snapshot = self._rows[row_index]
        self._selected_id = snapshot.get("id")
        selected = (snapshot.get("status") or "").upper() in ("DOWNLOADING", "PROCESSING", "RETRYING", "QUEUED")
        for button in (self.cancel_button, self.open_button, self.folder_button, self.save_button):
            button.setEnabled(True)
        self.cancel_button.setEnabled(selected)
        self.open_button.setEnabled(bool(snapshot.get("outputPath")))
        self.folder_button.setEnabled(bool(snapshot.get("outputPath")))
        self.save_button.setEnabled(bool(snapshot.get("outputPath")))
        self.detail.setText(
            f"{snapshot.get('title') or snapshot.get('url')}\n\n"
            f"Status   {snapshot.get('status')}\n"
            f"Progress {snapshot.get('progress'):.0f}%\n"
            f"Saved to {snapshot.get('outputPath') or '—'}"
        )

    def _cancel(self) -> None:
        if not self._selected_id:
            return
        try:
            api.cancel(self._selected_id)
            self.notify.emit("Download canceled.", "warning")
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
        self.refresh(force=True)

    def _open_selected(self, folder: bool) -> None:
        path = next((item.get("outputPath") for item in self._rows
                     if item.get("id") == self._selected_id), None)
        if not path:
            QMessageBox.information(self, "Tanzeel", "This download has no saved file yet.")
            return
        _open_path(os.path.dirname(path) if folder else path)

    def _save_copy(self) -> None:
        path = next((item.get("outputPath") for item in self._rows
                     if item.get("id") == self._selected_id), None)
        if not path or not os.path.exists(path):
            QMessageBox.information(self, "Tanzeel", "This download has no saved file yet.")
            return
        target, _ = QFileDialog.getSaveFileName(self, "Save a copy", os.path.basename(path))
        if target:
            import shutil
            shutil.copy2(path, target)

    def _clear_history(self) -> None:
        if QMessageBox.question(self, "Delete history",
                                "Remove completed, failed and cancelled downloads from history?") != QMessageBox.Yes:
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
        source = Card("Find images")
        self.url = QLineEdit()
        self.url.setPlaceholderText("Page URL to scan for images…")
        source.add(self.url)
        analyze = QPushButton("Analyze page")
        analyze.setObjectName("Primary")
        analyze.clicked.connect(self._analyze)
        save = QPushButton("Save selected…")
        save.clicked.connect(self._save_selected)
        source.add_layout(row(analyze, save, 1))
        self.status = QLabel("Images are saved at their original resolution.")
        self.status.setObjectName("Muted")
        source.add(self.status)
        self.add(source)

        self.gallery = QListWidget()
        self.gallery.setViewMode(QListWidget.IconMode)
        self.gallery.setIconSize(QSize(150, 150))
        self.gallery.setResizeMode(QListWidget.Adjust)
        self.gallery.setSpacing(10)
        self.gallery.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.gallery.itemDoubleClicked.connect(lambda _: self._preview_item())
        self.gallery.setMinimumHeight(320)
        self.add(self.gallery)
        self.finish()

    def _analyze(self) -> None:
        url = self.url.text().strip()
        if not url:
            return
        self.status.setText("Scanning the page…")
        if self.runner:
            self.runner(lambda: api.analyze_images(url), lambda result: self._apply_analysis(url, result),
                        lambda message: self.status.setText(message))
            return
        try:
            result = api.analyze_images(url)
        except api.ApiError as error:
            self.status.setText(str(error))
            return
        self._apply_analysis(url, result)

    def _apply_analysis(self, url: str, result: dict) -> None:
        candidates = (result or {}).get("images") or (result or {}).get("candidates") or []
        self._source = url
        self.gallery.clear()
        for candidate in candidates:
            image_url = candidate.get("url") if isinstance(candidate, dict) else str(candidate)
            item = QListWidgetItem(image_url.split("/")[-1][:28])
            item.setData(Qt.UserRole, image_url)
            item.setToolTip(image_url)
            payload = api.thumbnail(image_url)
            if payload:
                pixmap = QPixmap()
                if pixmap.loadFromData(payload):
                    item.setIcon(QIcon(pixmap.scaled(150, 150, Qt.KeepAspectRatio,
                                                    Qt.SmoothTransformation)))
            self.gallery.addItem(item)
        self.status.setText(f"{len(candidates)} images found.")

    def _preview_item(self) -> None:
        item = self.gallery.currentItem()
        if item:
            QMessageBox.information(self, "Image", item.data(Qt.UserRole))

    def _save_selected(self) -> None:
        items = self.gallery.selectedItems()
        if not items:
            self.status.setText("Select one or more images first.")
            return
        target = QFileDialog.getExistingDirectory(self, "Choose where to save the selected images")
        if not target:
            return
        saved = 0
        for item in items:
            try:
                result = api.download_image(item.data(Qt.UserRole), self._source)
                path = result.get("path") or result.get("savedPath")
                if path and os.path.exists(path):
                    import shutil
                    shutil.copy2(path, os.path.join(target, os.path.basename(path)))
                saved += 1
            except api.ApiError as error:
                self.status.setText(str(error))
        self.status.setText(f"Saved {saved} images to {target}")
        self.notify.emit(f"Saved {saved} images.", "success")


class OverviewPage(Page):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("Overview", "Keep an eye on your media engine and connected devices.", parent)
        self.active = StatCard("Active downloads")
        self.queued = StatCard("Queued")
        self.completed = StatCard("Completed")
        self.ready = StatCard("Engine")
        stats = QHBoxLayout()
        stats.setSpacing(10)
        for card in (self.active, self.queued, self.completed, self.ready):
            stats.addWidget(card, 1)
        self.add_layout(stats)

        engine = Card("Media engine")
        self.engine_info = QLabel("Checking media engine…")
        self.engine_info.setObjectName("Muted")
        self.engine_info.setWordWrap(True)
        engine.add(self.engine_info)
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
        show = QPushButton("Show pairing code")
        show.clicked.connect(self._load_qr)
        connect.add_layout(row(show, 1))
        self.add(connect)
        self.finish()

    def refresh(self) -> None:
        try:
            info = api.server_info()
        except api.ApiError as error:
            self.engine_info.setText(str(error))
            self.ready.set_value("offline")
            return
        if self.qr.pixmap().isNull():
            self._load_qr()
        server = info.get("server") or {}
        try:
            history = api.history()
        except api.ApiError:
            history = []
        states = [(item.get("status") or "").upper() for item in history]
        self.active.set_value(str(sum(1 for state in states if state in
                                      ("DOWNLOADING", "PROCESSING", "RETRYING"))))
        self.queued.set_value(str(sum(1 for state in states if state == "QUEUED")))
        self.completed.set_value(str(sum(1 for state in states if state == "COMPLETED")))
        self.ready.set_value("ready" if server.get("isServerRunning") or states else "idle")
        self.engine_info.setText(
            f"Version {server.get('version') or '—'} · Port {server.get('port') or 5000}\n"
            f"Local IP {server.get('localIp') or '—'} · Device {str(server.get('deviceId') or '—')[:8]}"
        )
        self.network_info.setText(
            f"Server running: {'yes' if server.get('isServerRunning') else 'no'} · "
            f"Unreachable devices can pair with the code above."
        )

    def _load_qr(self) -> None:
        payload = api.pairing_qr_png()
        if not payload:
            self.network_info.setText("Pairing code unavailable while the server is starting.")
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(payload):
            self.qr.setPixmap(pixmap.scaled(self.qr.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))


class SettingsPage(Page):
    """Settings with the same surface as the WinForms client."""

    theme_changed = Signal(bool)
    font_changed = Signal(str)
    pref_changed = Signal(str, bool)
    notify = Signal(str, str)

    def __init__(self, preferences: dict | None = None, parent: QWidget | None = None):
        super().__init__("Settings", "Make Tanzeel work the way you do.", parent)
        self.runner = None
        self._prefs = preferences if preferences is not None else {}

        self.tabs = SegmentedTabs(["Appearance", "Behaviour", "Files", "Licensing", "YouTube"])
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
        self.font_size.currentIndexChanged.connect(
            lambda _: self.font_changed.emit(self.font_size.currentData()))
        font_row.addWidget(self.font_size)
        font_row.addStretch(1)
        appearance.add_layout(font_row)
        self.appearance_card = appearance
        self.add(appearance)

        # -- behaviour --------------------------------------------------------
        behaviour = Card("Desktop behaviour")
        self.tray = self._switch("Keep running in the system tray when I close the window",
                                 "close_to_tray", behaviour)
        self.notify_switch = self._switch("Notify me when a download finishes or fails",
                                          "notify_on_completion", behaviour)
        self.clipboard = self._switch("Download copied media links automatically (clipboard monitoring)",
                                      "clipboard_auto_download", behaviour)
        self.startup = self._switch("Start in the background when Windows starts",
                                    "start_with_windows", behaviour)
        self.behaviour_card = behaviour
        self.add(behaviour)

        # -- files ------------------------------------------------------------
        files = Card("Your files")
        self.folder_label = QLabel("—")
        self.folder_label.setObjectName("Muted")
        self.folder_label.setWordWrap(True)
        files.add(self.folder_label)
        open_downloads = QPushButton("Open downloads")
        open_downloads.clicked.connect(lambda: _open_path(self.folder_label.text()))
        open_logs = QPushButton("Open logs")
        open_logs.clicked.connect(lambda: _open_path(self._logs_path()))
        files.add_layout(row(open_downloads, open_logs, 1))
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

        # -- youtube ----------------------------------------------------------
        youtube = Card("YouTube & Authentication")
        youtube.add(QLabel("Sign in once so downloads use your cookies and avoid bot checks."))
        self.cookie_status = QLabel("Checking YouTube cookies…")
        self.cookie_status.setObjectName("Muted")
        self.cookie_status.setWordWrap(True)
        youtube.add(self.cookie_status)
        import_button = QPushButton("Import cookies.txt…")
        import_button.clicked.connect(self._import_cookies)
        sync_button = QPushButton("Open sign-in window")
        sync_button.clicked.connect(self._request_sync)
        clear_button = QPushButton("Clear cookies")
        clear_button.setObjectName("Danger")
        clear_button.clicked.connect(self._clear_cookies)
        youtube.add_layout(row(import_button, sync_button, clear_button, 1))
        self.youtube_card = youtube
        self.add(youtube)

        self.finish()
        self._show_section(0)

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
        return os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Tanzeel", "logs")

    def _show_section(self, index: int) -> None:
        cards = (self.appearance_card, self.behaviour_card, self.files_card,
                 self.license_card, self.youtube_card)
        for position, card in enumerate(cards):
            card.setVisible(position == index)

    # -- actions --------------------------------------------------------------
    def _activate(self) -> None:
        key = self.license_key.text().strip()
        if not key:
            self.notify.emit("Enter a licence key first.", "warning")
            return
        if self.runner:
            self.runner(lambda: api.activate_license(key),
                        lambda result: self._activated(key, result),
                        lambda message: self.notify.emit(message, "danger"))
            return
        try:
            result = api.activate_license(key)
        except api.ApiError as error:
            self.notify.emit(str(error), "danger")
            return
        self._activated(key, result)

    def _activated(self, key: str, result: dict) -> None:
        if result and result.get("success"):
            self.notify.emit(result.get("message") or "License activated.", "success")
            self.license_key.clear()
        else:
            self.notify.emit((result or {}).get("message") or "License was rejected.", "danger")
        self.refresh()

    def _import_cookies(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select cookies.txt", "",
                                              "Cookie files (*.txt);;All files (*.*)")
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

    def _request_sync(self) -> None:
        try:
            api.request_cookie_sync()
            self.notify.emit("Sign-in window requested on the server machine.", "info")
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
        for widget in (self.dark, self.tray, self.notify_switch, self.clipboard, self.startup):
            widget.set_palette_tokens(palette)

    def refresh(self) -> None:
        try:
            status = api.setup_status()
        except api.ApiError as error:
            self.license_badge.set_status("Server offline", "danger")
            self.license_detail.setText(str(error))
        else:
            licensed = bool(status.get("isLicensed"))
            self.license_badge.set_status("Activated" if licensed else "Not activated",
                                          "success" if licensed else "danger")
            configured = status.get("licensingConfigured")
            self.license_detail.setText(
                "Machine hash  " + str(status.get("machineHash") or "—") + "\n"
                + "Licensing server  " + ("configured" if configured
                                          else "not configured (Licensing:BaseUrl)") + "\n"
                + "Local IP  " + str(status.get("localIp") or "—") + " : "
                + str(status.get("port") or 5000)
            )
            downloads = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                                     "Tanzeel", "Downloads")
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
                    "No cookies saved yet. Import cookies.txt or use the sign-in window.")
