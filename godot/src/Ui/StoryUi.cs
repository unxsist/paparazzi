using Flash.App;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The story on screen (driven by Story.MissionDirector): a short note at the top when the objective
/// changes (the details are on the mission screen, M); what Space does here, as a hint pill;
/// messages on Lou's phone; the words of a filmed conversation as subtitles; choices as
/// cards that say which way they push his reputation; a title card when a mission starts, a stamp
/// when it is done; an arrow at the screen's edge toward an objective out of view. Hidden behind
/// the viewfinder (photos never show it).
/// </summary>
public partial class StoryUi : CanvasLayer
{
    public Flash.Cameras.Viewfinder Viewfinder { get; set; } = null!;

    /// <summary>A conversation, message or choice is up.</summary>
    public bool Busy => _talking || _choice.Visible;
    /// <summary>The frame the last one closed (its Space press must not start the next thing).</summary>
    public ulong ClosedFrame { get; private set; }

    /// <summary>A line of a conversation or a message: who (their name and id), the words, the string key (its voice), their mouth.</summary>
    public sealed record SayLine(string Speaker, string Text, string? Key = null, string? Who = null, Action<bool>? Speaking = null);

    /// <summary>An option of a choice: its words and, perhaps, the reputation it feeds.</summary>
    public sealed record Option(string Text, string? Tag = null, Color? TagColour = null);

    private Control _root = null!;
    private PanelContainer _note = null!, _box = null!, _choice = null!;
    private HintPill _prompt = null!;
    private Label _noteTitle = null!, _noteText = null!;
    private Tween? _noteTween;
    private Label _boxSpeaker = null!, _boxLine = null!, _choiceSpeaker = null!, _choiceLine = null!;
    private VBoxContainer _options = null!;
    private PhoneUi _phoneUi = null!;
    private EdgeArrow _arrow = null!;
    private Control _card = null!;
    private Label _cardKicker = null!, _cardTitle = null!;
    private ColorRect _cardRule = null!, _cardBand = null!;
    private Stamp _stamp = null!;
    private Label _stampMoney = null!;
    private string _objectiveKey = "";

    private List<SayLine> _lines = new();
    private bool _talking, _cinematic, _phone;
    private Action<SayLine>? _onLine;
    private AudioStreamPlayer _voice = null!;
    private double _autoIn = -1;
    private int _lineIndex;
    private Action? _onDone;
    private ulong _openedFrame;
    private Tween? _type;
    private readonly Queue<(string Kicker, string Title, string Money)> _banners = new();
    private double _bannerLeft;
    private double _choiceReady;
    private (string Act, string Title, int Number)? _pendingCard;
    private Input.MouseModeEnum _mouseBefore;

    public override void _Ready()
    {
        Layer = 12;
        Settings.Bus("Voice");
        _voice = new AudioStreamPlayer { Name = "Voice", Bus = "Voice" };
        AddChild(_voice);
        _root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_root);

