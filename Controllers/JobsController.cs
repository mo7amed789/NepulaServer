using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using NebulaServer.Helpers;
using NebulaServer.Models;
using NebulaServer.Models.Jobs;
using NebulaServer.Services;
using NebulaServer.Services.Errors;
using NebulaServer.Services.Jobs;
using NebulaServer.Services.Server;
using System;
using System.Threading.Tasks;

namespace NebulaServer.Controllers;

/// <summary>Job lifecycle endpoints: create, inspect, cancel, manifest and events.</summary>
[ApiController]
[Route("api/jobs")]
[Route("api/v1/jobs")]
public class JobsController : ControllerBase
{
    private readonly IJobQueue _jobs;
    private readonly IJobStore _store;
    private readonly StreamingTransferService _streamingTransfers;
    private readonly ServerStateService _serverState;
    private readonly DuplicateDownloadGuard _duplicates;
    private readonly ILogger<JobsController> _logger;
    private readonly IHostEnvironment _environment;

    public JobsController(
        IJobQueue jobs,
        IJobStore store,
        StreamingTransferService streamingTransfers,
        ServerStateService serverState,
        DuplicateDownloadGuard duplicates,
        ILogger<JobsController> logger,
        IHostEnvironment environment)
    {
        _jobs = jobs;
        _store = store;
        _streamingTransfers = streamingTransfers;
        _serverState = serverState;
        _duplicates = duplicates;
        _logger = logger;
        _environment = environment;
    }

    [HttpGet("info")]
    public IActionResult GetInfo()
    {
        return Ok(new
        {
            success = true,
            server = _serverState.Get()
        });
    }

    [HttpGet("{id}/progress")]
    public IActionResult GetJobProgress(string id)
    {
        var job = _jobs.GetJob(id);
        if (job?.CurrentProgress != null)
        {
            return Ok(job.CurrentProgress);
        }

        var historyJob = _store.GetById(id);
        if (historyJob != null)
        {
            return Ok(new DownloadProgress
            {
                JobId = historyJob.Id,
                Status = historyJob.Status,
                Percent = historyJob.Progress,
                DownloadedBytes = 0,
                TotalBytes = 0,
                SpeedBytesPerSecond = -1,
                EtaSeconds = -1,
                Timestamp = historyJob.CreatedAt
            });
        }

        if (job != null)
        {
            return Ok(new DownloadProgress
            {
                JobId = job.JobId,
                Status = job.State.ToString(),
                Percent = 0,
                DownloadedBytes = 0,
                TotalBytes = 0,
                SpeedBytesPerSecond = -1,
                EtaSeconds = -1,
                Timestamp = job.CreatedAt
            });
        }

        return NotFound(new { error = "Job not found" });
    }

    [HttpPost]
    public ActionResult<JobStatusResponse> CreateJob([FromBody] JobRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.Url))
            return BadRequest("Url is required");

        request.Url = StorageService.NormalizeInputUrl(request.Url);
        if (!Uri.TryCreate(request.Url, UriKind.Absolute, out var requestUri) ||
            (requestUri.Scheme != Uri.UriSchemeHttp && requestUri.Scheme != Uri.UriSchemeHttps))
        {
            return BadRequest("A valid HTTP or HTTPS URL is required.");
        }
        if (!ProxyAddress.TryNormalize(request.Proxy, out var normalizedProxy))
            return BadRequest("Proxy must be a valid HTTP or HTTPS URL.");
        request.Proxy = normalizedProxy;

        // The same media is queued, running, or already on disk: refuse until the
        // caller confirms with AllowDuplicate so one link cannot be queued twice
        // by an accidental double click or a retried request.
        if (!request.AllowDuplicate)
        {
            var existing = _duplicates.Find(request);
            if (existing is not null)
            {
                _logger.LogInformation(
                    "Duplicate download refused for {Url}: existing job {JobId} ({State}, {Percent:0}%).",
                    request.Url, existing.JobId, existing.IsActive ? "active" : "completed", existing.Progress);

                var duplicate = ErrorCatalog.DuplicateDownload(
                    HttpContext, existing, ErrorCatalog.ShouldIncludeDetails(_environment));
                return StatusCode(duplicate.Error.Status, duplicate);
            }
        }

        var job = _jobs.CreateJob(request);

        // Keep the complete job configuration visible in the server console so
        // download issues can be diagnosed without attaching a debugger.
        _logger.LogInformation(
            "Job details {JobId}: Url={Url}, Quality={Quality}, Format={Format}, " +
            "Playlist={IsPlaylist}, PlaylistRange={PlaylistStart}-{PlaylistEnd}, " +
            "ExtractVocals={ExtractVocals}, Segment={SegmentStart}-{SegmentEnd}, " +
            "DataSaverMode={DataSaverMode}, MaxSpeedBytes={MaxSpeedBytes}, ProxyConfigured={ProxyConfigured}",
            job.JobId,
            request.Url,
            request.Quality,
            request.Format,
            request.IsPlaylist,
            request.PlaylistStart,
            request.PlaylistEnd,
            request.ExtractVocals,
            request.SegmentStart,
            request.SegmentEnd,
            request.DataSaverMode,
            request.MaxSpeedBytes,
            !string.IsNullOrWhiteSpace(request.Proxy));

        return Ok(JobStatusResponseMapper.From(job));
    }

    [HttpPost("{id}/cancel")]
    public async Task<IActionResult> CancelJob(string id)
    {
        var canceled = await _jobs.CancelJobAsync(id);

        if (canceled)
        {
            return Ok(new { message = "Job successfully canceled." });
        }

        return BadRequest(new { message = "Job not found or already finished." });
    }

    [HttpGet("{id}")]
    public ActionResult<JobStatusResponse> GetStatus(string id)
    {
        var job = _jobs.GetJob(id);

        if (job == null)
            return NotFound();

        return Ok(JobStatusResponseMapper.From(job));
    }

    [HttpGet("{id}/manifest")]
    public ActionResult<StreamingManifest> GetStreamingManifest(string id)
    {
        var job = _jobs.GetJob(id);

        if (job == null)
            return NotFound();

        if (!job.Request.IsPlaylist)
        {
            return Ok(new StreamingManifest
            {
                JobId = job.JobId,
                Playlist = false,
                GeneratedAtUtc = DateTime.UtcNow,
                Items = Array.Empty<StreamingManifestItem>()
            });
        }

        return Ok(_streamingTransfers.BuildManifest(job));
    }

    [HttpGet("{id}/events")]
    public ActionResult<TransferEventsResponse> GetTransferEvents(string id, [FromQuery] long after = 0)
    {
        var job = _jobs.GetJob(id);

        if (job == null)
            return NotFound();

        var events = _jobs.GetTransferEventsAfter(id, after);

        return Ok(new TransferEventsResponse
        {
            JobId = job.JobId,
            After = after,
            Latest = job.EventSequence,
            Events = events
        });
    }
}
