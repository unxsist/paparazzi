using Flash.App;
using Flash.Cameras;
using Flash.Npc;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Ui;

/// <summary>Clock, cash and hints while roaming; the frame, focus bracket and camera settings while aiming.</summary>
public partial class Hud : CanvasLayer
{
    public Viewfinder Viewfinder { get; set; } = null!;

    private Label _clock = null!, _hints = null!, _toast = null!, _settings = null!, _subject = null!;
    private ViewfinderOverlay _overlay = null!;
    private double _toastUntil;
    private bool _capturing;
    private ColorRect _blink = null!;
    private double _blinkAt = -10;

    private static LabelSettings Style(int size, Color? colour = null) => new()
    {
        FontSize = size, FontColor = colour ?? Colors.White, OutlineSize = Math.Max(3, size / 5), OutlineColor = new Color(0, 0, 0, 0.75f),
    };

    public override void _Ready()
    {
        Layer = 10;
        _clock = new Label { LabelSettings = Style(24), Position = new Vector2(24, 16) };
        AddChild(_clock);
        _hints = new Label { LabelSettings = Style(17, new Color(1, 1, 1, 0.85f)) };
        _hints.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        _hints.Position = new Vector2(24, -24); _hints.GrowVertical = Control.GrowDirection.Begin;
        AddChild(_hints);
        _overlay = new ViewfinderOverlay { Viewfinder = Viewfinder, Visible = false };
        _overlay.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_overlay);
        _settings = new Label { LabelSettings = Style(22), Visible = false };
        _settings.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _settings.HorizontalAlignment = HorizontalAlignment.Right; _settings.GrowHorizontal = Control.GrowDirection.Begin; _settings.GrowVertical = Control.GrowDirection.Begin;
        _settings.Position = new Vector2(-24, -24);
        AddChild(_settings);
        _subject = new Label { LabelSettings = Style(26, new Color("#ffd166")), Visible = false, HorizontalAlignment = HorizontalAlignment.Center };
        _subject.SetAnchorsPreset(Control.LayoutPreset.CenterTop); _subject.GrowHorizontal = Control.GrowDirection.Both;
        _subject.Position = new Vector2(0, 40);
        AddChild(_subject);
        _toast = new Label { LabelSettings = Style(30, new Color("#9ef01a")), HorizontalAlignment = HorizontalAlignment.Center, Visible = false };
        _toast.SetAnchorsPreset(Control.LayoutPreset.CenterBottom); _toast.GrowHorizontal = Control.GrowDirection.Both; _toast.GrowVertical = Control.GrowDirection.Begin;
        _toast.Position = new Vector2(0, -110);
        AddChild(_toast);
        _blink = new ColorRect { Color = new Color(0, 0, 0, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _blink.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_blink);
        Viewfinder.PhotoTaken += OnPhoto;
        Viewfinder.Capturing += () => { _capturing = true; Refresh(); };
        Viewfinder.Captured += () => { _capturing = false; _blinkAt = Time.GetTicksMsec() / 1000.0; Refresh(); };
    }

