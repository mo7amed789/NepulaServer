using Microsoft.AspNetCore.SignalR;
using NebulaServer.Hubs;
using NebulaServer.Models;
using NebulaServer.Services.Jobs;

namespace NebulaServer.Services.Dashboard;

public sealed class DashboardEventService : IDashboardEvents
{
    private readonly IHubContext<DashboardHub> _hub;

    public DashboardEventService(
        IHubContext<DashboardHub> hub)
    {
        _hub = hub;
    }

    public Task RefreshDashboard()
    {
        return _hub.Clients.All.SendAsync("DashboardUpdated");
    }

    public Task JobProgress(DownloadJob job)
    {
        return _hub.Clients.All.SendAsync(
            "JobProgress",
            JobStatusResponseMapper.From(job));
    }

    // ملاحظة: إذا كانت الواجهة لديك تحتوي أيضاً على دوال أخرى بنفس المشكلة، 
    // يجب عليك تغيير object إلى النوع الصحيح هنا أيضاً.
    public Task JobCompleted(object job)
    {
        return _hub.Clients.All.SendAsync(
            "JobCompleted",
            job);
    }

    public Task ServerStateChanged(object state)
    {
        return _hub.Clients.All.SendAsync(
            "ServerStateChanged",
            state);
    }

    public Task DownloadProgressChanged(NebulaServer.Models.Jobs.DownloadProgress progress)
    {
        return _hub.Clients.All.SendAsync(
            "DownloadProgress",
            progress);
    }
}