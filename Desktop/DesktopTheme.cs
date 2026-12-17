using System.Drawing;
using System.Windows.Forms;

namespace NebulaServer.Desktop;

/// <summary>
/// Pharmacy Enterprise visual language, ported to WinForms: Windows 11 Fluent
/// surfaces, Arabic-first typography, teal accent, flat cards and status pills.
/// Palette values are the same hex tokens the pharmacy app uses so both
/// products read as one family.
/// </summary>
internal static class DesktopTheme
{
    public const int CardRadius = 12;
    public const int ControlRadius = 8;
    public const int FieldHeight = 40;

    public static bool IsDark { get; private set; }

    public static Color Background { get; private set; } = Color.FromArgb(0xF3, 0xF3, 0xF3);
    public static Color Surface { get; private set; } = Color.White;
    public static Color Ink { get; private set; } = Color.FromArgb(0x1B, 0x1B, 0x1B);
    public static Color Muted { get; private set; } = Color.FromArgb(0x61, 0x61, 0x61);
    public static Color Accent { get; private set; } = Color.FromArgb(0x0D, 0x94, 0x88);
    public static Color AccentHover { get; private set; } = Color.FromArgb(0x14, 0xB8, 0xA6);
    public static Color Sidebar { get; private set; } = Color.FromArgb(0x0B, 0x3B, 0x39);
    public static Color SidebarBottom { get; private set; } = Color.FromArgb(0x08, 0x2B, 0x2A);
    public static Color Border { get; private set; } = Color.FromArgb(0xE0, 0xE0, 0xE0);
    public static Color RowAlt { get; private set; } = Color.FromArgb(0xF7, 0xF7, 0xF7);
    public static Color Selection { get; private set; } = Color.FromArgb(0xDC, 0xEA, 0xF7);
    public static Color InputFill { get; private set; } = Color.White;

    public static Color Success { get; private set; } = Color.FromArgb(0x05, 0x96, 0x69);
    public static Color SuccessBg { get; private set; } = Color.FromArgb(0xD1, 0xFA, 0xE5);
    public static Color Warning { get; private set; } = Color.FromArgb(0xD9, 0x77, 0x06);
    public static Color WarningBg { get; private set; } = Color.FromArgb(0xFE, 0xF3, 0xC7);
    public static Color Danger { get; private set; } = Color.FromArgb(0xDC, 0x26, 0x26);
    public static Color DangerBg { get; private set; } = Color.FromArgb(0xFE, 0xE2, 0xE2);
    public static Color Info { get; private set; } = Color.FromArgb(0x25, 0x63, 0xEB);
    public static Color InfoBg { get; private set; } = Color.FromArgb(0xDB, 0xEA, 0xFE);

    /// <summary>Brand deep-teal sidebar used by the pharmacy app's header bar.</summary>
    public static Color OnHeader => Color.White;
    public static Color OnHeaderMuted => Blend(Sidebar, Color.White, 0.62);
    public static Color NavActive => Blend(Sidebar, Color.White, 0.14);
    public static Color NavHover => Blend(Sidebar, Color.White, 0.08);

