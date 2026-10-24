using Flash.App;
using Flash.Cameras;
using Flash.Npc;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Ui;

/// <summary>
/// Roaming, the screen stays the county's (docs/art/concept/12_game_ui.png): the time, the day and the
/// money top left; the minimap with the neighbourhood's name top right; two or three small control
/// hints in the bottom corners. Nothing about the missions (M opens them). Aiming: the camera's own
/// readouts (shutter, focal length, focus scale, flash) and the subject. The photo just taken flies
/// in on the right.
/// </summary>
public partial class Hud : CanvasLayer
{
    public Viewfinder Viewfinder { get; set; } = null!;
    /// <summary>A cutscene, a filmed conversation or the mission screen is on: the HUD rests.</summary>
    public static bool Hidden { get; set; }

    /// <summary>The HUD's margins from the screen's edges.</summary>
    public const float Margin = 32;

    private PanelContainer _toast = null!, _polaroid = null!;
    private StatusCard _status = null!;
    private Label _time = null!, _cash = null!, _day = null!, _toastTitle = null!, _toastBody = null!, _subject = null!;
    private TextureRect _snap = null!;
    private Label _snapCaption = null!, _snapPrice = null!;
    private Tween? _snapTween;
    private SkyIcon _sky = null!;
    private Minimap _minimap = null!;
    private float _shownCash = -1;
    private HBoxContainer _hints = null!, _hintsRight = null!;
    private ViewfinderOverlay _overlay = null!;
    private double _toastUntil;
    private bool _capturing;
    private ColorRect _blink = null!;
    private double _blinkAt = -10;
    private bool _wasAiming;
    private int _lastMinute = -1, _lastDay = -1;

