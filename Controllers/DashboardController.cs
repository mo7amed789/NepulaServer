using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using NebulaServer.Services.Pairing;

namespace NebulaServer.Controllers;

[ApiController]
[Route("api/dashboard")]
public class DashboardController : ControllerBase
{
    private readonly PairingPresentationService _pairingPresentation;

    public DashboardController(PairingPresentationService pairingPresentation)
    {
        _pairingPresentation = pairingPresentation;
    }

    [HttpGet("qr")]
    public async Task<IActionResult> GetQrCode()
    {
        var payload = await _pairingPresentation.BuildPayloadAsync();
        var jsonPayload = JsonSerializer.Serialize(payload);
        return File(_pairingPresentation.CreateQrPng(jsonPayload), "image/png");
    }
}
