using System.Text.Encodings.Web;
using System.Text.Json;
using NebulaServer.Helpers;
using NebulaServer.Hubs;
using NebulaServer.Models.Pairing;
using NebulaServer.Services;
using NebulaServer.Services.Pairing;
using NebulaServer.Services.Server;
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

        app.MapGet("/pairing", async (PairingPresentationService pairingPresentation) =>
            Results.Content(await pairingPresentation.RenderPairingPageAsync(), "text/html; charset=utf-8"));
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
            SystemInfoService sysInfo,
            IPairingService pairingService) =>
        {
            var pairing = await pairingService.GetPairingInfoAsync();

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
                // Open-source build: activation is not required.
                isLicensed = true,
                licensingConfigured = false,
                licensingBaseUrl = "",
                machineHash = "",
                qrPayload
            }, embedJsonOptions, contentType: "application/json", statusCode: 200);
        });

        // The runtime-editable licensing URL was part of the old activation flow.
        // For the open-source (MIT) release these endpoints stay as harmless
        // no-op responses so older clients keep working without a licensing server.
        app.MapGet("/api/setup/licensing", () => Results.Json(new
        {
            configured = false,
            baseUrl = "",
            source = "open-source",
            appSettingsValue = "",
            licensingServerHint = (object?)null
        }, embedJsonOptions, contentType: "application/json", statusCode: 200));

        app.MapPost("/api/setup/licensing", () => Results.Json(new
        {
            success = true,
            saved = false,
            baseUrl = "",
            reachable = false,
            detail = "NepulaServer is open source (MIT) and does not use a licensing server.",
            source = "open-source"
        }, embedJsonOptions, contentType: "application/json", statusCode: 200));

        // Activation was removed for the open-source (MIT) release. Keep the
        // route as a benign success response so older clients do not error out.
        app.MapPost("/api/setup/license", () => Results.Ok(new
        {
            success = true,
            status = "OpenSource",
            expiresAt = (DateTime?)null,
            message = "NepulaServer is open source (MIT) and does not require activation."
        }));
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