    public override void _Ready()
    {
        Layer = 10;
        // Top left: the sun (or the moon) and the clock with the day beside it; the money under them.
        _status = new StatusCard { Position = new Vector2(Margin, 28) };
        var top = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; top.AddThemeConstantOverride("separation", 12);
        _sky = new SkyIcon { CustomMinimumSize = new Vector2(36, 36), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        _time = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 32, UiStyle.Cream, 0, null, 3), VerticalAlignment = VerticalAlignment.Center };
        var dayPill = new PanelContainer { SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MouseFilter = Control.MouseFilterEnum.Ignore };
        var pill = new StyleBoxFlat { BgColor = UiStyle.Gold, AntiAliasing = true, ContentMarginLeft = 10, ContentMarginRight = 10, ContentMarginTop = 1, ContentMarginBottom = 1 };
        pill.SetCornerRadiusAll(8);
        dayPill.AddThemeStyleboxOverride("panel", pill);
        _day = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 18, UiStyle.Ink), VerticalAlignment = VerticalAlignment.Center };
        dayPill.AddChild(_day);
        top.AddChild(_sky); top.AddChild(_time); top.AddChild(dayPill);
        var bottom = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; bottom.AddThemeConstantOverride("separation", 12);
        bottom.AddChild(new Icon { Glyph = "money", CustomMinimumSize = new Vector2(36, 36), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
        _cash = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 34, UiStyle.Gold, 0, null, 3), VerticalAlignment = VerticalAlignment.Center };
        bottom.AddChild(_cash);
        _status.Rows(top, bottom);
        AddChild(_status);

        // Top right: the minimap, its neighbourhood's name on a pill over its foot.
        _minimap = new Minimap();
        _minimap.SetAnchorsPreset(Control.LayoutPreset.TopRight);
        _minimap.OffsetLeft = -(Minimap.Radius * 2 + 40); _minimap.OffsetRight = -40;
        _minimap.OffsetTop = 28; _minimap.OffsetBottom = 28 + Minimap.Height;
        AddChild(_minimap);

        // The bottom corners: what the keys do (the camera and the bike on the left, the missions on the right).
        _hints = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        _hints.AddThemeConstantOverride("separation", 10);
        _hints.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        _hints.GrowVertical = Control.GrowDirection.Begin;
        _hints.OffsetLeft = Margin; _hints.OffsetBottom = -Margin; _hints.OffsetTop = -Margin;
        AddChild(_hints);
        _hintsRight = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End };
        _hintsRight.AddThemeConstantOverride("separation", 10);
        _hintsRight.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _hintsRight.GrowHorizontal = Control.GrowDirection.Begin; _hintsRight.GrowVertical = Control.GrowDirection.Begin;
        _hintsRight.OffsetRight = -Margin; _hintsRight.OffsetBottom = -Margin; _hintsRight.OffsetTop = -Margin; _hintsRight.OffsetLeft = -Margin;
        AddChild(_hintsRight);

        _overlay = new ViewfinderOverlay { Viewfinder = Viewfinder, Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _overlay.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_overlay);
        _subject = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 24, UiStyle.Gold, 6, new Color(0, 0, 0, 0.7f)), HorizontalAlignment = HorizontalAlignment.Center, Visible = false };
        _subject.SetAnchorsPreset(Control.LayoutPreset.CenterTop); _subject.GrowHorizontal = Control.GrowDirection.Both;
        _subject.Position = new Vector2(0, 56);
        AddChild(_subject);

        // The photo just taken: a polaroid flies in on the right, under the minimap, with what it would fetch.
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

        // A note for everything else, at the top in the middle (the corners are taken).
        _toast = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _toast.AddThemeStyleboxOverride("panel", HudKit.Card(UiStyle.Teal, radius: 16));
        _toast.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _toast.GrowHorizontal = Control.GrowDirection.Both;
        _toast.OffsetTop = 132;   // under the objective's note
        _toast.CustomMinimumSize = new Vector2(420, 0);
        var tcol = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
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

    // the hints follow the last device used: keys, or the pad's buttons
    public override void _Input(InputEvent e) => Glyphs.Feed(e);

    private void OnTurbo(bool on) => Toast(Tr(on ? "ui.turbo.on" : "ui.turbo.off"), Tr("ui.turbo.body"));

    /// <summary>A note at the top for a few seconds.</summary>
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
        foreach (var c in _hintsRight.GetChildren()) c.QueueFree();
        if (aiming)
        {
            _hints.AddChild(HudKit.Hint("LMB / Space", "RT", Tr("ui.hint.shoot"), "camera"));
            _hints.AddChild(HudKit.Hint("Wheel", "RS", Tr("ui.hint.lens")));
            _hints.AddChild(HudKit.Hint("Z X", null, Tr("ui.hint.focus")));
            _hints.AddChild(HudKit.Hint("C V", null, Tr("ui.hint.shutter")));
            _hints.AddChild(HudKit.Hint("F", null, Tr("ui.hint.flash")));
            _hintsRight.AddChild(HudKit.Hint("TAB", "LT", Tr("ui.hint.lower")));
        }
        else
        {
            _hints.AddChild(HudKit.Hint("TAB", "LT", Tr("ui.hint.camera"), "camera"));
            _hints.AddChild(HudKit.Hint("B", "Y", Tr("ui.hint.mount"), "bike"));
            _hintsRight.AddChild(HudKit.Hint("M", "View", Tr("ui.hint.map")));
        }
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("hud");
        var g = Game.Instance;
        // the words only when they change (a string a frame is garbage)
        var now = g.Clock.Now;
        var minute = (int)(now.SecondsOfDay / 60);
        if (minute != _lastMinute) { _lastMinute = minute; _time.Text = now.Clock; }
        if (now.Day != _lastDay) { _lastDay = now.Day; _day.Text = Tr("ui.day").Replace("{0}", (now.Day + 1).ToString()).ToUpperInvariant(); }
        _sky.Hour = (float)(now.SecondsOfDay / 3600);
        // the cash counts up (or down) to what Lou has, green while it rises
        if (_shownCash < 0) _shownCash = g.Money;
        var rising = g.Money > _shownCash + 0.5f;
        var before = Mathf.RoundToInt(_shownCash);
        _shownCash = Mathf.MoveToward(_shownCash, g.Money, Mathf.Max(40, Mathf.Abs(g.Money - _shownCash) * 3) * (float)delta);
        if (Mathf.RoundToInt(_shownCash) != before || _cash.Text.Length == 0) _cash.Text = $"${Mathf.RoundToInt(_shownCash)}";
        _cash.LabelSettings.FontColor = rising ? new Color("#9ef01a") : UiStyle.Gold;
        var aiming = Viewfinder.Active;
        if (aiming != _wasAiming)
        {
            SetHints(aiming); _wasAiming = aiming;
            // inside the viewfinder's frame, over its readout strip
            _hints.OffsetBottom = _hints.OffsetTop = _hintsRight.OffsetBottom = _hintsRight.OffsetTop = aiming ? -122 : -Margin;
            _hints.OffsetLeft = aiming ? 58 : Margin;
            _hintsRight.OffsetRight = _hintsRight.OffsetLeft = aiming ? -58 : -Margin;
            Flash.World.DevLabels.SetVisible(!aiming); // floating names are a roaming aid, never in the viewfinder
        }
        Refresh();
        if (aiming)
        {
            var s = Viewfinder.SubjectUnderCrosshair;
            _subject.Text = s is null ? "" : $"{s.Def.Name.Get(g.Locale)}  ·  {(s.Current is null ? "" : s.Current.MomentId.Replace('_', ' '))}";
            _overlay.QueueRedraw();
        }
        var wall = Time.GetTicksMsec() / 1000.0;
        if (_toast.Visible && wall > _toastUntil) _toast.Visible = false;
        var since = wall - _blinkAt;
        _blink.Color = new Color(0, 0, 0, since < 0.06 ? 1f : Mathf.Clamp(1f - (float)(since - 0.06) / 0.18f, 0, 1));
    }

    private void Refresh()
    {
        var show = Viewfinder.Active && Viewfinder.Raised > 0.85f && !_capturing;
        _overlay.Visible = show; _subject.Visible = show;
        _status.Visible = !_capturing && !Hidden && !show;   // the viewfinder is the camera's own screen
        _hints.Visible = _hintsRight.Visible = !_capturing && !Hidden && !PhoneUi.AnyOpen;
        _minimap.Visible = !_capturing && !Viewfinder.Active && !Hidden && !PhoneUi.AnyOpen;
        if (Hidden) { _toast.Visible = false; _polaroid.Visible = false; }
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
        // in from the right under the minimap, tilted, held, and away
        var screen = GetViewport().GetVisibleRect().Size;
        _polaroid.Visible = true;
        _polaroid.Position = new Vector2(screen.X + 20, 28 + Minimap.Height + 18);
        _polaroid.RotationDegrees = 9;
        _snapTween?.Kill();
        _snapTween = CreateTween();
        _snapTween.TweenProperty(_polaroid, "position:x", screen.X - 372, 0.45f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        _snapTween.Parallel().TweenProperty(_polaroid, "rotation_degrees", 3f, 0.5f);
        _snapTween.TweenInterval(3.4f);
        _snapTween.TweenProperty(_polaroid, "position:x", screen.X + 20, 0.35f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.In);
        _snapTween.TweenCallback(Callable.From(() => _polaroid.Visible = false));
    }
}

