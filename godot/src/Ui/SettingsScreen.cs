using Flash.App;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The settings, after docs/art/concept/11_settings.png: a tall dark panel on the left like a
/// camera's menu screen (film perforations down its edge, a red record dot by the title, a mode
/// dial and a camera in the corner), icon tabs (graphics, display, audio, game), grouped rows built
/// from Settings.Defs, the focused row's explanation, reset and back. The street stays visible on
/// the right, so a change shows at once. The menu that opened it closes it (back, Esc, B), which
/// saves.
/// </summary>
public partial class SettingsScreen : Control
{
    /// <summary>A setting that only takes effect when the street is rebuilt is not what it was when the screen opened.</summary>
    public bool RestartPending => _atOpen.Any(kv => !Mathf.IsEqualApprox(Settings.Current[kv.Key], kv.Value));

    private Dictionary<string, float> _atOpen = new();
    private VBoxContainer _list = null!;
    private ScrollContainer _scroll = null!;
    private Label _desc = null!, _title = null!;
    private readonly Dictionary<string, (Button Button, Icon Icon, Label Label)> _tabs = new();
    private readonly List<SettingRow> _rows = new();
    private string _tab = Settings.Tabs[0];
    private Button _back = null!, _reset = null!;

    private static readonly Dictionary<string, string> TabGlyphs = new() { ["graphics"] = "mountains", ["display"] = "lens", ["audio"] = "speaker", ["game"] = "gear" };

