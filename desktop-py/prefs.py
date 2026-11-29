# -*- coding: utf-8 -*-
"""Desktop preferences for the PySide6 client (mirrors DesktopPreferences.cs)."""
from __future__ import annotations

import json
import os

DEFAULTS = {
    "dark": False,
    "close_to_tray": True,
    "notify_on_completion": True,
    "clipboard_auto_download": False,
    "start_with_windows": False,
}


def _path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    directory = os.path.join(base, "Tanzeel")
    os.makedirs(directory, exist_ok=True)
    return os.path.join(directory, "desktop-py.json")


class Preferences(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            with open(_path(), encoding="utf-8") as handle:
                stored = json.load(handle)
            if isinstance(stored, dict):
                self.update({key: stored.get(key, value) for key, value in DEFAULTS.items()})
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        try:
            with open(_path(), "w", encoding="utf-8") as handle:
                json.dump(dict(self), handle, indent=2)
        except OSError:
            pass


# -- Windows startup ---------------------------------------------------------
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "TanzeelDesktop"


def startup_command() -> str:
    launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    python = os.path.join(os.path.dirname(os.sys.executable), "pythonw.exe")
    executable = python if os.path.exists(python) else os.sys.executable
    return f'"{executable}" "{launcher}"'


def startup_enabled() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, _RUN_NAME)
            return bool(value)
    except (ImportError, OSError):
        return False


def set_startup(enabled: bool) -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _RUN_NAME, 0, winreg.REG_SZ, startup_command())
            else:
                try:
                    winreg.DeleteValue(key, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except (ImportError, OSError):
        return False
