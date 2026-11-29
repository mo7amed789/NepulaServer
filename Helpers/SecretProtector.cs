using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

namespace NebulaServer.Helpers;

/// <summary>
/// Protects secrets at rest (JWT signing secret, license binding, server state).
///
/// On Windows the payload is sealed with DPAPI (LocalMachine scope) plus an
/// application entropy value, so a copied secret file is useless on any other
/// machine or for another local user account. On other platforms it falls
/// back to AES-GCM with a locally generated 256-bit key file.
///
/// Wire format: Base64( version[1] || ciphertext || tag/none ).
/// </summary>
public static class SecretProtector
{
    private const byte DpapiVersion = 0x01;
    private const byte AesGcmVersion = 0x02;
    private const int AesGcmNonceByteCount = 12;
    private const int AesGcmTagByteCount = 16;

    // Application entropy: the blob only opens for this application on this
    // machine, not for any LocalMachine caller.
    private static readonly byte[] Entropy =
        "NebulaServer::secret-protection::v1"u8.ToArray();

    private static readonly object KeyFileLock = new();
    private static byte[]? _aesKeyCache;

    public static string Protect(string plaintext)
    {
        ArgumentException.ThrowIfNullOrEmpty(plaintext);
        return Convert.ToBase64String(Protect(Encoding.UTF8.GetBytes(plaintext)));
    }

    public static string? Unprotect(string protectedText)
    {
        if (string.IsNullOrWhiteSpace(protectedText))
            return null;

        byte[] blob;
        try
        {
            blob = Convert.FromBase64String(protectedText.Trim());
        }
        catch (FormatException)
        {
            return null;
        }

        try
        {
            return Encoding.UTF8.GetString(Unprotect(blob));
        }
        catch (Exception ex) when (ex is CryptographicException or AuthenticationTagMismatchException)
        {
            return null;
        }
    }

    /// <summary>Returns true when the text looks like a protected blob.</summary>
    public static bool IsProtected(string text)
    {
        if (string.IsNullOrWhiteSpace(text))
            return false;
        try
        {
            var blob = Convert.FromBase64String(text.Trim());
            return blob.Length > 1 && blob[0] is DpapiVersion or AesGcmVersion;
        }
        catch (FormatException)
        {
            return false;
        }
    }

    /// <summary>
    /// Best-effort overwrite with random bytes before delete, used when a
    /// legacy plaintext secret file is migrated into the encrypted vault.
    /// </summary>
    public static void OverwriteAndDelete(string path)
    {
        try
        {
            var length = Math.Min(new FileInfo(path).Length, 16 * 1024 * 1024);
            using (var stream = new FileStream(path, FileMode.Open, FileAccess.Write, FileShare.None))
            {
                var noise = new byte[4096];
                long written = 0;
                while (written < length)
                {
                    RandomNumberGenerator.Fill(noise);
                    var chunk = (int)Math.Min(noise.Length, length - written);
                    stream.Write(noise, 0, chunk);
                    written += chunk;
                }
                stream.Flush();
            }
            File.Delete(path);
        }
        catch (IOException)
        {
            try { File.Delete(path); } catch { /* best effort */ }
        }
    }

    private static byte[] Protect(byte[] plain)
    {
        if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            var sealedBlob = ProtectedData.Protect(plain, Entropy, DataProtectionScope.LocalMachine);
            var blob = new byte[sealedBlob.Length + 1];
            blob[0] = DpapiVersion;
            sealedBlob.CopyTo(blob, 1);
            return blob;
        }

        var key = GetAesKey();
        var nonce = RandomNumberGenerator.GetBytes(AesGcmNonceByteCount);
        var cipher = new byte[plain.Length];
        var tag = new byte[AesGcmTagByteCount];
        using (var gcm = new AesGcm(key, AesGcmTagByteCount))
        {
            gcm.Encrypt(nonce, plain, cipher, tag);
        }

        var result = new byte[1 + nonce.Length + cipher.Length + tag.Length];
        result[0] = AesGcmVersion;
        nonce.CopyTo(result, 1);
        cipher.CopyTo(result, 1 + nonce.Length);
        tag.CopyTo(result, 1 + nonce.Length + cipher.Length);
        return result;
    }

    private static byte[] Unprotect(byte[] blob)
    {
        if (blob.Length < 2)
            throw new CryptographicException("Protected blob is too short.");

        if (blob[0] == DpapiVersion)
        {
            if (!RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
                throw new CryptographicException("DPAPI-protected secret cannot be opened on this platform.");

            return ProtectedData.Unprotect(blob[1..], Entropy, DataProtectionScope.LocalMachine);
        }

        if (blob[0] != AesGcmVersion)
            throw new CryptographicException($"Unknown protection version {blob[0]}.");

        if (blob.Length < 1 + AesGcmNonceByteCount + AesGcmTagByteCount)
            throw new CryptographicException("Protected blob is too short.");

        var key = GetAesKey();
        var nonce = blob[1..(1 + AesGcmNonceByteCount)];
        var cipher = blob[(1 + AesGcmNonceByteCount)..^AesGcmTagByteCount];
        var tag = blob[^AesGcmTagByteCount..];
        var plain = new byte[cipher.Length];
        using var gcm = new AesGcm(key, AesGcmTagByteCount);
        gcm.Decrypt(nonce, cipher, tag, plain);
        return plain;
    }

    private static byte[] GetAesKey()
    {
        if (_aesKeyCache is not null)
            return _aesKeyCache;

        lock (KeyFileLock)
        {
            if (_aesKeyCache is not null)
                return _aesKeyCache;

            var path = Path.Combine(RuntimePaths.Data, "datakey.bin");
            Directory.CreateDirectory(RuntimePaths.Data);

            if (File.Exists(path))
            {
                _aesKeyCache = File.ReadAllBytes(path);
                if (_aesKeyCache.Length == 32)
                    return _aesKeyCache;
                throw new CryptographicException($"Key file '{path}' has an unexpected size.");
            }

            var key = RandomNumberGenerator.GetBytes(32);
            File.WriteAllBytes(path, key);
            try
            {
                File.SetUnixFileMode(path,
                    System.IO.UnixFileMode.UserRead | System.IO.UnixFileMode.UserWrite);
            }
            catch (PlatformNotSupportedException)
            {
                // Windows: permission model differs; DPAPI path is used there anyway.
            }

            _aesKeyCache = key;
            return key;
        }
    }
}
