using Flash.App;
using Flash.Look;
using Godot;

namespace Flash.Ui;

/// <summary>
/// One row of the settings screen: the name, then a stepper (‹ value ›) for choices and toggles or
/// a slider. The whole row takes focus: left and right change it, accept steps forward; the mouse
/// can click the arrows, the value or the slider. Rows the renderer cannot do are dimmed.
/// </summary>
public partial class SettingRow : PanelContainer
{
    public Settings.Def Def { get; init; } = null!;
    public bool Available => !Def.ForwardOnly || Quality.ForwardPlus;
    /// <summary>Focused (or hovered): the screen shows this row's explanation.</summary>
    public event Action<SettingRow>? Focused;

    private Label _value = null!;
    private HSlider? _slider;
    private StyleBoxFlat _idle = null!, _lit = null!;

    public override void _Ready()
    {
        FocusMode = FocusModeEnum.All;
        MouseFilter = MouseFilterEnum.Stop;
        CustomMinimumSize = new Vector2(0, 48);
        _idle = UiStyle.Box(Colors.Transparent, 10, 14); _idle.ShadowSize = 0;
        _lit = UiStyle.Box(new Color(1, 1, 1, 0.07f), 10, 14, UiStyle.Gold, 2); _lit.ShadowSize = 0;
        AddThemeStyleboxOverride("panel", _idle);
        var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Pass };
        row.AddThemeConstantOverride("separation", 8);
        AddChild(row);
        row.AddChild(new Label
        {
            Text = Tr($"settings.{Def.Key}"), SizeFlagsHorizontal = SizeFlags.ExpandFill, VerticalAlignment = VerticalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 20, UiStyle.Cream), MouseFilter = MouseFilterEnum.Pass,
        });
        _value = new Label
        {
            HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 20, UiStyle.Gold), MouseFilter = MouseFilterEnum.Stop,
        };
        if (Def.Kind == Settings.Kind.Slider)
        {
            _slider = new HSlider
            {
                MinValue = Def.Min, MaxValue = Def.Max, Step = Def.Step, CustomMinimumSize = new Vector2(250, 24),
                SizeFlagsVertical = SizeFlags.ShrinkCenter, FocusMode = FocusModeEnum.None, MouseFilter = MouseFilterEnum.Stop,
            };
            _slider.ValueChanged += v => Settings.Current.Set(Def.Key, (float)v);
            _slider.MouseEntered += Hover;
            row.AddChild(_slider);
            _value.CustomMinimumSize = new Vector2(76, 0);
            row.AddChild(_value);
        }
        else
        {
            row.AddChild(Arrow("‹", -1));
            _value.CustomMinimumSize = new Vector2(250, 0);
            _value.GuiInput += e => { if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) Step(+1, wrap: true); };
            _value.MouseEntered += Hover;
            row.AddChild(_value);
            row.AddChild(Arrow("›", +1));
        }
        if (!Available) Modulate = new Color(1, 1, 1, 0.38f);
        MouseEntered += Hover;
        FocusEntered += () => { AddThemeStyleboxOverride("panel", _lit); Focused?.Invoke(this); };
        FocusExited += () => AddThemeStyleboxOverride("panel", _idle);
        Refresh();
    }

    private Button Arrow(string glyph, int dir)
    {
        var b = new Button { Text = glyph, ThemeTypeVariation = UiStyle.ArrowButton, FocusMode = FocusModeEnum.None, CustomMinimumSize = new Vector2(36, 36) };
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
        else if (Def.Kind == Settings.Kind.Toggle) next = v > 0.5f ? 0 : 1;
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
