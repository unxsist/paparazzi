using Flash.App;
using Flash.Cameras;
using Flash.Npc;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Ui;

/// <summary>
/// Roaming: a phone-style status chip (time, cash) and key hints. Aiming: the camera's own
/// readouts (shutter, focal length, focus scale, flash) and the subject. Notifications for photos.
/// </summary>
public partial class Hud : CanvasLayer
{
    public Viewfinder Viewfinder { get; set; } = null!;
    /// <summary>A cutscene or a filmed conversation is on: the HUD rests.</summary>
    public static bool Hidden { get; set; }

    private PanelContainer _status = null!, _toast = null!, _polaroid = null!;
    private Label _time = null!, _cash = null!, _day = null!, _toastTitle = null!, _toastBody = null!, _subject = null!, _area = null!, _unsold = null!;
    private TextureRect _snap = null!;
    private Label _snapCaption = null!, _snapPrice = null!;
    private Tween? _snapTween;
    private SkyIcon _sky = null!;
    private VBoxContainer _areaBox = null!;
    private Label _areaKicker = null!;
    private ColorRect _areaRule = null!;
    private RepBar _respect = null!, _sleaze = null!;
    private Minimap _minimap = null!;
    private float _shownCash = -1;
    private double _areaLeft;
    private HBoxContainer _hints = null!;
    private ViewfinderOverlay _overlay = null!;
    private double _toastUntil;
    private bool _capturing;
    private ColorRect _blink = null!;
    private double _blinkAt = -10;
    private bool _wasAiming;

