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
    /// <summary>Lou's place on the title screen: the sidewalk just west of the cinema.</summary>
    private static readonly Vector3 TitleSpot = new(-8, 0.15f, -17.8f);   // between the tree pits, clear of the palms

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

    /// <summary>
    /// The title, after docs/art/concept/10_title.png: the logo with Lou top left, the tagline,
    /// PLAY on a red tag and the other words below it, three polaroids of the stars (rendered live
    /// from their models), Lou's press pass on a lanyard, a film strip down the left edge, all on a warm dark shade
    /// that clears toward Lou on the right.
    /// </summary>
    private void BuildTitle()
    {
        _title = new Control { Name = "Title", MouseFilter = Control.MouseFilterEnum.Ignore };
        _title.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_title);
        var shade = new TextureRect { Texture = SettingsScreen.SideShade(0.9f, 0f, 0.42f), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.Scale, MouseFilter = Control.MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _title.AddChild(shade);

        // The stars' portraits, taken by the game: each is a little studio of its own.
        var portraits = new List<Texture2D>();
        foreach (var (model, expr, turn, rim) in new[]
                 {
                     ("celeb_aria", "smug", 16f, new Color(1f, 0.4f, 0.75f)),
                     ("celeb_dirk", "smug", -14f, new Color(1f, 0.55f, 0.25f)),
                     ("celeb_kiki", "cheer", 12f, new Color(0.4f, 0.8f, 1f)),
                 })
        {
            if (!Kit.Exists(model)) continue;
            var studio = new PortraitStudio { Name = $"Portrait_{model}", Model = model, Expression = expr, Turn = turn, Rim = rim };
            AddChild(studio);
            portraits.Add(studio.GetTexture());
        }

        _title.AddChild(new FilmStrip { Position = new Vector2(-14, 318), Length = 640, Thickness = 76, Tilt = 4, Pictures = portraits.ToArray() });

        var lou = GD.Load<Texture2D>("res://assets/ui/emblem.png");
        // the press pass's strap runs from its clip out to the right and up behind the polaroids
        _title.AddChild(new Lanyard { Through = new[] { new Vector2(566, 732), new Vector2(612, 700), new Vector2(676, 676), new Vector2(748, 664), new Vector2(800, 640) } });
        var backdrops = new[] { (new Color("#ff7cc0"), new Color("#4a2382")), (new Color("#ffb04a"), new Color("#9a2118")), (new Color("#53d2ff"), new Color("#b13fd6")) };
        var spots = new[] { (new Vector2(354, 438), -9f), (new Vector2(514, 398), 2.5f), (new Vector2(674, 423), 8f) };
        for (var i = 0; i < portraits.Count && i < spots.Length; i++)
            _title.AddChild(new Polaroid { Position = spots[i].Item1, Tilt = spots[i].Item2, Photo = portraits[i], Top = backdrops[i].Item1, Bottom = backdrops[i].Item2, Scale = new Vector2(0.9f, 0.9f) });
        _title.AddChild(new PressPass { Position = new Vector2(484, 736), Tilt = -9, Photo = new AtlasTexture { Atlas = lou, Region = new Rect2(250, 70, 330, 400) } });

        _title.AddChild(new Logo { Position = new Vector2(64, 14), CustomMinimumSize = new Vector2(610, 368) });
        var tagline = new Label
        {
            Position = new Vector2(236, 368), RotationDegrees = -4,
            LabelSettings = new LabelSettings { Font = UiStyle.Anton, FontSize = 30, FontColor = UiStyle.Cream, OutlineSize = 8, OutlineColor = UiStyle.Ink, ShadowSize = 0, ShadowColor = new Color(0, 0, 0, 0.5f), ShadowOffset = new Vector2(2, 3) },
        };
        Text(tagline, "menu.tagline", upper: true);
        _title.AddChild(tagline);

        var buttons = new VBoxContainer { Position = new Vector2(86, 430), RotationDegrees = -3 };
        buttons.AddThemeConstantOverride("separation", 0);
        _title.AddChild(buttons);
        _play = TitleButton(buttons, "menu.play", () => Play(resume: false));
        var resume = TitleButton(buttons, "menu.continue", () => Play(resume: true));
        if (!Game.HasSave) { resume.Disabled = true; resume.FocusMode = Control.FocusModeEnum.None; }   // nothing saved yet
        else _play = resume;   // a saved game: Continue is the first choice
        TitleButton(buttons, "menu.settings", () => OpenSettings(null));
        TitleButton(buttons, "menu.quit", Quit);

        var version = new Label { Text = Game.Instance.Version, LabelSettings = UiStyle.Text(UiStyle.Mono, 15, new Color(UiStyle.Cream, 0.55f)) };
        version.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        version.Position = new Vector2(34, -40);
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
        // the same camera-screen panel as the settings, smaller: perforations and the record dot
        var card = new CameraPanel { Dial = false, RecDot = new Vector2(84, 66) };
        card.SetAnchorsPreset(Control.LayoutPreset.Center);
        card.OffsetLeft = -250; card.OffsetRight = 250; card.OffsetTop = -330; card.OffsetBottom = 330;
        _pause.AddChild(card);
        var margin = new MarginContainer();
        margin.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        foreach (var (side, px) in new[] { ("margin_left", 60), ("margin_top", 18), ("margin_right", 30), ("margin_bottom", 24) }) margin.AddThemeConstantOverride(side, px);
        card.AddChild(margin);
        var col = new VBoxContainer { Alignment = BoxContainer.AlignmentMode.Center }; col.AddThemeConstantOverride("separation", 4);
        margin.AddChild(col);
        var head = new Label { LabelSettings = new LabelSettings { Font = UiStyle.Anton, FontSize = 70, FontColor = UiStyle.Cream }, HorizontalAlignment = HorizontalAlignment.Center };
        Text(head, "menu.paused", upper: true);
        col.AddChild(head);
        col.AddChild(new Control { CustomMinimumSize = new Vector2(380, 6) });
        _resume = TitleButton(col, "menu.resume", ClosePause, centred: true);
        TitleButton(col, "menu.missions", () => { ClosePause(); GameMenu.Instance?.Open("missions"); }, centred: true);
        TitleButton(col, "menu.photos", () => { ClosePause(); GameMenu.Instance?.Open("photos"); }, centred: true);
        TitleButton(col, "menu.settings", () => OpenSettings(null), centred: true);
        TitleButton(col, "menu.main_menu", ToTitle, centred: true);
        TitleButton(col, "menu.quit", Quit, centred: true);
        _pause.AddChild(Hints(back: true));
    }

    private Button TitleButton(Container parent, string key, Action action, bool centred = false)
    {
        var b = new Button { ThemeTypeVariation = UiStyle.TitleButton, Alignment = centred ? HorizontalAlignment.Center : HorizontalAlignment.Left, SizeFlagsHorizontal = centred ? Control.SizeFlags.Fill : Control.SizeFlags.ShrinkBegin };
        Text(b, key, upper: true);
        b.Pressed += () => { if (!_busy) { Flash.Audio.Sounds.Play("click", -8); action(); } };
        b.MouseEntered += () => b.GrabFocus();
        b.FocusEntered += () => Flash.Audio.Sounds.Play("click", -18, 1.3f);
        parent.AddChild(b);
        return b;
    }

    /// <summary>Key hints, bottom right: a key cap and what it does.</summary>
    private Control Hints(bool back)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        row.AddThemeConstantOverride("separation", 26);
        row.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        row.GrowHorizontal = Control.GrowDirection.Begin;
        row.Position = new Vector2(-40, -62);
        var select = new KeyHint { Glyph = "pad" };
        Text(select, "menu.hint_select");
        row.AddChild(select);
        if (back)
        {
            var esc = new KeyHint { Key = "ESC" };
            Text(esc, "menu.hint_back");
            row.AddChild(esc);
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
            if (node is Label l) l.Text = s; else if (node is Button b) b.Text = s; else if (node is KeyHint k) k.Caption = s;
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
        // Lou on his BMX by the cinema, facing down the boulevard (the title's hero shot)
        if (Rig.Target is Flash.Player.Player lou)
        {
            lou.SetMounted(true);
            lou.GlobalPosition = TitleSpot;
            lou.RotationDegrees = new Vector3(0, 90, 0);
            lou.ResetPhysicsInterpolation();
        }
        StageTitle();
        Hud.Visible = false;
        DevLabels.SetVisible(false);
        Input.MouseMode = Input.MouseModeEnum.Visible;
        _pause.Visible = false;
        _title.Visible = true;
        _play.CallDeferred(Control.MethodName.GrabFocus);
    }

    /// <summary>
    /// The title's scene, as in docs/art/concept/10_title.png: Aria and her bodyguard on the
    /// cinema's red carpet (she strolls off toward the boutique), Vic close by with his lens on
    /// her, Kiki and her fans along the walk of fame, and a crowd brought into view along the
    /// sidewalk. Everyone carries on from there.
    /// </summary>
    private void StageTitle()
    {
        var tree = GetTree();
        void Put(Node3D n, Vector3 at, float yawDeg)
        {
            n.GlobalPosition = at;
            n.RotationDegrees = new Vector3(0, yawDeg, 0);
            n.ResetPhysicsInterpolation();
        }
        var aria = Flash.Npc.Celeb.All.FirstOrDefault(c => c.Def.Id == "aria_vale");
        if (aria is not null)
        {
            Put(aria, new Vector3(1.5f, 0.15f, -18.8f), 70);
            foreach (var g in tree.Root.FindChildren("*", "CharacterBody3D", true, false).OfType<Flash.Npc.Bodyguard>().Where(g => g.Principal == aria))
                Put(g, new Vector3(3f, 0.15f, -19.6f), 80);
        }
        foreach (var vic in tree.Root.FindChildren("*", "CharacterBody3D", true, false).OfType<Flash.Npc.RivalPap>())
            Put(vic, new Vector3(-1.2f, 0.15f, -16.6f), -110);
        var rng = new RandomNumberGenerator { Seed = 1027 };
        var walkers = tree.Root.FindChildren("*", "CharacterBody3D", true, false).OfType<Flash.Npc.Pedestrian>()
            .Where(p => p.Def.Post is null).OrderBy(p => p.GlobalPosition.DistanceTo(TitleSpot)).Take(16).ToList();
        foreach (var p in walkers)
        {
            Vector3 at;
            var tries = 0;
            do at = new Vector3(rng.RandfRange(-24f, 7f), 0.15f, rng.RandfRange(-20.2f, -16.3f));
            while (++tries < 12 && (at.DistanceTo(TitleSpot) < 2f || at.DistanceTo(new Vector3(1.5f, 0.15f, -18.8f)) < 1.6f));
            Put(p, at, rng.RandfRange(0, 360));
        }
    }

    /// <summary>The flash goes off; behind it the morning of day one begins, or the saved game carries on.</summary>
    private void Play(bool resume)
    {
        _busy = true;
        _flashSfx.Play();
        var tw = CreateTween();
        tw.TweenProperty(_flash, "color:a", 1f, 0.07f);
        tw.TweenCallback(Callable.From(() =>
        {
            if (!resume || !Game.Instance.Load()) Game.Instance.NewGame();   // (the old save is replaced when this game saves)
            Game.Instance.InPlay = true;
            Flash.Story.MissionDirector.Instance?.BeginPlay();   // Lou where the save left him, or at home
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

    /// <summary>Back to the title (the game is saved; the street is rebuilt from scratch).</summary>
    private void ToTitle()
    {
        Game.Instance.Save();
        Rebuild();
    }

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
        if (Game.Instance.InPlay) Game.Instance.Save();
        Settings.Current.Save();
        GetTree().Quit();
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("MainMenu.frame");
        if (_busy) return;
        var back = Input.IsActionJustPressed(global::Flash.App.Names.Of("ui_cancel")) || Input.IsActionJustPressed(global::Flash.App.Names.Of("pause"));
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
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("pause")) && Game.Instance.InPlay && !GetTree().Paused
            && GameMenu.ClosedFrame != Engine.GetProcessFrames() && !GameMenu.IsOpen)
            OpenPause(true);
    }
}
