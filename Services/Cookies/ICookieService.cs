using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;

namespace NebulaServer.Services.Cookies;

public record CookieStatus(bool Exists, int Count, bool IsLoggedIn, DateTime? LastModified, string Path);

/// <summary>YouTube cookie file storage and interactive sign-in capture.</summary>
public interface ICookieService
{
    CookieStatus GetStatus();
    Task SaveNetscapeCookiesAsync(string content);
    void DeleteCookies();
    Task<bool> SaveCookiesFromManagerAsync(CoreWebView2CookieManager cookieManager);
    void ShowLoginWindow(IWin32Window? owner, Action<bool, string>? onCompleted = null, ApplicationContext? messageLoop = null);
}