    public override void _Ready()
    {
        Layer = 10;
        // The status card: the clock with the sun or the moon, the day, the cash, the two reputations, the photos not sold yet.
        _status = new PanelContainer { Position = new Vector2(24, 20), CustomMinimumSize = new Vector2(410, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _status.AddThemeStyleboxOverride("panel", HudKit.Card(UiStyle.Gold, top: true, radius: 18, padX: 18, padY: 11));
        var card = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; card.AddThemeConstantOverride("separation", 5);
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; row.AddThemeConstantOverride("separation", 10);
        _sky = new SkyIcon { CustomMinimumSize = new Vector2(30, 30), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        _time = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 28, UiStyle.Cream), VerticalAlignment = VerticalAlignment.Center };
        var dayPill = new PanelContainer { SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MouseFilter = Control.MouseFilterEnum.Ignore };
        var pill = new StyleBoxFlat { BgColor = new Color(UiStyle.Gold, 0.95f), AntiAliasing = true, ContentMarginLeft = 8, ContentMarginRight = 8, ContentMarginTop = 1, ContentMarginBottom = 1 };
        pill.SetCornerRadiusAll(8);
        dayPill.AddThemeStyleboxOverride("panel", pill);
        _day = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 15, UiStyle.Ink), VerticalAlignment = VerticalAlignment.Center };
        dayPill.AddChild(_day);
        _cash = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 36, UiStyle.Gold, 0, null, 4), HorizontalAlignment = HorizontalAlignment.Right, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        row.AddChild(_sky); row.AddChild(_time); row.AddChild(dayPill); row.AddChild(_cash);
        card.AddChild(row);
        var bars = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; bars.AddThemeConstantOverride("separation", 18);
        _respect = new RepBar { Title = Tr("ui.stat.respect").ToUpperInvariant(), Colour = UiStyle.Teal, Glyph = "★", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 24) };
        _sleaze = new RepBar { Title = Tr("ui.stat.sleaze").ToUpperInvariant(), Colour = new Color("#ff4f6d"), Glyph = "✦", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 24) };
        bars.AddChild(_respect); bars.AddChild(_sleaze);
        card.AddChild(bars);
        _unsold = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 13, new Color(UiStyle.Cream, 0.6f)) };
        card.AddChild(_unsold);
        _status.AddChild(card);
        AddChild(_status);

        // The minimap, bottom right, and over it the neighbourhood's name when Lou rides into one.
        _minimap = new Minimap();
        _minimap.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _minimap.OffsetLeft = -(Minimap.Radius * 2 + 30); _minimap.OffsetRight = -30;
        _minimap.OffsetTop = -(Minimap.Radius * 2 + 64); _minimap.OffsetBottom = -10;
        _minimap.Entered += ShowArea;
        AddChild(_minimap);
        _areaBox = new VBoxContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End };
        _areaBox.AddThemeConstantOverride("separation", -6);
        _areaBox.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _areaBox.GrowHorizontal = Control.GrowDirection.Begin; _areaBox.GrowVertical = Control.GrowDirection.Begin;
        _areaBox.OffsetRight = -34; _areaBox.OffsetBottom = -(Minimap.Radius * 2 + 80);
        _areaKicker = new Label { Text = Tr("ui.area.entering"), LabelSettings = UiStyle.Text(UiStyle.Anton, 18, UiStyle.Gold, 8, new Color(UiStyle.Ink, 0.9f)), HorizontalAlignment = HorizontalAlignment.Right };
        _area = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 58, UiStyle.Cream, 14, new Color(UiStyle.Ink, 0.92f)), HorizontalAlignment = HorizontalAlignment.Right };
        _areaRule = new ColorRect { Color = UiStyle.Tabloid, CustomMinimumSize = new Vector2(0, 5), SizeFlagsHorizontal = Control.SizeFlags.Fill };
        _areaBox.AddChild(_areaKicker); _areaBox.AddChild(_area); _areaBox.AddChild(new Control { CustomMinimumSize = new Vector2(0, 10) }); _areaBox.AddChild(_areaRule);
        AddChild(_areaBox);

        _hints = new HBoxContainer();
        _hints.AddThemeConstantOverride("separation", 10);
        _hints.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        _hints.Position = new Vector2(24, -64);
        AddChild(_hints);

        _overlay = new ViewfinderOverlay { Viewfinder = Viewfinder, Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _overlay.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_overlay);
        _subject = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 24, UiStyle.Gold, 6, new Color(0, 0, 0, 0.7f)), HorizontalAlignment = HorizontalAlignment.Center, Visible = false };
        _subject.SetAnchorsPreset(Control.LayoutPreset.CenterTop); _subject.GrowHorizontal = Control.GrowDirection.Both;
        _subject.Position = new Vector2(0, 56);
        AddChild(_subject);

        // The photo just taken: a polaroid flies in at the top right with what it would fetch.
        _polaroid = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore, RotationDegrees = 3 };
        var frame = new StyleBoxFlat { BgColor = new Color("#fbf8f1"), AntiAliasing = true, ShadowColor = new Color(0, 0, 0, 0.45f), ShadowSize = 18, ShadowOffset = new Vector2(-4, 10) };
        frame.SetCornerRadiusAll(4); frame.ContentMarginLeft = 12; frame.ContentMarginRight = 12; frame.ContentMarginTop = 12; frame.ContentMarginBottom = 14;
        _polaroid.AddThemeStyleboxOverride("panel", frame);
        var pcol = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; pcol.AddThemeConstantOverride("separation", 8);
        _snap = new TextureRect { CustomMinimumSize = new Vector2(300, 169), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered, MouseFilter = Control.MouseFilterEnum.Ignore };
        _snapCaption = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 15, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(300, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _snapPrice = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 20, UiStyle.Tabloid), MouseFilter = Control.MouseFilterEnum.Ignore };
        pcol.AddChild(_snap); pcol.AddChild(_snapCaption); pcol.AddChild(_snapPrice);
        _polaroid.AddChild(pcol);
        AddChild(_polaroid);

        // A note for everything else.
        _toast = new PanelContainer { Visible = false };
        _toast.AddThemeStyleboxOverride("panel", HudKit.Card(UiStyle.Teal, radius: 16));
        _toast.SetAnchorsPreset(Control.LayoutPreset.TopRight);
        _toast.GrowHorizontal = Control.GrowDirection.Begin;
        _toast.Position = new Vector2(-24, 20);
        _toast.CustomMinimumSize = new Vector2(420, 0);
        var tcol = new VBoxContainer();
        _toastTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 16, UiStyle.Teal) };
        _toastBody = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 18, UiStyle.Cream), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(380, 0) };
        tcol.AddChild(_toastTitle); tcol.AddChild(_toastBody);
        _toast.AddChild(tcol);
        AddChild(_toast);

        _blink = new ColorRect { Color = new Color(0, 0, 0, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _blink.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_blink);
        Viewfinder.PhotoTaken += OnPhoto;
        Viewfinder.Capturing += () => { _capturing = true; Refresh(); };
        Viewfinder.Captured += () => { _capturing = false; _blinkAt = Time.GetTicksMsec() / 1000.0; Refresh(); };
        SetHints(false);
        Settings.Changed += OnSettings;
        Flash.Player.Player.TurboChanged += OnTurbo;
    }

    public override void _ExitTree()
    {
        Settings.Changed -= OnSettings;
        Flash.Player.Player.TurboChanged -= OnTurbo;
    }

    private void OnTurbo(bool on) => Toast(Tr(on ? "ui.turbo.on" : "ui.turbo.off"), Tr("ui.turbo.body"));

    /// <summary>The neighbourhood's name, big, for a few seconds (riding into Eastside: EASTSIDE).</summary>
    private void ShowArea(string name)
    {
        _area.Text = name;
        _areaBox.Visible = true;
        _areaBox.Modulate = new Color(1, 1, 1, 0);
        _areaRule.PivotOffset = new Vector2(_areaRule.Size.X, 0);
        _areaRule.Scale = new Vector2(0, 1);
        var tw = CreateTween();
        tw.TweenProperty(_areaBox, "modulate:a", 1f, 0.35f);
        tw.Parallel().TweenProperty(_areaRule, "scale:x", 1f, 0.8f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.Out);
        tw.TweenInterval(2.4f);
        tw.TweenProperty(_areaBox, "modulate:a", 0f, 0.6f);
        _areaLeft = 3.8;
    }

    /// <summary>A note in the corner for a few seconds.</summary>
    public void Toast(string title, string body)
    {
        _toastTitle.Text = title;
        _toastBody.Text = body;
        _toast.Visible = true;
        _toastUntil = Time.GetTicksMsec() / 1000.0 + 3;
    }

    private void OnSettings(string key) { if (key is "language" or "*") SetHints(Viewfinder.Active); }

    private void SetHints(bool aiming)
    {
        foreach (var c in _hints.GetChildren()) c.QueueFree();
        var hints = aiming
            ? new (string Key, string? Pad, string Text)[] { ("LMB / Space", "RT", Tr("ui.hint.shoot")), ("Wheel", null, Tr("ui.hint.lens")), ("Z X", null, Tr("ui.hint.focus")), ("C V", null, Tr("ui.hint.shutter")), ("F", null, Tr("ui.hint.flash")) }
            : new (string Key, string? Pad, string Text)[] { ("RMB / Ctrl", "LT", Tr("ui.hint.aim")), ("R", "Y", Tr("ui.hint.mount")), ("Tab", "LB", Tr("ui.hint.review")), ("M", null, Tr("ui.hint.map")), ("T", null, Tr("ui.hint.turbo")) };
        foreach (var (key, pad, text) in hints)
        {
            var chip = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
            var cb = new StyleBoxFlat { BgColor = HudKit.NightSoft, AntiAliasing = true, ContentMarginLeft = 7, ContentMarginRight = 12, ContentMarginTop = 5, ContentMarginBottom = 5 };
            cb.SetCornerRadiusAll(12);
            chip.AddThemeStyleboxOverride("panel", cb);
            var h = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; h.AddThemeConstantOverride("separation", 8);
            h.AddChild(HudKit.Keys(key, pad, 14));
            var t = HudKit.Text(StripKeys(text), UiStyle.Nunito(800), 16, UiStyle.Cream);
            t.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            h.AddChild(t); chip.AddChild(h);
            _hints.AddChild(chip);
        }
    }

    /// <summary>The string tables carry "Key: action" for plain text; the chips show the key separately.</summary>
    private static string StripKeys(string s) => s.Contains(':') ? s[(s.LastIndexOf(':') + 1)..].Trim() : s;

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("hud");
        var g = Game.Instance;
        _time.Text = g.Clock.Now.Clock;
        _day.Text = Tr("ui.day").Replace("{0}", (g.Clock.Now.Day + 1).ToString()).ToUpperInvariant();
        _sky.Hour = (float)(g.Clock.Now.SecondsOfDay / 3600);
        // the cash counts up (or down) to what Lou has, green while it rises
        if (_shownCash < 0) _shownCash = g.Money;
        var rising = g.Money > _shownCash + 0.5f;
        _shownCash = Mathf.MoveToward(_shownCash, g.Money, Mathf.Max(40, Mathf.Abs(g.Money - _shownCash) * 3) * (float)delta);
        _cash.Text = $"${Mathf.RoundToInt(_shownCash)}";
        _cash.LabelSettings.FontColor = rising ? new Color("#9ef01a") : UiStyle.Gold;
        _respect.Value = g.Story.Respected; _sleaze.Value = g.Story.Sleaze;
        var unsold = g.Album.Photos.Count(p => !p.Sold && p.Score.HasSubject);
        _unsold.Text = unsold > 0 ? $"▣  {Tr("ui.stat.unsold").Replace("{0}", unsold.ToString())}   ·   {g.Lens.Name.Get(g.Locale)}" : $"▣  {g.Lens.Name.Get(g.Locale)}";
        _areaLeft -= delta;
        if (_areaBox.Visible && _areaLeft <= 0) _areaBox.Visible = false;
        var aiming = Viewfinder.Active;
        if (aiming != _wasAiming)
        {
            SetHints(aiming); _wasAiming = aiming;
            _hints.Position = new Vector2(24, aiming ? -140 : -64);
            Flash.World.DevLabels.SetVisible(!aiming); // floating names are a roaming aid, never in the viewfinder
        }
        Refresh();
        if (aiming)
        {
            var s = Viewfinder.SubjectUnderCrosshair;
            _subject.Text = s is null ? "" : $"{s.Def.Name.Get(g.Locale)}  ·  {(s.Current is null ? "" : s.Current.MomentId.Replace('_', ' '))}";
            _overlay.QueueRedraw();
        }
        var now = Time.GetTicksMsec() / 1000.0;
        if (_toast.Visible && now > _toastUntil) _toast.Visible = false;
        var since = now - _blinkAt;
        _blink.Color = new Color(0, 0, 0, since < 0.06 ? 1f : Mathf.Clamp(1f - (float)(since - 0.06) / 0.18f, 0, 1));
    }

    private void Refresh()
    {
        var show = Viewfinder.Active && Viewfinder.Raised > 0.85f && !_capturing;
        _overlay.Visible = show; _subject.Visible = show;
        _status.Visible = !_capturing && !Hidden; _hints.Visible = !_capturing && !Hidden;
        _minimap.Visible = !_capturing && !Viewfinder.Active && !Hidden && !PhoneUi.AnyOpen;
        if (Hidden) { _areaBox.Visible = false; _toast.Visible = false; _polaroid.Visible = false; }
        if (Viewfinder.Active || _capturing || PhoneUi.AnyOpen) _areaBox.Visible = false;
        if (_capturing) _toast.Visible = false;
    }

    private void OnPhoto(int id)
    {
        var g = Game.Instance;
        var entry = g.Album.Photos.First(p => p.Id == id);
        var best = Sim.Economy.PriceModel.EstimateAll(entry.Score, g.Content, g.Clock.Now, Flash.Story.MissionDirector.Here).FirstOrDefault();
        _snap.Texture = g.Pictures.GetValueOrDefault(id);
        _snapCaption.Text = entry.Score.HasSubject ? Caption.For(entry.Score, g.Content, g.Locale)
            : Flash.Photo.ShotBuilder.BlockedBy is { } who ? Tr("review.blocked").Replace("{0}", who) : Tr("review.nobody");
        _snapPrice.Text = entry.Score.HasSubject && best.Outlet is not null
            ? Tr("ui.snap.pays").Replace("{0}", best.Outlet.Name.Get(g.Locale).ToUpperInvariant()).Replace("{1}", best.Dollars.ToString())
            : Tr("ui.snap.nothing");
        // in from the right, tilted, held, and away
        var screen = GetViewport().GetVisibleRect().Size;
        _polaroid.Visible = true;
        _polaroid.Position = new Vector2(screen.X + 20, 26);
        _polaroid.RotationDegrees = 9;
        _snapTween?.Kill();
        _snapTween = CreateTween();
        _snapTween.TweenProperty(_polaroid, "position:x", screen.X - 360, 0.45f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        _snapTween.Parallel().TweenProperty(_polaroid, "rotation_degrees", 3f, 0.5f);
        _snapTween.TweenInterval(3.4f);
        _snapTween.TweenProperty(_polaroid, "position:x", screen.X + 20, 0.35f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.In);
        _snapTween.TweenCallback(Callable.From(() => _polaroid.Visible = false));
    }
}

