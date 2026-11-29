# NepulaServer

NepulaServer is a self-hosted media management backend built with ASP.NET Core. It provides a reliable API and web dashboard for media extraction, download queues, streaming transfers, device pairing, image retrieval, health monitoring, and license-aware deployments.

The project is designed for local-first operation: run it on a Windows server or workstation, connect clients over the local network, and keep downloaded media under your control.

## Highlights

- Media extraction and downloads through a unified API
- Background job queue with progress, snapshots, retries, and transfer events
- YouTube and public web media workflows, with authenticated-source extension points
- Image extraction and cached image delivery for supported media pages
- Browser dashboard, setup flow, pairing page, and server-state endpoints
- Device pairing and local-network client support
- Licensing and activation services for managed deployments
- Recovery, startup, health, and runtime monitoring services
- Optional Android companion client under `NebulaMobileAndroid`
- Python media helpers under `Python/nebula`

## Architecture

NepulaServer is a modular ASP.NET Core application. Controllers expose the HTTP API, services manage jobs and transfers, and the web assets in `Html` provide the browser experience.

```text
Client / Dashboard / Android
            |
       ASP.NET Core API
            |
  Queue + Media + Image Services
            |
   Storage / FFmpeg / Python helpers
```

The main API areas include:

| Area | Routes |
| --- | --- |
| Jobs and transfers | `/api/jobs`, `/api/v1/jobs` |
| Media extraction | `/api/media`, `/api/v1/media` |
| Image extraction | `/api/images` |
| System and health | `/api/system/*`, `/api/health` |
| Dashboard | `/api/dashboard` |
| Pairing | `/api/pairing`, `/pairing` |

## Requirements

- Windows 10 or later for the current desktop-oriented target
- [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0)
- FFmpeg and FFprobe available to the runtime when media conversion is required
- Python 3.11 when using the optional Python media helpers
- Android Studio for the companion Android project

## Run locally

Clone the repository and start the server:

```powershell
git clone https://github.com/mo7amed789/NepulaServer.git
cd NepulaServer
dotnet restore
dotnet run --project .\NebulaServer.csproj
```

The application serves its browser experience from `/app`. The root path redirects there automatically.

For a release build:

```powershell
dotnet build .\NebulaServer.csproj --configuration Release
```

Useful local endpoints:

```text
http://localhost:5000/app
http://localhost:5000/api/health
http://localhost:5000/api/system/ready
http://localhost:5000/pairing
```

The port can be changed through configuration or the `Server__Port` environment variable.

## Media toolchain

A clone that only builds cannot download anything yet: FFmpeg, Python, and (for YouTube) a session cookie are all required at runtime.

### FFmpeg

`ffmpeg.exe` and `ffprobe.exe` must sit next to the server binary. They are resolved from `AppContext.BaseDirectory` only — never from `PATH`:

```text
bin\Debug\net10.0-windows\win-x64\ffmpeg.exe
bin\Debug\net10.0-windows\win-x64\ffprobe.exe
```

Take a build from <https://www.gyan.dev/ffmpeg/builds/> and copy both executables there, again after any `dotnet clean`. `GET /api/dashboardapp` reports `runtime.ffmpegReady` as `false` while they are missing.

### Python

The media engine is launched with an interpreter resolved in this order: `Python\python.exe` next to the binary, the repository's `Python\python.exe`, `python` on `PATH`, then the usual `%LocalAppData%\Programs\Python\Python3xx` installs. Install the engine dependencies into whichever interpreter resolves:

```powershell
python -m pip install yt-dlp requests curl_cffi
```

Node.js 22+ on `PATH` is recommended — yt-dlp uses it for YouTube's JavaScript challenges and the server prepends it automatically. `GET /api/dashboardapp` reports `runtime.pythonReady` once both the interpreter and `Python\nebula_engine.py` are usable.

### YouTube cookies

YouTube bot-checks most server IP addresses. Without a session cookie, requests fail with `Sign in to confirm you're not a bot`, which surfaces as `AuthenticationRequired` from `/api/media/extract` and as `YouTube rejected the request (bot detection)` from download jobs. Cookies are the only reliable fix:

