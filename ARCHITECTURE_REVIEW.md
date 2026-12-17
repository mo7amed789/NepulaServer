# Architecture Review

Status: applied refactors + remaining roadmap  
Scope: `NepulaServer` ASP.NET Core host, services, controllers, desktop bridge, and the Python desktop client.

## 1. Executive summary

The server worked but concentrated too many responsibilities in a few files:

- `Program.cs` owned process startup, logging, Kestrel, DI, middleware, endpoints, startup repair, licensing restore, desktop launch and fatal handling.
- `JobQueueManager` owned queue scheduling, Python process lifecycle, protocol parsing, persistence, cleanup, console formatting, notifications and a residual activation gate.
- `JobsController` owned lifecycle, history, previews, thumbnail proxying, downloads and playlist streaming.
- `SystemController` called static desktop and cookie helpers directly.
- Pairing payload/QR code was duplicated between the dashboard endpoint and the `/pairing` page.
- Legacy licensing services, guards and DI registrations were still wired even though activation had been removed.

The refactor keeps the public HTTP and desktop behaviour intact while giving each concern a clearer owner. All server builds and regression checks pass.

## 2. What changed

### 2.1 Composition root (`Program.cs`)

`Program.cs` is now a thin process entry point (44 lines):

- parses `--headless` / background flags;
- resolves the configured port before DI exists;
- acquires the single-instance mutex and notifies an existing instance;
- delegates host startup to `NebulaServerHost`;
- reports fatal startup errors and flushes Serilog.

New hosting classes:

| File | Responsibility |
| --- | --- |
| `Hosting/ServerConfiguration.cs` | Reads `Server:Port` before the container exists. |
| `Hosting/SingleInstanceGuard.cs` | One process per runtime data directory; notifies the existing window. |
| `Hosting/ServerLogging.cs` | Process-wide Serilog configuration. |
| `Hosting/NebulaServerHost.cs` | Host builder, Kestrel, pipeline, startup state, maintenance and shutdown. |

### 2.2 Job queue and job execution

`JobQueueManager` still owns queue state and job transitions, but process and diagnostic concerns moved out:

| New type | Responsibility |
| --- | --- |
| `Services/Jobs/JobProcessRunner.cs` | Starts the Python process, forwards stdout, drains stderr with bounded retention, kills the process tree on cancellation. |
| `Services/Jobs/JobConsoleReporter.cs` | Console progress/stage formatting, throttling, completion beep. |
| `Services/Jobs/JobSnapshotMapper.cs` | One mapping from `DownloadJob` to persisted `JobSnapshot`. |
| `Services/Jobs/JobStatusResponseMapper.cs` | One mapping from `DownloadJob` to API/SignalR `JobStatusResponse`. |
| `Services/Jobs/IJobQueue.cs` | Queue operations consumed by controllers, dashboard, recovery and desktop UI. |
| `Services/Jobs/IJobStore.cs` | Persistence boundary for snapshots and history. |

`JobQueueManager` and `JobStore` implement the interfaces. Concrete registrations stay available for the existing checks and desktop composition.

### 2.3 Controller split

`JobsController` was split by concern while preserving every route:

| Controller | Endpoints |
| --- | --- |
| `JobsController` | `info`, `{id}/progress`, `POST /api/jobs`, `{id}/cancel`, `{id}`, `{id}/manifest`, `{id}/events` |
| `JobHistoryController` | `history`, `DELETE history/{id}`, `DELETE history` |
| `JobsMediaController` | `thumbnail-proxy`, `preview` |
| `JobDownloadsController` | `{id}/download`, `{id}/download/{index:int}`, `{id}/download/next` |

All controllers retain both `api/jobs` and `api/v1/jobs` route prefixes. Playlist download URLs are still generated through MVC `Url.Action`.

### 2.4 Desktop and cookie coupling

Static calls from HTTP endpoints were replaced with injectable abstractions:

| New abstraction | Implementation | Used by |
| --- | --- | --- |
| `IDesktopInteraction` | `DesktopInteraction` | `SystemController` |
| `ICookieService` | `CookieService` | `SystemController`, `MainForm` |
| `IYouTubeLoginHost` | `YouTubeLoginWindowHost` | `DesktopInteraction` |

The old static `YouTubeCookieService` and static `YouTubeLoginWindowHost` were removed. The WinForms client now resolves `ICookieService` from DI.

### 2.5 Pairing, auth and licensing residue

- `PairingPresentationService` now owns pairing payload creation, QR PNG rendering and the `/pairing` page. `DashboardController` and the `/pairing` endpoint share it.
- `ITokenService` / `JwtTokenService` now owns HS256 access-token creation. `AuthController` only validates pairing and returns the response.
- Removed runtime licensing coupling:
  - `LicenseService`, `LicensingClient`, `LicensingOptions`, `LicensingUrlSettings`, `MachineFingerprint`, `LicenseHeartbeatService`;
  - `ServerStateFileService`;
  - license guards in jobs, image and media controllers;
  - the queue activation gate;
  - startup license restore;
  - `ErrorCatalog.LicenseRequired`.
