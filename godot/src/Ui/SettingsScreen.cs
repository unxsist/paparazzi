using Flash.App;
using Flash.Look;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The settings: a dark panel on the left with tabs (graphics, display, audio, game) and grouped
/// rows built from Settings.Defs; the street stays visible on the right, so a change shows at once.
/// The focused row's explanation sits at the bottom. The menu that opened it closes it (back, Esc,
/// B), which saves.
/// </summary>
public partial class SettingsScreen : Control
{
    /// <summary>A setting that only takes effect when the street is rebuilt is not what it was when the screen opened.</summary>
    public bool RestartPending => _atOpen.Any(kv => !Mathf.IsEqualApprox(Settings.Current[kv.Key], kv.Value));

    private Dictionary<string, float> _atOpen = new();

    private VBoxContainer _list = null!;
    private ScrollContainer _scroll = null!;
    private Label _desc = null!;
    private readonly Dictionary<string, Button> _tabs = new();
    private readonly List<SettingRow> _rows = new();
    private string _tab = Settings.Tabs[0];
    private Button _back = null!, _reset = null!;
    private Label _title = null!;

    public event Action? BackPressed;

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);   // (in the tree already: the anchors alone would keep the zero size)
        MouseFilter = MouseFilterEnum.Stop;
        Visible = false;
        // Darker behind the panel, light over the street so changes read.
        var shade = new TextureRect { Texture = SideShade(0.55f, 0.12f), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale, MouseFilter = MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(LayoutPreset.FullRect);
        AddChild(shade);

        var panel = new PanelContainer();
        var box = UiStyle.Box(new Color(0.075f, 0.065f, 0.06f, 0.93f), 24, 34);
        box.ShadowSize = 24; box.ShadowColor = new Color(0, 0, 0, 0.4f);
        panel.AddThemeStyleboxOverride("panel", box);
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.LeftWide);   // full height on the left
        panel.OffsetLeft = 56; panel.OffsetTop = 44; panel.OffsetRight = 56 + 860; panel.OffsetBottom = -44;
        var col = new VBoxContainer(); col.AddThemeConstantOverride("separation", 14);
        panel.AddChild(col);

        _title = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 50, UiStyle.Cream) };
        col.AddChild(_title);
        var tabs = new HBoxContainer(); tabs.AddThemeConstantOverride("separation", 10);
        col.AddChild(tabs);
        var group = new ButtonGroup();
        foreach (var t in Settings.Tabs)
        {
            var tab = t;
            var b = new Button { ToggleMode = true, ButtonGroup = group, ThemeTypeVariation = UiStyle.TabButton, CustomMinimumSize = new Vector2(132, 40) };
            b.Pressed += () => ShowTab(tab);
            tabs.AddChild(b);
            _tabs[t] = b;
        }
        col.AddChild(new ColorRect { Color = new Color(1, 1, 1, 0.1f), CustomMinimumSize = new Vector2(0, 2) });

        _scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, FollowFocus = true };
        col.AddChild(_scroll);
        var inner = new MarginContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        inner.AddThemeConstantOverride("margin_right", 16);
        _scroll.AddChild(inner);
        _list = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _list.AddThemeConstantOverride("separation", 4);
        inner.AddChild(_list);

        col.AddChild(new ColorRect { Color = new Color(1, 1, 1, 0.1f), CustomMinimumSize = new Vector2(0, 2) });
        _desc = new Label
        {
            AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(0, 54), VerticalAlignment = VerticalAlignment.Top,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(600), 17, new Color(UiStyle.Cream, 0.78f)),
        };
        col.AddChild(_desc);
        var foot = new HBoxContainer(); foot.AddThemeConstantOverride("separation", 12);
        col.AddChild(foot);
        _reset = new Button { CustomMinimumSize = new Vector2(0, 44) };
        _reset.Pressed += () => { Settings.Current.ResetToDefaults(); RefreshAll(); };
        foot.AddChild(_reset);
        foot.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });
        _back = new Button { CustomMinimumSize = new Vector2(150, 44) };
        _back.Pressed += () => BackPressed?.Invoke();
        foot.AddChild(_back);
        Label();
        Settings.Changed += OnChanged;
    }

    /// <summary>The fixed texts, in the current language.</summary>
    private void Label()
    {
        _title.Text = Tr("settings.title").ToUpperInvariant();
        foreach (var (t, b) in _tabs) b.Text = Tr($"settings.tab.{t}").ToUpperInvariant();
        _reset.Text = Tr("settings.reset");
        _back.Text = Tr("settings.back");
    }

    public override void _ExitTree() => Settings.Changed -= OnChanged;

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
        _tabs[tab].ButtonPressed = true;
        foreach (var c in _list.GetChildren()) { _list.RemoveChild(c); c.QueueFree(); }
        _rows.Clear();
        string? group = null;
        foreach (var d in Settings.Defs.Where(d => d.Tab == tab))
        {
            if (d.Group != group)
            {
                group = d.Group;
                var head = new Label { Text = Tr($"settings.group.{group}").ToUpperInvariant(), LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 15, UiStyle.Gold) };
                var spaced = new MarginContainer(); spaced.AddThemeConstantOverride("margin_top", _rows.Count == 0 ? 0 : 14); spaced.AddThemeConstantOverride("margin_left", 14);
                spaced.AddChild(head);
                _list.AddChild(spaced);
            }
            var row = new SettingRow { Def = d };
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
            Colors = new[] { new Color(0.05f, 0.04f, 0.035f, left), new Color(0.05f, 0.04f, 0.035f, (left + right) * 0.45f), new Color(0.05f, 0.04f, 0.035f, right) },
        },
    };
}
