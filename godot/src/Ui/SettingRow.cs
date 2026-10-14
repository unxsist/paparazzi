using Flash.App;
using Flash.Look;
using Godot;

namespace Flash.Ui;

/// <summary>
/// One row of the settings screen, after docs/art/concept/11_settings.png: the name on the left;
/// on the right a stepper (gold arrows either side of the value), a switch, or a slider with its
/// percentage, and a small icon. Rows alternate a faint bar; the focused one has a gold outline.
/// The whole row takes focus: left and right change it, accept steps forward; the mouse can click
/// the arrows, the value, the switch or the slider. Rows the renderer cannot do are dimmed.
/// </summary>
public partial class SettingRow : PanelContainer
{
    public Settings.Def Def { get; init; } = null!;
    /// <summary>Every other row gets a faint bar.</summary>
    public bool Banded { get; init; }
    public bool Available => !Def.ForwardOnly || Quality.ForwardPlus;
    /// <summary>Focused (or hovered): the screen shows this row's explanation.</summary>
    public event Action<SettingRow>? Focused;

    private static readonly Dictionary<string, string> Glyphs = new()
    {
        ["preset"] = "mountains", ["render_scale"] = "monitor", ["upscaler"] = "monitor", ["anisotropy"] = "grid", ["lod"] = "grid",
        ["crowd"] = "person", ["shadows"] = "sun", ["ssao"] = "sun", ["gi"] = "sun", ["ssr"] = "sparkle", ["street_reflections"] = "sparkle",
        ["probes"] = "sparkle", ["glow"] = "sparkle", ["sss"] = "person", ["window_mode"] = "monitor", ["ui_scale"] = "monitor",
        ["brightness"] = "sun", ["show_fps"] = "monitor", ["master_volume"] = "speaker", ["effects_volume"] = "speaker",
        ["language"] = "gear", ["look_sensitivity"] = "camera", ["invert_look"] = "camera",
    };

    private Label _value = null!;
    private HSlider? _slider;
    private Switch? _switch;
    private Icon? _icon;
    private StyleBoxFlat _idle = null!, _lit = null!;

