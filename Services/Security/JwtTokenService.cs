using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace NebulaServer.Services.Security;

public interface ITokenService
{
    int AccessTokenExpiresInSeconds { get; }
    string? CreateAccessToken(Guid serverId, int schema, string? publicUrl);
}

/// <summary>Issues HS256 access tokens for paired clients.</summary>
public sealed class JwtTokenService : ITokenService
{
    private const int DefaultExpiresInSeconds = 60 * 60 * 24 * 30;
    private readonly string? _secret;

    public JwtTokenService(IConfiguration configuration)
    {
        _secret = configuration["Auth:JwtSecret"];
    }

    public int AccessTokenExpiresInSeconds => DefaultExpiresInSeconds;

    public string? CreateAccessToken(Guid serverId, int schema, string? publicUrl)
    {
        if (string.IsNullOrWhiteSpace(_secret))
            return null;

        var now = DateTimeOffset.UtcNow;
        var header = new { alg = "HS256", typ = "JWT" };
        var payload = new Dictionary<string, object?>
        {
            ["sub"] = "nebula-client",
            ["schema"] = schema,
            ["serverId"] = serverId.ToString(),
            ["publicUrl"] = string.IsNullOrWhiteSpace(publicUrl) ? string.Empty : publicUrl,
            ["iat"] = now.ToUnixTimeSeconds(),
            ["exp"] = now.AddSeconds(DefaultExpiresInSeconds).ToUnixTimeSeconds()
        };

        var headerJson = JsonSerializer.Serialize(header);
        var payloadJson = JsonSerializer.Serialize(payload);
        var encodedHeader = Base64UrlEncode(Encoding.UTF8.GetBytes(headerJson));
        var encodedPayload = Base64UrlEncode(Encoding.UTF8.GetBytes(payloadJson));
        var signingInput = $"{encodedHeader}.{encodedPayload}";

        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_secret));
        var signature = hmac.ComputeHash(Encoding.UTF8.GetBytes(signingInput));
        return $"{signingInput}.{Base64UrlEncode(signature)}";
    }

    private static string Base64UrlEncode(byte[] bytes)
    {
        return Convert.ToBase64String(bytes)
            .TrimEnd('=')
            .Replace('+', '-')
            .Replace('/', '_');
    }
}
