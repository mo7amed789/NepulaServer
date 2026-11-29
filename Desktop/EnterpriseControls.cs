using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace NebulaServer.Desktop;

/// <summary>
/// Arabic-first type stack copied from the pharmacy app: purpose-built Arabic UI
/// faces when installed, then the Windows Arabic-capable system fonts, then the
/// privately bundled IBM Plex files so the app still renders identically on a
/// clean machine.
/// </summary>
internal static class EnterpriseFonts
{
    private static readonly string[] UiPreference =
    [
        "Cairo", "Tajawal", "Noto Sans Arabic", "Noto Kufi Arabic", "Dubai",
        "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", "Tahoma"
    ];

    private static readonly string[] MonoPreference = ["Cascadia Mono", "Consolas", "Courier New"];

    private static readonly PrivateFontCollection Bundled = new();
    private static readonly Dictionary<string, Font> Cache = new();
    private static string _uiFamily = "Segoe UI";
    private static string _monoFamily = "Consolas";
    private static bool _loaded;

    [DllImport("gdi32.dll", CharSet = CharSet.Unicode)]
    private static extern int AddFontResourceEx(string path, uint flags, IntPtr reserved);

    public static Font Create(float size, bool bold = false, bool mono = false)
    {
        Load();
        var key = $"{size:G4}|{bold}|{mono}";
        if (!Cache.TryGetValue(key, out var font))
        {
            font = new Font(mono ? _monoFamily : _uiFamily, size, bold ? FontStyle.Bold : FontStyle.Regular);
            Cache[key] = font;
        }
        return font;
    }

    private static void Load()
    {
        if (_loaded) return;
        _loaded = true;
        var directory = Path.Combine(AppContext.BaseDirectory, "Assets", "Fonts");
        if (Directory.Exists(directory)) foreach (var file in Directory.GetFiles(directory, "*.ttf"))
            { Bundled.AddFontFile(file); AddFontResourceEx(file, 0x10, IntPtr.Zero); }
        _uiFamily = Resolve(UiPreference, Bundled.Families.FirstOrDefault(f => f.Name == "IBM Plex Sans")?.Name ?? "Segoe UI");
        _monoFamily = Resolve(MonoPreference, Bundled.Families.FirstOrDefault(f => f.Name == "IBM Plex Mono")?.Name ?? "Consolas");
    }

    private static string Resolve(IEnumerable<string> preference, string fallback)
    {
        var installed = new InstalledFontCollection().Families.Select(f => f.Name).ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (var candidate in preference)
            if (installed.Contains(candidate)) return candidate;
        return installed.Contains(fallback) ? fallback : "Microsoft Sans Serif";
    }
}

internal sealed class EnterpriseCard : TableLayoutPanel
{
    public EnterpriseCard() { DoubleBuffered = true; ResizeRedraw = true; }

    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        e.Graphics.Clear(Parent?.BackColor ?? DesktopTheme.Background);
        var bounds = new Rectangle(0, 0, Width - 1, Height - 1);
        using var path = Rounded(bounds, DesktopTheme.CardRadius);
        using (var fill = new SolidBrush(BackColor)) e.Graphics.FillPath(fill, path);
        using (var pen = new Pen(DesktopTheme.Border)) e.Graphics.DrawPath(pen, path);
        base.OnPaint(e);
    }

    internal static GraphicsPath Rounded(Rectangle r, int radius)
    {
        var path = new GraphicsPath();
        var d = Math.Min(radius * 2, Math.Min(r.Width, r.Height));
        if (d <= 0) return path;
        path.AddArc(r.X, r.Y, d, d, 180, 90); path.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); path.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        path.CloseFigure(); return path;
    }
}

/// <summary>Brand header bar in the pharmacy app's deep teal. Children paint the
/// same flat colour so nested panels never show a seam against this bar.</summary>
internal sealed class EnterpriseSidebar : Panel
{
    public EnterpriseSidebar() { DoubleBuffered = true; ResizeRedraw = true; BackColor = DesktopTheme.Sidebar; }

    protected override void OnPaintBackground(PaintEventArgs e)
    {
        using var brush = new SolidBrush(DesktopTheme.Sidebar);
        e.Graphics.FillRectangle(brush, ClientRectangle);
    }
}

/// <summary>
/// WinForms lets Windows paint disabled Button text, which can become nearly
/// black under the user's system dark-mode settings. Paint the small set of
/// app buttons ourselves so their contrast is controlled by DesktopTheme.
/// </summary>
internal sealed class EnterpriseButton : Button
{
    private bool _hover;

    public EnterpriseButton() { DoubleBuffered = true; UseVisualStyleBackColor = false; }

