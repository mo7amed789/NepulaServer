# -*- coding: utf-8 -*-
"""Embedded lifecycle manager for the local NebulaServer backend on Windows."""
from __future__ import annotations

import collections
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

import api


def find_repo_root() -> Path:
    """Resolve the NepulaServer root directory for source and frozen runs."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        for candidate in (exe_dir, exe_dir.parent, exe_dir.parent.parent):
            if (candidate / "NebulaServer.exe").exists() or (candidate / "bin").exists():
                return candidate
        return exe_dir
    return Path(__file__).resolve().parent.parent


def find_app_icon() -> Path | None:
    """Locate app.ico across frozen bundle and repository roots."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "app.ico")
    root = find_repo_root()
    candidates.extend([
        root / "app.ico",
        root / "Assets" / "icon.ico",
        Path(__file__).resolve().parent / "app.ico",
    ])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


class ServerManager:
    """Starts and supervises NebulaServer.exe --headless when running locally."""

    def __init__(self, max_log_lines: int = 500):
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()
        self._logs: collections.deque[str] = collections.deque(maxlen=max_log_lines)
        self._reader_thread: threading.Thread | None = None
        self._last_error: str = ""
        self._binary_path: str = ""

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def binary_path(self) -> str:
        return self._binary_path

    def is_managed_running(self) -> bool:
        with self._lock:
            return self._process is not None and self._process.poll() is None

    def recent_logs(self) -> str:
        with self._lock:
            return "\n".join(self._logs)

    def _append_log(self, line: str) -> None:
        with self._lock:
            self._logs.append(line.rstrip("\r\n"))

    def _resolve_launch_command(self, server_url: str) -> tuple[list[str], Path, dict[str, str]] | None:
        root = find_repo_root()
        parsed = urllib.parse.urlparse(server_url or api.get_base_url())
        port = parsed.port or (443 if parsed.scheme == "https" else 5000)
        host = parsed.hostname or "127.0.0.1"

        candidates = [
            root / "NebulaServer.exe",
            root / "bin" / "Release" / "net10.0-windows" / "win-x64" / "NebulaServer.exe",
            root / "bin" / "Debug" / "net10.0-windows" / "win-x64" / "NebulaServer.exe",
        ]
        exe_path = next((p for p in candidates if p.is_file()), None)

        env = dict(os.environ)
        # Ensure ffmpeg, ffprobe, and venv Python are discoverable by the server.
        extra_paths: list[str] = [str(root)]
        venv_scripts = root / ".venv" / "Scripts"
        if venv_scripts.is_dir():
            extra_paths.insert(0, str(venv_scripts))
        if exe_path is not None:
            extra_paths.insert(0, str(exe_path.parent))
        env["PATH"] = os.pathsep.join(extra_paths) + os.pathsep + env.get("PATH", "")

        if port != 5000:
            env["Server__Port"] = str(port)
        if host in ("127.0.0.1", "localhost"):
            # Preserve 0.0.0.0 when default so Android LAN pairing works unless user binds differently.
            pass
        else:
            env["Server__Host"] = host

        if exe_path is not None:
            self._binary_path = str(exe_path)
            return ([str(exe_path), "--headless"], exe_path.parent, env)

        csproj = root / "NebulaServer.csproj"
        dotnet = shutil.which("dotnet")
        if csproj.is_file() and dotnet:
            self._binary_path = f"{dotnet} run --project {csproj}"
            return ([dotnet, "run", "--project", str(csproj), "--", "--headless"], root, env)

        self._last_error = (
            "NebulaServer.exe was not found. Build the server with "
            "`dotnet build NebulaServer.csproj -c Release` or start it externally."
        )
        return None

    def ensure_started(self, server_url: str) -> bool:
        """Start the local backend if unreachable and not already managed."""
        parsed = urllib.parse.urlparse(server_url or api.get_base_url())
        if parsed.hostname not in (None, "", "127.0.0.1", "localhost", "::1"):
            self._append_log(f"[manager] Remote server configured ({server_url}); skipping local launch.")
            return False

        if api.server_ready():
            self._append_log("[manager] Local NebulaServer is already online.")
            return True

        with self._lock:
            if self._process is not None and self._process.poll() is None:
                return True

        cmd_spec = self._resolve_launch_command(server_url)
        if cmd_spec is None:
            self._append_log(f"[manager] {self._last_error}")
            return False

        cmd, cwd, env = cmd_spec
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creation_flags,
            )
        except OSError as exc:
            self._last_error = f"Failed to start NebulaServer: {exc}"
            self._append_log(f"[manager] {self._last_error}")
            return False

        with self._lock:
            self._process = proc
            self._last_error = ""
            self._logs.append(f"[manager] Started backend PID {proc.pid}: {' '.join(cmd)}")

        reader = threading.Thread(target=self._pump_output, args=(proc,), daemon=True)
        reader.start()
        self._reader_thread = reader
        return True

    def _pump_output(self, proc: subprocess.Popen) -> None:
        stream = proc.stdout
        if stream is None:
            return
        try:
            for line in stream:
                self._append_log(line)
        except Exception:
            pass
        finally:
            code = proc.poll()
            if code is not None:
                self._append_log(f"[manager] Backend process exited with code {code}.")

    def stop(self) -> None:
        with self._lock:
            proc = self._process
            self._process = None
        if proc is None or proc.poll() is not None:
            return
        self._append_log("[manager] Stopping managed NebulaServer…")
        try:
            proc.terminate()
            proc.wait(timeout=4.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def restart(self, server_url: str) -> bool:
        self.stop()
        return self.ensure_started(server_url)
