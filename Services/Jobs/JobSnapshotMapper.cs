using System.Text.Json;
using NebulaServer.Models;
using NebulaServer.Models.Jobs;

namespace NebulaServer.Services.Jobs;

/// <summary>Maps a live <see cref="DownloadJob"/> to the row persisted in the job store.</summary>
public static class JobSnapshotMapper
{
    public static JobSnapshot From(DownloadJob job) => new()
    {
        Id = job.JobId,
        Url = job.Request.Url,
        Status = job.State.ToString(),
        Progress = EngineProtocolParser.ParseProgressPercent(job.ProgressPercentage),
        OutputPath = job.OutputFileName,
        CreatedAt = job.CreatedAt,
        RequestJson = JsonSerializer.Serialize(job.Request),
        TransferJson = JsonSerializer.Serialize(TransferManifestHelper.BuildTransferSnapshot(job)),
        ThumbnailUrl = job.ThumbnailUrl,
        Title = job.OriginalTitle ?? string.Empty
    };
}
