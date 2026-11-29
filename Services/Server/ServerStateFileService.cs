using System.Text.Json;
using NebulaServer.Helpers;

namespace NebulaServer.Services.Server;

public sealed class ServerStateFileService
{
    private readonly string _filePath;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true
    };

    public ServerStateFileService()
    {
        _filePath = Path.Combine(RuntimePaths.Data, "server.json");
    }

    public async Task SaveAsync(ServerState state)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(_filePath)!);

        // server.json carries the license key, so the whole file is sealed
        // with DPAPI (Windows) or AES-GCM with a local key file.
        var json = JsonSerializer.Serialize(state, JsonOptions);
        await File.WriteAllTextAsync(_filePath, SecretProtector.Protect(json));
    }

    public async Task<ServerState?> LoadAsync()
    {
        if (!File.Exists(_filePath))
            return null;

        var text = await File.ReadAllTextAsync(_filePath);

        if (SecretProtector.IsProtected(text))
        {
            var json = SecretProtector.Unprotect(text);
            return string.IsNullOrWhiteSpace(json)
                ? null
                : JsonSerializer.Deserialize<ServerState>(json);
        }

        // Legacy plaintext file: read it, then rewrite it encrypted.
        ServerState? state;
        try
        {
            state = JsonSerializer.Deserialize<ServerState>(text);
        }
        catch (JsonException)
        {
            return null;
        }

        if (state is not null)
        {
            try
            {
                await SaveAsync(state);
                SecretProtector.OverwriteAndDelete(_filePath);
            }
            catch (IOException)
            {
                // Rewriting is best effort; the plaintext value still loads.
            }
        }

        return state;
    }

    public string FilePath => _filePath;
}