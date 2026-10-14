using Flash.App;
using Flash.Cameras;
using Flash.Look;
using Flash.Sim.Core;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The title screen, the pause menu and the settings over both. The title floats over the live
/// street at golden hour, the camera turning slowly round Lou (the clock stands still and nobody
/// takes input); Play goes off like a camera flash into a fresh day one. In play, Esc or Start
/// pauses: resume, photos, settings, back to the title (the street is rebuilt), quit.
/// </summary>
public partial class MainMenu : CanvasLayer
{
    public TopDownRig Rig { get; set; } = null!;
    public CanvasLayer Hud { get; set; } = null!;
    public ReviewScreen Review { get; set; } = null!;
    /// <summary>False: straight into play (harness runs, --play).</summary>
    public bool StartOnTitle { get; set; } = true;

    private static readonly GameTime TitleTime = GameTime.At(0, 18, 45);

    private Control _title = null!, _pause = null!;
    private SettingsScreen _settings = null!;
    private ColorRect _flash = null!;
    private Button _play = null!, _resume = null!;
    private Control? _returnFocus;
    private Input.MouseModeEnum _mouseBeforePause = Input.MouseModeEnum.Visible;
    private AudioStreamPlayer _flashSfx = null!;
    private bool _busy;
    private ulong _closedFrame;
    private readonly List<(Control Node, string Key, bool Upper)> _texts = new();

    public override void _Ready()
    {
        Layer = 30;
        ProcessMode = ProcessModeEnum.Always;
        _flashSfx = new AudioStreamPlayer { Stream = Flash.Audio.Sfx.Flash, VolumeDb = -8, Bus = "Effects" };
        AddChild(_flashSfx);
        BuildTitle();
        BuildPause();
        _settings = new SettingsScreen { Name = "Settings" };
        _settings.BackPressed += CloseSettings;
        AddChild(_settings);
        _flash = new ColorRect { Color = new Color(1, 1, 1, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _flash.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_flash);
        Settings.Changed += OnSettings;
        Relabel();
        if (StartOnTitle) ShowTitle();
        else { _title.Visible = false; _pause.Visible = false; }
        // harness: --settings <tab> opens the settings (for captures of the screen)
        var args = OS.GetCmdlineUserArgs();
        var i = Array.IndexOf(args, "--settings");
        if (i >= 0) OpenSettings(i + 1 < args.Length && Settings.Tabs.Contains(args[i + 1]) ? args[i + 1] : null);
        if (args.Contains("--pause")) Callable.From(() => OpenPause(pauseTree: false)).CallDeferred();   // the harness keeps counting frames
    }

    public override void _ExitTree() => Settings.Changed -= OnSettings;

    private void OnSettings(string key) { if (key is "language" or "*") Relabel(); }

    // ---------------------------------------------------------------- building

    private void BuildTitle()
    {
        _title = new Control { Name = "Title", MouseFilter = Control.MouseFilterEnum.Ignore };
        _title.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_title);
        // A shade on the left so the words read over the street; clear on the right where Lou is.
        var shade = new TextureRect { Texture = SettingsScreen.SideShade(0.78f, 0f, 0.45f), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale, MouseFilter = Control.MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _title.AddChild(shade);

        var col = new VBoxContainer { Position = new Vector2(92, 74), MouseFilter = Control.MouseFilterEnum.Ignore };
        col.AddThemeConstantOverride("separation", 6);
        _title.AddChild(col);
        col.AddChild(new Logo());
        var tagline = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 24, UiStyle.Cream, 0, null, 4) };
        Text(tagline, "menu.tagline");
        var tagMargin = new MarginContainer(); tagMargin.AddThemeConstantOverride("margin_left", 8); tagMargin.AddThemeConstantOverride("margin_bottom", 42);
        tagMargin.AddChild(tagline);
        col.AddChild(tagMargin);

        var buttons = new VBoxContainer();
        buttons.AddThemeConstantOverride("separation", 8);
        col.AddChild(buttons);
        _play = TitleButton(buttons, "menu.play", Play);
        TitleButton(buttons, "menu.settings", () => OpenSettings(null));
        TitleButton(buttons, "menu.quit", Quit);