        // the objective, for a few seconds when it changes: the mission's name over it, a red pin beside it
        _note = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _note.AddThemeStyleboxOverride("panel", HudKit.Pill(radius: 18, padX: 16, padY: 10));
        var nr = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; nr.AddThemeConstantOverride("separation", 14);
        nr.AddChild(new Icon { Glyph = "pin", Colour = new Color("#f0403f"), Inner = HudKit.Panel, CustomMinimumSize = new Vector2(26, 32), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
        var nc = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; nc.AddThemeConstantOverride("separation", -2);
        _noteTitle = HudKit.Text("", UiStyle.Anton, 17, UiStyle.Gold);
        _noteText = HudKit.Text("", UiStyle.Nunito(800), 21, UiStyle.Cream);
        nc.AddChild(_noteTitle); nc.AddChild(_noteText);
        nr.AddChild(nc);
        _note.AddChild(nr);
        _note.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _note.GrowHorizontal = Control.GrowDirection.Both;
        _note.OffsetTop = 28;
        _root.AddChild(_note);

        // what Space does here, a hint pill at the foot of the screen in the middle
        _prompt = HudKit.Hint("Space", "A", "");
        _prompt.Visible = false;
        _prompt.SetAnchorsPreset(Control.LayoutPreset.CenterBottom);
        _prompt.GrowHorizontal = Control.GrowDirection.Both; _prompt.GrowVertical = Control.GrowDirection.Begin;
        _prompt.OffsetBottom = -Hud.Margin; _prompt.OffsetTop = -Hud.Margin;
        _root.AddChild(_prompt);

        // a conversation that is not filmed (no county round it): a dark box at the foot of the screen
        _box = Bottom(out var bc);
        _boxSpeaker = HudKit.Text("", UiStyle.Anton, 24, UiStyle.Gold);
        _boxLine = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 24, UiStyle.Cream), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(760, 60) };
        var hint = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.End }; hint.AddThemeConstantOverride("separation", 8);
        hint.AddChild(HudKit.Keys("Space", "A", 13));
        hint.AddChild(HudKit.Text(Tr("ui.prompt.continue"), UiStyle.Nunito(700), 15, new Color(UiStyle.Cream, 0.6f)));
        bc.AddChild(_boxSpeaker); bc.AddChild(_boxLine); bc.AddChild(hint);
        _box.GuiInput += e => { if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) Advance(); };

        // the phone
        _phoneUi = new PhoneUi { Name = "Phone" };
        _root.AddChild(_phoneUi);

        // a choice: who asks, then the options as cards
        _choice = Bottom(out var cc);
        _choiceSpeaker = HudKit.Text("", UiStyle.Anton, 24, UiStyle.Gold);
        _choiceLine = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 23, UiStyle.Cream), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(760, 0) };
        _options = new VBoxContainer(); _options.AddThemeConstantOverride("separation", 8);
        cc.AddChild(_choiceSpeaker); cc.AddChild(_choiceLine); cc.AddChild(new Control { CustomMinimumSize = new Vector2(0, 6) }); cc.AddChild(_options);

        // the mission's title card: a dark band across the middle, the act over the title, a red line under it
        _card = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _card.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        _cardBand = new ColorRect { Color = new Color(0, 0, 0, 0.45f), MouseFilter = Control.MouseFilterEnum.Ignore };
        _cardBand.SetAnchorsPreset(Control.LayoutPreset.HcenterWide);
        _cardBand.OffsetTop = -120; _cardBand.OffsetBottom = 60;
        _card.AddChild(_cardBand);
        var cardCol = new VBoxContainer { Alignment = BoxContainer.AlignmentMode.Center, MouseFilter = Control.MouseFilterEnum.Ignore };
        cardCol.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center);
        cardCol.OffsetLeft = -700; cardCol.OffsetRight = 700; cardCol.OffsetTop = -130; cardCol.OffsetBottom = 70;
        _cardKicker = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 24, UiStyle.Gold, 8, new Color(UiStyle.Ink, 0.9f)), HorizontalAlignment = HorizontalAlignment.Center };
        _cardTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 92, UiStyle.Cream, 18, new Color(UiStyle.Ink, 0.95f)), HorizontalAlignment = HorizontalAlignment.Center };
        _cardRule = new ColorRect { Color = UiStyle.Tabloid, CustomMinimumSize = new Vector2(560, 6), SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter, PivotOffset = new Vector2(280, 3) };
        cardCol.AddChild(_cardKicker); cardCol.AddChild(_cardTitle); cardCol.AddChild(_cardRule);
        _card.AddChild(cardCol);
        _root.AddChild(_card);

        // the stamp: MISSION COMPLETE slammed down, the money under it
        _stamp = new Stamp { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore, RotationDegrees = -6 };
        _stamp.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _stamp.OffsetTop = 230;
        _root.AddChild(_stamp);
        _stampMoney = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 46, new Color("#9ef01a"), 12, UiStyle.Ink), HorizontalAlignment = HorizontalAlignment.Center, Visible = false };
        _stampMoney.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _stampMoney.GrowHorizontal = Control.GrowDirection.Both;
        _stampMoney.OffsetTop = 320;
        _root.AddChild(_stampMoney);

        _arrow = new EdgeArrow { MouseFilter = Control.MouseFilterEnum.Ignore };
        _arrow.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(_arrow);
    }

    private PanelContainer Bottom(out VBoxContainer column)
    {
        var panel = new PanelContainer { Visible = false };
        panel.AddThemeStyleboxOverride("panel", HudKit.Card(UiStyle.Gold, top: true, radius: 20, padX: 30, padY: 20));
        column = new VBoxContainer(); column.AddThemeConstantOverride("separation", 6);
        panel.AddChild(column);
        panel.SetAnchorsPreset(Control.LayoutPreset.CenterBottom);
        panel.GrowHorizontal = Control.GrowDirection.Both; panel.GrowVertical = Control.GrowDirection.Begin;
        panel.OffsetBottom = -150;
        _root.AddChild(panel);
        return panel;
    }

    // ---------------------------------------------------------------- the objective

    /// <summary>
    /// The objective (null: none) with the mission's title (and its act, how far, a tip: the mission
    /// screen shows those). A new objective shows for a few seconds at the top, with a soft tick.
    /// </summary>
    public void SetObjective(string? title, string? text, float? metres, string? tip = null, string? act = null)
    {
        if (text is null) return;
        // the same words with other numbers in them ("$1200 so far") are not a new objective
        var key = System.Text.RegularExpressions.Regex.Replace(text, "[0-9]", "");
        if (key == _objectiveKey) return;
        _objectiveKey = key;
        _noteTitle.Text = (title ?? "").ToUpperInvariant();
        _noteTitle.Visible = !string.IsNullOrEmpty(title);
        _noteText.Text = text;
        Flash.Audio.Sounds.Play("click", -14, 1.4f);
        _note.Visible = true;
        _note.Modulate = new Color(1, 1, 1, 0);
        _note.Scale = Vector2.One;
        _noteTween?.Kill();
        _noteTween = CreateTween();
        _noteTween.TweenInterval(0.4f);   // after the line that set it has gone
        _noteTween.TweenProperty(_note, "modulate:a", 1f, 0.3f);
        _noteTween.TweenInterval(4.2f);
        _noteTween.TweenProperty(_note, "modulate:a", 0f, 0.6f);
        _noteTween.TweenCallback(Callable.From(() => _note.Visible = false));
    }

    /// <summary>What Space does here (null: nothing).</summary>
    public void SetPrompt(string? text)
    {
        var show = text is not null && !Busy;
        if (show && !_prompt.Visible)
        {
            _prompt.Modulate = new Color(1, 1, 1, 0);
            CreateTween().TweenProperty(_prompt, "modulate:a", 1f, 0.2f);
        }
        _prompt.Visible = show;
        if (text is not null) _prompt.Caption = text;
    }

    /// <summary>Where the objective is: the arrow at the edge points there when it is out of view.</summary>
    public void SetTarget(Vector3? target) => _arrow.Target = target;

    // ---------------------------------------------------------------- conversations and messages

    /// <summary>
    /// A conversation (or, with <paramref name="phone"/>, a message on the phone): the lines one by
    /// one, each spoken when it has a voice (and then moving on by itself), Space or a click for the
    /// next; <paramref name="done"/> after the last. <paramref name="cinematic"/>: filmed (the
    /// Cinema frames each speaker, <paramref name="onLine"/> says who), the words as subtitles.
    /// </summary>
    public void Say(IEnumerable<SayLine> lines, bool phone, Action done, bool cinematic = false, Action<SayLine>? onLine = null)
    {
        _lines = lines.ToList();
        if (_lines.Count == 0) { done(); return; }
        _lineIndex = 0;
        _onDone = done;
        _phone = phone && !cinematic;
        _cinematic = cinematic;
        _onLine = onLine;
        _openedFrame = Engine.GetProcessFrames();
        _talking = true;
        _box.Visible = !_phone && !cinematic;
        _prompt.Visible = false;
        // a call on the phone leaves Lou riding (steer, throttle, brake); face to face and filmed talks hold him
        Game.Instance.Talking = !_phone;
        if (_phone)
        {
            Flash.Audio.Sounds.Play("phone");
            _phoneUi.Show(_lines[0].Who, _lines[0].Speaker);
        }
        ShowLine();
    }

    private void ShowLine()
    {
        var line = _lines[_lineIndex];
        var (speaker, text, key, who, speaking) = line;
        foreach (var l in _lines) l.Speaking?.Invoke(false);
        speaking?.Invoke(true);
        var voice = key is null ? null : Flash.Audio.Voice.For(key);
        _voice.Stop();
        var typing = Mathf.Clamp(text.Length / 70f, 0.25f, 2.2f);
        _autoIn = -1;
        // a message's voice note starts once its bubble is in (the "…" first)
        var delay = _phone ? 1.15 : 0;
        if (voice is not null)
        {
            _voice.Stream = voice;
            if (delay > 0) GetTree().CreateTimer(delay).Timeout += () => { if (_talking && _voice.Stream == voice) _voice.Play(); };
            else _voice.Play();
            typing = (float)voice.GetLength() * 0.85f;
            _autoIn = voice.GetLength() + delay + (_cinematic ? 0.45 : 1.1);
        }
        if (Flash.Audio.Music.Instance is { } m) m.Ducked = voice is not null;
        if (_phone) _phoneUi.Message(text, voice);
        else if (_cinematic) CutsceneUi.Instance?.Subtitle(speaker, text, typing, HudKit.Of(who));
        else
        {
            _boxSpeaker.Text = speaker.ToUpperInvariant();
            _boxSpeaker.LabelSettings.FontColor = HudKit.Of(who);
            _boxLine.Text = text;
            _boxLine.VisibleRatio = 0;
            _type?.Kill();
            _type = CreateTween();
            _type.TweenProperty(_boxLine, "visible_ratio", 1f, typing);
            _type.TweenCallback(Callable.From(() => speaking?.Invoke(false)));
        }
        _onLine?.Invoke(line);
    }

    private bool LineTyping => _cinematic ? CutsceneUi.Instance?.Typing == true : !_phone && _boxLine.VisibleRatio < 1;

    private void Advance(bool auto = false)
    {
        if (!_talking || Engine.GetProcessFrames() == _openedFrame) return;
        // (on the phone a press goes straight to the next message: finishing the typing first read as "nothing happened")
        if (!auto && LineTyping && !_phone)
        {
            // the rest of the line at once
            _type?.Kill(); _boxLine.VisibleRatio = 1; CutsceneUi.Instance?.Finish();
            _lines[_lineIndex].Speaking?.Invoke(false);
            return;
        }
        Flash.Audio.Sounds.Play("click", -16, 1.2f);
        if (Settings.Harness) GD.Print($"story ui: line {_lineIndex + 1} of {_lines.Count} done ({(auto ? "auto" : "pressed")})");
        if (++_lineIndex < _lines.Count) { ShowLine(); return; }
        foreach (var l in _lines) l.Speaking?.Invoke(false);
        _voice.Stop();
        _autoIn = -1;
        if (Flash.Audio.Music.Instance is { } m) m.Ducked = false;
        if (_cinematic) CutsceneUi.Instance?.Subtitle(null, null);
        if (_phone) _phoneUi.Hide();
        _box.Visible = false;
        _talking = false;
        Game.Instance.Talking = false;
        ClosedFrame = Engine.GetProcessFrames();
        var done = _onDone; _onDone = null;
        done?.Invoke();
    }

    // ---------------------------------------------------------------- choices

    /// <summary>A choice: who asks and what, then the options; <paramref name="chose"/> gets the option's index.</summary>
    public void Choose(string speaker, string text, IReadOnlyList<Option> options, Action<int> chose, string? who = null)
    {
        _choiceSpeaker.Text = speaker.ToUpperInvariant();
        _choiceSpeaker.LabelSettings.FontColor = HudKit.Of(who);
        _choiceLine.Text = text;
        foreach (var c in _options.GetChildren()) c.QueueFree();
        _choiceReady = Time.GetTicksMsec() / 1000.0 + 0.35;   // the press that closed the last line does not pick an option
        Button? first = null;
        for (var i = 0; i < options.Count; i++)
        {
            var index = i;
            var o = options[i];
            var b = new Button { CustomMinimumSize = new Vector2(0, 56), FocusMode = Control.FocusModeEnum.All };
            b.AddThemeStyleboxOverride("normal", OptionBox(new Color(1, 1, 1, 0.06f), new Color(1, 1, 1, 0.12f)));
            b.AddThemeStyleboxOverride("hover", OptionBox(new Color(UiStyle.Gold, 0.22f), UiStyle.Gold));
            b.AddThemeStyleboxOverride("focus", OptionBox(new Color(UiStyle.Gold, 0.22f), UiStyle.Gold));
            b.AddThemeStyleboxOverride("pressed", OptionBox(new Color(UiStyle.Tabloid, 0.5f), UiStyle.Tabloid));
            var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
            row.AddThemeConstantOverride("separation", 14);
            row.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            row.OffsetLeft = 14; row.OffsetRight = -14;
            var cap = new Keycap { Text = $"{i + 1}", FontSize = 15, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
            row.AddChild(cap);
            var words = HudKit.Text(o.Text, UiStyle.Nunito(800), 21, UiStyle.Cream);
            words.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            words.VerticalAlignment = VerticalAlignment.Center;
            row.AddChild(words);
            if (o.Tag is not null)
            {
                var pill = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
                var pb = new StyleBoxFlat { BgColor = new Color(o.TagColour ?? UiStyle.Teal, 0.22f), BorderColor = o.TagColour ?? UiStyle.Teal, AntiAliasing = true };
                pb.SetCornerRadiusAll(12); pb.SetBorderWidthAll(2); pb.ContentMarginLeft = 10; pb.ContentMarginRight = 10; pb.ContentMarginTop = 2; pb.ContentMarginBottom = 2;
                pill.AddThemeStyleboxOverride("panel", pb);
                pill.AddChild(HudKit.Text(o.Tag, UiStyle.Anton, 15, o.TagColour ?? UiStyle.Teal));
                row.AddChild(pill);
            }
            b.AddChild(row);
            b.Pressed += () => { Flash.Audio.Sounds.Play("click", -6); Pick(index, chose); };
            b.FocusEntered += () => Flash.Audio.Sounds.Play("click", -20, 1.4f);
            b.MouseEntered += () => b.GrabFocus();
            _options.AddChild(b);
            first ??= b;
        }
        _choice.Visible = true;
        _choice.Modulate = new Color(1, 1, 1, 0);
        CreateTween().TweenProperty(_choice, "modulate:a", 1f, 0.25f);
        _prompt.Visible = false;
        Game.Instance.Talking = true;
        _mouseBefore = Input.MouseMode;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        first?.CallDeferred(Control.MethodName.GrabFocus);
    }

    private static StyleBoxFlat OptionBox(Color bg, Color border)
    {
        var s = new StyleBoxFlat { BgColor = bg, BorderColor = border, AntiAliasing = true };
        s.SetCornerRadiusAll(14); s.SetBorderWidthAll(2);
        return s;
    }

    private void Pick(int index, Action<int> chose)
    {
        if (!_choice.Visible || Time.GetTicksMsec() / 1000.0 < _choiceReady) return;
        _choice.Visible = false;
        Game.Instance.Talking = false;
        ClosedFrame = Engine.GetProcessFrames();
        Input.MouseMode = _mouseBefore;
        chose(index);
    }

    // ---------------------------------------------------------------- titles and stamps

    /// <summary>
    /// A mission's title, big in the middle of the screen for a moment: the act and the mission's
    /// number over it, a line drawn under it. Play goes on underneath.
    /// </summary>
    public void TitleCard(string act, string title, int number)
    {
        // after the stamp of the mission just done, not over it
        if (_stamp.Visible || _banners.Count > 0) { _pendingCard = (act, title, number); return; }
        _cardKicker.Text = $"{act}   ·   {Tr("ui.mission.number").Replace("{0}", number.ToString())}";
        _cardTitle.Text = title;
        _card.Visible = true;
        Flash.Audio.Sounds.Play("whoosh", -8);
        _card.Modulate = new Color(1, 1, 1, 0);
        _cardRule.Scale = new Vector2(0, 1);
        _cardTitle.Scale = new Vector2(1.08f, 1.08f);
        _cardTitle.PivotOffset = _cardTitle.Size / 2;
        var tw = CreateTween();
        tw.TweenProperty(_card, "modulate:a", 1f, 0.35f);
        tw.Parallel().TweenProperty(_cardTitle, "scale", Vector2.One, 0.6f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.Out);
        tw.Parallel().TweenProperty(_cardRule, "scale:x", 1f, 0.7f).SetTrans(Tween.TransitionType.Cubic).SetEase(Tween.EaseType.Out);
        tw.TweenInterval(2.6f);
        tw.TweenProperty(_card, "modulate:a", 0f, 0.6f);
        tw.TweenCallback(Callable.From(() => _card.Visible = false));
    }

    /// <summary>A stamp across the top for a few seconds (queued behind the one showing): the kicker stamped, the title under it, the money.</summary>
    public void Banner(string kicker, string title, string money = "") => _banners.Enqueue((kicker, title, money));

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("story ui");
        var g = Game.Instance;
        var aiming = Viewfinder.Active;
        // the conversation goes on under a cutscene's bars (its words are the subtitles then)
        if (_talking && Input.IsActionJustPressed(global::Flash.App.Names.Of("interact"))) Advance();
        if (_talking && _autoIn > 0)
        {
            _autoIn -= delta;
            if (_autoIn <= 0) Advance(auto: true);
        }
        if (_phone && _talking) _phoneUi.Playing(_voice.Playing, _voice.GetPlaybackPosition());
        _root.Visible = g.InPlay && !aiming && (!Hud.Hidden || _choice.Visible);
        if (!_root.Visible) return;
        if (_choice.Visible)
            for (var i = 0; i < _options.GetChildCount() && i < 9; i++)
                if (Input.IsKeyPressed(Key.Key1 + i) && _options.GetChild(i) is Button b) { b.EmitSignal(BaseButton.SignalName.Pressed); break; }
        _bannerLeft -= delta;   // game time, not the wall clock: a slow frame or the pause menu does not eat it
        if (_stamp.Visible && _bannerLeft <= 0) { _stamp.Visible = false; _stampMoney.Visible = false; }
        if (!_stamp.Visible && _banners.Count > 0)
        {
            var (kicker, title, money) = _banners.Dequeue();
            _stamp.Title = kicker.Length > 0 ? kicker : title;
            _stamp.Sub = kicker.Length > 0 ? title.ToUpperInvariant() : "";
            _stamp.Visible = true;
            _stamp.QueueRedraw();
            // slammed down: big and faint, then hard onto the page
            _stamp.Scale = new Vector2(1.9f, 1.9f);
            _stamp.Modulate = new Color(1, 1, 1, 0);
            var tw = CreateTween();
            tw.TweenProperty(_stamp, "scale", Vector2.One, 0.22f).SetTrans(Tween.TransitionType.Quad).SetEase(Tween.EaseType.In);
            tw.Parallel().TweenProperty(_stamp, "modulate:a", 1f, 0.15f);
            tw.TweenCallback(Callable.From(() => Flash.Audio.Sounds.Play("stamp", -2)));
            tw.TweenInterval(2.4f);
            tw.TweenProperty(_stamp, "modulate:a", 0f, 0.5f);
            _stampMoney.Text = money;
            _stampMoney.Visible = money.Length > 0;
            _stampMoney.Modulate = new Color(1, 1, 1, 0);
            var mt = CreateTween();
            mt.TweenInterval(0.35f);
            mt.TweenProperty(_stampMoney, "modulate:a", 1f, 0.25f);
            mt.TweenInterval(2.1f);
            mt.TweenProperty(_stampMoney, "modulate:a", 0f, 0.5f);
            _bannerLeft = 3.4;
        }
        if (_pendingCard is { } pc && !_stamp.Visible && _banners.Count == 0) { _pendingCard = null; TitleCard(pc.Act, pc.Title, pc.Number); }
        _arrow.Visible = !Busy;
        _arrow.QueueRedraw();
    }
}