- Kept the compatibility surface: `/api/setup/status` still returns `isLicensed: true` and `licensingConfigured: false`; `/api/setup/license` and `/api/setup/licensing` remain harmless no-op responses for older clients.

## 3. SOLID / clean architecture assessment

| Principle | Applied outcome |
| --- | --- |
| Single Responsibility | Startup, host pipeline, process execution, console diagnostics, snapshot mapping, response mapping, pairing presentation, token creation, cookie storage and desktop interaction each have one owner. |
| Open/Closed | New job execution and diagnostics behaviour can be replaced through `JobProcessRunner` / `JobConsoleReporter` injection without editing queue transitions. |
| Liskov Substitution | `JobQueueManager` and `JobStore` satisfy `IJobQueue` / `IJobStore`; consumers depend on the boundary rather than implementation details. |
| Interface Segregation | `IJobQueue`, `IJobStore`, `ICookieService`, `IYouTubeLoginHost`, `IDesktopInteraction`, `ITokenService` expose only the operations their consumers need. |
| Dependency Inversion | Controllers, dashboard, recovery and desktop UI depend on abstractions; concrete implementations are composed in `ServiceCollectionExtensions`. |

## 4. Compatibility constraints preserved

- `Tools/QueueChecks` still compiles the production `JobQueueManager.cs` and constructs it with the original seven arguments: `(logger, configuration, python, storage, events, store, bus)`. New collaborators are optional constructor parameters with production defaults.
- `ParseEngineMessageAsync(DownloadJob, string)` remains available for the reflection-based protocol checks.
- `Tools/DesktopChecks` still calls `AddNebulaServices()`, resolves `StorageService`, `JobStore`, `JobQueueManager`, and constructs `MainForm(provider)`.
- Existing `/api/jobs` and `/api/v1/jobs` URLs, SignalR method names and JSON field names are unchanged.
- `ServerState.IsLicensed` / `LicenseKey` remain as compatibility fields for older clients, but no runtime path reads them as a gate.

## 5. Remaining architecture roadmap

These are lower-risk follow-ups rather than blockers.

1. **Split `StorageService` by responsibility.** It still mixes path resolution, preview/metadata extraction, file locks, playlist archive creation/deletion and artifact cleanup. A reasonable split is `IStoragePaths`, `IDownloadFileStore`, `IPlaylistArchiveService`, `IArtifactCleaner` and a preview facade.
2. **Abstract `PythonProcessService`.** It returns a raw `System.Diagnostics.Process`; a small `IProcessLauncher` boundary would make engine execution easier to fake and would keep process setup out of services.
3. **Extract queue cleanup scheduling.** `JobQueueManager` still runs a periodic cleanup pass. A `JobArtifactCleanupService` would keep queue transitions focused on execution.
4. **Introduce options objects.** Replace raw `IConfiguration.GetValue` reads in `JobQueueManager`, `PythonProcessService` and hosting with validated `IOptions<...>` settings.
5. **Reduce controller dependencies further.** Controllers still depend on concrete `StorageService` and `StreamingTransferService`; interfaces would improve controller-level testing.
6. **Split the Python desktop client.** `desktop-py/pages.py` (about 1,447 lines) and `desktop-py/main.py` (about 574 lines) still mix UI construction, state and API calls. A `pages/` + `services/` + `state/` split would mirror the server-side separation.
7. **Keep the error envelope as the API boundary.** `ErrorCatalog` is already the single place that turns exceptions and status codes into actionable responses; continue routing new endpoints through it.

## 6. Validation performed

- `dotnet build .\NebulaServer.csproj` — success, 0 errors.
- `dotnet run --project Tools\QueueChecks\QueueChecks.csproj` — 17 queue/store regression checks passed, including the reflection protocol check.
- `dotnet run --project Tools\LifecycleChecks\LifecycleChecks.csproj` — lifecycle scenarios passed.
- `dotnet run --project Tools\ImageChecks\ImageChecks.csproj` — image safety and resume checks passed.
- `dotnet run --project Tools\DesktopChecks\DesktopChecks.csproj` — desktop validation and native page renders passed.
- `powershell -NoProfile -ExecutionPolicy Bypass -File Tools\minify-web.ps1`, `node Tools\validate-web.mjs`, `node Tools\test-dashboard-web.mjs` — web assets and dashboard behaviour passed.
- `python desktop-py\tools\smoke_pages.py`, `python desktop-py\tools\render_pages.py` — all five desktop pages rendered.
- Isolated headless API smoke test on a temporary data directory and test port:
  - `/api/setup/status` returned `isLicensed=true`, `licensingConfigured=false`;
  - `/api/health`, `/api/jobs/info`, `/api/system/cookies` returned 200;
  - `/pairing` returned HTML;
  - `/api/dashboard/qr` returned `image/png`;
  - `/api/setup/license` and `/api/setup/licensing` remained compatible no-ops;
  - the port was released after shutdown.

## 7. Verification note

The running server process must be stopped before building because the output executable is locked. The final validation was run with the application stopped, then the host was restarted separately for the user.
