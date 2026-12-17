using Microsoft.AspNetCore.Mvc;
using NebulaServer.Services.Jobs;

namespace NebulaServer.Controllers;

/// <summary>Download history listing and cleanup endpoints.</summary>
[ApiController]
[Route("api/jobs")]
[Route("api/v1/jobs")]
public sealed class JobHistoryController : ControllerBase
{
    private readonly IJobQueue _jobs;
    private readonly IJobStore _store;

    public JobHistoryController(IJobQueue jobs, IJobStore store)
    {
        _jobs = jobs;
        _store = store;
    }

    [HttpGet("history")]
    public IActionResult GetHistory()
    {
        // History lists render id/url/status/title/thumbnail only. Transfer
        // manifests are tens of KB per playlist row, so they stay out of this
        // response; per-job progress remains available via {id}/progress.
        var history = _store.GetHistoryWithoutTransfers();
        return Ok(history);
    }

    [HttpDelete("history/{id}")]
    public IActionResult DeleteHistory(string id)
    {
        var historyJob = _store.GetById(id);
        if (historyJob is null) return NotFound(new { error = "History item not found" });
        if (historyJob.Status is not ("COMPLETED" or "FAILED" or "CANCELED"))
            return Conflict(new { error = "Active downloads cannot be deleted from history" });

        _jobs.RemoveJob(id);
        _store.DeleteJob(id);
        return Ok();
    }

    [HttpDelete("history")]
    public IActionResult ClearHistory()
    {
        var history = _store.GetAllHistory();
        foreach (var historyJob in history)
        {
            if (historyJob.Status is "COMPLETED" or "FAILED" or "CANCELED")
                _jobs.RemoveJob(historyJob.Id);
        }
        _store.ClearHistory();
        return Ok();
    }
}
