using Flash.App;
using Godot;

namespace Flash.Ui;

/// <summary>
/// What a cutscene and a filmed conversation put on screen: black bars top and bottom, the
/// subtitle in the lower one (who speaks and what), a title card (the game's logo, the end of an
/// act), the hint to hold Space to skip with its ring filling, and a fade to black between scenes.
/// </summary>
public partial class CutsceneUi : CanvasLayer
{
    public static CutsceneUi? Instance { get; private set; }

    private ColorRect _top = null!, _bottom = null!, _fade = null!;
    private Label _speaker = null!, _line = null!, _skip = null!;
    private Control _card = null!;
    private TextureRect _logo = null!;
    private VBoxContainer _actEnd = null!;
    private Label _actTitle = null!, _actSub = null!, _actMore = null!;
    private Control _ring = null!;
    private float _bars, _barsGoal, _skipHeld;
    private Tween? _type;

    public bool SkipShown { get; set; }
    /// <summary>0..1: how far the skip button has been held.</summary>
    public float SkipHeld { get => _skipHeld; set { _skipHeld = value; _ring.QueueRedraw(); } }

    public override void _Ready()
    {
        Instance = this;
        Layer = 35;
        ProcessMode = ProcessModeEnum.Always;
        _top = new ColorRect { Color = Colors.Black, MouseFilter = Control.MouseFilterEnum.Ignore };
        _bottom = new ColorRect { Color = Colors.Black, MouseFilter = Control.MouseFilterEnum.Ignore };
        AddChild(_top); AddChild(_bottom);
        _speaker = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 22, UiStyle.Gold), HorizontalAlignment = HorizontalAlignment.Center };
        _line = new Label
        {
            LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 26, UiStyle.Cream, 0, null, 4), HorizontalAlignment = HorizontalAlignment.Center,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        _line.LabelSettings.LineSpacing = -2;
        AddChild(_speaker); AddChild(_line);
        _card = new Control { MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false };
        _card.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(_card);
        _logo = new TextureRect
        {
            Texture = GD.Load<Texture2D>("res://assets/ui/logo.png"), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered, Visible = false,
        };
        _logo.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center);
        _logo.OffsetLeft = -380; _logo.OffsetRight = 380; _logo.OffsetTop = -220; _logo.OffsetBottom = 220;
        _card.AddChild(_logo);
        _actEnd = new VBoxContainer { Alignment = BoxContainer.AlignmentMode.Center, Visible = false };
        _actEnd.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        _actTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 92, UiStyle.Cream, 14, UiStyle.Ink), HorizontalAlignment = HorizontalAlignment.Center };
        _actSub = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 40, UiStyle.Gold, 10, UiStyle.Ink), HorizontalAlignment = HorizontalAlignment.Center };
        _actMore = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 24, new Color(UiStyle.Cream, 0.8f)), HorizontalAlignment = HorizontalAlignment.Center };
        _actEnd.AddChild(_actTitle); _actEnd.AddChild(_actSub); _actEnd.AddChild(new Control { CustomMinimumSize = new Vector2(0, 20) }); _actEnd.AddChild(_actMore);
        _card.AddChild(_actEnd);
        _skip = new Label { Text = Tr("story.cut.skip"), LabelSettings = UiStyle.Text(UiStyle.Mono, 15, new Color(UiStyle.Cream, 0.55f)), Visible = false };
        AddChild(_skip);
        _ring = new Control { MouseFilter = Control.MouseFilterEnum.Ignore, Size = new Vector2(30, 30) };
        _ring.Draw += () =>
        {
            if (!SkipShown) return;
            _ring.DrawArc(new Vector2(15, 15), 11, 0, Mathf.Tau, 32, new Color(1, 1, 1, 0.2f), 3, true);
            if (_skipHeld > 0) _ring.DrawArc(new Vector2(15, 15), 11, -Mathf.Pi / 2, -Mathf.Pi / 2 + Mathf.Tau * _skipHeld, 32, UiStyle.Gold, 3, true);
        };
        AddChild(_ring);
        _fade = new ColorRect { Color = new Color(0, 0, 0, 0), MouseFilter = Control.MouseFilterEnum.Ignore };
        _fade.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        AddChild(_fade);
        Layout();
    }

    public override void _ExitTree() { if (Instance == this) Instance = null; }

    /// <summary>The black bars in (a cutscene, a filmed conversation) or out.</summary>
    public void Bars(bool on) => _barsGoal = on ? 1 : 0;

    /// <summary>A subtitle (null clears it); <paramref name="seconds"/>: how long the words take to appear.</summary>
    public void Subtitle(string? speaker, string? text, float seconds = 0.8f, Color? colour = null)
    {
        _speaker.Text = speaker?.ToUpperInvariant() ?? "";
        _speaker.LabelSettings.FontColor = colour ?? UiStyle.Gold;
        _line.Text = text ?? "";
        _type?.Kill();
        _line.VisibleRatio = 0;
        if (text is null) return;
        _type = CreateTween();
        _type.TweenProperty(_line, "visible_ratio", 1f, Mathf.Max(0.2f, seconds));
    }

    /// <summary>Shows the whole line at once (Space pressed while it was typing).</summary>
    public void Finish() { _type?.Kill(); _line.VisibleRatio = 1; }

    public bool Typing => _line.VisibleRatio < 1 && _line.Text.Length > 0;

    /// <summary>A title card: "logo", "act_end", or null for none.</summary>
    public void Card(string? kind)
    {
        _card.Visible = kind is not null;
        _logo.Visible = kind == "logo";
        _actEnd.Visible = kind == "act_end";
        if (kind == "act_end")
        {
            _actTitle.Text = Tr("story.cut.act_end.title");
            _actSub.Text = Tr("story.cut.act_end.subtitle").ToUpperInvariant();
            _actMore.Text = Tr("story.act1.end");
        }
        if (kind is null) return;
        _card.Modulate = new Color(1, 1, 1, 0);
        _card.Scale = Vector2.One;
        var tw = CreateTween();
        tw.TweenProperty(_card, "modulate:a", 1f, 0.6f).SetTrans(Tween.TransitionType.Sine);
    }

    /// <summary>To black (1) or back (0) over a moment.</summary>
    public Tween Fade(float to, float seconds)
    {
        var tw = CreateTween();
        tw.TweenProperty(_fade, "color:a", to, seconds).SetTrans(Tween.TransitionType.Sine);
        return tw;
    }

    private void Layout()
    {
        var size = GetViewport().GetVisibleRect().Size;
        var h = size.Y * 0.13f * _bars;
        _top.Position = Vector2.Zero; _top.Size = new Vector2(size.X, h);
        _bottom.Position = new Vector2(0, size.Y - h); _bottom.Size = new Vector2(size.X, h);
        // the words in the lower bar: the name over them in the speaker's colour
        var barH = size.Y * 0.13f;
        _speaker.Position = new Vector2(size.X * 0.14f, size.Y - barH + 6); _speaker.Size = new Vector2(size.X * 0.72f, 26);
        _line.Position = new Vector2(size.X * 0.14f, size.Y - barH + 32); _line.Size = new Vector2(size.X * 0.72f, 80);
        _skip.Position = new Vector2(size.X - 300, 18);
        _ring.Position = new Vector2(size.X - 345, 11);
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CutsceneUi.frame");
        _bars = Mathf.MoveToward(_bars, _barsGoal, (float)delta * 2.2f);
        _skip.Visible = SkipShown;
        _speaker.Visible = _line.Visible = _bars > 0.5f || _card.Visible;
        Layout();
    }
}
