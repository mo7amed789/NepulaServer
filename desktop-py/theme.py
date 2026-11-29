# -*- coding: utf-8 -*-
"""Pharmacy App design tokens and QSS for the Nebula desktop client.

The palette is the same one Pharmacy-App/ui_theme.py uses, so both products
share a visual language: Fluent surfaces, teal accent, deep-teal brand bar.
"""
from __future__ import annotations

FONT_STACK = "'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Segoe UI Variable Text', 'Segoe UI', 'Tahoma'"

_PREFERRED = ("Cairo", "Tajawal", "Noto Sans Arabic", "Noto Kufi Arabic", "Dubai",
              "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Tahoma")
_resolved_family: str | None = None


def resolve_family() -> str:
    """Pick the best installed font, the way the pharmacy app resolves its stack."""
    global _resolved_family
    if _resolved_family:
        return _resolved_family
    from PySide6.QtGui import QFontDatabase
    available = set(QFontDatabase.families())
    _resolved_family = next((name for name in _PREFERRED if name in available), "Segoe UI")
    return _resolved_family

LIGHT = {
    # White + black: pure white surfaces, black text and black action colour.
    "bg": "#FFFFFF",
    "card": "#FFFFFF",
    "header": "#FFFFFF",
    "header2": "#F2F2F2",
    "text": "#000000",
    "muted": "#5F5F5F",
    "accent": "#000000",
    "accent_hover": "#262626",
    "success": "#059669",
    "success_bg": "#D1FAE5",
    "warning": "#D97706",
    "warning_bg": "#FEF3C7",
    "danger": "#DC2626",
    "danger_bg": "#FEE2E2",
    "info": "#2563EB",
    "info_bg": "#DBEAFE",
    "input": "#FFFFFF",
    "border": "#DFDFDF",
    "row_alt": "#F7F7F7",
    "row": "#FFFFFF",
    "selected": "#EDEDED",
}

DARK = {
    # Black + blue: true black surfaces with a single blue action colour.
    "bg": "#000000",
    "card": "#101010",
    "header": "#000000",
    "header2": "#151515",
    "text": "#FFFFFF",
    "muted": "#9A9A9A",
    "accent": "#3B82F6",
    "accent_hover": "#60A5FA",
    "success": "#34D399",
    "success_bg": "#052E22",
    "warning": "#FBBF24",
    "warning_bg": "#3B2A05",
    "danger": "#F87171",
    "danger_bg": "#3F0D0D",
    "info": "#60A5FA",
    "info_bg": "#0B1E3D",
    "input": "#0F0F0F",
    "border": "#2A2A2A",
    "row_alt": "#161616",
    "row": "#101010",
    "selected": "#16243B",
}

PALETTES = {"light": LIGHT, "dark": DARK}


STATUS_KINDS = ("success", "warning", "danger", "info", "muted")

# Each theme owns one accent: black on white, blue on black.
THEME_ACCENTS = {"light": "black", "dark": "blue"}
FONT_SCALES = {"normal": 0, "large": 1, "xlarge": 2}
FONT_SCALE_LABELS = {"normal": "Normal", "large": "Large", "xlarge": "Extra large"}


def palette(theme_name: str = "light", accent: str | None = None) -> dict:
    """Theme palette. Light is white/black, dark is black/blue.

    `accent` is accepted for call-site compatibility and ignored: the accent is
    fixed per theme.
    """
    return dict(DARK if theme_name == "dark" else LIGHT)


def status_colors(kind: str, palette: dict) -> tuple[str, str]:
    table = {
        "success": (palette["success"], palette["success_bg"]),
        "warning": (palette["warning"], palette["warning_bg"]),
        "danger": (palette["danger"], palette["danger_bg"]),
        "info": (palette["info"], palette["info_bg"]),
        "muted": (palette["muted"], palette["row_alt"]),
    }
    return table.get(kind, table["info"])


def kind_for_state(state: str) -> str:
    return {
        "COMPLETED": "success",
        "FAILED": "danger",
        "QUEUED": "muted",
        "CANCELED": "muted",
        "DOWNLOADING": "info",
        "PROCESSING": "info",
        "RETRYING": "warning",
    }.get((state or "").upper(), "info")


