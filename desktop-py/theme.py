# -*- coding: utf-8 -*-
"""Pharmacy-App design tokens and QSS for the Nebula desktop client.

The palette is the same one Pharmacy-App/ui_theme.py and mobile.html use, so
both products share one visual language: Windows 11 Fluent surfaces, teal
accent, deep-teal brand bar, Arabic-first typography.

  Light — #F3F3F3 canvas, #FFFFFF cards, #1B1B1B text, #0D9488 teal accent
  Dark  — #202020 canvas, #2C2C2C cards, #F2F2F2 text, #14B8A6 teal accent
  Header — deep teal gradient #0B3B39 → #082B2A (kept in both themes)
"""
from __future__ import annotations

# Arabic-first stack: purpose-built Arabic UI faces when installed, then the
# Windows Arabic-capable system UI fonts.  The resolved face leads and the rest
# travel with it through QFont.setFamilies() so missing glyphs fall through.
_PREFERRED = (
    "Cairo",
    "Tajawal",
    "Noto Sans Arabic",
    "Noto Kufi Arabic",
    "Dubai",
    "Segoe UI Variable Text",
    "Segoe UI Variable",
    "Segoe UI",
    "Tahoma",
    "Arial",
    "DejaVu Sans",
)
FONT_STACK = ("'Cairo', 'Tajawal', 'Noto Sans Arabic', 'Noto Kufi Arabic', 'Dubai', "
              "'Segoe UI Variable Text', 'Segoe UI Variable', 'Segoe UI', 'Tahoma'")

_resolved_family: str | None = None


def resolve_family() -> str:
    """Pick the best installed font from the pharmacy Arabic-first stack."""
    global _resolved_family
    if _resolved_family:
        return _resolved_family
    from PySide6.QtGui import QFontDatabase
    available = set(QFontDatabase.families())
    _resolved_family = next((name for name in _PREFERRED if name in available), "Segoe UI")
    return _resolved_family


def font_fallbacks(family: str | None = None) -> list[str]:
    """Ordered family list for QFont.setFamilies(): UI face first, then the
    remaining Arabic-capable faces from the pharmacy stack."""
    first = family or resolve_family()
    return [first] + [name for name in _PREFERRED if name != first]


# ── Pharmacy Light ───────────────────────────────────────────────────────────
LIGHT = {
    "name":         "light",
    "bg":           "#F3F3F3",   # Fluent canvas
    "card":         "#FFFFFF",   # card / elevated surface
    "header":       "#0B3B39",   # brand deep teal (header bar start)
    "header2":      "#082B2A",   # brand deep teal (header bar end)
    "header_fg":    "#FFFFFF",   # text on the brand bar
    "text":         "#1B1B1B",
    "muted":        "#616161",
    "accent":       "#0D9488",   # teal accent
    "accent_hover": "#14B8A6",
    "success":      "#059669",
    "success_bg":   "#D1FAE5",
    "warning":      "#D97706",
    "warning_bg":   "#FEF3C7",
    "danger":       "#DC2626",
    "danger_bg":    "#FEE2E2",
    "info":         "#2563EB",
    "info_bg":      "#DBEAFE",
    "input":        "#FFFFFF",
    "border":       "#E0E0E0",
    "row_alt":      "#F7F7F7",
    "row":          "#FFFFFF",
    "selected":     "#DCEAF7",
}

# ── Pharmacy Dark ────────────────────────────────────────────────────────────
DARK = {
    "name":         "dark",
    "bg":           "#202020",
    "card":         "#2C2C2C",
    "header":       "#0B3B39",   # branded header keeps the teal in both themes
    "header2":      "#082B2A",
    "header_fg":    "#FFFFFF",
    "text":         "#F2F2F2",
    "muted":        "#B8B8B8",
    "accent":       "#14B8A6",
    "accent_hover": "#2DD4BF",
    "success":      "#34D399",
    "success_bg":   "#052E22",
    "warning":      "#FBBF24",
    "warning_bg":   "#3B2A05",
    "danger":       "#F87171",
    "danger_bg":    "#3F0D0D",
    "info":         "#60A5FA",
    "info_bg":      "#0B1E3D",
    "input":        "#3A3A3A",
    "border":       "#4B4B4B",
    "row_alt":      "#323232",
    "row":          "#2C2C2C",
    "selected":     "#3B4C5E",
}

