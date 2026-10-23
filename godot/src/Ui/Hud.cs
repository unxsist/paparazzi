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

    private PanelContainer _status = null!, _toast = null!;
    private Label _time = null!, _cash = null!, _day = null!, _toastTitle = null!, _toastBody = null!, _subject = null!, _area = null!;
    private SkyIcon _sky = null!;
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
        // The status card: the clock with the sun or the moon, the day, the cash, the two reputations.
        _status = new PanelContainer { Position = new Vector2(24, 20), CustomMinimumSize = new Vector2(380, 0) };
        _status.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Glass, 18, 14));
        var card = new VBoxContainer(); card.AddThemeConstantOverride("separation", 6);
        var row = new HBoxContainer(); row.AddThemeConstantOverride("separation", 10);
        _sky = new SkyIcon { CustomMinimumSize = new Vector2(28, 28), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        _time = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 24, UiStyle.Cream), VerticalAlignment = VerticalAlignment.Center };
        _day = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 17, new Color(UiStyle.Cream, 0.6f)), VerticalAlignment = VerticalAlignment.Center };
        _cash = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 30, UiStyle.Gold), HorizontalAlignment = HorizontalAlignment.Right, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        row.AddChild(_sky); row.AddChild(_time); row.AddChild(_day); row.AddChild(_cash);
        card.AddChild(row);
        var bars = new HBoxContainer(); bars.AddThemeConstantOverride("separation", 16);
        _respect = new RepBar { Title = Tr("ui.stat.respect").ToUpperInvariant(), Colour = UiStyle.Teal, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 26) };
        _sleaze = new RepBar { Title = Tr("ui.stat.sleaze").ToUpperInvariant(), Colour = new Color("#ff4f6d"), SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 26) };
        bars.AddChild(_respect); bars.AddChild(_sleaze);
        card.AddChild(bars);
        _status.AddChild(card);
        AddChild(_status);

        // The minimap, bottom right, and over it the neighbourhood's name when Lou rides into one.
        _minimap = new Minimap();
        _minimap.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _minimap.OffsetLeft = -(Minimap.Radius * 2 + 30); _minimap.OffsetRight = -30;
        _minimap.OffsetTop = -(Minimap.Radius * 2 + 64); _minimap.OffsetBottom = -10;
        _minimap.Entered += ShowArea;
        AddChild(_minimap);
        _area = new Label
        {
            LabelSettings = UiStyle.Text(UiStyle.Anton, 52, UiStyle.Cream, 12, new Color(UiStyle.Ink, 0.9f)), HorizontalAlignment = HorizontalAlignment.Right, Visible = false,
        };
        _area.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _area.GrowHorizontal = Control.GrowDirection.Begin; _area.GrowVertical = Control.GrowDirection.Begin;
        _area.OffsetRight = -34; _area.OffsetBottom = -(Minimap.Radius * 2 + 74);
        AddChild(_area);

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

        // A phone notification for each photo.
        _toast = new PanelContainer { Visible = false };
        _toast.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Cream, 18, 18));
        _toast.SetAnchorsPreset(Control.LayoutPreset.TopRight);
        _toast.GrowHorizontal = Control.GrowDirection.Begin;
        _toast.Position = new Vector2(-24, 20);
        _toast.CustomMinimumSize = new Vector2(420, 0);
        var tcol = new VBoxContainer();
        _toastTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 15, UiStyle.Tabloid) };
        _toastBody = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 19, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(380, 0) };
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
        _area.Visible = true;
        _area.Modulate = new Color(1, 1, 1, 0);
        var tw = CreateTween();
        tw.TweenProperty(_area, "modulate:a", 1f, 0.35f);
        _areaLeft = 3.2;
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
            ? new[] { ("LMB · RT", Tr("ui.hint.shoot")), ("Wheel", Tr("ui.hint.lens")), ("Z X", Tr("ui.hint.focus")), ("C V", Tr("ui.hint.shutter")), ("F", Tr("ui.hint.flash")) }
            : new[] { ("RMB · LT", Tr("ui.hint.aim")), ("R · Y", Tr("ui.hint.mount")), ("Tab · LB", Tr("ui.hint.review")), ("M", Tr("ui.hint.map")), ("T", Tr("ui.hint.turbo")) };
        foreach (var (key, text) in hints)
        {
            var chip = new PanelContainer();
            chip.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Glass, 10, 10));
            var h = new HBoxContainer(); h.AddThemeConstantOverride("separation", 8);
            var k = new Label { Text = key, LabelSettings = UiStyle.Text(UiStyle.Mono, 15, UiStyle.Gold) };
            var t = new Label { Text = StripKeys(text), LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 16, UiStyle.Cream) };
            h.AddChild(k); h.AddChild(t); chip.AddChild(h);
            _hints.AddChild(chip);
        }
    }

    /// <summary>The string tables carry "Key: action" for plain text; the chips show the key separately.</summary>
    private static string StripKeys(string s) => s.Contains(':') ? s[(s.LastIndexOf(':') + 1)..].Trim() : s;

    public override void _Process(double delta)
    {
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
        _areaLeft -= delta;
        if (_area.Visible && _areaLeft <= 0) { _area.Visible = false; }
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
        _status.Visible = !_capturing; _hints.Visible = !_capturing;
        _minimap.Visible = !_capturing && !Viewfinder.Active;
        if (Viewfinder.Active || _capturing) _area.Visible = false;
        if (_capturing) _toast.Visible = false;
    }

    private void OnPhoto(int id)
    {
        var g = Game.Instance;
        var entry = g.Album.Photos.First(p => p.Id == id);
        var best = Sim.Economy.PriceModel.EstimateAll(entry.Score, g.Content, g.Clock.Now, Flash.Story.MissionDirector.Here).FirstOrDefault();
        _toastTitle.Text = entry.Score.HasSubject ? $"{best.Outlet?.Name.Get(g.Locale).ToUpperInvariant()} WOULD PAY ${best.Dollars}" : "PHOTOS";
        _toastBody.Text = entry.Score.HasSubject ? Caption.For(entry.Score, g.Content, g.Locale)
            : Flash.Photo.ShotBuilder.BlockedBy is { } who ? Tr("review.blocked").Replace("{0}", who) : Tr("review.nobody");
        _toast.Visible = true;
        _toastUntil = Time.GetTicksMsec() / 1000.0 + 3;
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

/// <summary>A reputation: its name and ten segments, filled to its value.</summary>
public partial class RepBar : Control
{
    public string Title { get; set; } = "";
    public Color Colour { get; set; } = UiStyle.Teal;
    private int _value = -1;
    public int Value { get => _value; set { if (value != _value) { _value = value; QueueRedraw(); } } }

    public override void _Draw()
    {
        DrawString(UiStyle.Anton, new Vector2(0, 17), Title, HorizontalAlignment.Left, -1, 14, new Color(UiStyle.Cream, 0.7f));
        var x0 = 78f; var w = (Size.X - x0) / 10f;
        for (var i = 0; i < 10; i++)
        {
            var on = i < Mathf.Clamp(_value, 0, 10);
            DrawRect(new Rect2(x0 + i * w, 7, w - 3, 11), on ? Colour : new Color(1, 1, 1, 0.13f));
        }
    }
}