def qss(p: dict, family: str | None = None, font_offset: int = 0) -> str:
    font = family or resolve_family()
    base_pt = 10 + font_offset
    return f"""
* {{ font-family: '{font}'; font-size: {base_pt}pt; }}
QWidget {{ background: {p['bg']}; color: {p['text']}; }}
QMainWindow, QDialog {{ background: {p['bg']}; }}

/* ---------- brand sidebar ---------- */
#Sidebar {{ background: {p['header']}; border-right: 1px solid {p['border']}; }}
#Sidebar QLabel {{ background: transparent; }}
#Sidebar QLabel#Brand {{ color: {p['text']}; font-size: 20pt; font-weight: 700; }}
#Sidebar QLabel#BrandSub {{ color: {p['muted']}; font-size: 9pt; }}
#Sidebar QLabel#BrandSection {{ color: {p['muted']}; font-size: 8pt; font-weight: 700; }}
#Sidebar QPushButton {{
    background: transparent; color: {p['muted']}; border: none; border-radius: 8px;
    padding: 10px 12px; text-align: left; font-size: 10pt; font-weight: 600;
}}
#Sidebar QPushButton:hover {{ background: {p['row_alt']}; color: {p['text']}; }}
#Sidebar QPushButton:disabled {{ color: {p['border']}; }}

/* ---------- content ---------- */
#Content {{ background: {p['bg']}; }}
QLabel#Breadcrumb {{ color: {p['muted']}; font-size: 9pt; }}
QLabel#PageTitle {{ font-size: 20pt; font-weight: 700; }}
QLabel#PageSubtitle {{ color: {p['muted']}; font-size: 10pt; }}
QLabel#Muted {{ color: {p['muted']}; }}
QLabel#CardTitle {{ font-size: 12pt; font-weight: 600; }}
QLabel#StatValue {{ color: {p['accent']}; font-size: 22pt; font-weight: 700; }}
QLabel#StatTitle {{ color: {p['muted']}; font-size: 9pt; font-weight: 600; }}

QFrame#Card {{
    background: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px;
}}
QFrame#Card QLabel, QFrame#StatCard QLabel {{ background: transparent; }}
QFrame#Card QComboBox, QFrame#Card QLineEdit, QFrame#Card QPlainTextEdit {{ background: {p['input']}; }}
QFrame#Card QTableWidget, QFrame#Card QTableView {{ background: {p['card']}; }}
QFrame#Card QProgressBar {{ background: {p['row_alt']}; }}
QFrame#StatCard {{
    background: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px;
}}

/* ---------- buttons ---------- */
QPushButton {{
    background: {p['card']}; color: {p['text']}; border: 1px solid {p['border']};
    border-radius: 8px; padding: 8px 16px; font-weight: 600;
}}
QPushButton:hover {{ background: {p['row_alt']}; }}
QPushButton:pressed {{ background: {p['selected']}; }}
QPushButton:disabled {{ color: {p['muted']}; background: {p['row_alt']}; border-color: {p['border']}; }}
QPushButton#Primary {{ background: {p['accent']}; color: #FFFFFF; border: 1px solid {p['accent']}; }}
QPushButton#Primary:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
QPushButton#Danger {{ color: {p['danger']}; border-color: {p['danger_bg']}; }}
QPushButton#Danger:hover {{ background: {p['danger_bg']}; }}
QPushButton#Chip {{ border-radius: 15px; padding: 6px 14px; font-weight: 500; }}
QPushButton#Chip:checked {{ background: {p['accent']}; color: #FFFFFF; border-color: {p['accent']}; }}

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {p['input']}; border: 1px solid {p['border']}; border-radius: 8px;
    padding: 8px 10px; selection-background-color: {p['accent']}; selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border: 1px solid {p['accent']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {p['muted']}; background: {p['row_alt']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {p['card']}; border: 1px solid {p['border']}; border-radius: 8px;
    selection-background-color: {p['accent']}; selection-color: #FFFFFF; padding: 4px;
}}

/* ---------- tables ---------- */
QTableWidget, QTableView {{
    background: {p['card']}; alternate-background-color: {p['row_alt']};
    border: none; gridline-color: {p['border']}; outline: none;
}}
QTableWidget::item {{ padding: 8px 10px; border: none; }}
QTableWidget::item:selected {{ background: {p['selected']}; color: {p['text']}; }}
QHeaderView::section {{
    background: {p['bg']}; color: {p['muted']}; border: none;
    border-bottom: 1px solid {p['border']}; padding: 10px; font-weight: 600; font-size: 9pt;
}}

/* ---------- progress ---------- */
QProgressBar {{ background: {p['row_alt']}; border: none; border-radius: 3px; height: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 3px; }}

/* ---------- misc ---------- */
QScrollArea {{ border: none; background: {p['bg']}; }}
QScrollArea > QWidget > QWidget {{ background: {p['bg']}; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 6px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle:horizontal {{ background: {p['border']}; border-radius: 6px; min-width: 30px; }}
QToolTip {{ background: {p['card']}; color: {p['text']}; border: 1px solid {p['border']}; padding: 6px; }}
QStatusBar {{ background: {p['bg']}; color: {p['muted']}; border-top: 1px solid {p['border']}; }}
QStatusBar::item {{ border: none; }}
QCheckBox {{ spacing: 8px; }}
QMenu {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['selected']}; }}
QListWidget {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px; padding: 8px; outline: none; }}
QListWidget::item {{ border-radius: 8px; padding: 6px; }}
QListWidget::item:selected {{ background: {p['selected']}; color: {p['text']}; border: 1px solid {p['accent']}; }}
QSplitter::handle {{ background: {p['border']}; }}
"""
