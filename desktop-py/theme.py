# -*- coding: utf-8 -*-
"""Apple HIG design tokens and QSS for the Nebula desktop client.

Palette mirrors apple.com and Apple's Human Interface Guidelines:
  Light — #FAFAFA background, #1D1D1F text, #0066CC accent (Apple Blue)
  Dark  — #000000 background, #F5F5F7 text, #2997FF accent (Apple Blue dark)
Font: SF Pro → falls back to Segoe UI Variable → Segoe UI
"""
from __future__ import annotations

# Apple uses SF Pro on macOS; on Windows we fall back through the stack.
FONT_STACK = ("'SF Pro Display', 'SF Pro Text', 'Segoe UI Variable Text', "
              "'Segoe UI Variable', 'Segoe UI', 'Helvetica Neue', 'Arial'")

_PREFERRED = (
    "SF Pro Display", "SF Pro Text",
    "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI",
    "Helvetica Neue", "Arial",
)
_resolved_family: str | None = None


def resolve_family() -> str:
    """Pick the best installed font from the Apple SF Pro fallback stack."""
    global _resolved_family
    if _resolved_family:
        return _resolved_family
    from PySide6.QtGui import QFontDatabase
    available = set(QFontDatabase.families())
    _resolved_family = next((name for name in _PREFERRED if name in available), "Segoe UI")
    return _resolved_family


# ── Apple Light (apple.com) ──────────────────────────────────────────────────
LIGHT = {
    "bg":           "#FAFAFA",   # apple.com page background (near-white)
    "card":         "#FFFFFF",   # card/surface — pure white
    "header":       "#FFFFFF",   # nav bar surface (frosted glass on web → solid here)
    "header2":      "#F2F2F7",   # secondary header / grouped table bg (iOS gray)
    "text":         "#1D1D1F",   # apple.com primary text (not pure black)
    "muted":        "#6E6E73",   # apple.com secondary text
    "accent":       "#0066CC",   # Apple Blue (apple.com links & CTAs)
    "accent_hover": "#004F9F",   # Apple Blue darkened ~15 %
    "success":      "#28A745",   # Apple green (HIG)
    "success_bg":   "#D4EDDA",
    "warning":      "#FF9500",   # Apple orange (HIG)
    "warning_bg":   "#FFF3CD",
    "danger":       "#FF3B30",   # Apple red (HIG)
    "danger_bg":    "#FDDEDE",
    "info":         "#0066CC",   # same as accent
    "info_bg":      "#E3F0FF",
    "input":        "#FFFFFF",
    "border":       "#D2D2D7",   # apple.com hairline divider
    "row_alt":      "#F5F5F7",   # apple.com light-gray section bg
    "row":          "#FFFFFF",
    "selected":     "#E5F0FF",   # light blue wash for selection
}

# ── Apple Dark (Apple HIG dark mode) ────────────────────────────────────────
DARK = {
    "bg":           "#000000",   # true black (iPhone / apple.com dark hero)
    "card":         "#1C1C1E",   # Apple systemGray6 dark — elevated surface
    "header":       "#000000",   # nav bar
    "header2":      "#2C2C2E",   # Apple systemGray5 dark
    "text":         "#F5F5F7",   # apple.com dark-mode copy
    "muted":        "#86868B",   # apple.com dark secondary text
    "accent":       "#2997FF",   # Apple Blue dark variant (apple.com dark CTAs)
    "accent_hover": "#5ABAFF",   # lighter on hover
    "success":      "#30D158",   # Apple green dark
    "success_bg":   "#0A2D18",
    "warning":      "#FF9F0A",   # Apple orange dark
    "warning_bg":   "#2D1E00",
    "danger":       "#FF453A",   # Apple red dark
    "danger_bg":    "#3A0C0A",
    "info":         "#2997FF",
    "info_bg":      "#001E42",
    "input":        "#1C1C1E",
    "border":       "#3A3A3C",   # Apple systemGray4 dark
    "row_alt":      "#2C2C2E",
    "row":          "#1C1C1E",
    "selected":     "#0A2A4A",
}

PALETTES = {"light": LIGHT, "dark": DARK}

STATUS_KINDS = ("success", "warning", "danger", "info", "muted")

# Apple Blue is the accent for both themes (light: #0066CC, dark: #2997FF)
THEME_ACCENTS = {"light": "blue", "dark": "blue"}
FONT_SCALES = {"normal": 0, "large": 1, "xlarge": 2}
FONT_SCALE_LABELS = {"normal": "Normal", "large": "Large", "xlarge": "Extra large"}


def palette(theme_name: str = "light", accent: str | None = None) -> dict:
    """Apple HIG palette. Light uses apple.com colors, dark uses Apple dark-mode colors.

    `accent` is accepted for call-site compatibility and ignored.
    """
    return dict(DARK if theme_name == "dark" else LIGHT)