/// <summary>An arrow at the screen's edge pointing at the objective while it is out of view, with how far.</summary>
public partial class EdgeArrow : Control
{
    public Vector3? Target { get; set; }

    public override void _Draw()
    {
        if (Target is not { } t || GetViewport().GetCamera3D() is not { } cam) return;
        var size = Size;
        var centre = size / 2;
        var behind = cam.IsPositionBehind(t);
        var p = cam.UnprojectPosition(t);
        if (behind) p = centre - (p - centre) * 10;
        var margin = 60f;
        if (!behind && p.X > margin && p.X < size.X - margin && p.Y > margin && p.Y < size.Y - margin) return;   // in view: the marker shows it
        // where the ray from the centre leaves the screen, inside the HUD: under the status card and
        // the minimap, over the hints
        var area = new Rect2(margin, 170, size.X - margin * 2, size.Y - 170 - 110);
        var mid = area.GetCenter();
        var dir = (p - mid).Normalized();
        var half = area.Size / 2;
        var k = Mathf.Min(Mathf.Abs(dir.X) > 1e-4f ? half.X / Mathf.Abs(dir.X) : 1e9f, Mathf.Abs(dir.Y) > 1e-4f ? half.Y / Mathf.Abs(dir.Y) : 1e9f);
        var pulse = 1 + 0.12f * Mathf.Sin((float)Time.GetTicksMsec() / 160f);
        var at = mid + dir * k;
        if (at.X > size.X - Minimap.Radius * 2 - 70 && at.Y < 28 + Minimap.Height + 30) at.Y = 28 + Minimap.Height + 30;
        var side = new Vector2(-dir.Y, dir.X);
        DrawCircle(at, 24 * pulse, new Color(UiStyle.Tabloid, 0.25f));
        DrawColoredPolygon(new[] { at + dir * 22, at - dir * 10 + side * 17, at - dir * 4, at - dir * 10 - side * 17 }, UiStyle.Ink);
        DrawColoredPolygon(new[] { at + dir * 17, at - dir * 7 + side * 13, at - dir * 2, at - dir * 7 - side * 13 }, new Color("#ff4f6d"));
    }
}
