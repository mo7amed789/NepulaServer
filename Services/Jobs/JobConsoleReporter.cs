using System.Collections.Concurrent;
using System.Runtime.InteropServices;
using Microsoft.Extensions.Logging;
using NebulaServer.Models;
using NebulaServer.Models.Jobs;

namespace NebulaServer.Services.Jobs;

/// <summary>
/// Console diagnostics and completion sound for queue activity. Kept separate
/// from job execution so operators can follow progress without the queue
/// implementation owning formatting, throttling or platform calls.
/// </summary>
public sealed class JobConsoleReporter
{
    private static readonly object OutputLock = new();
    private readonly ConcurrentDictionary<string, double> _lastPercent = new();
    private readonly ILogger<JobConsoleReporter> _logger;

    public JobConsoleReporter(ILogger<JobConsoleReporter> logger)
    {
        _logger = logger;
    }

    public void ReportProgress(DownloadJob job, DownloadProgress progress)
    {
        var percent = progress.Percent;
        var previousPercent = _lastPercent.GetOrAdd(job.JobId, -1);
        if (percent < 100 && previousPercent >= 0 && percent - previousPercent < 1)
            return;

        _lastPercent[job.JobId] = percent;
        Write(job, progress.Status, $"{percent:F1}%", job.Speed, job.Eta);
    }

    public void ReportStage(DownloadJob job, string stage, string? message = null)
    {
        Write(job, stage, null, null, null, message);
    }

    public void Forget(string jobId)
    {
        _lastPercent.TryRemove(jobId, out _);
    }

    public void NotifyCompleted()
    {
        try
        {
            if (OperatingSystem.IsWindows())
                MessageBeep(0x00000040);
        }
        catch (Exception ex)
        {
            _logger.LogDebug(ex, "Failed to play Windows completion sound.");
        }
    }

    private static void Write(
        DownloadJob job,
        string stage,
        string? progress,
        string? speed,
        string? eta,
        string? message = null)
    {
        try
        {
            var id = job.JobId.Length > 8 ? job.JobId[..8] : job.JobId;
            var details = new List<string>();
            if (!string.IsNullOrWhiteSpace(progress)) details.Add(progress);
            if (!string.IsNullOrWhiteSpace(speed)) details.Add($"Speed {speed}");
            if (!string.IsNullOrWhiteSpace(eta)) details.Add($"ETA {eta}");
            if (!string.IsNullOrWhiteSpace(message)) details.Add(message);

            lock (OutputLock)
            {
                Console.WriteLine($"[{DateTime.Now:HH:mm:ss}] [{id}] {stage}: {string.Join(" | ", details)}");
            }
        }
        catch
        {
            // Console output is diagnostic only and must never affect a job.
        }
    }

    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool MessageBeep(uint uType);
}
