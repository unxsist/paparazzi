using Godot;

namespace Flash.Ui;

/// <summary>
/// Lou's phone, for the messages people send him: it slides in from the right, the sender's face
/// live in a round avatar, a typing "…" and then the message, as a voice note with its waveform
/// moving while it plays and the words under it. Slides away when he has read it.
/// </summary>
public partial class PhoneUi : Control
{
    private PanelContainer _body = null!;
    private Control _avatar = null!;
    private TextureRect _face = null!;
    private Label _name = null!, _status = null!, _clock = null!;
    private VBoxContainer _chat = null!;
    private Control _footer = null!;
    private PortraitStudio? _studio;
    private string? _who;
    private Tween? _slide;
    private Waveform? _wave;
    public const float Width = 372, Height = 640;

    public bool Open { get; private set; }
    /// <summary>A phone is up somewhere (the minimap steps aside for it).</summary>
    public static bool AnyOpen { get; private set; }

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        SetAnchorsPreset(LayoutPreset.CenterRight);
        Size = new Vector2(Width, Height);
        CustomMinimumSize = Size;
        Position = new Vector2(GetViewportRect().Size.X + 40, (GetViewportRect().Size.Y - Height) / 2);
        Visible = false;
        // the handset: a dark rounded body, the screen inset in it
        _body = new PanelContainer { Size = Size, MouseFilter = MouseFilterEnum.Ignore };
        var shell = new StyleBoxFlat { BgColor = new Color("#151210"), BorderColor = new Color("#3a322b"), AntiAliasing = true, ShadowColor = new Color(0, 0, 0, 0.5f), ShadowSize = 26, ShadowOffset = new Vector2(-6, 12) };
        shell.SetCornerRadiusAll(52); shell.SetBorderWidthAll(3); shell.SetContentMarginAll(12);
        _body.AddThemeStyleboxOverride("panel", shell);
        AddChild(_body);
        var screen = new PanelContainer { MouseFilter = MouseFilterEnum.Ignore };
        var glass = new StyleBoxFlat { BgColor = new Color("#f3ebde"), AntiAliasing = true };
        glass.SetCornerRadiusAll(42);
        screen.AddThemeStyleboxOverride("panel", glass);
        _body.AddChild(screen);
        var col = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        col.AddThemeConstantOverride("separation", 0);
        screen.AddChild(col);
        // the status bar and the chat's header
        var header = new PanelContainer { MouseFilter = MouseFilterEnum.Ignore };
        var hb = new StyleBoxFlat { BgColor = new Color("#1f1b18"), AntiAliasing = true, CornerRadiusTopLeft = 42, CornerRadiusTopRight = 42 };
        hb.ContentMarginLeft = 18; hb.ContentMarginRight = 18; hb.ContentMarginTop = 12; hb.ContentMarginBottom = 14;
        header.AddThemeStyleboxOverride("panel", hb);
        col.AddChild(header);
        var hcol = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        header.AddChild(hcol);
        var bar = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        _clock = HudKit.Text("", UiStyle.Mono, 13, new Color(UiStyle.Cream, 0.8f));
        bar.AddChild(_clock);
        bar.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill, MouseFilter = MouseFilterEnum.Ignore });
        bar.AddChild(HudKit.Text("●●●  ▮▮▮▯", UiStyle.Mono, 12, new Color(UiStyle.Cream, 0.7f)));
        hcol.AddChild(bar);
        var who = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        who.AddThemeConstantOverride("separation", 12);
        _avatar = new Control { CustomMinimumSize = new Vector2(58, 58), ClipChildren = ClipChildrenMode.Only, MouseFilter = MouseFilterEnum.Ignore };
        _avatar.Draw += () => _avatar.DrawCircle(new Vector2(29, 29), 29, new Color("#3b332c"));
        _face = new TextureRect { Size = new Vector2(58, 58), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCovered, MouseFilter = MouseFilterEnum.Ignore };
        _avatar.AddChild(_face);
        var ring = new Control { CustomMinimumSize = new Vector2(58, 58), Position = Vector2.Zero, MouseFilter = MouseFilterEnum.Ignore };
        who.AddChild(_avatar);
        var names = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore, SizeFlagsVertical = SizeFlags.ShrinkCenter };
        names.AddThemeConstantOverride("separation", -2);
        _name = HudKit.Text("", UiStyle.Anton, 25, UiStyle.Cream);
        _status = HudKit.Text("", UiStyle.Nunito(700), 14, UiStyle.Teal);
        names.AddChild(_name); names.AddChild(_status);
        who.AddChild(names);
        hcol.AddChild(who);
        _ = ring;
        // the messages
        var chatPad = new MarginContainer { SizeFlagsVertical = SizeFlags.ExpandFill, MouseFilter = MouseFilterEnum.Ignore };
        foreach (var (side, v) in new[] { ("margin_left", 16), ("margin_right", 16), ("margin_top", 18), ("margin_bottom", 8) }) chatPad.AddThemeConstantOverride(side, v);
        col.AddChild(chatPad);
        _chat = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End };
        _chat.AddThemeConstantOverride("separation", 10);
        chatPad.AddChild(_chat);
        // what Space does
        var foot = new MarginContainer { MouseFilter = MouseFilterEnum.Ignore };
        foreach (var (side, v) in new[] { ("margin_left", 18), ("margin_right", 18), ("margin_top", 6), ("margin_bottom", 22) }) foot.AddThemeConstantOverride(side, v);
        col.AddChild(foot);
        var fr = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End };
        fr.AddThemeConstantOverride("separation", 8);
        fr.AddChild(HudKit.Keys("Space", "A", 13));
        fr.AddChild(HudKit.Text(Tr("ui.prompt.continue"), UiStyle.Nunito(800), 15, new Color(UiStyle.Ink, 0.7f)));
        foot.AddChild(fr);
        _footer = fr;
    }

    /// <summary>The phone comes up with a chat from <paramref name="who"/> (an id: their face) named <paramref name="name"/>.</summary>
    public void Show(string? who, string name)
    {
        Open = true;
        AnyOpen = true;
        Visible = true;
        foreach (var c in _chat.GetChildren()) c.QueueFree();
        _name.Text = name;
        _status.Text = Tr("ui.phone.online");
        _clock.Text = Flash.App.Game.Instance.Clock.Now.Clock;
        if (who != _who)
        {
            _who = who;
            _studio?.QueueFree();
            _studio = null;
            _face.Texture = null;
            if (HudKit.ModelOf(who) is { } model && Flash.World.Kit.Exists(model))
            {
                _studio = new PortraitStudio { Model = model, Expression = "smile", Turn = 12, Rim = HudKit.Of(who), Live = true, Pixels = 192 };
                AddChild(_studio);
                _face.Texture = _studio.GetTexture();
            }
        }
        if (_studio is not null) _studio.RenderTargetUpdateMode = SubViewport.UpdateMode.Always;
        var screen = GetViewportRect().Size;
        Position = new Vector2(screen.X + 40, (screen.Y - Height) / 2 - 20);
        _slide?.Kill();
        _slide = CreateTween();
        _slide.TweenProperty(this, "position:x", screen.X - Width - 46, 0.45f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
    }

    /// <summary>A message arrives: "…" for a moment, then the bubble (a voice note with the words when it is spoken).</summary>
    public void Message(string text, AudioStream? voice)
    {
        var typing = Bubble(null, null);
        var dots = (Label)typing.GetChild(0);
        var tw = CreateTween().SetLoops(3);
        tw.TweenCallback(Callable.From(() => dots.Text = "•")).SetDelay(0.12f);
        tw.TweenCallback(Callable.From(() => dots.Text = "• •")).SetDelay(0.12f);
        tw.TweenCallback(Callable.From(() => dots.Text = "• • •")).SetDelay(0.12f);
        tw.Finished += () =>
        {
            typing.QueueFree();
            var b = Bubble(text, voice);
            b.Modulate = new Color(1, 1, 1, 0);
            b.Scale = new Vector2(0.92f, 0.92f);
            var pop = CreateTween();
            pop.TweenProperty(b, "modulate:a", 1f, 0.18f);
            pop.Parallel().TweenProperty(b, "scale", Vector2.One, 0.22f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
            Flash.Audio.Sounds.Play("phone", -10, 1.15f);
        };
        _status.Text = voice is not null ? Tr("ui.phone.voice") : Tr("ui.phone.typing");
    }

    private PanelContainer Bubble(string? text, AudioStream? voice)
    {
        var b = new PanelContainer { MouseFilter = MouseFilterEnum.Ignore, SizeFlagsHorizontal = SizeFlags.ShrinkBegin };
        var box = new StyleBoxFlat { BgColor = Colors.White, AntiAliasing = true, CornerRadiusTopLeft = 6, CornerRadiusTopRight = 20, CornerRadiusBottomLeft = 20, CornerRadiusBottomRight = 20, ShadowColor = new Color(0, 0, 0, 0.1f), ShadowSize = 4, ShadowOffset = new Vector2(0, 2) };
        box.ContentMarginLeft = 16; box.ContentMarginRight = 16; box.ContentMarginTop = 11; box.ContentMarginBottom = 12;
        b.AddThemeStyleboxOverride("panel", box);
        if (text is null)
        {
            b.AddChild(HudKit.Text("•", UiStyle.Anton, 22, new Color(UiStyle.Ink, 0.5f)));
            _chat.AddChild(b);
            return b;
        }
        var col = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        col.AddThemeConstantOverride("separation", 8);
        b.AddChild(col);
        if (voice is not null)
        {
            var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
            row.AddThemeConstantOverride("separation", 10);
            row.AddChild(new PlayDisc { CustomMinimumSize = new Vector2(30, 30) });
            _wave = new Waveform { CustomMinimumSize = new Vector2(170, 30), Seconds = (float)voice.GetLength() };
            row.AddChild(_wave);
            row.AddChild(HudKit.Text($"0:{(int)Math.Ceiling(voice.GetLength()):00}", UiStyle.Mono, 12, new Color(UiStyle.Ink, 0.55f)));
            col.AddChild(row);
        }
        var words = new Label
        {
            Text = text, LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 18, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(262, 0), MouseFilter = MouseFilterEnum.Ignore,
        };
        col.AddChild(words);
        _chat.AddChild(b);
        return b;
    }

    /// <summary>The voice note is playing (its waveform moves, the face talks).</summary>
    public void Playing(bool on, double t)
    {
        if (_wave is not null) { _wave.Progress = on ? (float)t : _wave.Progress; _wave.QueueRedraw(); }
        if (_studio is not null) _studio.Talking = on;
    }

    /// <summary>Away again.</summary>
    public void Hide(Action? then = null)
    {
        if (!Open) { then?.Invoke(); return; }
        Open = false;
        AnyOpen = false;
        if (_studio is not null) _studio.Talking = false;
        var screen = GetViewportRect().Size;
        _slide?.Kill();
        _slide = CreateTween();
        _slide.TweenProperty(this, "position:x", screen.X + 40, 0.32f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.In);
        _slide.TweenCallback(Callable.From(() =>
        {
            Visible = false;
            if (_studio is not null) _studio.RenderTargetUpdateMode = SubViewport.UpdateMode.Disabled;
        }));
        then?.Invoke();
    }
}

/// <summary>A voice note's play button.</summary>
public partial class PlayDisc : Control
{
    public override void _Draw()
    {
        var c = Size / 2;
        DrawCircle(c, Size.X / 2, UiStyle.Teal);
        DrawColoredPolygon(new[] { c + new Vector2(-4, -7), c + new Vector2(8, 0), c + new Vector2(-4, 7) }, Colors.White);
    }
}

/// <summary>A voice note's waveform: bars, the played part in the accent colour.</summary>
public partial class Waveform : Control
{
    public float Seconds { get; set; } = 2;
    public float Progress { get; set; }
    private float[]? _bars;

    public override void _Draw()
    {
        var n = 28;
        _bars ??= Enumerable.Range(0, n).Select(i => 0.25f + 0.75f * Mathf.Abs(Mathf.Sin(i * 1.7f) * Mathf.Cos(i * 0.6f + 1))).ToArray();
        var w = Size.X / n;
        var played = Mathf.Clamp(Progress / Mathf.Max(Seconds, 0.01f), 0, 1);
        for (var i = 0; i < n; i++)
        {
            var on = i / (float)n < played;
            var h = _bars[i] * Size.Y * (on ? 1f : 0.85f);
            DrawRect(new Rect2(i * w + 1, (Size.Y - h) / 2, w - 2.5f, h), on ? UiStyle.Teal : new Color(UiStyle.Ink, 0.22f));
        }
    }
}
