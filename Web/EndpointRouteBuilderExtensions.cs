using System.Text.Encodings.Web;
using System.Text.Json;
using Microsoft.Extensions.Options;
using NebulaServer.Helpers;
using NebulaServer.Hubs;
using NebulaServer.Models.Pairing;
using NebulaServer.Services;
using NebulaServer.Services.Core;
using NebulaServer.Services.Pairing;
using NebulaServer.Services.Licensing;
using NebulaServer.Services.Server;
using QRCoder;
namespace NebulaServer.Web;

public static class EndpointRouteBuilderExtensions
{
    public static void MapNebulaEndpoints(this WebApplication app)
    {
        var embedJsonOptions = new JsonSerializerOptions { Encoder = JavaScriptEncoder.Default };
        var appPagePath = Path.Combine(AppContext.BaseDirectory, "Html", "app.min.html");
        var imagesPagePath = Path.Combine(AppContext.BaseDirectory, "Html", "images.min.html");
        var setupPagePath = Path.Combine(AppContext.BaseDirectory, "Html", "setup.min.html");
        app.MapHub<DashboardHub>("/dashboardHub");
        app.MapControllers();

        app.MapGet("/", () => Results.Redirect("/app"));
        app.MapGet("/setup", () => PageFile(setupPagePath));

        app.MapGet("/app", () =>
        {
            return PageFile(appPagePath);
        });

        app.MapGet("/images", () =>
        {
            return PageFile(imagesPagePath);
        });

        app.MapGet("/pairing", async (ServerStateService serverState, IPairingService pairingService) =>
        {
            var state = serverState.Get();
            var pairing = await pairingService.GetPairingInfoAsync();
            var payload = new PairingPayload
            {
                ServerId = pairing.ServerId,
                PairingKey = pairing.PairingKey,
                DeviceId = state.DeviceId,
                LocalIp = state.LocalIp,
                Port = state.Port,
                Version = state.Version
            };

            var json = JsonSerializer.Serialize(payload);
            using var qrGenerator = new QRCodeGenerator();
            using var qrData = qrGenerator.CreateQrCode(json, QRCodeGenerator.ECCLevel.Q);
            using var qr = new PngByteQRCode(qrData);
            var qrBase64 = Convert.ToBase64String(qr.GetGraphic(20,
                new byte[] { 255, 255, 255, 255 }, new byte[] { 30, 30, 30, 255 }));
            var safeJson = System.Net.WebUtility.HtmlEncode(json);

            var pairingTemplatePath = Path.Combine(AppContext.BaseDirectory, "Html", "pairing.html");
            var html = await File.ReadAllTextAsync(pairingTemplatePath);
            html = html.Replace("__QR_BASE64__", qrBase64, StringComparison.Ordinal)
                .Replace("__PAIRING_JSON__", safeJson, StringComparison.Ordinal)
                .Replace("__LOCAL_IP__", System.Net.WebUtility.HtmlEncode(state.LocalIp), StringComparison.Ordinal)
                .Replace("__PORT__", state.Port.ToString(), StringComparison.Ordinal)
                .Replace("__VERSION__", System.Net.WebUtility.HtmlEncode(state.Version), StringComparison.Ordinal);
            return Results.Content(html, "text/html; charset=utf-8");
        });
        app.MapGet("/api/system/ready", (ServerStateService serverState) =>
        {
            var state = serverState.Get();

            return Results.Ok(new
            {
                status = "ready",
                server = state.IsServerRunning,
                updated = state.LastUpdated
            });
        });
        app.MapGet("/api/setup/status", async (
            HttpContext context,
            SystemInfoService sysInfo,
            ServerStateService serverState,
            LicenseService licenseService,
            LicensingUrlSettings urlSettings,
            IPairingService pairingService,
            CancellationToken ct) =>
        {
            var pairing = await pairingService.GetPairingInfoAsync();
            var state = serverState.Get();

            var qrPayload = new PairingQrPayload
            {
                ServerId = pairing.ServerId,
                PairingKey = pairing.PairingKey,
                LocalIp = sysInfo.GetLocalIpAddress(),
                Port = sysInfo.Port,
            };
            return Results.Json(new
            {
                localIp = sysInfo.GetLocalIpAddress(),
                deviceId = sysInfo.DeviceId,
                port = sysInfo.Port,
                isLicensed = state.IsLicensed,
                licensingConfigured = licenseService.IsLicensingServerConfigured,
                licensingBaseUrl = urlSettings.BaseUrl,
                machineHash = licenseService.MachineHash,
                qrPayload
            }, embedJsonOptions, contentType: "application/json", statusCode: 200);
        });
        // ---- licensing base URL (v: editable at runtime) ----
        // A URL that differed from the licensing server by scheme, port or a
        // trailing slash used to fail deep inside activation with no clue about
        // which part was wrong. These endpoints normalise the value, save it for
        // the next start, and prove the link works before it is relied on.
        app.MapGet("/api/setup/licensing", (
            LicensingUrlSettings urlSettings,
            LicenseService licenseService) =>
        {
            return Results.Json(new
            {
                configured = licenseService.IsLicensingServerConfigured,
                baseUrl = urlSettings.BaseUrl,
                source = urlSettings.Source,
                appSettingsValue = urlSettings.ConfiguredInAppSettings,
                licensingServerHint = new
                {
                    https = "https://localhost:7087",
                    http = "https://localhost:5244"
                }
            }, embedJsonOptions, contentType: "application/json", statusCode: 200);
        });

        app.MapPost("/api/setup/licensing", async (
            HttpContext context,
            LicensingUrlSettings urlSettings,
            IOptions<LicensingOptions> licensingOptions,
            CancellationToken ct) =>
        {
            using var reader = new StreamReader(context.Request.Body);
            var body = await reader.ReadToEndAsync(ct);

            string? requested = null;
            var force = false;
            try
            {
                var data = JsonSerializer.Deserialize<JsonElement>(body);
                if (data.ValueKind == JsonValueKind.Object)
                {
                    if (data.TryGetProperty("baseUrl", out var prop) && prop.ValueKind == JsonValueKind.String)
                    {
                        requested = prop.GetString();
                    }
                    if (data.TryGetProperty("force", out var forceProp) && forceProp.ValueKind == JsonValueKind.True)
                    {
                        force = true;
                    }
                }
            }
            catch (JsonException)
            {
                var bad = NebulaServer.Services.Errors.ErrorCatalog.FromStatusCode(400, context,
                    "The JSON body could not be parsed. Send { \"baseUrl\": \"https://host:port\" }.");
                return Results.Json(bad, statusCode: bad.Error.Status);
            }

            // 1. normalise what was typed (scheme, port, trailing slash)
            var edit = LicensingUrlSettings.Normalize(requested);
            if (!edit.Ok)
            {
                return Results.Json(new
                {
                    success = false,
                    error = edit.Error,
                    notes = edit.Notes,
                    baseUrl = urlSettings.BaseUrl
                }, embedJsonOptions, contentType: "application/json", statusCode: 400);
            }

            // 2. prove the link works before replacing a working URL, so a typo
            //    cannot take licensing down. "force" saves anyway (server offline).
            var probe = await urlSettings.ProbeAsync(edit.Value!, licensingOptions.Value.AllowInvalidCertificate, ct);
            var saved = probe.Ok || force;
            if (saved)
            {
                urlSettings.Persist(edit.Value!);
            }

            return Results.Json(new
            {
                success = probe.Ok,
                saved,
                baseUrl = saved ? urlSettings.BaseUrl : urlSettings.BaseUrl,
                candidate = edit.Value,
                normalized = edit.Value,
                notes = edit.Notes,
                reachable = probe.Ok,
                detail = probe.Detail,
                httpStatus = probe.Status,
                source = urlSettings.Source
            }, embedJsonOptions, contentType: "application/json", statusCode: probe.Ok ? 200 : 502);
        });

        app.MapPost("/api/setup/license", async (
            HttpContext context,
            LicenseService licenseService,
            CancellationToken ct) =>
        {
            using var reader = new StreamReader(context.Request.Body);
            var body = await reader.ReadToEndAsync(ct);

            var data = JsonSerializer.Deserialize<JsonElement>(body);
            if (!data.TryGetProperty("licenseKey", out var keyProp))
            {
                var missing = NebulaServer.Services.Errors.ErrorCatalog.FromStatusCode(400, context,
                    "The JSON body has no licenseKey field.");
                return Results.Json(missing, statusCode: missing.Error.Status);
            }

            var licenseKey = keyProp.GetString()?.Trim();
            if (string.IsNullOrWhiteSpace(licenseKey))
            {
                var empty = NebulaServer.Services.Errors.ErrorCatalog.FromStatusCode(400, context,
                    "licenseKey was present but empty.");
                return Results.Json(empty, statusCode: empty.Error.Status);
            }

            var result = await licenseService.ActivateAndPersistAsync(licenseKey, ct);
            if (!result.IsValid)
            {
                var reason = licenseService.IsLicensingServerConfigured
                    ? result.Message
                    : "Licensing is not linked: Licensing:BaseUrl is empty in appsettings.json, so no key can be verified.";
                var fix = licenseService.IsLicensingServerConfigured
                    ? "Check the key in the NebulaLicensingServer dashboard, confirm it is not revoked or expired, and that it is bound to this machine."
                    : "Set Licensing:BaseUrl to your NebulaLicensingServer origin (for example https://localhost:7087) and restart the server.";
                var invalid = NebulaServer.Services.Errors.ErrorCatalog.FromStatusCode(403, context, reason, fix);
                return Results.Json(invalid, statusCode: invalid.Error.Status);
            }

            return Results.Ok(new
            {
                success = true,
                status = result.Status,
                expiresAt = result.ExpiresAt,
                message = result.Message
            });
        });
    }

    private static IResult PageFile(string path)
    {
        var file = new FileInfo(path);
        var etag = new Microsoft.Net.Http.Headers.EntityTagHeaderValue(
            $"\"{file.LastWriteTimeUtc.Ticks:x}-{file.Length:x}\"");
        return Results.File(path, "text/html; charset=utf-8",
            lastModified: file.LastWriteTimeUtc, entityTag: etag);
    }
}