- **Desktop app:** open **Settings -> YouTube & Authentication** and sign in. The WebView2 window captures the session and writes `%ProgramData%\Tanzeel\cookies.txt` automatically.
- **Headless:** run `Tools\Export-BrowserCookies.cmd`. The target browser must be closed first — Chrome and Edge keep an exclusive lock on their cookie database while running, which makes yt-dlp fail with `Could not copy Chrome cookie database`.

The engine looks for `cookies.txt` in `Python\cookies.txt`, then in the app directory, then in `%ProgramData%\Tanzeel\cookies.txt`, and falls back to the browser's own cookie store when no file exists. Cookies expire, so re-export when downloads start failing again. `GET /api/system/cookies` reports whether a file exists and whether it looks logged in. A PO token provider (for example `bgutil-ytdlp-pot-provider`) reduces 403 errors on format URLs but does not replace cookies for the bot check.

## Configuration

Use `appsettings.json` for non-sensitive defaults and environment variables or a local configuration provider for deployment-specific values. Never commit private signing keys, JWT secrets, access tokens, downloaded media, or machine-specific identity files.

Example:

```powershell
$env:Server__Port = "5000"
$env:Server__PublicUrl = "https://example.com"
dotnet run --project .\NebulaServer.csproj
```

Review the startup and licensing services before exposing the API outside a trusted network. Put public deployments behind HTTPS and a properly configured reverse proxy.

## Licensing server link

