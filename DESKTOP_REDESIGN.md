# Tanzeel native desktop redesign

The desktop uses Windows Forms controls and the existing media services directly. No embedded browser is required. The six-page Tanzeel Enterprise Redesign brief supplied on November 2, 2026 is the visual reference; its sample jobs and statistics are not production data.

Implemented: IBM Plex Sans/Mono bundled privately with their OFL license, dark navigation, breadcrumbs, responsive cards, guided source/format flow, metadata quality choices, live size/format summary, queue actions with disabled states, status badges and progress bars, media thumbnails, image selection gallery, runtime/queue overview, pairing QR, settings toggles and section links.

Thumbnails are loaded asynchronously with four concurrent requests, a 20-second timeout, a 10 MB transfer limit, public-address validation, and cancellation when controls are replaced or disposed. Older requests cannot replace a newer selection. Unsupported image formats show a fallback without blocking downloads. Get media info retries a failed thumbnail.

Run `dotnet run --project Tools/DesktopChecks -c Release -- <render-directory>` for native layout, option validation, retention and live HTTPS thumbnail checks. This check uses a separate data directory and renders both 1180px and 960px windows. It needs internet access for the real thumbnail check. Run `Python/python.exe Tools/test-server-smoke.py` for the existing server smoke checks.

Launch `bin/Release/net10.0-windows/win-x64/NebulaServer.exe`. Keep the output folder intact. A development build resolves the Python runtime from this repository; use `dotnet publish -c Release` to package the bundled runtime for another computer.

The word Enterprise describes the requested redesign. This change does not certify the application for organizational deployment, add SSO, or change the existing LAN authentication policy.

## Visual language: Pharmacy App parity

The desktop now uses the Pharmacy Enterprise tokens (`Pharmacy-App/ui_theme.py`) so both products read as one family:

- Palette: canvas `#F3F3F3` (`#202020` dark), cards `#FFFFFF` (`#2C2C2C`), ink `#1B1B1B` (`#F2F2F2`), muted `#616161` (`#A9A9A9`), border `#E0E0E0` (`#454545`), accent `#0D9488` (`#14B8A6`) and the shared brand header `#0B3B39`.
- Status pills reuse the pharmacy success/warning/danger/info pairs (foreground plus tinted background) in the queue grid.
- Tables follow the pharmacy grid: 42px muted header, 44px rows, `#F7F7F7` alternating rows, `#DCEAF7` selection with ink text.
- Typography resolves the Arabic-first stack (Cairo, Tajawal, Noto Sans Arabic, Dubai, Segoe UI Variable, Segoe UI, Tahoma) and falls back to the bundled IBM Plex files, so Arabic glyphs render correctly if the app is later localized.
- Inputs sit in rounded frames with the Fluent focus ring; containers inside cards inherit the card surface instead of the canvas colour.

The desktop copy remains English and left-to-right. Only the visual language follows the pharmacy app; Arabic RTL localization is a separate change.

## PySide6 client (`desktop-py/`)

A second desktop front-end written in Python with PySide6 and a QSS theme, using
the same pharmacy tokens as the WinForms client. It talks to the local server over
loopback HTTP (no pairing required) and covers the same five pages: New download,
Downloads, Images, Overview and Settings.

Run it with `python desktop-py/main.py` while the server is running; see
`desktop-py/README.md` for the page-to-endpoint table, the render check
(`desktop-py/tools/render_pages.py`) and current gaps (no tray icon, read-only
license state).

## Local licensing

`appsettings.json` ships with `Licensing:BaseUrl` empty, so licensing is disabled
until an install is pointed at a real NebulaLicensingServer. `Development` runs
instead target a licensing server on the workstation:

```bat
scriptsun-local-licensed.bat     :: licensing -> http://localhost:5244
```

Release builds deliberately skip `appsettings.Development.json`, so the local
URL is passed as `Licensing__BaseUrl` by that script rather than baked into a
shipped config file.

Run NebulaLicensingServer locally with SQLite (see its `docs/LOCAL_SETUP.md`),
then activate once:

```bat
curl -X POST http://127.0.0.1:5000/api/setup/license ^
  -H "Content-Type: application/json" -d "{\"licenseKey\":\"NBL-....\"}"
```

The activated key is stored in `%ProgramData%\Tanzeel\license-binding.json`, so
later starts stay licensed even if the licensing server is offline (heartbeats
resume when it returns).

### Engine prerequisites

The desktop downloads rely on the Python engine, which needs `requests` and
`yt_dlp` installed in the interpreter the server resolves, and `ffmpeg.exe` plus
`ffprobe.exe` beside `NebulaServer.exe` (the engine checks the application
folder first, then PATH). Without them every job fails with
`ModuleNotFoundError` or `ffmpeg.exe not found`.
