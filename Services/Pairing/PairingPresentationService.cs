using System.Text.Json;
using NebulaServer.Models.Pairing;
using NebulaServer.Services.Server;
using QRCoder;

namespace NebulaServer.Services.Pairing;

/// <summary>
/// Builds pairing payloads and renders their QR/image/page representations.
/// Shared by the dashboard QR endpoint and the /pairing page so the payload
/// shape and QR styling have a single source of truth.
/// </summary>
public sealed class PairingPresentationService
{
    private static readonly byte[] LightPixel = { 255, 255, 255, 255 };
    private static readonly byte[] DarkPixel = { 30, 30, 30, 255 };

    private readonly ServerStateService _serverState;
    private readonly IPairingService _pairingService;

    public PairingPresentationService(
        ServerStateService serverState,
        IPairingService pairingService)
    {
        _serverState = serverState;
        _pairingService = pairingService;
    }

    public async Task<PairingPayload> BuildPayloadAsync()
    {
        var state = _serverState.Get();
        var pairing = await _pairingService.GetPairingInfoAsync();
        return new PairingPayload
        {
            ServerId = pairing.ServerId,
            PairingKey = pairing.PairingKey,
            DeviceId = state.DeviceId,
            LocalIp = state.LocalIp,
            Port = state.Port,
            Version = state.Version
        };
    }

    public byte[] CreateQrPng(string jsonPayload, int pixelsPerModule = 20)
    {
        using var qrGenerator = new QRCodeGenerator();
        using var qrData = qrGenerator.CreateQrCode(jsonPayload, QRCodeGenerator.ECCLevel.Q);
        using var qr = new PngByteQRCode(qrData);
        return qr.GetGraphic(pixelsPerModule, LightPixel, DarkPixel);
    }

    public async Task<string> RenderPairingPageAsync()
    {
        var state = _serverState.Get();
        var payload = await BuildPayloadAsync();
        var json = JsonSerializer.Serialize(payload);
        var qrBase64 = Convert.ToBase64String(CreateQrPng(json));
        var safeJson = System.Net.WebUtility.HtmlEncode(json);

        var pairingTemplatePath = Path.Combine(AppContext.BaseDirectory, "Html", "pairing.html");
        var html = await File.ReadAllTextAsync(pairingTemplatePath);
        return html.Replace("__QR_BASE64__", qrBase64, StringComparison.Ordinal)
            .Replace("__PAIRING_JSON__", safeJson, StringComparison.Ordinal)
            .Replace("__LOCAL_IP__", System.Net.WebUtility.HtmlEncode(state.LocalIp), StringComparison.Ordinal)
            .Replace("__PORT__", state.Port.ToString(), StringComparison.Ordinal)
            .Replace("__VERSION__", System.Net.WebUtility.HtmlEncode(state.Version), StringComparison.Ordinal);
    }
}
