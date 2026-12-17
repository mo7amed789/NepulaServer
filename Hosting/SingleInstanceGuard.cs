using System.Security.Cryptography;
using System.Text;
using NebulaServer.Helpers;

namespace NebulaServer.Hosting;

/// <summary>
/// Ensures only one server process runs for a given runtime data directory.
/// When another instance already owns the mutex it asks that instance to show
/// its desktop window instead of starting a second HTTP server.
/// </summary>
public sealed class SingleInstanceGuard : IDisposable
{
    private const string MutexPrefix = @"Global\Tanzeel_Media_Server_SingleInstance";
    private readonly Mutex _mutex;

    private SingleInstanceGuard(Mutex mutex)
    {
        _mutex = mutex;
    }

    /// <summary>
    /// Returns a guard when this process is the first instance for the current
    /// data directory, otherwise notifies the existing instance and returns null.
    /// </summary>
    public static SingleInstanceGuard? TryAcquire(int port)
    {
        var mutexName = BuildMutexName();
        var mutex = new Mutex(initiallyOwned: true, mutexName, out var isFirstInstance);
        if (isFirstInstance)
            return new SingleInstanceGuard(mutex);

        mutex.Dispose();
        NotifyExistingInstance(port);
        return null;
    }

    private static string BuildMutexName()
    {
        var mutexName = MutexPrefix;
        if (!string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("TANZEEL_DATA_DIR")))
        {
            var identity = SHA256.HashData(Encoding.UTF8.GetBytes(RuntimePaths.Data.ToUpperInvariant()));
            mutexName += "_" + Convert.ToHexString(identity)[..16];
        }

        return mutexName;
    }

    private static void NotifyExistingInstance(int port)
    {
        try
        {
            using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(2) };
            client.GetAsync($"http://127.0.0.1:{port}/api/system/show").GetAwaiter().GetResult();
        }
        catch
        {
            // Ignore if existing instance API is not ready.
        }
    }

    public void Dispose()
    {
        try
        {
            _mutex.ReleaseMutex();
        }
        catch (ApplicationException)
        {
            // The async entry point may resume on a different thread; the OS
            // releases the mutex when the process exits anyway.
        }

        _mutex.Dispose();
    }
}
