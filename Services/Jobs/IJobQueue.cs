using NebulaServer.Models;
using NebulaServer.Models.Dashboard;
using NebulaServer.Models.Jobs;

namespace NebulaServer.Services.Jobs;

/// <summary>
/// Queue operations used by HTTP endpoints, dashboard, recovery and desktop UI.
/// </summary>
public interface IJobQueue
{
    DownloadJob CreateJob(JobRequest request, PreviewData? preview = null);
    DownloadJob? GetJob(string id);
    void RemoveJob(string id);
    void RestoreJob(DownloadJob job);
    void RestoreTransferState(DownloadJob job, TransferSnapshot snapshot);
    bool TrySetPlaylistItemState(DownloadJob job, int index, TransferState state);
    IReadOnlyList<TransferEventRecord> GetTransferEventsAfter(string jobId, long afterSequence);
    Task<bool> CancelJobAsync(string jobId);
    DownloadJob? GetCurrentJob();
    QueueStatistics GetStatistics();
}
