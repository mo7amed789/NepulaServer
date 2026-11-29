using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Security.Authentication;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using NebulaServer.Helpers;

namespace NebulaServer.Services.Licensing;

/// <summary>
/// The licensing server base URL, editable at runtime.
///
/// Before this, the only way to point the media server at NebulaLicensingServer
/// was to edit <c>Licensing:BaseUrl</c> in appsettings.json and restart, and a
/// value that differed by a scheme, a port or a trailing slash produced an
/// opaque "mismatch" with no hint about which part was wrong. The URL is now
/// normalised, saved to <c>&lt;Data&gt;/licensing-url.json</c> (so it survives
/// restarts and upgrades) and can be tested before it is committed:
///
///   GET  /api/setup/licensing   current value, its source and the normalised form
///   POST /api/setup/licensing   { "baseUrl": "..." } — normalise, save, test
///
/// Precedence: saved value -> appsettings Licensing:BaseUrl.
/// </summary>
public sealed class LicensingUrlSettings
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = true };

    private readonly ILogger<LicensingUrlSettings> _logger;
    private readonly string _configValue;
    private readonly string _storePath;
    private readonly object _gate = new();

    private string _effective = string.Empty;

    public LicensingUrlSettings(IConfiguration configuration, ILogger<LicensingUrlSettings> logger)
    {
        _logger = logger;
        _configValue = configuration[$"{LicensingOptions.SectionName}:BaseUrl"] ?? string.Empty;
        _storePath = Path.Combine(RuntimePaths.Data, "licensing-url.json");
        _effective = LoadPersisted() ?? Normalize(_configValue).Value ?? string.Empty;
    }

    /// <summary>URL used for every licensing call; empty means licensing is off.</summary>
    public string BaseUrl => _effective;

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_effective);

    /// <summary>"saved" when it came from the settings file, "appsettings" otherwise.</summary>
    public string Source
    {
        get
        {
            var saved = LoadPersisted();
            return !string.IsNullOrWhiteSpace(saved) && Same(saved, _effective) ? "saved" : "appsettings";
        }
    }

    private static bool HasExplicitPort(Uri uri)
    {
        var rest = uri.OriginalString;
        var schemeEnd = rest.IndexOf("://", StringComparison.Ordinal);
        if (schemeEnd >= 0)
        {
            rest = rest[(schemeEnd + 3)..];
        }

        var cut = rest.IndexOfAny(new[] { '/', '?', '#' });
        if (cut >= 0)
        {
            rest = rest[..cut];
        }

        // IPv6 literals carry colons of their own: [::1]:7087 has a port only
        // when something follows the closing bracket.
        var close = rest.LastIndexOf(']');
        var tail = close >= 0 ? rest[(close + 1)..] : rest;
        return tail.Contains(':');
    }

    public string ConfiguredInAppSettings => _configValue;

    /// <summary>
    /// Cleans up whatever the user typed so small differences cannot break the
    /// link any more. Returns the normalised URL plus a description of what was
    /// changed, or an error explaining why the value cannot be used.
    /// </summary>
    public static UrlEdit Normalize(string? raw)
    {
        var text = (raw ?? string.Empty).Trim().Trim('"', '\'');
        if (text.Length == 0)
        {
            return UrlEdit.Fail("العنوان فارغ — أدخل عنوان خادم التراخيص، مثال: https://localhost:7087");
        }
        if (text.Any(char.IsWhiteSpace))
        {
            return UrlEdit.Fail("العنوان يحتوي مسافة — لا تضع أي فراغ داخل الرابط.");
        }

        var notes = new List<string>();

        // Bare "host:port" or "host/path" is the most common paste; assume https,
        // which is what the licensing server actually listens on.
        if (!text.Contains("://", StringComparison.Ordinal))
        {
            text = "https://" + text;
            notes.Add("أُضيف https:// في البداية");
        }

        if (!Uri.TryCreate(text, UriKind.Absolute, out var uri))
        {
            return UrlEdit.Fail("ليس رابطاً صحيحاً — الصيغة المطلوبة: https://host:port");
        }

        if (!string.Equals(uri.Scheme, "http", StringComparison.OrdinalIgnoreCase)
            && !string.Equals(uri.Scheme, "https", StringComparison.OrdinalIgnoreCase))
        {
            return UrlEdit.Fail("البروتوكول غير مدعوم — استخدم http أو https فقط.");
        }

        // 0.0.0.0 / * / + are listen addresses, never connect addresses.
        var host = uri.Host;
        if (host is "0.0.0.0" or "*" or "+")
        {
            host = "localhost";
            notes.Add("استُبدل عنوان الاستماع 0.0.0.0 بـ localhost");
        }

        var loopback = host is "localhost" or "127.0.0.1" or "::1" or "[::1]";

        var scheme = uri.Scheme.ToLowerInvariant();
        var port = uri.Port;

        // Only fill in the licensing server's ports when the user did not type
        // one: http://localhost:7087 must keep 7087 even though it is unusual.
        if (!HasExplicitPort(uri) && loopback)
        {
            // NebulaLicensingServer listens on 7087 (https) and 5244 (http); a
            // bare https://localhost would otherwise hit 443 and "not match".
            if (scheme == "https" && port != 7087)
            {
                port = 7087;
                notes.Add("أُضيف المنفذ 7087 (منفذ HTTPS لخادم التراخيص)");
            }
            else if (scheme == "http" && port != 5244)
            {
                port = 5244;
                notes.Add("أُضيف المنفذ 5244 (منفذ HTTP لخادم التراخيص)");
            }
        }

        // NebulaLicensingServer listens with HTTPS on 7087 and HTTP on 5244. A
        // scheme that contradicts the port is the classic "base URL mismatch":
        // correct it and say so instead of failing later with a TLS error.
        if (scheme == "http" && port == 7087)
        {
            scheme = "https";
            notes.Add("المنفذ 7087 يستخدم HTTPS — حُوِّل البروتوكول إلى https");
        }
        else if (scheme == "https" && port == 5244)
        {
            scheme = "http";
            notes.Add("المنفذ 5244 يستخدم HTTP — حُوِّل البروتوكول إلى http");
        }

        var path = uri.AbsolutePath.TrimEnd('/');
        if (path.Length > 0)
        {
            notes.Add("احتُفظ بالمسار " + path);
        }

        var builder = new UriBuilder(scheme, host, port, path.Length == 0 ? "/" : path);
        var normalised = builder.Uri.GetLeftPart(UriPartial.Path).TrimEnd('/');

        return new UrlEdit(normalised, notes, null);
    }

    /// <summary>
    /// Persist a value that has already been normalised (and, normally, proven
    /// reachable). The endpoint tests first and usually saves afterwards, so a
    /// broken address never replaces a working one; <c>force</c> is for the case
    /// where the licensing server is temporarily down but the URL is known good.
    /// </summary>
    public void Persist(string value)
    {
        var edit = Normalize(value);
        if (!edit.Ok)
        {
            return;
        }

        lock (_gate)
        {
            _effective = edit.Value!;
            try
            {
                if (RuntimePaths.Data is { Length: > 0 } data && Directory.Exists(data) || Directory.CreateDirectory(RuntimePaths.Data).Exists)
                {
                    File.WriteAllText(_storePath, JsonSerializer.Serialize(new SavedUrl(edit.Value!), Json));
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not persist the licensing base URL to {Path}", _storePath);
            }
        }

        _logger.LogInformation("Licensing base URL set to {Url}", _effective);
    }

    /// <summary>
    /// Ask the licensing server for its public key. This is the exact request the
    /// media server makes before activation, so a success here means the link
    /// matches: right scheme, right port, right path, reachable TLS, right app.
    /// </summary>
    public Task<UrlProbe> ProbeAsync(bool allowInvalidCertificate, CancellationToken ct = default)
        => ProbeAsync(_effective, allowInvalidCertificate, ct);

    /// <summary>Test one URL without saving it.</summary>
    public async Task<UrlProbe> ProbeAsync(string url, bool allowInvalidCertificate, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(url))
        {
            return new UrlProbe(false, "لا يوجد عنوان لخادم التراخيص بعد.", null);
        }

        var handler = new HttpClientHandler();
        if (allowInvalidCertificate)
        {
            handler.ServerCertificateCustomValidationCallback = (_, _, _, _) => true;
        }

        using var http = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(8) };
        var target = url.Trim().TrimEnd('/') + "/api/client/public-key";

        try
        {
            using var response = await http.GetAsync(target, ct);
            var body = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                var status = (int)response.StatusCode;
                return new UrlProbe(false, status switch
                {
                    404 => "الخادم موجود لكنه ليس خادم تراخيص Nebula (ردّ 404 على /api/client/public-key) — تأكد من المنفذ: 7087 للـ https و5244 للـ http.",
                    401 or 403 => "الخادم ردّ " + status + " — قد يكون خادم الوسائط نفسه بدل خادم التراخيص. صحّح المنفذ.",
                    _ => "الخادم ردّ HTTP " + status + ". راجع سجل خادم التراخيص."
                }, status);
            }

            // the server answers with a PEM public key; ExportRSAPublicKeyPem
            // writes "BEGIN RSA PUBLIC KEY", RFC 7468 SubjectPublicKeyInfo writes
            // "BEGIN PUBLIC KEY" -- accept both
            if (!body.Contains("BEGIN PUBLIC KEY", StringComparison.Ordinal)
                && !body.Contains("BEGIN RSA PUBLIC KEY", StringComparison.Ordinal))
            {
                return new UrlProbe(false, "الرد لا يحتوي مفتاحاً عاماً — العنوان يشير إلى خدمة أخرى، وليس إلى NebulaLicensingServer.", (int)response.StatusCode);
            }

            return new UrlProbe(true, "الاتصال سليم: خادم التراخيص ردّ بمفتاحه العام.", (int)response.StatusCode);
        }
        catch (TaskCanceledException)
        {
            return new UrlProbe(false, "انتهت المهلة بدون رد — تأكد أن الخادم يعمل وأن المنفذ غير محجوب بجدار الحماية.", null);
        }
        catch (AuthenticationException)
        {
            return new UrlProbe(false, "شهادة TLS غير موثوقة (شهادة تطوير). فعّل خيار «قبول شهادة غير موثوقة» أو استخدم شهادة صحيحة.", null);
        }
        catch (HttpRequestException ex) when (ex.InnerException is SocketException socket)
        {
            return socket.SocketErrorCode switch
            {
                SocketError.ConnectionRefused => new UrlProbe(false, "المنفذ مغلق على هذا العنوان — الخادم لا يعمل أو أن المنفذ غير صحيح (7087 https / 5244 http).", null),
                SocketError.HostNotFound or SocketError.NoData => new UrlProbe(false, "لا يوجد جهاز بهذا الاسم — راجع اسم المضيف.", null),
                _ => new UrlProbe(false, "تعذّر الاتصال: " + socket.SocketErrorCode + ".", null)
            };
        }
        catch (HttpRequestException ex)
        {
            var text = (ex.InnerException?.Message ?? ex.Message);
            if (text.Contains("SSL", StringComparison.OrdinalIgnoreCase)
                || text.Contains("TLS", StringComparison.OrdinalIgnoreCase))
            {
                return new UrlProbe(false,
                    "فشل اتصال TLS: المنفذ لا يتحدث HTTPS، أو أن الشهادة غير موثوقة. "
                    + "خادم التراخيص يستخدم 7087 لـ https و5244 لـ http.", null);
            }

            return new UrlProbe(false, "تعذّر الاتصال (" + text + ") — راجع المنفذ والبروتوكول.", null);
        }
    }

    // ---------------- persistence ----------------

    private string? LoadPersisted()
    {
        try
        {
            if (!File.Exists(_storePath))
            {
                return null;
            }

            var saved = JsonSerializer.Deserialize<SavedUrl>(File.ReadAllText(_storePath), Json);
            return string.IsNullOrWhiteSpace(saved?.BaseUrl) ? null : saved!.BaseUrl!.Trim();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Ignoring unreadable licensing URL file {Path}", _storePath);
            return null;
        }
    }

    private static bool Same(string a, string b) =>
        string.Equals(a.TrimEnd('/'), b.TrimEnd('/'), StringComparison.OrdinalIgnoreCase);

    private sealed class SavedUrl
    {
        public SavedUrl()
        {
        }

        public SavedUrl(string baseUrl) => BaseUrl = baseUrl;

        public string? BaseUrl { get; set; }
    }
}

/// <summary>Result of normalising an entered URL.</summary>
public sealed record UrlEdit(string? Value, IReadOnlyList<string> Notes, string? Error)
{
    public bool Ok => Error is null && !string.IsNullOrWhiteSpace(Value);

    public static UrlEdit Fail(string error) => new(null, Array.Empty<string>(), error);
}

/// <summary>Result of the reachability test.</summary>
public sealed record UrlProbe(bool Ok, string Detail, int? Status);
