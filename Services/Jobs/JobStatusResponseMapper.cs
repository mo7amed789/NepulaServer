using System.Linq;
using NebulaServer.Models;
using NebulaServer.Models.Jobs;

namespace NebulaServer.Services.Jobs;

/// <summary>Single mapping from a live <see cref="DownloadJob"/> to its API/SignalR shape.</summary>
public static class JobStatusResponseMapper
{
    public static JobStatusResponse From(DownloadJob job) => new()
    {
        JobId = job.JobId,
        State = job.State.ToString(),
        ProgressPercentage = job.ProgressPercentage,
        Speed = job.Speed,
        Eta = job.Eta,
        Message = job.Message,
        OutputFileName = job.OutputFileName,
        CompletedItems = job.CompletedItems.Values.OrderBy(item => item.Index).ToList(),
        ManifestVersion = job.ManifestVersion,
        EventSequence = job.EventSequence,
        CompletedCount = job.CompletedItems.Values.Count(item => item.State == TransferState.Completed),
        TotalCount = job.CompletedItems.Count,
        ThumbnailUrl = job.ThumbnailUrl
    };
}
