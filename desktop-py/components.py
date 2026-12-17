# -*- coding: utf-8 -*-
"""Fluent navigation, segmented tabs and InfoBar-style toasts.

These mirror the qfluentwidgets pieces the pharmacy app relies on:
NavigationView (top group plus Settings pinned to the bottom, collapsible to an
icon rail, animated selection pill), InfoBar toasts and animated page fades.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, QRect, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

import theme

NAV_COLLAPSE_WIDTH = 1100   # pharmacy: setMinimumExpandWidth(1100)
NAV_RAIL_WIDTH = 76
NAV_FULL_WIDTH = 236


class NavIndicator(QFrame):
    """Rounded pill painted behind the active navigation item."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("NavIndicator")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._palette = theme.palette()
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.hide()

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self._restyle()

    def _restyle(self) -> None:
        self.setStyleSheet(
            f"#NavIndicator {{ background: {self._palette['header2']};"
            f" border-left: 3px solid {self._palette['accent_hover']}; border-radius: 8px; }}"
        )

    def slide_to(self, target: QRect, animate: bool = True) -> None:
        # Never animate before the sidebar has been laid out: an invalid start
        # geometry makes Qt interpolate a huge rectangle over the whole panel.
        ready = (target.width() > 0 and target.height() > 0
                 and self.parentWidget() is not None and self.parentWidget().isVisible()
                 and not self.geometry().isNull())
        self._anim.stop()
        if not animate or not ready:
            self.setGeometry(target)
            self.show()
            return
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(target)
        self._anim.start()
        self.show()


class SidebarNav(QWidget):
    """NavigationView-style sidebar: brand, TOP group, BOTTOM group."""

    changed = Signal(int)

    def __init__(self, top_items: list[str], bottom_items: list[str] | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        # A plain QWidget ignores a QSS background unless it is told to paint one;
        # without this the collapsed icon rail falls back to the canvas colour.
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._palette = theme.palette()
        self._collapsed = False
        self._current = 0

        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(20, 26, 16, 18)
        self._column.setSpacing(6)

        self.indicator = NavIndicator(self)

        self.brand = QLabel("↓  Tanzeel")
        self.brand.setObjectName("Brand")
        self.brand_sub = QLabel("Media Downloader")
        self.brand_sub.setObjectName("BrandSub")
        self.section = QLabel("WORKSPACE")
        self.section.setObjectName("BrandSection")
        self._column.addWidget(self.brand)
        self._column.addWidget(self.brand_sub)
        self._column.addSpacing(18)
        self._column.addWidget(self.section)
        self._column.addSpacing(6)

        self.buttons: list[QPushButton] = []
        self._labels: list[str] = []
        self._icons: list[str] = []
        for index, label in enumerate(top_items):
            self._add_item(index, label)
        self._column.addStretch(1)

        self._bottom: list[QPushButton] = []
        for offset, label in enumerate(bottom_items or []):
            index = len(top_items) + offset
            button = self._add_item(index, label, bottom=True)
            self._bottom.append(button)

        self.hint = QLabel("Ctrl+1…5  jump between pages")
        self.hint.setObjectName("BrandSub")
        self.status = QLabel("●  Engine starting")
        self.status.setObjectName("BrandSub")
        self._column.addWidget(self.hint)
        self._column.addWidget(self.status)

    # -- construction ---------------------------------------------------------
    def _add_item(self, index: int, label: str, bottom: bool = False) -> QPushButton:
        icon, text = (label.split("  ", 1) + [""])[:2] if "  " in label else ("", label)
        button = QPushButton(label)
        button.setCheckable(False)
        button.setCursor(Qt.PointingHandCursor)
        button.setProperty("navIndex", index)
        button.installEventFilter(self)
        button.clicked.connect(lambda _=False, i=index: self.set_index(i, emit=True))
        self._labels.append(label)
        self._icons.append(icon)
        self.buttons.append(button)
        if bottom:
            self._column.addWidget(button)
        else:
            self._column.addWidget(button)
        return button

    def eventFilter(self, watched, event):  # noqa: N802
        if event.type() == QEvent.Enter and watched in self.buttons:
            self._hover(watched, True)
        elif event.type() == QEvent.Leave and watched in self.buttons:
            self._hover(watched, False)
        return super().eventFilter(watched, event)

    def _hover(self, button: QPushButton, entered: bool) -> None:
        if self.buttons.index(button) == self._current:
            return
        colour = self._palette["header2"] if entered else "transparent"
        foreground = self._palette["header_fg"] if entered else "#CFE2E0"
        button.setStyleSheet(f"background: {colour}; color: {foreground}; border: none;")

    # -- state ----------------------------------------------------------------
    def set_index(self, index: int, emit: bool = False, animate: bool = True) -> None:
        self._current = index
        animate = animate and self.isVisible()
        for button in self.buttons:
            active = button.property("navIndex") == index
            button.setStyleSheet(
                "background: transparent; color: #FFFFFF; border: none;"
                if active else "background: transparent; color: #CFE2E0; border: none;"
            )
        target = next((b for b in self.buttons if b.property("navIndex") == index), None)
        if target is not None:
            self.indicator.slide_to(QRect(8, target.y(), self.width() - 16, target.height()), animate)
            for button in self.buttons:
                button.raise_()
        if emit:
            self.changed.emit(index)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.set_index(self._current, animate=False)

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self.indicator.set_palette_tokens(palette)
        self.set_index(self._current, animate=False)

    def set_collapsed(self, collapsed: bool) -> None:
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        for button, label, icon in zip(self.buttons, self._labels, self._icons):
            button.setText(icon or label)
            button.setToolTip(label if collapsed else "")
            button.setStyleSheet(button.styleSheet() + ("padding-left: 16px;" if collapsed else ""))
        self.brand.setText("↓" if collapsed else "↓  Tanzeel")
        self.brand_sub.setVisible(not collapsed)
        self.section.setVisible(not collapsed)
        self.hint.setVisible(not collapsed)
        self.status.setVisible(not collapsed)
        self.set_index(self._current, animate=False)

    def set_status(self, text: str) -> None:
        self.status.setText(text)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.set_index(self._current, animate=False)


class SegmentedTabs(QWidget):
    """Segmented pill tabs with a sliding indicator (pharmacy settings style)."""

    changed = Signal(int)

    def __init__(self, titles: list[str], parent=None):
        super().__init__(parent)
        self._palette = theme.palette()
        self._current = 0
        # A stylesheet background only paints on a plain QWidget subclass with
        # WA_StyledBackground, and the control must span the full card width.
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(36)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(2)

        self.indicator = QFrame(self)
        self.indicator.setObjectName("SegmentIndicator")
        self.indicator.setAttribute(Qt.WA_TransparentForMouseEvents)

        self.buttons = []
        for index, title in enumerate(titles):
            button = QPushButton(title)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, i=index: self.set_index(i, emit=True))
            self._layout.addWidget(button, 1)
            self.buttons.append(button)
        self._restyle()

    def _restyle(self) -> None:
        self.indicator.setStyleSheet(
            f"#SegmentIndicator {{ background: {self._palette['card']};"
            f" border: 1px solid {self._palette['border']}; border-radius: 15px; }}"
        )
        for index, button in enumerate(self.buttons):
            active = index == self._current
            button.setStyleSheet(
                "background: transparent; border: none; padding: 6px 8px; font-weight: 600;"
                + (f" color: {self._palette['accent']};" if active else f" color: {self._palette['muted']};")
            )

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self.setStyleSheet(
            f"SegmentedTabs {{ background: {palette['row_alt']}; border-radius: 17px;"
            f" border: 1px solid {palette['border']}; }}"
        )
        self._restyle()
        self.set_index(self._current, animate=False)

    def set_index(self, index: int, emit: bool = False, animate: bool = True) -> None:
        self._current = index
        animate = animate and self.isVisible()
        self._restyle()
        button = self.buttons[index]
        target = QRect(button.geometry())
        if animate and not self.indicator.geometry().isNull():
            animation = QPropertyAnimation(self.indicator, b"geometry", self)
            animation.setDuration(170)
            animation.setEasingCurve(QEasingCurve.OutCubic)
            animation.setStartValue(self.indicator.geometry())
            animation.setEndValue(target)
            animation.start(QPropertyAnimation.DeleteWhenStopped)
        else:
            self.indicator.setGeometry(target)
        self.indicator.show()
        self.indicator.lower()
        if emit:
            self.changed.emit(index)

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self.set_index(self._current, animate=False)


