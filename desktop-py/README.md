# Tanzeel desktop — PySide6 client

A PySide6 desktop client for the Nebula server, styled with the same design
language as the Pharmacy App (`Pharmacy-App/ui_theme.py`): Windows 11 Fluent
surfaces, teal accent, deep-teal brand bar, status pills.

It is a **client**, not a replacement for the server: it drives the local
`NebulaServer` over loopback HTTP, so start the server first. Loopback requests
skip pairing (`PairingAuthenticationMiddleware`), so no key is needed.

## Requirements

- Windows, Python 3.10+ (developed on 3.12)
- `PySide6` (`pip install PySide6-Essentials`) — only Widgets/Core/Gui are used
- A running Nebula server on `http://127.0.0.1:5000`

## Run

```bat
:: 1. start the server (headless, no WinForms window)
bin\Release\net10.0-windows\win-x64\NebulaServer.exe --headless

:: 2. start the client
pip install PySide6-Essentials
python desktop-py\main.py
```

If the server is not up yet the window still opens and shows
“Engine starting…” until `/api/system/ready` answers.

## Pages

| Page | What it does | Endpoints |
|---|---|---|
| New download | URL, format/quality, toggles, playlist range, advanced (trim, speed limit, proxy, data saver), live preview + thumbnail, start or queue | `GET /api/jobs/preview`, `POST /api/jobs` |
| Downloads | Filter/search, status pills, progress, speed/ETA, cancel, open, save a copy | `GET /api/jobs/history`, `GET /api/jobs/{id}/progress`, `POST /api/jobs/{id}/cancel`, `DELETE /api/jobs/history` |
| Images | Scan a page for images, save the selected ones | `POST /api/images/analyze`, `POST /api/images/download` |
| Overview | Active/queued/completed counts, engine details, pairing QR | `GET /api/jobs/info`, `GET /api/dashboard/qr` |
| Settings | Appearance, behaviour, files, licence activation, YouTube cookies | `GET /api/setup/status`, `POST /api/setup/license`, `GET/POST/DELETE /api/system/cookies*` |

`Ctrl+1` … `Ctrl+5` switch pages.

## Layout

```
desktop-py/
  main.py            window shell, sidebar, polling, theme switching
  pages.py           the five pages
  widgets.py         Card, StatCard, Switch, Badge, StatusPillDelegate
  theme.py           palette tokens + QSS (shared with the pharmacy app)
  api.py             loopback HTTP client for the Nebula server
  tools/render_pages.py   renders every page to PNG for review
```

## Design tokens

Identical hex values to the pharmacy app: canvas `#F3F3F3` / `#202020`,
cards `#FFFFFF` / `#2C2C2C`, ink `#1B1B1B` / `#F2F2F2`, accent `#0D9488` /
`#14B8A6`, brand bar `#0B3B39`, and the success/warning/danger/info pill pairs.
Typography resolves the Arabic-first stack (Cairo → Tajawal → Noto Sans Arabic →
Segoe UI → Tahoma) so Arabic glyphs render if the UI is localized later. The
copy itself is English.

## Render check

```bat
python desktop-py\tools\render_pages.py renders
```

Writes `new-download`, `downloads`, `images`, `overview`, `settings` plus a dark
table render and a 960px wide window. It injects fixture jobs, so it never
downloads anything.

Do **not** verify this app with `QT_QPA_PLATFORM=offscreen` on Windows: that
plugin reports zero font families here and every glyph renders as a box.

## Not done yet

- No tray icon or “close to tray” behaviour (the WinForms client has both).
- License activation is read-only here; activate through the web UI or the
  WinForms settings page.
- Nothing launches this client automatically — it is started by hand as above.

## Request budget

The server rate-limits traffic per IP (100 requests / 60 s by default,
`RateLimiting:PermitLimit`). The client therefore polls one active download per
2.5 s tick (round-robin) and does a full refresh every 12.5 s, which stays near
50 requests/minute even with a long queue.

## Themes: white/black and black/blue

The light theme is **white + black**: pure `#FFFFFF` canvas, white cards, black
text and a black action colour (primary buttons, active navigation pill).
The dark theme is **black + blue**: true `#000000` canvas and sidebar with
`#101010` cards, `#2A2A2A` borders and `#3B82F6` blue as the only accent.

Switch themes with the dark-mode toggle under Settings → Appearance; the whole
window re-themes immediately. A font scale (Normal / Large / Extra large) is
available next to it.

## Navigation and animation

- **NavigationView layout**: TOP items plus Settings pinned to the bottom, an
  animated selection pill (180 ms `OutCubic`), and automatic collapse to an icon
  rail below 1100 px — the pharmacy app's `setMinimumExpandWidth(1100)`.
- **Segmented tabs** on the Settings page (Appearance / Your files / License)
  with a sliding indicator.
- **InfoBar-style toasts** for success and error feedback, plus page cross-fades
  on navigation.

All animation durations are 170–220 ms with `OutCubic`/`InOutQuad`.

## Settings coverage

Settings is split into segmented tabs and now covers the same surface as the
WinForms client:

| Tab | Controls |
|---|---|
| Appearance | dark mode, font size |
| Behaviour | close to tray, completion notifications, clipboard monitoring, start with Windows |
| Files | downloads folder, open downloads, open logs |
| Licensing | live activation state, key field, **Activate license**, refresh |
| YouTube | cookie count / sign-in state, import `cookies.txt`, request sign-in window, clear cookies |

Preferences are stored in `%APPDATA%\Tanzeel\desktop-py.json` (mirroring
`DesktopPreferences.cs`). Tray behaviours are real: closing the window hides to
the tray, finished downloads raise a tray balloon, and clipboard monitoring
queues any copied media link through `POST /api/jobs`.

Two settings are intentionally server-side and only triggered from here: the
YouTube sign-in window and Windows startup registration run through the API and
`HKCU\...\Run` respectively.

## Engine prerequisites (downloads need these)

A download fails with "ModuleNotFoundError" or "ffmpeg.exe not found" when the
server's media engine is missing its runtime:

```bat
python -m pip install requests yt-dlp curl_cffi
```

`ffmpeg.exe` and `ffprobe.exe` must sit next to `NebulaServer.exe` (the engine
looks in the application folder, then on PATH). A static Windows build from
gyan.dev works; copy both binaries into `bin\Release
et10.0-windows\win-x64\`.

Two more behaviours worth knowing:

- Requesting a specific quality (e.g. `720`) on a link that exposes a single
  format fails with "Requested format is not available". Use `best` for direct
  files.
- "Extract vocals" needs the optional Demucs/PyTorch stack, which is not
  installed by default; the job reports the missing module.
