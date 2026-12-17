using System.Runtime.Versioning;
using System.Windows.Forms;
using NebulaServer.Helpers;
using NebulaServer.Hosting;
using Serilog;

[assembly: SupportedOSPlatform("windows")]

var headless = args.Contains("--headless", StringComparer.OrdinalIgnoreCase);
var startInBackground = args.Any(a =>
    string.Equals(a, "--background", StringComparison.OrdinalIgnoreCase) ||
    string.Equals(a, "--minimized", StringComparison.OrdinalIgnoreCase) ||
    string.Equals(a, "--silent", StringComparison.OrdinalIgnoreCase));
var configuredPort = ServerConfiguration.ResolveConfiguredPort();

using var singleInstance = SingleInstanceGuard.TryAcquire(configuredPort);
if (singleInstance is null)
{
    return 0;
}

try
{
    await NebulaServerHost.RunAsync(args, headless, startInBackground);
    return 0;
}
catch (Exception ex)
{
    Log.Fatal(ex, "Unhandled fatal application error.");
    if (!startInBackground && !headless)
    {
        MessageBox.Show(
            $"Tanzeel Media Server failed to start:\n\n{ex.Message}\n\nCheck logs at:\n{Path.Combine(RuntimePaths.Logs, "log_.txt")}",
            "Tanzeel Media Server - Startup Error",
            MessageBoxButtons.OK,
            MessageBoxIcon.Error);
    }

    return 1;
}
finally
{
    Log.CloseAndFlush();
}
