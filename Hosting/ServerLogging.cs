using Serilog;

namespace NebulaServer.Hosting;

/// <summary>Configures the process-wide Serilog logger.</summary>
public static class ServerLogging
{
    public static void Configure(string logDirectory)
    {
        Log.Logger = new LoggerConfiguration()
            .MinimumLevel.Information()
            .Enrich.FromLogContext()
            .WriteTo.Console()
            .WriteTo.File(
                Path.Combine(logDirectory, "log_.txt"),
                rollingInterval: RollingInterval.Day,
                retainedFileCountLimit: 7)
            .CreateLogger();
    }
}