    public override void _Process(double delta)
    {
        var g = Game.Instance;
        _clock.Text = $"{Tr("ui.day").Replace("{0}", (g.Clock.Now.Day + 1).ToString())}  {g.Clock.Now.Clock}     {Tr("ui.money")} ${g.Money}";
        var aiming = Viewfinder.Active;
        Refresh();
        _hints.Text = aiming
            ? $"{Tr("ui.hint.shoot")}   {Tr("ui.hint.lens")}   {Tr("ui.hint.focus")}   {Tr("ui.hint.shutter")}   {Tr("ui.hint.flash")}"
            : $"{Tr("ui.hint.aim")}   {Tr("ui.hint.mount")}   {Tr("ui.hint.review")}";
        if (aiming)
        {
            var vf = Viewfinder;
            _settings.Text = $"{Tr("ui.lens")} {vf.FocalMm:0} mm\n{Tr("ui.shutter")} 1/{1 / vf.ShutterSeconds:0}\n{Tr("ui.focus")} {vf.FocusDistance:0.0} m{(vf.Autofocus ? " AF" : " MF")}\n{Tr("ui.flash")} {(vf.Flash ? Tr("ui.on") : Tr("ui.off"))}";
            var s = vf.SubjectUnderCrosshair;
            _subject.Text = s is null ? "" : $"{s.Def.Name.Get(Game.Instance.Locale)}: {MomentName(s)}";
            _overlay.QueueRedraw();
        }
        var now = Time.GetTicksMsec() / 1000.0;
        if (_toast.Visible && now > _toastUntil) _toast.Visible = false;
        var sinceBlink = now - _blinkAt;
        _blink.Color = new Color(0, 0, 0, sinceBlink < 0.06 ? 1f : Mathf.Clamp(1f - (float)(sinceBlink - 0.06) / 0.18f, 0, 1));
    }

    private void Refresh()
    {
        var show = Viewfinder.Active && !_capturing;
        _overlay.Visible = show; _settings.Visible = show; _subject.Visible = show;
        _clock.Visible = !_capturing; _hints.Visible = !_capturing; _toast.Visible = _toast.Visible && !_capturing;
    }

    private static string MomentName(Celeb c) => c.Current is null ? "" : c.Current.MomentId.Replace('_', ' ');

    private void OnPhoto(int id)
    {
        var g = Game.Instance;
        var entry = g.Album.Photos.First(p => p.Id == id);
        var best = Sim.Economy.PriceModel.EstimateAll(entry.Score, g.Content, g.Clock.Now).FirstOrDefault();
        _toast.Text = entry.Score.HasSubject ? $"{Caption.For(entry.Score, g.Content, g.Locale)}  ~${best.Dollars}" : Tr("review.nobody");
        _toast.Visible = true;
        _toastUntil = Time.GetTicksMsec() / 1000.0 + 2.5;
    }
}

/// <summary>Frame corners, centre bracket (green when focused), and a subtle vignette.</summary>
public partial class ViewfinderOverlay : Control
{
    public Viewfinder Viewfinder { get; set; } = null!;

    public override void _Draw()
    {
        var size = Size;
        var white = new Color(1, 1, 1, 0.9f);
        var len = 40f; var m = 36f; var w = 3f;
        foreach (var (x, y, sx, sy) in new[] { (m, m, 1, 1), (size.X - m, m, -1, 1), (m, size.Y - m, 1, -1), (size.X - m, size.Y - m, -1, -1) })
        {
            DrawLine(new Vector2(x, y), new Vector2(x + sx * len, y), white, w);
            DrawLine(new Vector2(x, y), new Vector2(x, y + sy * len), white, w);
        }
        var c = size / 2; var r = 28f;
        var col = Viewfinder.FocusLocked ? new Color("#9ef01a") : new Color(1, 0.85f, 0.3f);
        DrawRect(new Rect2(c - new Vector2(r, r), new Vector2(2 * r, 2 * r)), col, false, 2);
        DrawLine(c - new Vector2(6, 0), c + new Vector2(6, 0), col, 2);
        DrawLine(c - new Vector2(0, 6), c + new Vector2(0, 6), col, 2);
        // Rule-of-thirds guides.
        var faint = new Color(1, 1, 1, 0.12f);
        DrawLine(new Vector2(size.X / 3, 0), new Vector2(size.X / 3, size.Y), faint, 1);
        DrawLine(new Vector2(2 * size.X / 3, 0), new Vector2(2 * size.X / 3, size.Y), faint, 1);
        DrawLine(new Vector2(0, size.Y / 3), new Vector2(size.X, size.Y / 3), faint, 1);
        DrawLine(new Vector2(0, 2 * size.Y / 3), new Vector2(size.X, 2 * size.Y / 3), faint, 1);
    }
}