    protected override void OnMouseEnter(EventArgs e) { _hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { _hover = false; Invalidate(); base.OnMouseLeave(e); }

    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        e.Graphics.Clear(Parent?.BackColor ?? DesktopTheme.Background);
        var bounds = Rectangle.Inflate(ClientRectangle, -1, -1);
        using var path = EnterpriseCard.Rounded(bounds, DesktopTheme.ControlRadius);

        var primary = Tag is "primary";
        var active = Enabled && _hover;
        var fill = !Enabled ? DesktopTheme.Background
            : primary ? (active ? DesktopTheme.AccentHover : DesktopTheme.Accent)
            : Tag is "nav" ? (active ? DesktopTheme.NavHover : BackColor)
            : active ? DesktopTheme.Blend(DesktopTheme.Surface, DesktopTheme.Accent, 0.08)
            : BackColor;
        using (var brush = new SolidBrush(fill)) e.Graphics.FillPath(brush, path);

        var borderColor = !Enabled ? DesktopTheme.Border
            : primary ? fill
            : Tag is "danger" ? DesktopTheme.DangerBg
            : Tag is "nav" ? fill
            : DesktopTheme.Border;
        using (var pen = new Pen(borderColor)) e.Graphics.DrawPath(pen, path);

        if (Tag is "nav-active")
        {
            using var activeBrush = new SolidBrush(DesktopTheme.AccentHover);
            using var activePath = EnterpriseCard.Rounded(new Rectangle(0, 7, 3, Math.Max(1, Height - 14)), 2);
            e.Graphics.FillPath(activeBrush, activePath);
        }

        var textColor = !Enabled ? DesktopTheme.Muted
            : primary ? Color.White
            : Tag is "danger" ? DesktopTheme.Danger
            : ForeColor;
        // Honour TextAlign so left-aligned navigation and centered actions both
        // look intentional; the accent bar needs a little leading space.
        var leftAligned = TextAlign is ContentAlignment.MiddleLeft or ContentAlignment.TopLeft or ContentAlignment.BottomLeft;
        var textBounds = leftAligned ? new Rectangle(16, 0, Math.Max(1, Width - 32), Height) : ClientRectangle;
        var flags = TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix;
        flags |= leftAligned ? TextFormatFlags.Left : TextFormatFlags.HorizontalCenter;
        TextRenderer.DrawText(e.Graphics, Text, Font, textBounds, textColor, flags);
        if (Focused) ControlPaint.DrawFocusRectangle(e.Graphics, Rectangle.Inflate(bounds, -3, -3));
    }
}

/// <summary>Rounded input frame with the Fluent focus ring, hosting a borderless editor.</summary>
internal sealed class EnterpriseFieldFrame : Panel
{
    private bool _focused;

    public EnterpriseFieldFrame(Control editor)
    {
        DoubleBuffered = true;
        ResizeRedraw = true;
        BackColor = DesktopTheme.InputFill;
        Padding = new Padding(10, 8, 10, 8);
        Controls.Add(editor);
        editor.GotFocus += (_, _) => { _focused = true; Invalidate(); };
        editor.LostFocus += (_, _) => { _focused = false; Invalidate(); };
    }

    protected override void OnPaintBackground(PaintEventArgs e)
    {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        e.Graphics.Clear(Parent?.BackColor ?? DesktopTheme.Background);
        var bounds = new Rectangle(0, 0, Width - 1, Height - 1);
        using var path = EnterpriseCard.Rounded(bounds, DesktopTheme.ControlRadius);
        using (var fill = new SolidBrush(DesktopTheme.InputFill)) e.Graphics.FillPath(fill, path);
        using var pen = new Pen(_focused ? DesktopTheme.Accent : DesktopTheme.Border, _focused ? 1.6f : 1f);
        e.Graphics.DrawPath(pen, path);
    }
}

/// <summary>Owner-drawn combo box so Windows light/dark settings cannot make
/// the popup unreadable or replace the app's visual language.</summary>
internal sealed class EnterpriseComboBox : ComboBox
{
    public EnterpriseComboBox()
    {
        DrawMode = DrawMode.OwnerDrawFixed;
        ItemHeight = 30;
        DropDownHeight = 320;
        IntegralHeight = false;
        FlatStyle = FlatStyle.Flat;
        BackColor = DesktopTheme.InputFill;
        ForeColor = DesktopTheme.Ink;
        Font = EnterpriseFonts.Create(10);
    }

    protected override void OnDrawItem(DrawItemEventArgs e)
    {
        if (e.Index < 0) { e.DrawBackground(); return; }

        var selected = (e.State & DrawItemState.Selected) == DrawItemState.Selected;
        using (var brush = new SolidBrush(selected ? DesktopTheme.Accent : DesktopTheme.Surface))
            e.Graphics.FillRectangle(brush, e.Bounds);

        var bounds = Rectangle.Inflate(e.Bounds, -10, 0);
        TextRenderer.DrawText(e.Graphics, GetItemText(Items[e.Index]), Font, bounds,
            selected ? Color.White : DesktopTheme.Ink,
            TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);

        if (!selected && e.Index < Items.Count - 1)
        {
            using var pen = new Pen(DesktopTheme.Border);
            e.Graphics.DrawLine(pen, e.Bounds.Left + 10, e.Bounds.Bottom - 1, e.Bounds.Right - 10, e.Bounds.Bottom - 1);
        }
    }
}

internal sealed class ToggleSwitch : CheckBox
{
    public ToggleSwitch() { AutoSize = false; Width = 300; Height = 40; DoubleBuffered = true; Cursor = Cursors.Hand; }

    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(Parent?.BackColor ?? DesktopTheme.Background);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        var track = new Rectangle(Width - 44, (Height - 22) / 2, 40, 22);
        using var path = EnterpriseCard.Rounded(track, 11);
        var offTrack = DesktopTheme.IsDark ? Color.FromArgb(0x45, 0x45, 0x45) : Color.FromArgb(0xE0, 0xE0, 0xE0);
        using var brush = new SolidBrush(Enabled && Checked ? DesktopTheme.Accent : offTrack);
        e.Graphics.FillPath(brush, path);
        e.Graphics.FillEllipse(Brushes.White, track.X + (Checked ? 20 : 2), track.Y + 2, 18, 18);
        TextRenderer.DrawText(e.Graphics, Text, Font, new Rectangle(0, 0, Math.Max(1, Width - 55), Height),
            Enabled ? ForeColor : DesktopTheme.Muted, TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);
        if (Focused) ControlPaint.DrawFocusRectangle(e.Graphics, ClientRectangle);
    }
}