def status_colors(kind: str, palette: dict) -> tuple[str, str]:
    table = {
        "success": (palette["success"], palette["success_bg"]),
        "warning": (palette["warning"], palette["warning_bg"]),
        "danger":  (palette["danger"],  palette["danger_bg"]),
        "info":    (palette["info"],    palette["info_bg"]),
        "muted":   (palette["muted"],   palette["row_alt"]),
    }
    return table.get(kind, table["info"])


def kind_for_state(state: str) -> str:
    return {
        "COMPLETED":   "success",
        "FAILED":      "danger",
        "QUEUED":      "muted",
        "CANCELED":    "muted",
        "DOWNLOADING": "info",
        "PROCESSING":  "info",
        "RETRYING":    "warning",
    }.get((state or "").upper(), "info")


def qss(p: dict, family: str | None = None, font_offset: int = 0) -> str:
    """Generate Apple HIG-inspired QSS stylesheet.

    Design tokens mirror apple.com:
      • SF Pro font stack (falls back to Segoe UI Variable on Windows)
      • #1D1D1F / #F5F5F7 text, #0066CC / #2997FF Apple Blue accent
      • 12 px border-radius for cards, 20 px for pill buttons
      • #D2D2D7 / #3A3A3C hairline borders
      • Generous 10–16 px padding, airy line-heights
    """
    font = family or resolve_family()
    base_pt = 10 + font_offset
    h1_pt   = 22 + font_offset   # apple.com hero headline
    h2_pt   = 17 + font_offset   # section title
    h3_pt   = 13 + font_offset   # card title
    sm_pt   =  9 + font_offset   # caption / footnote
    return f"""
/* ── Apple HIG global reset ───────────────────────────────────────────────── */
* {{
    font-family: '{font}';
    font-size: {base_pt}pt;
    letter-spacing: 0.01em;
}}
QWidget      {{ background: {p['bg']};  color: {p['text']}; }}
QMainWindow,
QDialog      {{ background: {p['bg']}; }}

/* ── Sidebar — white/black surface, hairline right border ─────────────────── */
#Sidebar {{
    background: {p['header']};
    border-right: 1px solid {p['border']};
}}
#Sidebar QLabel {{ background: transparent; }}

/* Brand name — SF Pro Display heavy */
#Sidebar QLabel#Brand {{
    color: {p['text']};
    font-size: {h1_pt}pt;
    font-weight: 700;
    letter-spacing: -0.5px;
}}
#Sidebar QLabel#BrandSub     {{ color: {p['muted']}; font-size: {sm_pt}pt; }}
#Sidebar QLabel#BrandSection {{
    color: {p['muted']};
    font-size: {sm_pt}pt;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}}

/* Nav items — no border, pill hover */
#Sidebar QPushButton {{
    background: transparent;
    color: {p['muted']};
    border: none;
    border-radius: 10px;
    padding: 10px 14px;
    text-align: left;
    font-size: {base_pt}pt;
    font-weight: 500;
}}
#Sidebar QPushButton:hover    {{ background: {p['row_alt']}; color: {p['text']}; }}
#Sidebar QPushButton:checked  {{ background: {p['selected']}; color: {p['accent']}; font-weight: 600; }}
#Sidebar QPushButton:disabled {{ color: {p['border']}; }}

/* ── Content area ─────────────────────────────────────────────────────────── */
#Content {{ background: {p['bg']}; }}

QLabel#Breadcrumb   {{ color: {p['muted']}; font-size: {sm_pt}pt; }}
QLabel#PageTitle    {{ font-size: {h1_pt}pt; font-weight: 700; letter-spacing: -0.5px; }}
QLabel#PageSubtitle {{ color: {p['muted']}; font-size: {base_pt}pt; font-weight: 400; }}
QLabel#Muted        {{ color: {p['muted']}; }}
QLabel#CardTitle    {{ font-size: {h3_pt}pt; font-weight: 600; }}
QLabel#FieldCaption {{ color: {p['muted']}; font-size: {sm_pt}pt; font-weight: 600; }}
QLabel#StatValue    {{ color: {p['accent']}; font-size: 24pt; font-weight: 700; letter-spacing: -0.5px; }}
QLabel#StatTitle    {{ color: {p['muted']}; font-size: {sm_pt}pt; font-weight: 500; letter-spacing: 0.06em; text-transform: uppercase; }}

/* Cards — white surface, D2D2D7 hairline, 16 px radius (Apple standard) */
QFrame#Card {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 16px;
}}
QFrame#Card QLabel,
QFrame#StatCard QLabel         {{ background: transparent; }}
QFrame#Card QComboBox,
QFrame#Card QLineEdit,
QFrame#Card QPlainTextEdit     {{ background: {p['input']}; }}
QFrame#Card QTableWidget,
QFrame#Card QTableView         {{ background: {p['card']}; }}
QFrame#Card QProgressBar       {{ background: {p['row_alt']}; }}

QFrame#StatCard {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 16px;
}}

/* ── Buttons — Apple pill shape ──────────────────────────────────────────── */
/* Default: outlined, 20 px radius */
QPushButton {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 20px;
    padding: 9px 20px;
    font-weight: 500;
    font-size: {base_pt}pt;
}}
QPushButton:hover   {{ background: {p['row_alt']}; border-color: {p['muted']}; }}
QPushButton:pressed {{ background: {p['selected']}; }}
QPushButton:disabled {{
    color: {p['muted']};
    background: {p['row_alt']};
    border-color: {p['border']};
}}

/* Primary CTA — Apple Blue fill, white text */
QPushButton#Primary {{
    background: {p['accent']};
    color: #FFFFFF;
    border: 1px solid {p['accent']};
    border-radius: 20px;
    font-weight: 600;
}}
QPushButton#Primary:hover   {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
QPushButton#Primary:pressed {{ background: {p['accent_hover']}; }}

/* Destructive */
QPushButton#Danger {{ color: {p['danger']}; border-color: {p['danger_bg']}; }}
QPushButton#Danger:hover {{ background: {p['danger_bg']}; }}

/* Chip / filter pill */
QPushButton#Chip {{
    border-radius: 15px;
    padding: 6px 16px;
    font-weight: 500;
    font-size: {sm_pt}pt;
}}
QPushButton#Chip:checked {{
    background: {p['accent']};
    color: #FFFFFF;
    border-color: {p['accent']};
}}

/* ── Inputs — Apple rounded rect, 1px border, blue focus ring ────────────── */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {p['input']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    padding: 9px 12px;
    selection-background-color: {p['accent']};
    selection-color: #FFFFFF;
}}
QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus,
QPlainTextEdit:focus {{
    border: 1.5px solid {p['accent']};
    outline: none;
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {p['muted']};
    background: {p['row_alt']};
}}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 10px;
    selection-background-color: {p['selected']};
    selection-color: {p['accent']};
    padding: 4px;
}}

/* ── Tables — no border, alternate-row gray ──────────────────────────────── */
QTableWidget, QTableView {{
    background: {p['card']};
    alternate-background-color: {p['row_alt']};
    border: none;
    gridline-color: {p['border']};
    outline: none;
}}
QTableWidget::item {{ padding: 10px 12px; border: none; }}
QTableWidget::item:selected {{ background: {p['selected']}; color: {p['text']}; }}
QHeaderView::section {{
    background: {p['bg']};
    color: {p['muted']};
    border: none;
    border-bottom: 1px solid {p['border']};
    padding: 10px 12px;
    font-weight: 600;
    font-size: {sm_pt}pt;
    letter-spacing: 0.06em;
}}

/* ── Progress bar — Apple thin track (4 px) ──────────────────────────────── */
QProgressBar {{
    background: {p['row_alt']};
    border: none;
    border-radius: 4px;
    height: 4px;
    text-align: center;
    font-size: 0pt;   /* hide percentage label */
}}
QProgressBar::chunk {{
    background: {p['accent']};
    border-radius: 4px;
}}

/* ── Scroll bars — invisible track, rounded thumb ────────────────────────── */
QScrollArea {{ border: none; background: {p['bg']}; }}
QScrollArea > QWidget > QWidget {{ background: {p['bg']}; }}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p['border']};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p['border']};
    border-radius: 4px;
    min-width: 32px;
}}

/* ── Misc widgets ────────────────────────────────────────────────────────── */
QToolTip {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: {sm_pt}pt;
}}
QStatusBar {{
    background: {p['header']};
    color: {p['muted']};
    border-top: 1px solid {p['border']};
    font-size: {sm_pt}pt;
}}
QStatusBar::item {{ border: none; }}

QCheckBox {{
    spacing: 8px;
    color: {p['text']};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {p['border']};
    border-radius: 4px;
    background: {p['input']};
}}
QCheckBox::indicator:checked {{
    background: {p['accent']};
    border-color: {p['accent']};
}}

/* Context menu — vibrancy-like: rounded, padded, hairline border */
QMenu {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 12px;
    padding: 6px 4px;
}}
QMenu::item {{ padding: 7px 20px; border-radius: 8px; margin: 1px 4px; }}
QMenu::item:selected {{ background: {p['selected']}; color: {p['accent']}; }}
QMenu::separator {{
    height: 1px;
    background: {p['border']};
    margin: 4px 12px;
}}

/* List widget */
QListWidget {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 12px;
    padding: 6px;
    outline: none;
}}
QListWidget::item {{ border-radius: 8px; padding: 7px 10px; }}
QListWidget::item:selected {{
    background: {p['selected']};
    color: {p['accent']};
    border: none;
}}

/* Splitter handle — hairline */
QSplitter::handle {{ background: {p['border']}; }}
"""