        var version = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 15, new Color(UiStyle.Cream, 0.6f)) };
        version.Text = $"{Game.Instance.Version}  ·  {(Quality.ForwardPlus ? "Forward+" : "Compatibility")}  ·  {RenderingServer.GetVideoAdapterName()}";
        version.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        version.Position = new Vector2(96, -54);
        _title.AddChild(version);
        _title.AddChild(Hints(back: false));
    }

    private void BuildPause()
    {
        _pause = new Control { Name = "Pause", Visible = false };
        _pause.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_pause);
        var dim = new ColorRect { Color = new Color(0.05f, 0.04f, 0.035f, 0.55f) };
        dim.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _pause.AddChild(dim);
        var card = new PanelContainer();
        var box = UiStyle.Box(new Color(0.075f, 0.065f, 0.06f, 0.94f), 24, 44);
        box.ShadowSize = 24; box.ShadowColor = new Color(0, 0, 0, 0.4f);
        card.AddThemeStyleboxOverride("panel", box);
        card.SetAnchorsPreset(Control.LayoutPreset.Center);
        card.GrowHorizontal = Control.GrowDirection.Both; card.GrowVertical = Control.GrowDirection.Both;
        _pause.AddChild(card);
        var col = new VBoxContainer(); col.AddThemeConstantOverride("separation", 6);
        card.AddChild(col);
        var head = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 64, UiStyle.Gold), HorizontalAlignment = HorizontalAlignment.Center };
        Text(head, "menu.paused", upper: true);
        col.AddChild(head);
        col.AddChild(new Control { CustomMinimumSize = new Vector2(380, 10) });
        _resume = TitleButton(col, "menu.resume", ClosePause, centred: true);
        TitleButton(col, "menu.photos", () => { ClosePause(); Review.Toggle(true); }, centred: true);
        TitleButton(col, "menu.settings", () => OpenSettings(null), centred: true);
        TitleButton(col, "menu.main_menu", ToTitle, centred: true);
        TitleButton(col, "menu.quit", Quit, centred: true);
        _pause.AddChild(Hints(back: true));
    }

    private Button TitleButton(Container parent, string key, Action action, bool centred = false)
    {
        var b = new Button { ThemeTypeVariation = UiStyle.TitleButton, Alignment = centred ? HorizontalAlignment.Center : HorizontalAlignment.Left, SizeFlagsHorizontal = centred ? Control.SizeFlags.Fill : Control.SizeFlags.ShrinkBegin };
        Text(b, key, upper: true);
        b.Pressed += () => { if (!_busy) action(); };
        b.MouseEntered += () => b.GrabFocus();
        parent.AddChild(b);
        return b;
    }

    /// <summary>Key and pad hints, bottom right.</summary>
    private Control Hints(bool back)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        row.AddThemeConstantOverride("separation", 10);
        row.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        row.GrowHorizontal = Control.GrowDirection.Begin;
        row.Position = new Vector2(-40, -64);
        foreach (var (keys, text) in new[] { ("Enter · A", "menu.hint_select"), ("Esc · B", "menu.hint_back") })
        {
            if (!back && text == "menu.hint_back") continue;
            var chip = new PanelContainer();
            chip.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Glass, 10, 10));
            var h = new HBoxContainer(); h.AddThemeConstantOverride("separation", 8);
            h.AddChild(new Label { Text = keys, LabelSettings = UiStyle.Text(UiStyle.Mono, 15, UiStyle.Gold) });
            var t = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 16, UiStyle.Cream) };
            Text(t, text);
            h.AddChild(t);
            chip.AddChild(h);
            row.AddChild(chip);
        }
        return row;
    }

    private void Text(Control node, string key, bool upper = false) => _texts.Add((node, key, upper));

    private void Relabel()
    {
        foreach (var (node, key, upper) in _texts)
        {
            var s = Tr(key);
            if (upper) s = s.ToUpperInvariant();
            if (node is Label l) l.Text = s; else if (node is Button b) b.Text = s;
        }
    }

    // ---------------------------------------------------------------- flow

    public void ShowTitle()
    {
        var g = Game.Instance;
        g.InPlay = false;
        g.ClockRunning = false;
        g.Clock = new Clock(TitleTime);
        Rig.Attract = true;
        Hud.Visible = false;
        DevLabels.SetVisible(false);
        Input.MouseMode = Input.MouseModeEnum.Visible;
        _pause.Visible = false;
        _title.Visible = true;
        _play.CallDeferred(Control.MethodName.GrabFocus);
    }

    /// <summary>The flash goes off; behind it the morning of day one begins.</summary>
    private void Play()
    {
        _busy = true;
        _flashSfx.Play();
        var tw = CreateTween();
        tw.TweenProperty(_flash, "color:a", 1f, 0.07f);
        tw.TweenCallback(Callable.From(() =>
        {
            Game.Instance.NewGame();
            Game.Instance.InPlay = true;
            Rig.Attract = false;
            Rig.Zoom = 0.42f;
            if (Rig.Target is { } t) Rig.GlobalPosition = t.GlobalPosition;
            _title.Visible = false;
            Hud.Visible = true;
            DevLabels.SetVisible(true);
        }));
        tw.TweenInterval(0.08f);
        tw.TweenProperty(_flash, "color:a", 0f, 0.7f).SetEase(Tween.EaseType.Out).SetTrans(Tween.TransitionType.Quad);
        tw.TweenCallback(Callable.From(() => _busy = false));
    }

    public void OpenPause(bool pauseTree = true)
    {
        if (_pause.Visible || _title.Visible) return;
        GetTree().Paused = pauseTree;
        _mouseBeforePause = Input.MouseMode;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        _pause.Visible = true;
        _resume.CallDeferred(Control.MethodName.GrabFocus);
    }

    private void ClosePause()
    {
        _pause.Visible = false;
        GetTree().Paused = false;
        Input.MouseMode = _mouseBeforePause;
    }

    private void OpenSettings(string? tab)
    {
        _returnFocus = GetViewport().GuiGetFocusOwner();
        _title.Visible = false;
        _pause.Visible = false;
        _settings.Open(tab);
    }

    private void CloseSettings()
    {
        _settings.Close();
        _closedFrame = Engine.GetProcessFrames();
        if (Game.Instance.InPlay)
        {
            _pause.Visible = true;
            (_returnFocus ?? _resume).CallDeferred(Control.MethodName.GrabFocus);
            return;
        }
        // On the title a new crowd density needs the street rebuilt: do it now, behind a fade.
        if (_settings.RestartPending) { Rebuild(); return; }
        _title.Visible = true;
        (_returnFocus ?? _play).CallDeferred(Control.MethodName.GrabFocus);
    }

    /// <summary>Back to the title: the street is rebuilt from scratch.</summary>
    private void ToTitle() => Rebuild();

    private void Rebuild()
    {
        _busy = true;
        Settings.Current.Save();
        var tw = CreateTween();
        tw.TweenProperty(_flash, "color", new Color(0, 0, 0, 1), 0.25f);
        tw.TweenCallback(Callable.From(() =>
        {
            GetTree().Paused = false;
            GetTree().ReloadCurrentScene();
        }));
    }

    private void Quit()
    {
        Settings.Current.Save();
        GetTree().Quit();
    }

    public override void _Process(double delta)
    {
        if (_busy) return;
        var back = Input.IsActionJustPressed("ui_cancel") || Input.IsActionJustPressed("pause");
        if (_settings.Visible)
        {
            if (back) CloseSettings();
            return;
        }
        if (Engine.GetProcessFrames() == _closedFrame) return;   // the press that closed the settings
        if (_pause.Visible)
        {
            if (back) ClosePause();
            return;
        }
        if (Input.IsActionJustPressed("pause") && Game.Instance.InPlay && !GetTree().Paused
            && ReviewScreen.ClosedByPauseFrame != Engine.GetProcessFrames() && !Review.IsOpen)
            OpenPause(true);
    }
}