# The pharmacy app's four selectable accents, including their header shades.
ACCENTS = {
    "teal":   {"label": "Teal (default)", "accent": "#0D9488", "hover": "#14B8A6", "header": "#0B3B39", "header2": "#082B2A"},
    "blue":   {"label": "Electric blue",  "accent": "#3B82F6", "hover": "#60A5FA", "header": "#1E3A8A", "header2": "#172554"},
    "green":  {"label": "Emerald",        "accent": "#10B981", "hover": "#34D399", "header": "#064E3B", "header2": "#022C22"},
    "violet": {"label": "Violet",         "accent": "#8B5CF6", "hover": "#A78BFA", "header": "#4C1D95", "header2": "#2E1065"},
}

PALETTES = {"light": LIGHT, "dark": DARK}

STATUS_KINDS = ("success", "warning", "danger", "info", "muted")

# Teal is the default accent for both themes, as in Pharmacy-App.
THEME_ACCENTS = {"light": "teal", "dark": "teal"}
FONT_SCALES = {"normal": 0, "large": 1, "xlarge": 2}
FONT_SCALE_LABELS = {"normal": "Normal", "large": "Large", "xlarge": "Extra large"}

# Short aliases used by the pharmacy app's own palette dictionary.
_ALIASES = {
    "card_bg": "card",
    "header_bg": "header",
    "header_bg2": "header2",
    "input_bg": "input",
    "row_bg": "row",
    "selected_bg": "selected",
}


def palette(theme_name: str = "light", accent: str | None = None) -> dict:
    """Base palette plus the selected accent, like ui_theme.palette()."""
    base = dict(DARK if theme_name == "dark" else LIGHT)
    chosen = ACCENTS.get(str(accent or "teal"), ACCENTS["teal"])
    base["accent"] = chosen["accent"]
    base["accent_hover"] = chosen["hover"]
    base["header"] = chosen["header"]
    base["header2"] = chosen["header2"]
    for alias, key in _ALIASES.items():
        base[alias] = base[key]
    return base


