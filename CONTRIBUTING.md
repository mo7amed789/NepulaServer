# Contributing to NepulaServer

Thanks for your interest in improving NepulaServer! Contributions of all sizes
are welcome — bug reports, documentation fixes, new features, and platform
improvements.

By participating in this project you agree to follow our
[Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to contribute

- **Report a bug** using the [bug report template](.github/ISSUE_TEMPLATE/bug_report.yml).
- **Request a feature** using the [feature request template](.github/ISSUE_TEMPLATE/feature_request.yml).
- **Improve the docs** — README files, setup notes, troubleshooting.
- **Send a pull request** for a bug fix or a discussed feature.

For security vulnerabilities, please follow [SECURITY.md](SECURITY.md) instead of
opening a public issue.

## Development setup

Requirements: Windows 10 or later, [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0),
and optionally Node.js 22+ and Python 3.11+ for the media engine helpers.

```powershell
git clone https://github.com/mo7amed789/NepulaServer.git
cd NepulaServer
dotnet restore
dotnet build .\NebulaServer.csproj
```

Run the server locally:

```powershell
dotnet run --project .\NebulaServer.csproj
```

The dashboard is served at `/app` (default `http://localhost:5000/app`), with
`/setup` and `/pairing` alongside it. FFmpeg/FFprobe and the Python runtime are
only needed for actual downloads — see the README for details.

## Project layout

| Path | What lives there |
| --- | --- |
| `Controllers/`, `Services/`, `Extensions/`, `Web/` | ASP.NET Core API, queue, media, image and system services |
| `Html/` | Web dashboard, setup page, pairing page and static assets |
| `Desktop/` | WinForms desktop shell |
| `desktop-py/` | PySide6 desktop client |
| `Python/` | Media extraction helper engine |
| `NebulaMobileAndroid/` | Optional Android companion app |
| `Tools/` | Web validation scripts and helper checks |

## Making changes

1. Fork the repository and create a topic branch from `main`.
2. Keep changes focused — one fix or feature per pull request.
3. Follow the surrounding code style (C# nullable enabled, Python 4-space
   indentation, 2/4-space CSS as used in the file you edit).
4. If you change files in `Html/`, regenerate the minified assets:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File Tools\minify-web.ps1
   ```

5. Run the relevant checks before opening a pull request:

   ```powershell
   dotnet build .\NebulaServer.csproj
   node Tools\validate-web.mjs
   node Tools\test-dashboard-web.mjs
   python desktop-py\tools\smoke_pages.py .\Temp\smoke
   ```

6. Write a clear pull request description: what changed, why, and how you
   tested it. Link any related issue.

## Commit messages

Use short, imperative subjects, for example:

```text
web: fix progress bar colour in dark mode
api: handle empty playlist URLs
```

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE).
