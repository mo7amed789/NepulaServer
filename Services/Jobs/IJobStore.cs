using NebulaServer.Models.Jobs;

namespace NebulaServer.Services.Jobs;

/// <summary>Persistence boundary for job snapshots and history.</summary>
public interface IJobStore
{
    long HistoryRevision { get; }
    void Save(JobSnapshot job);
    JobSnapshot? GetById(string id);
    List<JobSnapshot> GetUnfinished();
    List<JobSnapshot> GetAllHistory();
    List<JobSnapshot> GetHistoryWithoutTransfers();
    void DeleteJob(string id);
    void ClearHistory();
}
