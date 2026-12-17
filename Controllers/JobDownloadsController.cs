using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using NebulaServer.Helpers;
using NebulaServer.Models;
using NebulaServer.Models.Jobs;
using NebulaServer.Services;
using NebulaServer.Services.Jobs;

namespace NebulaServer.Controllers;

/// <summary>File download endpoints: single files, archived playlists and ordered item streaming.</summary>
[ApiController]
[Route("api/jobs")]
[Route("api/v1/jobs")]
public sealed class JobDownloadsController : ControllerBase
{
    private readonly IJobQueue _jobs;
    private readonly IJobStore _store;
    private readonly StorageService _storage;
    private readonly StreamingTransferService _streamingTransfers;
    private readonly ILogger<JobDownloadsController> _logger;

    public JobDownloadsController(
        IJobQueue jobs,
        IJobStore store,
        StorageService storage,
        StreamingTransferService streamingTransfers,
        ILogger<JobDownloadsController> logger)
    {
        _jobs = jobs;
        _store = store;
        _storage = storage;
        _streamingTransfers = streamingTransfers;
        _logger = logger;
    }

    [HttpGet("{id}/download")]
    public IActionResult DownloadFile(string id, [FromQuery] bool archive = false)
    {
        _logger.LogWarning("=== DOWNLOAD ENDPOINT HIT === JobId={JobId}", id);
        var job = _jobs.GetJob(id);
        JobSnapshot? historyJob = null;

        if (job == null)
        {
            historyJob = _store.GetById(id);
            if (historyJob == null) return NotFound("Job not found.");
        }

        if (job != null)
        {
            if (!job.Request.IsPlaylist && job.State != JobState.COMPLETED) return BadRequest("Job not completed.");
            if (!job.Request.IsPlaylist && string.IsNullOrWhiteSpace(job.OutputFileName))
                return NotFound("Output file name is missing from job metadata.");
        }

        try
        {
            string fileToServe;
            string mimeType;
            string downloadFileName;

            if (job != null && job.Request.IsPlaylist)
            {
                var playlistFiles = _storage.GetPlaylistFiles(job.JobId);

                if (!archive)
                {
                    return Ok(new PlaylistDownloadResponse
                    {
                        JobId = job.JobId,
                        Playlist = true,
                        TotalFiles = playlistFiles.Count,
                        NextDownloadUrl = Url.Action(
                            nameof(DownloadNextPlaylistItem),
                            "JobDownloads",
                            new { id = job.JobId }),
                        Files = playlistFiles.Select((file, index) =>
                        {
                            var itemIndex = index + 1;

                            return new PlaylistDownloadItem
                            {
                                Index = itemIndex,
                                FileName = Path.GetFileName(file),
                                DownloadUrl = Url.Action(
                                    nameof(DownloadPlaylistItem),
                                    "JobDownloads",
                                    new { id = job.JobId, index = itemIndex }) ?? string.Empty,
                                NextDownloadUrl = itemIndex < playlistFiles.Count
                                    ? Url.Action(
                                        nameof(DownloadPlaylistItem),
                                        "JobDownloads",
                                        new { id = job.JobId, index = itemIndex + 1 })
                                    : null
                            };
                        }).ToArray()
                    });
                }

                if (job.State != JobState.COMPLETED)
                    return BadRequest("Playlist archive is only available after the job completes.");

                fileToServe = _storage.CreatePlaylistArchive(job.JobId, job.OutputFileName);
                mimeType = "application/zip";
                downloadFileName = Path.GetFileName(fileToServe);
            }
            else
            {
                var outputFileName = (job != null ? job.OutputFileName : Path.GetFileName(historyJob?.OutputPath)) ?? string.Empty;

                fileToServe = _storage.GetDownloadFilePath(outputFileName);
                if (!System.IO.File.Exists(fileToServe) && historyJob?.OutputPath != null && System.IO.File.Exists(historyJob.OutputPath))
                {
                    fileToServe = historyJob.OutputPath;
                }

                mimeType = MimeTypeHelper.FromFilePath(fileToServe);
                downloadFileName = Path.GetFileName(fileToServe);

                if (!System.IO.File.Exists(fileToServe))
                    return NotFound($"File not found on server disk. Expected: {fileToServe}");
            }

            var safeAsciiName = "video_" + id[..Math.Min(8, id.Length)] + Path.GetExtension(downloadFileName);
            var encodedFileName = Uri.EscapeDataString(downloadFileName);

            Response.Headers["Content-Disposition"] = $"attachment; filename=\"{safeAsciiName}\"; filename*=UTF-8''{encodedFileName}";

            return PhysicalFile(fileToServe, mimeType);
        }
        catch (DirectoryNotFoundException ex)
        {
            return NotFound(ex.Message);
        }
        catch (Exception ex)
        {
            return StatusCode(500, $"Internal server error: {ex.Message}");
        }
    }