def status_colors(kind: str, palette: dict) -> tuple[str, str]:
    table = {
        "success": (palette["success"], palette["success_bg"]),
        "warning": (palette["warning"], palette["warning_bg"]),
        "danger":  (palette["danger"],  palette["danger_bg"]),
        "error":   (palette["danger"],  palette["danger_bg"]),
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
    """Generate the pharmacy Fluent QSS stylesheet.

    Design tokens mirror Pharmacy-App/ui_theme.py + mobile.html:
      • Arabic-first font stack (Cairo → Tajawal → Segoe UI → Tahoma)
      • deep-teal brand sidebar gradient (#0B3B39 → #082B2A)
      • teal accent (#0D9488 / #14B8A6), white cards, #E0E0E0 hairlines
      • Fluent radii: 12 px cards, 8 px buttons and inputs
    """
    font = family or resolve_family()
    base_pt = 10 + font_offset
    h1_pt   = 20 + font_offset   # page title
    h2_pt   = 15 + font_offset   # section title
    h3_pt   = 12 + font_offset   # card title
    sm_pt   =  9 + font_offset   # caption / footnote
    return f"""
/* ── Pharmacy Fluent global reset ─────────────────────────────────────────── */
* {{
    font-family: '{font}';
    font-size: {base_pt}pt;
}}
QWidget      {{ background: {p['bg']};  color: {p['text']}; }}
QMainWindow,
QDialog      {{ background: {p['bg']}; }}

/* ── Sidebar — branded deep-teal header bar (same in light and dark) ──────── */
#Sidebar {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {p['header']}, stop:1 {p['header2']});
    border-right: none;
}}
#Sidebar QLabel {{ background: transparent; }}

/* Brand name — white on deep teal */
#Sidebar QLabel#Brand {{
    color: {p['header_fg']};
    font-size: {h1_pt}pt;
    font-weight: 700;
}}
#Sidebar QLabel#BrandSub {{ color: #9FC0BE; font-size: {sm_pt}pt; }}
#Sidebar QLabel#BrandSection {{
    color: #7FA8A6;
    font-size: {sm_pt}pt;
    font-weight: 700;
    letter-spacing: 0.08em;
}}

/* Nav items — transparent by default, white text, deep-teal active pill */
#Sidebar QPushButton {{
    background: transparent;
    color: #CFE2E0;
    border: none;
    border-radius: 8px;
    padding: 10px 12px;
    text-align: left;
    font-size: {base_pt}pt;
    font-weight: 600;
}}
#Sidebar QPushButton:hover    {{ background: {p['header2']}; color: {p['header_fg']}; }}
#Sidebar QPushButton:checked  {{
    background: {p['header2']};
    color: {p['header_fg']};
    border-left: 3px solid {p['accent_hover']};
}}
#Sidebar QPushButton:disabled {{ color: #6E8B89; }}

/* ── Content area ─────────────────────────────────────────────────────────── */
#Content {{ background: {p['bg']}; }}

QLabel#Breadcrumb   {{ color: {p['muted']}; font-size: {sm_pt}pt; }}
QLabel#PageTitle    {{ font-size: {h1_pt}pt; font-weight: 700; }}
QLabel#PageSubtitle {{ color: {p['muted']}; font-size: {base_pt}pt; font-weight: 400; }}
QLabel#Muted        {{ color: {p['muted']}; }}
QLabel#CardTitle    {{ font-size: {h3_pt}pt; font-weight: 600; }}
QLabel#FieldCaption {{ color: {p['muted']}; font-size: {sm_pt}pt; font-weight: 600; }}
QLabel#StatValue    {{ color: {p['accent']}; font-size: 22pt; font-weight: 700; }}
QLabel#StatTitle    {{ color: {p['muted']}; font-size: {sm_pt}pt; font-weight: 600; }}

/* Cards — white surface, #E0E0E0 hairline, 12 px Fluent radius */
QFrame#Card {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 12px;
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
    border-radius: 12px;
}}

/* ── Buttons — Fluent 8 px radius ─────────────────────────────────────────── */
QPushButton {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: {base_pt}pt;
}}
QPushButton:hover   {{ background: {p['row_alt']}; }}
QPushButton:pressed {{ background: {p['selected']}; }}
QPushButton:disabled {{
    color: {p['muted']};
    background: {p['row_alt']};
    border-color: {p['border']};
}}

/* Primary CTA — teal fill, white text */
QPushButton#Primary {{
    background: {p['accent']};
    color: #FFFFFF;
    border: 1px solid {p['accent']};
    border-radius: 8px;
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
    padding: 6px 14px;
    font-weight: 500;
    font-size: {sm_pt}pt;
}}
QPushButton#Chip:checked {{
    background: {p['accent']};
    color: #FFFFFF;
    border-color: {p['accent']};
}}

/* ── Inputs — Fluent rounded rect, 1 px border, teal focus ────────────────── */
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
    background: {p['input']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 8px 10px;
    selection-background-color: {p['accent']};
    selection-color: #FFFFFF;
}}
QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus,
QPlainTextEdit:focus {{
    border: 1px solid {p['accent']};
    outline: none;
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {p['muted']};
    background: {p['row_alt']};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    selection-background-color: {p['accent']};
    selection-color: #FFFFFF;
    padding: 4px;
}}

/* ── Tables — no outer border, alternate-row gray ─────────────────────────── */
QTableWidget, QTableView {{
    background: {p['card']};
    alternate-background-color: {p['row_alt']};
    border: none;
    gridline-color: {p['border']};
    outline: none;
}}
QTableWidget::item {{ padding: 8px 10px; border: none; }}
QTableWidget::item:selected {{ background: {p['selected']}; color: {p['text']}; }}
QHeaderView::section {{
    background: {p['bg']};
    color: {p['muted']};
    border: none;
    border-bottom: 1px solid {p['border']};
    padding: 10px;
    font-weight: 600;
    font-size: {sm_pt}pt;
}}

/* ── Progress bar — Fluent 6 px track ─────────────────────────────────────── */
QProgressBar {{
    background: {p['row_alt']};
    border: none;
    border-radius: 3px;
    height: 6px;
    text-align: center;
    font-size: 0pt;   /* hide percentage label */
}}
QProgressBar::chunk {{
    background: {p['accent']};
    border-radius: 3px;
}}

/* ── Scroll bars — transparent track, rounded thumb ───────────────────────── */
QScrollArea {{ border: none; background: {p['bg']}; }}
QScrollArea > QWidget > QWidget {{ background: {p['bg']}; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p['border']};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {p['border']};
    border-radius: 4px;
    min-width: 30px;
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
    background: {p['bg']};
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
    border: 1px solid {p['border']};
    border-radius: 4px;
    background: {p['input']};
}}
QCheckBox::indicator:checked {{
    background: {p['accent']};
    border-color: {p['accent']};
}}

/* Context menu — rounded, padded, hairline border */
QMenu {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['selected']}; color: {p['text']}; }}
QMenu::separator {{
    height: 1px;
    background: {p['border']};
    margin: 4px 10px;
}}

/* List widget */
QListWidget {{
    background: {p['card']};
    border: 1px solid {p['border']};
    border-radius: 8px;
    padding: 4px;
    outline: none;
}}
QListWidget::item {{ border-radius: 6px; padding: 6px 8px; }}
QListWidget::item:selected {{
    background: {p['selected']};
    color: {p['text']};
    border: none;
}}

/* Splitter handle — hairline */
QSplitter::handle {{ background: {p['border']}; }}
"""
