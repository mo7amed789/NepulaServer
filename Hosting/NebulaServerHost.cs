using System.Globalization;
using System.Text;
using Microsoft.Extensions.FileProviders;
using NebulaServer.Desktop;
using NebulaServer.Extensions;
using NebulaServer.Helpers;
using NebulaServer.Middleware;
using NebulaServer.Services;
using NebulaServer.Services.Pairing;
using NebulaServer.Services.Server;
using NebulaServer.Web;
using Serilog;

namespace NebulaServer.Hosting;

/// <summary>
/// Composition root for the web host. Keeps Program.cs limited to process
/// concerns (single-instance guard, fatal error reporting) while this class
/// owns host configuration, middleware, startup initialization and shutdown.
/// </summary>
public static class NebulaServerHost
{
    public static async Task RunAsync(string[] args, bool headless, bool startInBackground)
    {
        Console.OutputEncoding = Encoding.UTF8;
        Console.InputEncoding = Encoding.UTF8;

        var options = new WebApplicationOptions
        {
            Args = args,
            ContentRootPath = AppContext.BaseDirectory
        };

        RuntimePaths.EnsureDirectories();
        ServerLogging.Configure(RuntimePaths.Logs);

        var builder = WebApplication.CreateBuilder(options);
        builder.Host.UseSerilog();

        ConfigureKestrel(builder);
        builder.AddNebulaWebServices();
        builder.Services.AddNebulaServices();

        Directory.SetCurrentDirectory(AppContext.BaseDirectory);
        await using var app = builder.Build();

        ConfigurePipeline(app);
        await InitializeServerStateAsync(app);
        PrintRuntimePaths();

        await app.StartAsync();
        ApplyStartupMaintenance(app, headless);

        if (headless)
        {
            await app.WaitForShutdownAsync();
        }
        else
        {
            await DesktopApplication.RunAsync(app.Services, startInBackground, app.Lifetime.ApplicationStopping);
        }

        await app.StopAsync();
    }

    private static void ConfigureKestrel(WebApplicationBuilder builder)
    {
        var hostName = builder.Configuration["Server:Host"] ?? "127.0.0.1";
        var configuredPort = Math.Clamp(builder.Configuration.GetValue("Server:Port", 5000), 1, 65535);
        var portName = configuredPort.ToString(CultureInfo.InvariantCulture);
        builder.WebHost.UseUrls($"http://{hostName}:{portName}");

        builder.WebHost.ConfigureKestrel(kestrelOptions =>
        {
            kestrelOptions.Limits.MaxRequestBodySize = 30 * 1024 * 1024;
        });

#if !DEBUG
        if (!builder.Environment.IsDevelopment() && !builder.Environment.IsProduction())
        {
            builder.Environment.EnvironmentName = Environments.Production;
        }
#endif
    }

    private static void ConfigurePipeline(WebApplication app)
    {
        // Every failure leaves the server in one shape: success=false plus an error
        // object that names the cause and the fix. See ErrorCatalog for the map.
        app.UseMiddleware<ExceptionHandlingMiddleware>();
        app.UseNebulaStatusCodeErrors();

        app.UseForwardedHeaders();
        app.UseResponseCompression();
        app.UseRouting();
        app.UseRateLimiter();
        app.UseStaticFiles(new StaticFileOptions
        {
            FileProvider = new PhysicalFileProvider(Path.Combine(AppContext.BaseDirectory, "Html")),
            RequestPath = "/static"
        });

        // Authentication is intentionally disabled for this local/LAN deployment.
        // Every API route is reachable without bearer tokens or pairing headers.
        app.MapNebulaEndpoints();
    }

    private static async Task InitializeServerStateAsync(WebApplication app)
    {
        using var scope = app.Services.CreateScope();
        var pairing = scope.ServiceProvider.GetRequiredService<IPairingService>();
        var systemInfo = scope.ServiceProvider.GetRequiredService<SystemInfoService>();
        var serverState = scope.ServiceProvider.GetRequiredService<ServerStateService>();

        serverState.Update(state =>
        {
            state.DeviceId = systemInfo.DeviceId;
            state.LocalIp = systemInfo.GetLocalIpAddress();
            state.Port = systemInfo.Port;
            state.IsServerRunning = true;
            state.Version = systemInfo.Version;
        });

        var info = await pairing.GetPairingInfoAsync();

        static string TruncateGuid(Guid value) => value.ToString("N")[..8];
        static string TruncateText(string value) => string.IsNullOrWhiteSpace(value)
            ? string.Empty
            : value.Length <= 8 ? value : $"{value[..4]}…{value[^4..]}";

        Console.WriteLine("======================================");
        Console.WriteLine($"ServerId   : {TruncateGuid(info.ServerId)}");
        Console.WriteLine($"PairingKey : {TruncateText(info.PairingKey)}");
        Console.WriteLine("======================================");
    }

    private static void PrintRuntimePaths()
    {
        Console.WriteLine(RuntimePaths.Data);
        Console.WriteLine(Path.Combine(RuntimePaths.Data, "jobs.db"));
    }

    private static void ApplyStartupMaintenance(WebApplication app, bool headless)
    {
        if (!headless &&
            string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("TANZEEL_DATA_DIR")) &&
            StartupHelper.RepairStartupRegistrationIfEnabled())
        {
            app.Logger.LogInformation(
                "Updated the Windows startup command to the current executable: {ExecutablePath}",
                StartupHelper.GetExecutablePath());
        }
    }
}