/// <summary>The viewfinder: frame corners, the focus bracket, and the camera's readout strip with a focus scale.</summary>
public partial class ViewfinderOverlay : Control
{
    public Viewfinder Viewfinder { get; set; } = null!;

    public override void _Draw()
    {
        var size = Size;
        var white = new Color(1, 1, 1, 0.92f);
        var len = 46f; var m = 40f; var w = 3f;
        foreach (var (x, y, sx, sy) in new[] { (m, m, 1, 1), (size.X - m, m, -1, 1), (m, size.Y - m - 70, 1, -1), (size.X - m, size.Y - m - 70, -1, -1) })
        {
            DrawLine(new Vector2(x, y), new Vector2(x + sx * len, y), white, w, true);
            DrawLine(new Vector2(x, y), new Vector2(x, y + sy * len), white, w, true);
        }
        var c = size / 2;   // the lens's axis: where the autofocus looks and what the photo centres on
        var locked = Viewfinder.FocusLocked;
        var col = locked ? new Color("#9ef01a") : new Color(1, 0.85f, 0.3f);
        var r = 30f;
        foreach (var (sx, sy) in new[] { (-1, -1), (1, -1), (-1, 1), (1, 1) })
        {
            var corner = c + new Vector2(sx * r, sy * r);
            DrawLine(corner, corner - new Vector2(sx * 12, 0), col, 2.5f, true);
            DrawLine(corner, corner - new Vector2(0, sy * 12), col, 2.5f, true);
        }
        DrawCircle(c, 2.5f, col);
        var faint = new Color(1, 1, 1, 0.1f);
        for (var i = 1; i < 3; i++)
        {
            DrawLine(new Vector2(size.X * i / 3, 0), new Vector2(size.X * i / 3, size.Y - 70), faint, 1);
            DrawLine(new Vector2(0, (size.Y - 70) * i / 3), new Vector2(size.X, (size.Y - 70) * i / 3), faint, 1);
        }
        // The readout strip: a dark camera LCD band at the bottom.
        var band = new Rect2(0, size.Y - 70, size.X, 70);
        DrawRect(band, new Color(0.05f, 0.045f, 0.04f, 0.92f));
        var mono = Flash.Ui.UiStyle.Mono;
        var amber = new Color("#ffcf6e");
        var y0 = size.Y - 26;
        var shutter = $"1/{1 / Viewfinder.ShutterSeconds:0}";
        DrawString(mono, new Vector2(48, y0), shutter, HorizontalAlignment.Left, -1, 30, amber);
        DrawString(mono, new Vector2(200, y0), $"{Viewfinder.FocalMm:0}mm", HorizontalAlignment.Left, -1, 30, amber);
        DrawString(mono, new Vector2(350, y0), Viewfinder.Flash ? "⚡ ON" : "⚡ OFF", HorizontalAlignment.Left, -1, 26, Viewfinder.Flash ? amber : new Color(1, 1, 1, 0.4f));
        DrawString(mono, new Vector2(size.X - 48, y0), $"{(Viewfinder.Autofocus ? "AF" : "MF")} {Viewfinder.FocusDistance:0.0}m", HorizontalAlignment.Right, -1, 26, locked ? new Color("#9ef01a") : amber);
        // Focus scale: 0.5 m to infinity on a log axis, with the focus marker.
        var x0 = 520f; var x1 = size.X - 300f; var sy0 = size.Y - 36;
        DrawLine(new Vector2(x0, sy0), new Vector2(x1, sy0), new Color(1, 1, 1, 0.35f), 2);
        foreach (var d in new[] { 0.5f, 1, 2, 3, 5, 10, 20, 50 })
        {
            var t = Mathf.Log(d / 0.5f) / Mathf.Log(100f);
            var x = Mathf.Lerp(x0, x1, t);
            DrawLine(new Vector2(x, sy0 - 6), new Vector2(x, sy0 + 6), new Color(1, 1, 1, 0.45f), 1.5f);
            DrawString(mono, new Vector2(x, sy0 + 24), d < 1 ? ".5" : $"{d:0}", HorizontalAlignment.Center, -1, 14, new Color(1, 1, 1, 0.55f));
        }
        DrawString(mono, new Vector2(x1 + 12, sy0 + 6), "∞", HorizontalAlignment.Left, -1, 18, new Color(1, 1, 1, 0.55f));
        var ft = Mathf.Clamp(Mathf.Log(Mathf.Max(0.5f, Viewfinder.FocusDistance) / 0.5f) / Mathf.Log(100f), 0, 1);
        var fx = Mathf.Lerp(x0, x1, ft);
        DrawRect(new Rect2(fx - 3, sy0 - 12, 6, 24), locked ? new Color("#9ef01a") : amber);
    }
}