    public static void Apply(bool dark)
    {
        IsDark = dark;
        Background = dark ? Color.FromArgb(0x20, 0x20, 0x20) : Color.FromArgb(0xF3, 0xF3, 0xF3);
        // BackColor values must stay opaque: WinForms rejects alpha on the
        // standard TextBox/ComboBox/Panel controls.
        Surface = dark ? Color.FromArgb(0x2C, 0x2C, 0x2C) : Color.White;
        Ink = dark ? Color.FromArgb(0xF2, 0xF2, 0xF2) : Color.FromArgb(0x1B, 0x1B, 0x1B);
        Muted = dark ? Color.FromArgb(0xB8, 0xB8, 0xB8) : Color.FromArgb(0x61, 0x61, 0x61);
        Accent = dark ? Color.FromArgb(0x14, 0xB8, 0xA6) : Color.FromArgb(0x0D, 0x94, 0x88);
        AccentHover = dark ? Color.FromArgb(0x2D, 0xD4, 0xBF) : Color.FromArgb(0x14, 0xB8, 0xA6);
        // The branded header keeps the pharmacy teal in both themes.
        Sidebar = Color.FromArgb(0x0B, 0x3B, 0x39);
        SidebarBottom = Color.FromArgb(0x08, 0x2B, 0x2A);
        Border = dark ? Color.FromArgb(0x4B, 0x4B, 0x4B) : Color.FromArgb(0xE0, 0xE0, 0xE0);
        RowAlt = dark ? Color.FromArgb(0x32, 0x32, 0x32) : Color.FromArgb(0xF7, 0xF7, 0xF7);
        Selection = dark ? Color.FromArgb(0x3B, 0x4C, 0x5E) : Color.FromArgb(0xDC, 0xEA, 0xF7);
        InputFill = dark ? Color.FromArgb(0x3A, 0x3A, 0x3A) : Color.White;
        Success = dark ? Color.FromArgb(0x34, 0xD3, 0x99) : Color.FromArgb(0x05, 0x96, 0x69);
        SuccessBg = dark ? Color.FromArgb(0x05, 0x2E, 0x22) : Color.FromArgb(0xD1, 0xFA, 0xE5);
        Warning = dark ? Color.FromArgb(0xFB, 0xBF, 0x24) : Color.FromArgb(0xD9, 0x77, 0x06);
        WarningBg = dark ? Color.FromArgb(0x3B, 0x2A, 0x05) : Color.FromArgb(0xFE, 0xF3, 0xC7);
        Danger = dark ? Color.FromArgb(0xF8, 0x71, 0x71) : Color.FromArgb(0xDC, 0x26, 0x26);
        DangerBg = dark ? Color.FromArgb(0x3F, 0x0D, 0x0D) : Color.FromArgb(0xFE, 0xE2, 0xE2);
        Info = dark ? Color.FromArgb(0x60, 0xA5, 0xFA) : Color.FromArgb(0x25, 0x63, 0xEB);
        InfoBg = dark ? Color.FromArgb(0x0B, 0x1E, 0x3D) : Color.FromArgb(0xDB, 0xEA, 0xFE);
    }

    /// <summary>Foreground/background pair for a status pill.</summary>
    public static (Color Fore, Color Back) Status(string kind) => kind switch
    {
        "success" => (Success, SuccessBg),
        "warning" => (Warning, WarningBg),
        "danger" => (Danger, DangerBg),
        "muted" => (Muted, RowAlt),
        _ => (Info, InfoBg)
    };

    public static Color Blend(Color from, Color to, double ratio)
    {
        var t = Math.Clamp(ratio, 0, 1);
        return Color.FromArgb(
            (int)Math.Round(from.R + (to.R - from.R) * t),
            (int)Math.Round(from.G + (to.G - from.G) * t),
            (int)Math.Round(from.B + (to.B - from.B) * t));
    }

    public static Label Label(string text, float size = 10, bool bold = false) => new()
    {
        Text = text, AutoSize = true, ForeColor = Ink, UseMnemonic = false,
        Font = EnterpriseFonts.Create(size, bold),
        Margin = new Padding(0, 0, 0, 8)
    };

    public static Button Button(string text, Action click, bool primary = false)
    {
        var button = new EnterpriseButton
        {
            Text = text, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            MinimumSize = new Size(104, 40), Padding = new Padding(14, 5, 14, 5),
            FlatStyle = FlatStyle.Flat, BackColor = primary ? Accent : Surface,
            ForeColor = primary ? Color.White : Ink, Cursor = Cursors.Hand,
            Margin = new Padding(0, 0, 10, 0), UseVisualStyleBackColor = false,
            Tag = primary ? "primary" : null
        };
        button.FlatAppearance.BorderSize = 1;
        button.FlatAppearance.BorderColor = primary ? Accent : Border;
        button.Click += (_, _) => click();
        return button;
    }

