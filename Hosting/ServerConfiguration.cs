using Microsoft.Extensions.Configuration;

namespace NebulaServer.Hosting;

/// <summary>
/// Reads startup configuration before the host container exists (for example
/// to notify an already running instance which port it listens on).
/// </summary>
public static class ServerConfiguration
{
    public const int DefaultPort = 5000;

    public static int ResolveConfiguredPort()
    {
        try
        {
            var configuration = new ConfigurationBuilder()
                .SetBasePath(AppContext.BaseDirectory)
                .AddJsonFile("appsettings.json", optional: true, reloadOnChange: false)
                .AddEnvironmentVariables()
                .Build();

            return Math.Clamp(configuration.GetValue("Server:Port", DefaultPort), 1, 65535);
        }
        catch
        {
            return DefaultPort;
        }
    }
}