    public override void _Ready()
    {
        FocusMode = FocusModeEnum.All;
        MouseFilter = MouseFilterEnum.Stop;
        CustomMinimumSize = new Vector2(0, 38);
        _idle = UiStyle.Box(Banded ? new Color(1, 1, 1, 0.035f) : Colors.Transparent, 4, 12); _idle.ShadowSize = 0;
        _idle.ContentMarginTop = _idle.ContentMarginBottom = 2;
        _lit = UiStyle.Box(new Color(UiStyle.Gold, 0.08f), 4, 12, UiStyle.Gold, 2); _lit.ShadowSize = 0;
        _lit.ContentMarginTop = _lit.ContentMarginBottom = 2;
        AddThemeStyleboxOverride("panel", _idle);

        var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Pass };
        row.AddThemeConstantOverride("separation", 6);
        AddChild(row);
        row.AddChild(new Label
        {
            Text = Tr($"settings.{Def.Key}"), SizeFlagsHorizontal = SizeFlags.ExpandFill, VerticalAlignment = VerticalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(600), 18, UiStyle.Cream), MouseFilter = MouseFilterEnum.Pass,
        });
        _value = new Label
        {
            HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 18, new Color("#fff3dc")), MouseFilter = MouseFilterEnum.Stop,
        };
        var control = new HBoxContainer { CustomMinimumSize = new Vector2(300, 0), MouseFilter = MouseFilterEnum.Pass, Alignment = BoxContainer.AlignmentMode.Center };
        control.AddThemeConstantOverride("separation", 6);
        row.AddChild(control);
        switch (Def.Kind)
        {
            case Settings.Kind.Slider:
                _slider = new HSlider
                {
                    MinValue = Def.Min, MaxValue = Def.Max, Step = Def.Step, CustomMinimumSize = new Vector2(214, 24),
                    SizeFlagsVertical = SizeFlags.ShrinkCenter, FocusMode = FocusModeEnum.None, MouseFilter = MouseFilterEnum.Stop,
                };
                _slider.ValueChanged += v => Settings.Current.Set(Def.Key, (float)v);
                _slider.MouseEntered += Hover;
                control.AddChild(_slider);
                _value.CustomMinimumSize = new Vector2(64, 0);
                _value.HorizontalAlignment = HorizontalAlignment.Right;
                control.AddChild(_value);
                break;
            case Settings.Kind.Toggle:
                _switch = new Switch();
                _switch.Clicked += () => Step(+1, wrap: true);
                _switch.MouseEntered += Hover;
                control.AddChild(_switch);
                _value.CustomMinimumSize = new Vector2(48, 0);
                _value.HorizontalAlignment = HorizontalAlignment.Left;
                control.AddChild(_value);
                break;
            default:
                control.AddChild(Arrow(-1));
                _value.CustomMinimumSize = new Vector2(212, 0);
                _value.GuiInput += e => { if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) Step(+1, wrap: true); };
                _value.MouseEntered += Hover;
                control.AddChild(_value);
                control.AddChild(Arrow(+1));
                break;
        }
        // a small icon on the rows that have one (the others keep the room, so the columns line up)
        var iconBox = new MarginContainer { CustomMinimumSize = new Vector2(34, 22) }; iconBox.AddThemeConstantOverride("margin_left", 8); iconBox.AddThemeConstantOverride("margin_right", 4);
        if (Glyphs.TryGetValue(Def.Key, out var glyph))
        {
            _icon = new Icon { Glyph = glyph, CustomMinimumSize = new Vector2(22, 22), Colour = new Color(UiStyle.Cream, 0.3f), SizeFlagsVertical = SizeFlags.ShrinkCenter };
            iconBox.AddChild(_icon);
        }
        row.AddChild(iconBox);
        if (!Available) Modulate = new Color(1, 1, 1, 0.38f);
        MouseEntered += Hover;
        FocusEntered += () => { AddThemeStyleboxOverride("panel", _lit); if (_icon is not null) _icon.Colour = UiStyle.Gold; Focused?.Invoke(this); };
        FocusExited += () => { AddThemeStyleboxOverride("panel", _idle); if (_icon is not null) _icon.Colour = new Color(UiStyle.Cream, 0.3f); };
        Refresh();
    }

    private Chevron Arrow(int dir)
    {
        var b = new Chevron { Direction = dir, CustomMinimumSize = new Vector2(30, 30) };
        b.Pressed += () => Step(dir, wrap: false);
        b.MouseEntered += Hover;
        return b;
    }

    private void Hover() { if (!HasFocus()) GrabFocus(); }

    public void Refresh()
    {
        var v = Settings.Current[Def.Key];
        _value.Text = Tr(Settings.Format(Def, v));
        _slider?.SetValueNoSignal(v);
        if (_switch is not null) _switch.On = v > 0.5f;
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e.IsActionPressed("ui_left", allowEcho: true)) { Step(-1, wrap: false); AcceptEvent(); }
        else if (e.IsActionPressed("ui_right", allowEcho: true)) { Step(+1, wrap: false); AcceptEvent(); }
        else if (e.IsActionPressed("ui_accept") && Def.Kind != Settings.Kind.Slider) { Step(+1, wrap: true); AcceptEvent(); }
    }

    /// <summary>The next or previous offered choice (or a slider notch).</summary>
    private void Step(int dir, bool wrap)
    {
        if (!Available) return;
        var s = Settings.Current;
        var v = s[Def.Key];
        float next;
        if (Def.Kind == Settings.Kind.Slider) next = Mathf.Clamp(v + dir * Def.Step, Def.Min, Def.Max);
        else if (Def.Kind == Settings.Kind.Toggle) next = wrap ? (v > 0.5f ? 0 : 1) : dir > 0 ? 1 : 0;
        else
        {
            var offered = Def.Choices.Where(c => Def.Offer?.Invoke(c.Value) ?? true).Where(c => Def.Key != "preset" || c.Value < Settings.Custom).Select(c => c.Value).ToList();
            var i = offered.FindIndex(c => Mathf.IsEqualApprox(c, v));
            if (i < 0) i = dir > 0 ? -1 : offered.Count;   // from Custom: up goes to Low, down to Ultra
            i += dir;
            i = wrap ? (i % offered.Count + offered.Count) % offered.Count : Math.Clamp(i, 0, offered.Count - 1);
            next = offered[i];
        }
        if (Mathf.IsEqualApprox(next, v)) return;
        s.Set(Def.Key, next);
    }
}

/// <summary>A gold triangle button (the steppers' arrows).</summary>
public partial class Chevron : Button
{
    public int Direction { get; set; } = 1;

    public override void _Ready()
    {
        FocusMode = FocusModeEnum.None;
        Flat = true;
        foreach (var st in new[] { "normal", "hover", "pressed", "focus", "disabled" }) AddThemeStyleboxOverride(st, new StyleBoxEmpty());
        MouseEntered += QueueRedraw; MouseExited += QueueRedraw;
    }

    public override void _Draw()
    {
        var c = Size / 2;
        var colour = IsHovered() ? Colors.White : UiStyle.Gold;
        var d = Direction;
        DrawColoredPolygon(new[] { c + new Vector2(-5 * d, -7), c + new Vector2(6 * d, 0), c + new Vector2(-5 * d, 7) }, colour);
    }
}

/// <summary>An on/off switch like a camera's: a pill track, gold when on, with a knob.</summary>
public partial class Switch : Control
{
    public event Action? Clicked;
    private bool _on;
    public bool On { get => _on; set { _on = value; QueueRedraw(); } }

    public override void _Ready()
    {
        CustomMinimumSize = new Vector2(48, 26);
        SizeFlagsVertical = SizeFlags.ShrinkCenter;
        MouseFilter = MouseFilterEnum.Stop;
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) { Clicked?.Invoke(); AcceptEvent(); }
    }

    public override void _Draw()
    {
        var r = Size.Y / 2;
        var track = _on ? UiStyle.Gold : new Color(1, 1, 1, 0.16f);
        DrawCircle(new Vector2(r, r), r, track);
        DrawCircle(new Vector2(Size.X - r, r), r, track);
        DrawRect(new Rect2(r, 0, Size.X - 2 * r, Size.Y), track);
        DrawCircle(new Vector2(_on ? Size.X - r : r, r), r - 3, _on ? Colors.White : new Color("#bfb4a2"));
    }
}