    public static FlowLayoutPanel Row(params Control[] controls)
    {
        var row = new FlowLayoutPanel { AutoSize = true, Dock = DockStyle.Top, WrapContents = true, Margin = new Padding(0, 0, 0, 12) };
        row.Controls.AddRange(controls);
        return row;
    }

    public static TableLayoutPanel Stack()
    {
        var stack = new TableLayoutPanel
        {
            Dock = DockStyle.Top, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            ColumnCount = 1, Padding = new Padding(0), Margin = new Padding(0)
        };
        stack.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        return stack;
    }

    public static TableLayoutPanel Card(string title)
    {
        var card = new EnterpriseCard { Dock = DockStyle.Top, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, ColumnCount = 1, RowCount = 0, GrowStyle = TableLayoutPanelGrowStyle.AddRows };
        card.BackColor = Surface;
        card.Padding = new Padding(20);
        card.Margin = new Padding(0, 0, 0, 16);
        card.ControlAdded += (_, _) =>
        {
            while (card.RowStyles.Count < card.Controls.Count)
                card.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        };
        card.Controls.Add(Label(title, 13, true));
        card.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        card.SizeChanged += (_, _) =>
        {
            var width = Math.Max(80, card.ClientSize.Width - card.Padding.Horizontal);
            foreach (Control child in card.Controls)
                if (child is System.Windows.Forms.Label or FlowLayoutPanel) child.MaximumSize = new Size(width, 0);
        };
        return card;
    }

    public static Control Field(string label, Control input, int width = 180)
    {
        var field = Stack();
        field.Dock = DockStyle.None;
        field.Width = width;
        field.Margin = new Padding(0, 0, 16, 10);
        field.Controls.Add(Label(label, 9, true));
        var frame = new EnterpriseFieldFrame(input) { Dock = DockStyle.Top, Width = width, Height = FieldHeight };
        input.Dock = DockStyle.Fill;
        input.AccessibleName = label;
        field.Controls.Add(frame);
        return field;
    }

    public static ComboBox Choices(params string[] values)
    {
        var box = new EnterpriseComboBox { DropDownStyle = ComboBoxStyle.DropDownList };
        box.Items.AddRange(values);
        box.SelectedIndex = 0;
        return box;
    }

    public static DataGridView Grid(params (string Name, string Header, int Weight)[] columns)
    {
        var grid = new DataGridView
        {
            Dock = DockStyle.Fill, BackgroundColor = Surface, BorderStyle = BorderStyle.None,
            AllowUserToAddRows = false, AllowUserToDeleteRows = false, ReadOnly = true,
            MultiSelect = false, SelectionMode = DataGridViewSelectionMode.FullRowSelect,
            RowHeadersVisible = false, AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
            EnableHeadersVisualStyles = false, ColumnHeadersHeight = 42,
            CellBorderStyle = DataGridViewCellBorderStyle.SingleHorizontal,
            GridColor = Border, AutoGenerateColumns = false
        };
        grid.ColumnHeadersDefaultCellStyle = new DataGridViewCellStyle
        { BackColor = Background, ForeColor = Muted, Font = EnterpriseFonts.Create(9, true), Padding = new Padding(10, 0, 10, 0) };
        grid.DefaultCellStyle = new DataGridViewCellStyle
        {
            ForeColor = Ink, BackColor = Surface, SelectionBackColor = Selection, SelectionForeColor = Ink,
            Padding = new Padding(10, 0, 10, 0), Font = EnterpriseFonts.Create(10)
        };
        grid.AlternatingRowsDefaultCellStyle = new DataGridViewCellStyle
        { BackColor = RowAlt, SelectionBackColor = Selection, SelectionForeColor = Ink, Padding = new Padding(10, 0, 10, 0) };
        grid.RowTemplate.Height = 44;
        foreach (var (name, header, weight) in columns)
            grid.Columns.Add(new DataGridViewTextBoxColumn { Name = name, HeaderText = header, FillWeight = weight, SortMode = DataGridViewColumnSortMode.NotSortable });
        return grid;
    }
}