class Toast(QFrame):
    """InfoBar-style toast: fades and drops in at the top centre, then leaves."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._palette = theme.palette()
        self._kind = "info"
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        self.label = QLabel("")
        self.label.setWordWrap(True)
        layout.addWidget(self.label)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._effect.setOpacity(0.0)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)

    def set_palette_tokens(self, palette: dict) -> None:
        self._palette = palette
        self._restyle()

    def _restyle(self) -> None:
        fore, back = theme.status_colors(self._kind, self._palette)
        self.setStyleSheet(
            f"#Toast {{ background: {self._palette['card']}; border: 1px solid {self._palette['border']};"
            f" border-radius: 10px; }}"
            f"#Toast QLabel {{ color: {fore}; background: transparent; font-weight: 600; }}"
        )

    def show_message(self, text: str, kind: str = "info", duration: int = 2500) -> None:
        self._kind = kind if kind in theme.STATUS_KINDS else "info"
        self._restyle()
        self.label.setText(text)
        self.adjustSize()
        self.setFixedWidth(min(520, max(220, self.label.sizeHint().width() + 40)))
        parent = self.parentWidget()
        x = max(12, (parent.width() - self.width()) // 2)
        self.move(x, 16)
        self.show()
        self.raise_()
        animation = QPropertyAnimation(self._effect, b"opacity", self)
        animation.setDuration(180)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.start(QPropertyAnimation.DeleteWhenStopped)
        self._timer.start(duration)

    def _fade_out(self) -> None:
        animation = QPropertyAnimation(self._effect, b"opacity", self)
        animation.setDuration(220)
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.finished.connect(self.hide)
        animation.start(QPropertyAnimation.DeleteWhenStopped)


def fade_in(widget: QWidget, duration: int = 180) -> None:
    """Cross-fade a page in, the way NavigationView swaps interfaces."""
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.setStartValue(0.25)
    animation.setEndValue(1.0)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    animation.start(QPropertyAnimation.DeleteWhenStopped)