    public event Action? BackPressed;

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);   // (in the tree already: the anchors alone would keep the zero size)
        MouseFilter = MouseFilterEnum.Stop;
        Visible = false;
        // Darker behind the panel, light over the street so changes read.
        var shade = new TextureRect { Texture = SideShade(0.6f, 0.08f), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale, MouseFilter = MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(LayoutPreset.FullRect);
        AddChild(shade);

        var panel = new CameraPanel();
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.LeftWide);   // full height on the left
        panel.OffsetLeft = 30; panel.OffsetTop = 16; panel.OffsetRight = 30 + 850; panel.OffsetBottom = -16;
        var margin = new MarginContainer();
        margin.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        foreach (var (side, px) in new[] { ("margin_left", 66), ("margin_top", 6), ("margin_right", 34), ("margin_bottom", 22) }) margin.AddThemeConstantOverride(side, px);
        panel.AddChild(margin);
        var col = new VBoxContainer(); col.AddThemeConstantOverride("separation", 8);
        margin.AddChild(col);

        var head = new HBoxContainer(); head.AddThemeConstantOverride("separation", 0);
        col.AddChild(head);
        head.AddChild(new Control { CustomMinimumSize = new Vector2(34, 0) });   // the record dot's room
        _title = new Label { LabelSettings = new LabelSettings { Font = UiStyle.Anton, FontSize = 64, FontColor = UiStyle.Cream, ShadowSize = 0, ShadowColor = new Color(0, 0, 0, 0.5f), ShadowOffset = new Vector2(2, 3) } };
        head.AddChild(_title);

        var tabs = new HBoxContainer(); tabs.AddThemeConstantOverride("separation", 10);
        var tabRow = new MarginContainer(); tabRow.AddThemeConstantOverride("margin_left", 40);
        tabRow.AddChild(tabs);
        col.AddChild(tabRow);
        var group = new ButtonGroup();
        foreach (var t in Settings.Tabs)
        {
            var tab = t;
            var b = new Button { ToggleMode = true, ButtonGroup = group, ThemeTypeVariation = UiStyle.TabButton, CustomMinimumSize = new Vector2(158, 42) };
            var inner = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.Center, MouseFilter = MouseFilterEnum.Ignore };
            inner.SetAnchorsPreset(LayoutPreset.FullRect);
            inner.AddThemeConstantOverride("separation", 10);
            var icon = new Icon { Glyph = TabGlyphs[t], CustomMinimumSize = new Vector2(20, 20), SizeFlagsVertical = SizeFlags.ShrinkCenter };
            var label = new Label { VerticalAlignment = VerticalAlignment.Center, LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 17, UiStyle.Cream), MouseFilter = MouseFilterEnum.Ignore };
            inner.AddChild(icon); inner.AddChild(label);
            b.AddChild(inner);
            b.Pressed += () => ShowTab(tab);
            b.Toggled += on => TintTab(tab, on);
            tabs.AddChild(b);
            _tabs[t] = (b, icon, label);
            TintTab(t, false);
        }

        _scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, FollowFocus = true };
        col.AddChild(_scroll);
        var inner2 = new MarginContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        inner2.AddThemeConstantOverride("margin_right", 14);
        _scroll.AddChild(inner2);
        _list = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _list.AddThemeConstantOverride("separation", 2);
        inner2.AddChild(_list);

        _desc = new Label
        {
            AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(0, 46), VerticalAlignment = VerticalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(600), 16, new Color(UiStyle.Cream, 0.72f)),
        };
        col.AddChild(_desc);
        var foot = new HBoxContainer(); foot.AddThemeConstantOverride("separation", 12);
        col.AddChild(foot);
        _reset = new Button { ThemeTypeVariation = UiStyle.OutlineButton, CustomMinimumSize = new Vector2(200, 38) };
        _reset.Pressed += () => { Settings.Current.ResetToDefaults(); RefreshAll(); };
        foot.AddChild(_reset);
        foot.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });
        _back = new Button { ThemeTypeVariation = UiStyle.OutlineButton, CustomMinimumSize = new Vector2(150, 38) };
        _back.Pressed += () => BackPressed?.Invoke();
        foot.AddChild(_back);

        var version = new Label { Text = Game.Instance.Version, LabelSettings = UiStyle.Text(UiStyle.Mono, 13, new Color(UiStyle.Cream, 0.5f)) };
        version.SetAnchorsPreset(LayoutPreset.BottomLeft);
        version.Position = new Vector2(16, -30);
        panel.AddChild(version);
        Label();
        Settings.Changed += OnChanged;
    }

    public override void _ExitTree() => Settings.Changed -= OnChanged;

    private void TintTab(string tab, bool on)
    {
        var (_, icon, label) = _tabs[tab];
        var c = on ? UiStyle.Ink : UiStyle.Cream;
        icon.Colour = c;
        label.LabelSettings.FontColor = c;
    }

    /// <summary>The fixed texts, in the current language.</summary>
    private void Label()
    {
        _title.Text = Tr("settings.title").ToUpperInvariant();
        foreach (var (t, tab) in _tabs) tab.Label.Text = Tr($"settings.tab.{t}").ToUpperInvariant();
        _reset.Text = Tr("settings.reset").ToUpperInvariant();
        _back.Text = Tr("settings.back").ToUpperInvariant();
    }

    public void Open(string? tab = null)
    {
        _atOpen = Settings.Defs.Where(d => d.Restart).ToDictionary(d => d.Key, d => Settings.Current[d.Key]);
        Visible = true;
        ShowTab(tab ?? _tab);
    }

    /// <summary>Saves; the opener hides it.</summary>
    public void Close()
    {
        Settings.Current.Save();
        Visible = false;
    }

    private void ShowTab(string tab)
    {
        _tab = tab;
        _tabs[tab].Button.ButtonPressed = true;
        foreach (var (t, _) in _tabs) TintTab(t, t == tab);
        foreach (var c in _list.GetChildren()) { _list.RemoveChild(c); c.QueueFree(); }
        _rows.Clear();
        string? group = null;
        foreach (var d in Settings.Defs.Where(d => d.Tab == tab))
        {
            if (d.Group != group)
            {
                group = d.Group;
                var head = new Label { Text = Tr($"settings.group.{group}").ToUpperInvariant(), LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 16, UiStyle.Gold) };
                var spaced = new MarginContainer(); spaced.AddThemeConstantOverride("margin_top", _rows.Count == 0 ? 2 : 10); spaced.AddThemeConstantOverride("margin_left", 2);
                spaced.AddChild(head);
                _list.AddChild(spaced);
            }
            var row = new SettingRow { Def = d, Banded = _rows.Count % 2 == 0 };
            row.Focused += Describe;
            _list.AddChild(row);
            _rows.Add(row);
        }
        _scroll.ScrollVertical = 0;
        if (_rows.Count == 0) return;
        var first = _rows[0];
        Callable.From(() => { if (IsInstanceValid(first) && first.IsInsideTree()) first.GrabFocus(); }).CallDeferred();
    }

    private void Describe(SettingRow row)
    {
        var text = Tr($"settings.{row.Def.Key}.desc");
        if (row.Def.Restart) text += "  " + Tr("settings.restart_note");
        if (!row.Available) text += "  " + Tr("settings.needs_forward");
        _desc.Text = text;
    }

    // Any change can move others (a preset sets all graphics; a graphics change makes it Custom).
    private void OnChanged(string key)
    {
        if (!Visible) return;
        if (key is "language" or "*") { Label(); ShowTab(_tab); }   // every label re-reads its string
        else RefreshAll();
    }

    private void RefreshAll() { foreach (var r in _rows) r.Refresh(); }

    /// <summary>A horizontal shade: <paramref name="left"/> opacity at the left edge, <paramref name="right"/> at the right.</summary>
    public static GradientTexture2D SideShade(float left, float right, float stop = 0.62f) => new()
    {
        Width = 256, Height = 4, FillFrom = new Vector2(0, 0.5f), FillTo = new Vector2(1, 0.5f),
        Gradient = new Gradient
        {
            Offsets = new[] { 0f, stop, 1f },
            Colors = new[] { new Color(0.07f, 0.04f, 0.025f, left), new Color(0.07f, 0.04f, 0.025f, (left + right) * 0.45f), new Color(0.07f, 0.04f, 0.025f, right) },
        },
    };
}

