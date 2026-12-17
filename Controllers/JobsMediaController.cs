using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using NebulaServer.Helpers;
using NebulaServer.Services;

namespace NebulaServer.Controllers;

/// <summary>Job-adjacent media helpers: previews and safe thumbnail proxy.</summary>
[ApiController]
[Route("api/jobs")]
[Route("api/v1/jobs")]
public sealed class JobsMediaController : ControllerBase
{
    private readonly StorageService _storage;
    private readonly ILogger<JobsMediaController> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public JobsMediaController(
        StorageService storage,
        ILogger<JobsMediaController> logger,
        IHttpClientFactory httpClientFactory)
    {
        _storage = storage;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    [HttpGet("thumbnail-proxy")]
    public async Task<IActionResult> DownloadThumbnailProxy([FromQuery] string url, [FromQuery] string? proxy = null)
    {
        if (string.IsNullOrWhiteSpace(url)) return BadRequest();
        if (!Uri.TryCreate(url, UriKind.Absolute, out var uri) || (uri.Scheme != Uri.UriSchemeHttp && uri.Scheme != Uri.UriSchemeHttps))
            return BadRequest("Invalid URL scheme.");
        if (!ProxyAddress.TryNormalize(proxy, out var normalizedProxy))
            return BadRequest("Proxy must be a valid HTTP or HTTPS URL.");

        try
        {
            await SafeOutboundHttp.EnsureSafeUriAsync(uri, HttpContext.RequestAborted);
            using var handler = string.IsNullOrWhiteSpace(normalizedProxy)
                ? null
                : new HttpClientHandler { Proxy = ProxyAddress.CreateWebProxy(normalizedProxy), UseProxy = true };
            using var client = handler is null
                ? _httpClientFactory.CreateClient("ImageDownloaderClient")
                : new HttpClient(handler);
            using var request = new HttpRequestMessage(HttpMethod.Get, uri);
            var response = await client.SendAsync(
                request,
                HttpCompletionOption.ResponseHeadersRead,
                HttpContext.RequestAborted);

            response.EnsureSuccessStatusCode();

            var contentType = response.Content.Headers.ContentType?.MediaType;
            if (contentType == null || !contentType.StartsWith("image/"))
                return BadRequest("Not an image.");

            var contentLength = response.Content.Headers.ContentLength;
            if (contentLength > 10 * 1024 * 1024)
                return BadRequest("Image too large.");

            var stream = await response.Content.ReadAsStreamAsync();
            return File(stream, contentType, "thumbnail.jpg");
        }
        catch (Exception ex) when (ex is InvalidOperationException or HttpRequestException or TaskCanceledException)
        {
            _logger.LogWarning(ex, "Thumbnail proxy rejected or failed to retrieve {Url}.", url);
            return BadRequest("Unable to retrieve this thumbnail safely.");
        }
    }

    [HttpGet("preview")]
    public async Task<IActionResult> GetPreview([FromQuery] string url, [FromQuery] string? proxy = null)
    {
        if (string.IsNullOrWhiteSpace(url))
            return BadRequest("Url is required");

        try
        {
            var preview = await _storage.ExtractPreviewDataAsync(url, proxy);
            return Ok(new
            {
                title = preview.Title,
                thumbnailUrl = preview.ThumbnailUrl,
                availableQualities = preview.AvailableQualities
            });
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Preview extraction failed for {Url}.", url);
            return Ok(new { title = (string?)null, thumbnailUrl = (string?)null, availableQualities = Array.Empty<string>() });
        }
    }
}
