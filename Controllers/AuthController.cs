using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using NebulaServer.Models.Auth;
using NebulaServer.Services.Pairing;
using NebulaServer.Services.Security;

namespace NebulaServer.Controllers;

[ApiController]
[Route("api/auth")]
public sealed class AuthController : ControllerBase
{
    private readonly IPairingService _pairingService;
    private readonly ITokenService _tokenService;

    public AuthController(
        IPairingService pairingService,
        ITokenService tokenService)
    {
        _pairingService = pairingService;
        _tokenService = tokenService;
    }

    [HttpPost("pair")]
    [Microsoft.AspNetCore.RateLimiting.EnableRateLimiting("StrictAuth")]
    public async Task<ActionResult<PairAuthResponse>> Pair([FromBody] PairAuthRequest request)
    {
        if (request.Schema != 1)
        {
            return BadRequest(new { success = false, message = "Unsupported pairing schema." });
        }

        if (request.ServerId == Guid.Empty || string.IsNullOrWhiteSpace(request.PairingKey))
        {
            return BadRequest(new { success = false, message = "ServerId and PairingKey are required." });
        }

        var pairing = await _pairingService.GetPairingInfoAsync(forceRefresh: true);
        if (pairing.ServerId != request.ServerId)
        {
            return Unauthorized(new { success = false, message = "Invalid ServerId." });
        }

        if (!await _pairingService.ValidateKeyAsync(request.PairingKey))
        {
            return Unauthorized(new { success = false, message = "Invalid PairingKey." });
        }

        var token = _tokenService.CreateAccessToken(pairing.ServerId, request.Schema, request.PublicUrl);
        if (token is null)
        {
            return StatusCode(StatusCodes.Status500InternalServerError, new
            {
                success = false,
                message = "Server authentication is not configured."
            });
        }

        return Ok(new PairAuthResponse
        {
            AccessToken = token,
            TokenType = "Bearer",
            ExpiresInSeconds = _tokenService.AccessTokenExpiresInSeconds
        });
    }
}