/// <summary>
/// The settings panel's body, drawn like a camera's menu screen: dark glass with a fine rim,
/// film perforations down the left edge, a red record dot by the title, a mode dial (M A S P)
/// cut by the top edge and a small camera in the top right corner.
/// </summary>
public partial class CameraPanel : Control
{
    /// <summary>The mode dial and the camera in the corner (the full settings panel; the pause card has neither).</summary>
    public bool Dial { get; set; } = true;
    /// <summary>Where the record dot sits.</summary>
    public Vector2 RecDot { get; set; } = new(72, 58);

    private StyleBoxFlat _body = null!, _hole = null!;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Stop;
        _body = UiStyle.Box(new Color(0.085f, 0.068f, 0.055f, 0.95f), 26, 0, new Color(1, 0.9f, 0.75f, 0.09f), 2);
        _body.ShadowSize = 30; _body.ShadowColor = new Color(0, 0, 0, 0.5f); _body.ShadowOffset = new Vector2(0, 8);
        _hole = UiStyle.Box(new Color(0.02f, 0.014f, 0.01f, 1f), 5, 0, new Color(1, 1, 1, 0.05f), 1); _hole.ShadowSize = 0;
        Resized += QueueRedraw;
    }

    public override void _Draw()
    {
        DrawStyleBox(_body, new Rect2(Vector2.Zero, Size));
        // film perforations down the left edge
        for (var y = 34f; y < Size.Y - 40; y += 34) DrawStyleBox(_hole, new Rect2(14, y, 18, 22));
        // the record dot, with a soft glow
        var dot = RecDot;
        for (var k = 4; k >= 1; k--) DrawCircle(dot, 13 + k * 4, new Color(UiStyle.Tabloid, 0.05f));
        DrawCircle(dot, 13, UiStyle.Tabloid);
        DrawCircle(dot + new Vector2(-4, -4), 4, new Color(1, 1, 1, 0.35f));
        if (!Dial) return;
        // the mode dial in the corner, its lower half showing below the top edge
        var hub = new Vector2(Size.X - 175, -40);
        const float R = 118;
        DrawArc(hub, R, 0.15f, Mathf.Pi - 0.15f, 48, new Color(1, 1, 1, 0.14f), 2, true);
        DrawArc(hub, R - 30, 0.25f, Mathf.Pi - 0.25f, 48, new Color(1, 1, 1, 0.08f), 1, true);
        for (var a = 0.2f; a < Mathf.Pi - 0.15f; a += 0.07f)
        {
            var d = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
            DrawLine(hub + d * (R - 9), hub + d * R, new Color(1, 1, 1, 0.22f), 1.5f);
        }
        var letters = new[] { "P", "S", "A", "M", "C" };
        for (var i = 0; i < letters.Length; i++)
        {
            var a = 0.5f + i * 0.5f;
            var p = hub + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * (R - 20);
            DrawString(UiStyle.Nunito(900), p + new Vector2(-6, 6), letters[i], HorizontalAlignment.Left, -1, 15, new Color(UiStyle.Cream, i == 3 ? 0.9f : 0.4f));
        }
        Icons.Draw(this, "camera", new Rect2(Size.X - 78, 24, 42, 42), new Color(UiStyle.Cream, 0.55f));
    }
}