    [HttpGet("{id}/download/{index:int}")]
    public async Task<IActionResult> DownloadPlaylistItem(string id, int index)
    {
        var job = _jobs.GetJob(id);

        if (job == null) return NotFound("Job not found.");
        if (!job.Request.IsPlaylist) return BadRequest("Job is not a playlist.");

        if (!job.CompletedItems.TryGetValue(index, out var item))
            return NotFound("Playlist item not ready yet.");

        var session = _streamingTransfers.GetOrCreateSession(job.JobId);
        var nextReady = job.CompletedItems.Values
            .Where(i => !session.IsDelivered(i.Index))
            .OrderBy(i => i.Index)
            .FirstOrDefault();

        if (nextReady == null || nextReady.Index != index)
        {
            return Conflict(new
            {
                message = "Download playlist items in order using /download/next."
            });
        }

        return await ReserveAndServePlaylistItemAsync(job, item, session);
    }

    [HttpGet("{id}/download/next")]
    public async Task<IActionResult> DownloadNextPlaylistItem(string id)
    {
        var job = _jobs.GetJob(id);

        if (job == null) return NotFound("Job not found.");
        if (!job.Request.IsPlaylist) return BadRequest("Job is not a playlist.");

        var session = _streamingTransfers.GetOrCreateSession(job.JobId);
        var item = job.CompletedItems.Values
            .Where(i => !session.IsDelivered(i.Index))
            .OrderBy(i => i.Index)
            .FirstOrDefault();

        if (item == null)
        {
            return Accepted(new
            {
                ready = false,
                message = "No playlist item is ready yet."
            });
        }

        return await ReserveAndServePlaylistItemAsync(job, item, session);
    }

    private async Task<IActionResult> ReserveAndServePlaylistItemAsync(
        DownloadJob job,
        PlaylistItemResult item,
        DownloadSession session)
    {
        if (!session.TryReserve(item))
            return Conflict(new { message = "Playlist item already downloaded or in progress." });

        _jobs.TrySetPlaylistItemState(job, item.Index, TransferState.Transferring);
        return await ServePlaylistItemAsync(job, item, session);
    }

    private async Task<IActionResult> ServePlaylistItemAsync(DownloadJob job, PlaylistItemResult item, DownloadSession session)
    {
        void ReleaseReservation()
        {
            session.Release(item);
            _jobs.TrySetPlaylistItemState(job, item.Index, TransferState.Ready);
        }

        var fileToServe = Path.Combine(_storage.GetPlaylistDirectoryPath(job.JobId), item.FileName);
        if (!System.IO.File.Exists(fileToServe))
        {
            ReleaseReservation();
            return NotFound($"File not found on server disk. Expected: {fileToServe}");
        }

        FileTransferSession transfer;
        try
        {
            transfer = await _streamingTransfers.OpenPlaylistItemAsync(
                job,
                item,
                session.SessionId,
                HttpContext.RequestAborted);
        }
        catch (FileNotFoundException ex)
        {
            ReleaseReservation();
            return NotFound(ex.Message);
        }
        catch
        {
            ReleaseReservation();
            throw;
        }

        Response.OnCompleted(() =>
        {
            var fullRepresentationCompleted =
                !HttpContext.RequestAborted.IsCancellationRequested &&
                HttpMethods.IsGet(HttpContext.Request.Method) &&
                HttpContext.Response.StatusCode == StatusCodes.Status200OK &&
                !HttpContext.Request.Headers.ContainsKey("Range") &&
                transfer.WasFullyRead;

            if (!fullRepresentationCompleted)
            {
                ReleaseReservation();
            }
            else
            {
                session.MarkCompleted(item);
                item.State = TransferState.Completed;
                _jobs.TrySetPlaylistItemState(job, item.Index, TransferState.Completed);

                if (job.CompletedItems.Values.All(x => x.State == TransferState.Completed))
                {
                    _storage.SchedulePlaylistDeletion(
                        job.JobId,
                        TimeSpan.FromSeconds(10));
                    _jobs.RemoveJob(job.JobId);
                }
            }

            _streamingTransfers.CompleteTransfer(transfer);
            _logger.LogInformation("Stream transfer finished for {JobId}:{Index}", job.JobId, item.Index);
            return transfer.DisposeAsync().AsTask();
        });

        return File(
            transfer.Stream,
            transfer.ContentType,
            Path.GetFileName(transfer.FilePath),
            enableRangeProcessing: true);
    }
}
