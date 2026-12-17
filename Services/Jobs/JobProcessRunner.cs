using System.Diagnostics;
using System.Text;
using Microsoft.Extensions.Logging;

namespace NebulaServer.Services.Jobs;

public sealed record EngineRunResult(bool Canceled, int ExitCode, string ErrorOutput);

/// <summary>
/// Owns the Python engine process lifecycle for one job: starting the process,
/// killing the process tree on cancellation, forwarding stdout lines and
/// draining stderr with bounded retention. Job state transitions stay in
/// <see cref="JobQueueManager"/>.
/// </summary>
public sealed class JobProcessRunner
{
    private const int MaxErrorCharacters = 64 * 1024;

    private readonly PythonProcessService _python;
    private readonly ILogger<JobProcessRunner> _logger;

    public JobProcessRunner(PythonProcessService python, ILogger<JobProcessRunner> logger)
    {
        _python = python;
        _logger = logger;
    }

    public async Task<EngineRunResult> RunAsync(
        string jobId,
        string jsonPath,
        Func<string, Task> onOutputLine,
        CancellationToken token)
    {
        using var process = _python.StartProcess(jsonPath);
        using var processKiller = token.Register(() =>
        {
            _logger.LogWarning("Killing python process for {JobId}", jobId);
            try
            {
                if (!process.HasExited)
                    process.Kill(true);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Kill failed for {JobId}", jobId);
            }
        });

        var errorBuffer = new StringBuilder();
        var outputTask = ReadStandardOutputAsync(process, jobId, onOutputLine, token);
        var errorTask = ReadStandardErrorAsync(process, jobId, errorBuffer, token);

        try
        {
            await process.WaitForExitAsync(token);
        }
        finally
        {
            try
            {
                await Task.WhenAll(outputTask, errorTask);
            }
            finally
            {
                if (token.IsCancellationRequested)
                    await process.WaitForExitAsync(CancellationToken.None);
            }
        }

        return token.IsCancellationRequested
            ? new EngineRunResult(true, 0, errorBuffer.ToString())
            : new EngineRunResult(false, process.ExitCode, errorBuffer.ToString());
    }

    private async Task ReadStandardOutputAsync(
        Process process,
        string jobId,
        Func<string, Task> onOutputLine,
        CancellationToken token)
    {
        while (!token.IsCancellationRequested)
        {
            var line = await process.StandardOutput.ReadLineAsync(token);
            if (line is null) break;
            if (string.IsNullOrWhiteSpace(line)) continue;

            if (line.Contains("JOB_PROGRESS|", StringComparison.Ordinal))
                _logger.LogDebug("Python stdout [{JobId}]: {Line}", jobId, line);
            else
                _logger.LogInformation("Python stdout [{JobId}]: {Line}", jobId, line);

            await onOutputLine(line);
        }
    }

    private async Task ReadStandardErrorAsync(
        Process process,
        string jobId,
        StringBuilder buffer,
        CancellationToken token)
    {
        while (!token.IsCancellationRequested)
        {
            var line = await process.StandardError.ReadLineAsync(token);
            if (line is null) break;
            if (string.IsNullOrWhiteSpace(line)) continue;

            if (line.Length > MaxErrorCharacters) line = line[^MaxErrorCharacters..];
            if (buffer.Length + line.Length > MaxErrorCharacters)
                buffer.Remove(0, Math.Min(buffer.Length, buffer.Length + line.Length - MaxErrorCharacters));
            buffer.AppendLine(line);
            _logger.LogWarning("Python stderr [{JobId}]: {Line}", jobId, line);
        }
    }
}