/// <summary>The sun or the moon by the clock: a sun that rises and sets, a crescent at night.</summary>
public partial class SkyIcon : Control
{
    private float _hour;
    public float Hour { get => _hour; set { if (Mathf.Abs(value - _hour) > 0.02f) { _hour = value; QueueRedraw(); } } }

    public override void _Draw()
    {
        var c = Size / 2;
        var day = _hour is > 6.2f and < 19.9f;
        if (day)
        {
            var warm = _hour < 8 || _hour > 17.5f;
            var sun = warm ? new Color("#ff9d5c") : UiStyle.Gold;
            for (var i = 0; i < 8; i++)
            {
                var d = Vector2.Up.Rotated(i * Mathf.Tau / 8);
                DrawLine(c + d * 9, c + d * 13, sun, 2.5f, true);
            }
            DrawCircle(c, 7, sun);
        }
        else
        {
            DrawCircle(c, 9, new Color("#e9e4ff"));
            DrawCircle(c + new Vector2(4.5f, -3), 8, new Color(0.08f, 0.07f, 0.07f, 1));
        }
    }
}

/// <summary>A reputation: its glyph and name, ten rounded segments filled to its value (a new one lights up).</summary>
public partial class RepBar : Control
{
    public string Title { get; set; } = "";
    public string Glyph { get; set; } = "★";
    public Color Colour { get; set; } = UiStyle.Teal;
    private int _value = -1;
    private float _glow;
    public int Value
    {
        get => _value;
        set
        {
            if (value == _value) return;
            if (_value >= 0 && value > _value) { _glow = 1; Flash.Audio.Sounds.Play("click", -10, 1.6f); }
            _value = value; QueueRedraw();
        }
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("hud");
        if (_glow <= 0) return;
        _glow = Mathf.Max(0, _glow - (float)delta * 0.8f);
        QueueRedraw();
    }

    public override void _Draw()
    {
        DrawString(UiStyle.Nunito(900), new Vector2(0, 17), Glyph, HorizontalAlignment.Left, -1, 15, Colour);
        DrawString(UiStyle.Anton, new Vector2(18, 17), Title, HorizontalAlignment.Left, -1, 13, new Color(UiStyle.Cream, 0.72f));
        var x0 = 92f; var w = (Size.X - x0) / 10f;
        for (var i = 0; i < 10; i++)
        {
            var on = i < Mathf.Clamp(_value, 0, 10);
            var c = on ? Colour.Lerp(Colors.White, i == _value - 1 ? _glow * 0.7f : 0) : new Color(1, 1, 1, 0.12f);
            var seg = new StyleBoxFlat { BgColor = c, AntiAliasing = true };
            seg.SetCornerRadiusAll(3);
            DrawStyleBox(seg, new Rect2(x0 + i * w, 8, w - 3, 9));
        }
    }
}