NepulaServer validates its license against [NebulaLicensingServer](https://github.com/mo7amed789/NebulaLicensingServer). The link stays inactive until `Licensing:BaseUrl` is set, so a plain clone runs unlicensed.

### Configuration

```json
"Licensing": {
  "BaseUrl": "https://license.example.com",
  "LicenseKey": "",
  "DeviceName": "",
  "NebulaVersion": "1.0.0",
  "HeartbeatMinutes": 30,
  "RequestTimeoutSeconds": 15,
  "RequireSignature": true,
  "PublicKeyPem": "",
  "AllowInvalidCertificate": false,
  "MachineHashOverride": ""
}
```

| Key | Meaning |
| --- | --- |
| `BaseUrl` | Licensing server origin. Empty disables licensing. |
| `LicenseKey` | Key shipped with the install (`NBL-XXXX-XXXX-XXXX-XXXX`). A key saved through `POST /api/setup/license` wins over this. |
| `DeviceName` | Name bound to the license. Defaults to the machine name. |
| `HeartbeatMinutes` | Interval between background checks. |
| `RequestTimeoutSeconds` | Per-request HTTP timeout. |
| `RequireSignature` | Reject responses whose RSA signature does not verify. Disable only when debugging. |
| `PublicKeyPem` | Pinned licensing-server public key. When empty it is fetched once and cached. |
| `AllowInvalidCertificate` | Accept a self-signed certificate (on-premise or `dotnet dev-certs` only). |
| `MachineHashOverride` | Fixed machine hash for testing. |

### Endpoints used

| Call | Purpose |
| --- | --- |
| `POST /api/client/activate` | binds the key to this machine's hash |
| `POST /api/client/validate` | periodic check, returns the signed expiry |
| `POST /api/client/heartbeat` | liveness, sent after each successful check |
| `GET /api/client/public-key` | fetched once, cached at `%ProgramData%\Tanzeel\license-public-key.pem` |

Responses are signed RSA-SHA256 over
`licenseKey|machineHash|deviceName|nebulaVersion|serverId|expiresAt|signedAt|graceUntil|activated`
(round-trip UTC dates) and verified with the licensing server key. `serverId` is the server's `deviceId`; `deviceName` is read back from `%ProgramData%\Tanzeel\license-binding.json`, written on activation.

### Behaviour

- Activation runs automatically at startup when a key is available from configuration, the binding file, or `POST /api/setup/license`.
- `GET /api/server/state` exposes `isLicensed` and `licenseKey`.
- **Machine binding:** SHA-256 over the Windows `MachineGuid`, machine name, `PROCESSOR_IDENTIFIER` and OS version. Moving the install to another machine requires reactivation.
- **Offline grace:** when the licensing server cannot be reached, the install stays licensed until `offlineGraceUntilUtc` from the last signed response (7 days by default on the server side); after that it is revoked.
- **Rejections** (unknown, revoked, expired, machine mismatch) revoke immediately.

### Running the licensing server locally

It needs SQL Server or LocalDB, generates its RSA key pair on first start under `NebulaLicensingServer/Keys`, and seeds an `admin` account (`admin123` in Development):

```powershell
cd NebulaLicensingServer
dotnet run --project NebulaLicensingServer --urls "http://localhost:5244"
```

Issue a license, then point NepulaServer at it:

```powershell
$login = Invoke-RestMethod -Method Post http://localhost:5244/api/auth/login `
    -ContentType application/json -Body '{"username":"admin","password":"admin123"}'
$license = Invoke-RestMethod -Method Post https://localhost:7087/api/licenses `
    -ContentType application/json -Headers @{ Authorization = "Bearer $($login.data.accessToken)" } `
    -Body '{"validMonths":1}'
$license.data.licenseKey
```

```powershell
$env:Licensing__BaseUrl = "https://localhost:7087"
$env:Licensing__LicenseKey = "NBL-XXXX-XXXX-XXXX-XXXX"
$env:Licensing__AllowInvalidCertificate = "true"   # development certificate only
dotnet run --project .\NebulaServer.csproj
```

## Android companion

The optional Android client is located in `NebulaMobileAndroid`:

```text
Open NebulaMobileAndroid in Android Studio and run the app on an emulator or device.
```

The Android client communicates with the server over the configured local-network address and uses the pairing flow to establish the connection.

## Development

Build the server before opening a pull request:

```powershell
dotnet restore
dotnet build .\NebulaServer.csproj --configuration Release
```

Keep generated folders such as `bin`, `obj`, build caches, Python virtual-environment files, and local Android configuration out of commits. Add focused tests or smoke checks under `Tools` when changing queue, media, image, or lifecycle behavior.

## Security

- Do not commit `Keys/private.pem`, JWT secrets, credentials, or API tokens.
- Restrict the server to trusted interfaces until authentication and HTTPS are configured.
- Validate and limit outbound media URLs and downloaded content.
- Store downloads and runtime state outside the source tree in production.
- Review license and pairing behavior before enabling public access.

## License

No open-source license has been declared in this repository. All rights are reserved unless a separate written license says otherwise.

## Maintainer

Maintained by [Mohamed Jamal](https://github.com/mo7amed789).

## Licensing server base URL (editable at runtime)

`Licensing:BaseUrl` no longer has to be typed into `appsettings.json` and followed
by a restart, and a value that differs from the server by scheme, port or a
trailing slash is normalised instead of failing later with an opaque mismatch.

- **Setup page** (`/setup`): "Licensing Server URL" field with **Save & Test**.
- `GET /api/setup/licensing` — effective URL, where it comes from
  (`saved` / `appsettings`), and the value currently in appsettings.json.
- `POST /api/setup/licensing` `{ "baseUrl": "https://localhost:7087" }` —
  normalises, **tests, and only then saves**; add `"force": true` to save even
  while the licensing server is offline.
- The value is stored in `<Data>/licensing-url.json` (`%ProgramData%\Tanzeel` on
  Windows) and takes precedence over appsettings, so it survives restarts and
  upgrades. Sending an empty `baseUrl` clears it.

What the normaliser fixes, with a note for every change: adds `https://` when the
scheme is missing, adds the licensing server's ports for loopback hosts
(7087 https / 5244 http), swaps a scheme that contradicts the port (`http://…:7087`
→ `https`, `https://…:5244` → `http`), maps listen addresses (`0.0.0.0`, `*`) to
`localhost`, and drops the trailing slash.

The test calls `GET /api/client/public-key` — the same request the media server
makes before activation — so a green result means the link really matches, and a
failure says which part is wrong: closed port, unknown host, TLS/certificate,
something else answering (404), or the media server itself instead of the
licensing server.