/// <summary>
/// The status card: dark warm glass round two rows (the clock and the day, the money), its edge
/// hugging them: where the money's row is shorter the card steps in under the day.
/// </summary>
public partial class StatusCard : Control
{
    private Control _top = null!, _bottom = null!;
    private const float PadX = 18, PadY = 12, Gap = 2, R = 16, Fillet = 10;
    private Vector2 _laid;

    public void Rows(Control top, Control bottom)
    {
        _top = top; _bottom = bottom;
        AddChild(top); AddChild(bottom);
    }

    public override void _Ready() => MouseFilter = MouseFilterEnum.Ignore;

    public override void _Process(double delta)
    {
        var a = _top.GetCombinedMinimumSize(); var b = _bottom.GetCombinedMinimumSize();
        var key = new Vector2(a.X * 1000 + a.Y, b.X * 1000 + b.Y);
        if (key == _laid) return;
        _laid = key;
        _top.Position = new Vector2(PadX, PadY); _top.Size = a;
        _bottom.Position = new Vector2(PadX, PadY + a.Y + Gap); _bottom.Size = b;
        Size = CustomMinimumSize = new Vector2(Mathf.Max(a.X, b.X) + PadX * 2, PadY * 2 + a.Y + Gap + b.Y);
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (Size.X < R * 4 || _top is null) return;   // not laid out yet
        var a = _top.Size; var b = _bottom.Size;
        var w1 = a.X + PadX * 2; var w2 = b.X + PadX * 2 + 10; var h = Size.Y;
        var h1 = PadY + a.Y + Gap * 0.5f;
        var pts = new List<Vector2>();
        void Arc(Vector2 c, float r, float from, float to)
        {
            for (var i = 0; i <= 8; i++) { var t = Mathf.Lerp(from, to, i / 8f); pts.Add(c + new Vector2(Mathf.Cos(t), Mathf.Sin(t)) * r); }
        }
        if (w2 >= w1 - R * 2 - Fillet)
        {
            var w = Mathf.Max(w1, w2);
            Arc(new Vector2(R, R), R, Mathf.Pi, Mathf.Pi * 1.5f); Arc(new Vector2(w - R, R), R, Mathf.Pi * 1.5f, Mathf.Tau);
            Arc(new Vector2(w - R, h - R), R, 0, Mathf.Pi * 0.5f); Arc(new Vector2(R, h - R), R, Mathf.Pi * 0.5f, Mathf.Pi);
        }
        else
        {
            // the top row's full width, then in under it to the money's
            Arc(new Vector2(R, R), R, Mathf.Pi, Mathf.Pi * 1.5f); Arc(new Vector2(w1 - R, R), R, Mathf.Pi * 1.5f, Mathf.Tau);
            Arc(new Vector2(w1 - R, h1 - R), R, 0, Mathf.Pi * 0.5f);
            Arc(new Vector2(w2 + Fillet, h1 + Fillet), Fillet, Mathf.Pi * 1.5f, Mathf.Pi);
            Arc(new Vector2(w2 - R, h - R), R, 0, Mathf.Pi * 0.5f); Arc(new Vector2(R, h - R), R, Mathf.Pi * 0.5f, Mathf.Pi);
        }
        var shape = pts.ToArray();
        // a soft shadow under it, the glass, a faint warm edge
        for (var i = 3; i >= 1; i--)
        {
            var off = new Vector2(0, 2 + i * 2);
            DrawColoredPolygon(shape.Select(p => p + off).ToArray(), new Color(0, 0, 0, 0.09f));
        }
        DrawColoredPolygon(shape, HudKit.Panel);
        DrawPolyline(shape.Append(shape[0]).ToArray(), new Color(1f, 0.88f, 0.7f, 0.16f), 1.5f, true);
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
        var k = Mathf.Min(Size.X, Size.Y) / 30f;   // drawn for 30 px, scaled to the control
        var day = _hour is > 6.2f and < 19.9f;
        if (day)
        {
            var warm = _hour < 8 || _hour > 17.5f;
            var sun = warm ? new Color("#ff9d5c") : new Color("#ffc53d");
            for (var i = 0; i < 8; i++)
            {
                var d = Vector2.Up.Rotated(i * Mathf.Tau / 8);
                DrawLine(c + d * 9.5f * k, c + d * 14 * k, sun, 2.6f * k, true);
            }
            DrawCircle(c, 7 * k, sun);
        }
        else
        {
            DrawCircle(c, 9 * k, new Color("#e9e4ff"));
            DrawCircle(c + new Vector2(4.5f, -3) * k, 8 * k, new Color(0.085f, 0.068f, 0.056f, 1));
        }
    }
}
