# -*- coding: utf-8 -*-
"""Small themed widgets: cards, stat tiles, toggle switch, status pill delegate."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, QSize, Qt, Property
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLayout, QSizePolicy, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QVBoxLayout, QWidget,
)

import theme


class Card(QFrame):
    """Rounded surface with an optional title, mirroring the pharmacy cards."""

    def __init__(self, title: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 14, 18, 14)
        self.body.setSpacing(8)
        if title:
            label = QLabel(title)
            label.setObjectName("CardTitle")
            label.setWordWrap(True)
            self.body.addWidget(label)

    def add(self, widget: QWidget) -> QWidget:
        self.body.addWidget(widget)
        return widget

    def add_layout(self, layout) -> None:
        self.body.addLayout(layout)


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "—", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.setMinimumSize(170, 108)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(2)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("StatValue")
        title_label = QLabel(title)
        title_label.setObjectName("StatTitle")
        layout.addWidget(self.value_label)
        layout.addWidget(title_label)
        layout.addStretch(1)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class Switch(QWidget):
    """Teal pill switch with an animated knob (the WinForms ToggleSwitch port)."""

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self._text = text
        self._checked = False
        self._offset = 0.0
        self._palette = theme.LIGHT
        self.setCursor(Qt.PointingHandCursor)
        self._animation = QPropertyAnimation(self, b"offset", self)
        self._animation.setDuration(140)
        self._animation.setEasingCurve(QEasingCurve.InOutQuad)

    # -- API used by the pages ------------------------------------------------
    def isChecked(self) -> bool:  # noqa: N802 (Qt naming)
        return self._checked

    def setChecked(self, value: bool) -> None:  # noqa: N802
        value = bool(value)
        if value == self._checked:
            return
        self._checked = value
        self._animation.stop()
        self._animation.setStartValue(self._offset)
        self._animation.setEndValue(1.0 if value else 0.0)
        self._animation.start()

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self.update()

    def sizeHint(self) -> QSize:
        metrics = self.fontMetrics()
        return QSize(metrics.horizontalAdvance(self._text) + 62, 30)

    # -- painting -------------------------------------------------------------
    def get_offset(self) -> float:
        return self._offset

    def set_offset(self, value: float) -> None:
        self._offset = value
        self.update()

    offset = Property(float, get_offset, set_offset)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setChecked(not self._checked)
            self.checkedChanged(self._checked)
        super().mouseReleaseEvent(event)

    def checkedChanged(self, checked: bool) -> None:  # overridden by pages
        pass

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        track = QRectF(self.width() - 44, (self.height() - 22) / 2, 40, 22)
        off = self._palette["border"]
        track_color = QColor(self._palette["accent"] if self._checked else off)
        painter.setPen(Qt.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, 11, 11)
        knob_x = track.x() + (20 if self._checked else 2)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(knob_x, track.y() + 2, 18, 18))
        if self._text:
            painter.setPen(QColor(self._palette["text"]))
            painter.drawText(QRectF(0, 0, track.x() - 10, self.height()),
                             Qt.AlignVCenter | Qt.AlignLeft, self._text)
        painter.end()


class StatusPillDelegate(QStyledItemDelegate):
    """Draws the queue status as a pharmacy-style pill instead of plain text."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.palette_tokens = theme.LIGHT

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        state = str(index.data(Qt.DisplayRole) or "")
        kind = theme.kind_for_state(state)
        fore, back = theme.status_colors(kind, self.palette_tokens)

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        background = option.palette.base().color()
        if index.row() % 2 == 1:
            background = QColor(self.palette_tokens["row_alt"])
        if option.state & QStyle.State_Selected:
            background = QColor(self.palette_tokens["selected"])
        painter.fillRect(option.rect, background)

        pill = QRectF(option.rect).adjusted(10, 12, -10, -12)
        path = QPainterPath()
        radius = min(pill.height() / 2, 12)
        path.addRoundedRect(pill, radius, radius)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(back))
        painter.drawPath(path)

        font = QFont(option.font)
        font.setBold(True)
        font.setPointSizeF(max(7.5, font.pointSizeF() - 0.5))
        painter.setFont(font)
        painter.setPen(QColor(fore))
        painter.drawText(pill, Qt.AlignCenter, state.replace("_", " "))
        painter.restore()

    def sizeHint(self, option, index):
        hint = super().sizeHint(option, index)
        hint.setHeight(max(hint.height(), 46))
        return hint


class ProgressBarDelegate(QStyledItemDelegate):
    """Paints a rounded progress bar directly in a table cell (no child-widget lag)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.palette_tokens = theme.LIGHT

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        raw = index.data(Qt.UserRole)
        pct = max(0.0, min(100.0, float(raw if raw is not None else 0.0)))

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        background = option.palette.base().color()
        if index.row() % 2 == 1:
            background = QColor(self.palette_tokens["row_alt"])
        if option.state & QStyle.State_Selected:
            background = QColor(self.palette_tokens["selected"])
        painter.fillRect(option.rect, background)

        bar_rect = QRectF(
            option.rect.left() + 10,
            option.rect.center().y() - 4,
            max(24, option.rect.width() - 20),
            8,
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self.palette_tokens["row_alt"] if index.row() % 2 == 0 else self.palette_tokens["border"]))
        painter.drawRoundedRect(bar_rect, 4, 4)

        if pct > 0:
            fill_w = max(8.0, bar_rect.width() * (pct / 100.0))
            fill_rect = QRectF(bar_rect.left(), bar_rect.top(), min(fill_w, bar_rect.width()), bar_rect.height())
            painter.setBrush(QColor(self.palette_tokens["accent"]))
            painter.drawRoundedRect(fill_rect, 4, 4)
        painter.restore()


class Badge(QWidget):
    """Inline status pill used outside tables (license, engine, cookies)."""

    def __init__(self, text: str = "", kind: str = "info", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Badge")
        self._text = text
        self._kind = kind
        self._palette = theme.LIGHT
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

    def set_status(self, text: str, kind: str) -> None:
        self._text, self._kind = text, kind
        self.updateGeometry()
        self.update()

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.fontMetrics().horizontalAdvance(self._text) + 28, 28)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        fore, back = theme.status_colors(self._kind, self._palette)
        pill = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(back))
        painter.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        painter.setPen(QColor(fore))
        font = QFont(self.font())
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pill, Qt.AlignCenter, self._text)
        painter.end()


def row(*widgets: QWidget | QLayout, spacing: int = 10) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    layout.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        if isinstance(widget, int):
            layout.addStretch(widget)
        elif isinstance(widget, QLayout):
            layout.addLayout(widget)
        else:
            layout.addWidget(widget)
    return layout


def capsule_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("CardTitle")
    return label
