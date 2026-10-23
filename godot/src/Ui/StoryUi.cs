using Flash.App;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The story on screen (driven by Story.MissionDirector): the objective under the status chip with
/// how far it is, a prompt for what Space does here, conversations and phone messages line by line,
/// choices, the banners for a new and a finished mission, and an arrow at the screen's edge toward
/// an objective out of view. Hidden behind the viewfinder (photos never show it).
/// </summary>
public partial class StoryUi : CanvasLayer
{
    public Flash.Cameras.Viewfinder Viewfinder { get; set; } = null!;

    /// <summary>A conversation, message or choice is up.</summary>
    public bool Busy => _dialogue.Visible || _choice.Visible;
    /// <summary>The frame the last one closed (its Space press must not start the next thing).</summary>
    public ulong ClosedFrame { get; private set; }

    private Control _root = null!;
    private PanelContainer _objective = null!, _prompt = null!, _dialogue = null!, _choice = null!, _banner = null!;
    private Label _objTitle = null!, _objText = null!, _objDistance = null!, _promptKey = null!, _promptText = null!;
    private Label _speaker = null!, _line = null!, _continue = null!, _choiceSpeaker = null!, _choiceLine = null!;
    private Label _bannerKicker = null!, _bannerTitle = null!, _bannerMoney = null!;
    private VBoxContainer _options = null!;
    private EdgeArrow _arrow = null!;
    private PanelContainer _jobs = null!;
    private VBoxContainer _jobList = null!;
    private string _jobsKey = "";

    private List<(string Speaker, string Text, Action<bool>? Speaking)> _lines = new();
    private int _lineIndex;
    private Action? _onDone;
    private ulong _openedFrame;
    private Tween? _type;
    private readonly Queue<(string Kicker, string Title, string Money)> _banners = new();
    private double _bannerLeft;
    private double _choiceReady;
    private Input.MouseModeEnum _mouseBefore;

    public override void _Ready()
    {
        Layer = 12;
        _root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_root);

        // the objective and the day's jobs, under the status card
        var left = new VBoxContainer { Position = new Vector2(24, 128), MouseFilter = Control.MouseFilterEnum.Ignore };
        left.AddThemeConstantOverride("separation", 8);
        _root.AddChild(left);
        _objective = new PanelContainer { Visible = false };
        _objective.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Glass, 16, 14));
        var oc = new VBoxContainer(); oc.AddThemeConstantOverride("separation", 2);
        _objTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 17, UiStyle.Gold) };
        _objText = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 19, UiStyle.Cream), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(380, 0) };
        _objDistance = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 15, new Color(UiStyle.Cream, 0.75f)) };
        oc.AddChild(_objTitle); oc.AddChild(_objText); oc.AddChild(_objDistance);
        _objective.AddChild(oc);
        left.AddChild(_objective);
        _jobs = new PanelContainer { Visible = false };
        _jobs.AddThemeStyleboxOverride("panel", UiStyle.Box(new Color(UiStyle.Glass, 0.55f), 14, 12));
        _jobList = new VBoxContainer(); _jobList.AddThemeConstantOverride("separation", 3);
        _jobList.AddChild(new Label { Text = Tr("ui.jobs.title"), LabelSettings = UiStyle.Text(UiStyle.Anton, 14, new Color(UiStyle.Cream, 0.6f)) });
        _jobs.AddChild(_jobList);
        left.AddChild(_jobs);

        // what Space does here
        _prompt = new PanelContainer { Visible = false };
        _prompt.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Glass, 14, 12));
        var pr = new HBoxContainer(); pr.AddThemeConstantOverride("separation", 10);
        _promptKey = new Label { Text = "Space · A", LabelSettings = UiStyle.Text(UiStyle.Mono, 17, UiStyle.Gold) };
        _promptText = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 20, UiStyle.Cream) };
        pr.AddChild(_promptKey); pr.AddChild(_promptText);
        _prompt.AddChild(pr);
        _prompt.SetAnchorsPreset(Control.LayoutPreset.CenterBottom);
        _prompt.GrowHorizontal = Control.GrowDirection.Both; _prompt.GrowVertical = Control.GrowDirection.Begin;
        _prompt.OffsetBottom = -150;
        _root.AddChild(_prompt);

        // a conversation or a phone message
        _dialogue = Panel(out var dc);
        _speaker = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 26, UiStyle.Tabloid) };
        _line = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 24, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(780, 64) };
        _continue = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 15, new Color(UiStyle.Ink, 0.55f)), HorizontalAlignment = HorizontalAlignment.Right };
        dc.AddChild(_speaker); dc.AddChild(_line); dc.AddChild(_continue);
        _dialogue.GuiInput += e => { if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) Advance(); };

        // a choice
        _choice = Panel(out var cc);
        _choiceSpeaker = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 26, UiStyle.Tabloid) };
        _choiceLine = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 24, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(780, 0) };
        _options = new VBoxContainer(); _options.AddThemeConstantOverride("separation", 8);
        cc.AddChild(_choiceSpeaker); cc.AddChild(_choiceLine); cc.AddChild(_options);

        // NEW MISSION / MISSION COMPLETE
        _banner = new PanelContainer { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _banner.AddThemeStyleboxOverride("panel", UiStyle.Box(new Color(UiStyle.Ink, 0.82f), 10, 22));
        var bc = new VBoxContainer { Alignment = BoxContainer.AlignmentMode.Center }; bc.AddThemeConstantOverride("separation", 0);
        _bannerKicker = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 22, UiStyle.Gold), HorizontalAlignment = HorizontalAlignment.Center };
        _bannerTitle = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 56, UiStyle.Cream), HorizontalAlignment = HorizontalAlignment.Center };
        _bannerMoney = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 30, new Color("#9ef01a")), HorizontalAlignment = HorizontalAlignment.Center };
        bc.AddChild(_bannerKicker); bc.AddChild(_bannerTitle); bc.AddChild(_bannerMoney);
        _banner.AddChild(bc);
        _banner.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _banner.GrowHorizontal = Control.GrowDirection.Both;
        _banner.OffsetTop = 110;
        _root.AddChild(_banner);

        _arrow = new EdgeArrow { MouseFilter = Control.MouseFilterEnum.Ignore };
        _arrow.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(_arrow);
    }

    private PanelContainer Panel(out VBoxContainer column)
    {
        var panel = new PanelContainer { Visible = false };
        var box = UiStyle.Box(UiStyle.Cream, 18, 24);
        box.ShadowSize = 14; box.ShadowColor = new Color(0, 0, 0, 0.4f); box.ShadowOffset = new Vector2(0, 6);
        panel.AddThemeStyleboxOverride("panel", box);
        column = new VBoxContainer(); column.AddThemeConstantOverride("separation", 6);
        panel.AddChild(column);
        panel.SetAnchorsPreset(Control.LayoutPreset.CenterBottom);
        panel.GrowHorizontal = Control.GrowDirection.Both; panel.GrowVertical = Control.GrowDirection.Begin;
        panel.OffsetBottom = -96;
        _root.AddChild(panel);
        return panel;
    }

    /// <summary>The objective line (null: none), with the mission's title and how far it is (metres, or null).</summary>
    public void SetObjective(string? title, string? text, float? metres)
    {
        _objective.Visible = text is not null;
        if (text is null) return;
        _objTitle.Text = (title ?? "").ToUpperInvariant();
        _objText.Text = text;
        _objDistance.Visible = metres is not null;
        if (metres is { } m) _objDistance.Text = m >= 1000 ? $"{m / 1000:0.0} km" : $"{m:0} m";
    }

    /// <summary>The day's open jobs: a line each with until when (sightings marked with a star).</summary>
    public void SetJobs(IReadOnlyList<(string Line, string Until, bool Sighting)> jobs)
    {
        var key = string.Join("|", jobs.Select(j => j.Line + j.Until));
        if (key == _jobsKey) return;
        _jobsKey = key;
        while (_jobList.GetChildCount() > 1) { var c = _jobList.GetChild(1); _jobList.RemoveChild(c); c.QueueFree(); }
        foreach (var (line, until, sighting) in jobs)
        {
            var row = new HBoxContainer(); row.AddThemeConstantOverride("separation", 8);
            row.AddChild(new Label { Text = sighting ? "★" : "✎", LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 16, sighting ? UiStyle.Gold : UiStyle.Teal) });
            row.AddChild(new Label { Text = line, LabelSettings = UiStyle.Text(UiStyle.Nunito(800), 16, UiStyle.Cream) });
            row.AddChild(new Label { Text = until, LabelSettings = UiStyle.Text(UiStyle.Mono, 13, new Color(UiStyle.Cream, 0.6f)), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
            _jobList.AddChild(row);
        }
        _jobs.Visible = jobs.Count > 0;
    }

    /// <summary>What Space does here (null: nothing).</summary>
    public void SetPrompt(string? text)
    {
        _prompt.Visible = text is not null && !Busy;
        if (text is not null) _promptText.Text = text;
    }

    /// <summary>Where the objective is: the arrow at the edge points there when it is out of view.</summary>
    public void SetTarget(Vector3? target) => _arrow.Target = target;

    /// <summary>
    /// A conversation (or, with <paramref name="phone"/>, a message on the phone): the lines one by
    /// one, Space or a click for the next; <paramref name="done"/> after the last.
    /// </summary>
    public void Say(IEnumerable<(string Speaker, string Text, Action<bool>? Speaking)> lines, bool phone, Action done)
    {
        _lines = lines.ToList();
        _lineIndex = 0;
        _onDone = done;
        _phone = phone;
        _openedFrame = Engine.GetProcessFrames();
        _dialogue.Visible = true;
        _prompt.Visible = false;
        Game.Instance.Talking = true;
        ShowLine();
    }

    private bool _phone;

    private void ShowLine()
    {
        var (speaker, text, speaking) = _lines[_lineIndex];
        foreach (var l in _lines) l.Speaking?.Invoke(false);
        speaking?.Invoke(true);
        _speaker.Text = _phone ? $"{Tr("ui.message.title")} · {speaker.ToUpperInvariant()}" : speaker.ToUpperInvariant();
        _speaker.LabelSettings.FontColor = _phone ? UiStyle.Teal : UiStyle.Tabloid;
        _line.Text = text;
        _line.VisibleRatio = 0;
        _type?.Kill();
        _type = CreateTween();
        _type.TweenProperty(_line, "visible_ratio", 1f, Mathf.Clamp(text.Length / 70f, 0.25f, 2.2f));
        _type.TweenCallback(Callable.From(() => speaking?.Invoke(false)));
        _continue.Text = $"Space · A   {Tr("ui.prompt.continue")}  ({_lineIndex + 1}/{_lines.Count})";
    }

    private void Advance()
    {
        if (!_dialogue.Visible || Engine.GetProcessFrames() == _openedFrame) return;
        if (_line.VisibleRatio < 1) { _type?.Kill(); _line.VisibleRatio = 1; _lines[_lineIndex].Speaking?.Invoke(false); return; }   // the rest of the line at once
        if (++_lineIndex < _lines.Count) { ShowLine(); return; }
        foreach (var l in _lines) l.Speaking?.Invoke(false);
        _dialogue.Visible = false;
        Game.Instance.Talking = false;
        ClosedFrame = Engine.GetProcessFrames();
        var done = _onDone; _onDone = null;
        done?.Invoke();
    }

    /// <summary>A choice: who asks and what, then the options; <paramref name="chose"/> gets the option's index.</summary>
    public void Choose(string speaker, string text, IReadOnlyList<string> options, Action<int> chose)
    {
        _choiceSpeaker.Text = speaker.ToUpperInvariant();
        _choiceLine.Text = text;
        foreach (var c in _options.GetChildren()) c.QueueFree();
        _choiceReady = Time.GetTicksMsec() / 1000.0 + 0.35;   // the press that closed the last line does not pick an option
        Button? first = null;
        for (var i = 0; i < options.Count; i++)
        {
            var index = i;
            var b = new Button { Text = $"{i + 1}.  {options[i]}", Alignment = HorizontalAlignment.Left, CustomMinimumSize = new Vector2(0, 48) };
            b.AddThemeStyleboxOverride("normal", UiStyle.Box(new Color(UiStyle.Ink, 0.08f), 12, 14));
            b.AddThemeStyleboxOverride("hover", UiStyle.Box(new Color(UiStyle.Gold, 0.55f), 12, 14));
            b.AddThemeStyleboxOverride("focus", UiStyle.Box(UiStyle.Gold, 12, 14));
            b.AddThemeStyleboxOverride("pressed", UiStyle.Box(UiStyle.Tabloid, 12, 14));
            b.AddThemeFontOverride("font", UiStyle.Nunito(800)); b.AddThemeFontSizeOverride("font_size", 21);
            foreach (var c in new[] { "font_color", "font_hover_color", "font_focus_color", "font_pressed_color" }) b.AddThemeColorOverride(c, UiStyle.Ink);
            b.Pressed += () => Pick(index, chose);
            _options.AddChild(b);
            first ??= b;
        }
        _choice.Visible = true;
        _prompt.Visible = false;
        Game.Instance.Talking = true;
        _mouseBefore = Input.MouseMode;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        first?.CallDeferred(Control.MethodName.GrabFocus);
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

    /// <summary>A banner across the top for a few seconds (queued behind the one showing).</summary>
    public void Banner(string kicker, string title, string money = "") => _banners.Enqueue((kicker, title, money));

    public override void _Process(double delta)
    {
        var g = Game.Instance;
        var aiming = Viewfinder.Active;
        _root.Visible = g.InPlay && !aiming;
        if (!_root.Visible) return;
        if (_dialogue.Visible && Input.IsActionJustPressed("interact")) Advance();
        if (_choice.Visible)
            for (var i = 0; i < _options.GetChildCount() && i < 9; i++)
                if (Input.IsKeyPressed(Key.Key1 + i) && _options.GetChild(i) is Button b) { b.EmitSignal(BaseButton.SignalName.Pressed); break; }
        _bannerLeft -= delta;   // game time, not the wall clock: a slow frame or the pause menu does not eat it
        if (_banner.Visible && _bannerLeft <= 0) _banner.Visible = false;
        if (!_banner.Visible && _banners.Count > 0)
        {
            var (kicker, title, money) = _banners.Dequeue();
            _bannerKicker.Text = kicker; _bannerTitle.Text = title; _bannerMoney.Text = money; _bannerMoney.Visible = money.Length > 0;
            _banner.Visible = true;
            _banner.Modulate = new Color(1, 1, 1, 0);
            CreateTween().TweenProperty(_banner, "modulate:a", 1f, 0.25f);
            _bannerLeft = 3.2;
        }
        _arrow.Visible = !Busy;
        _arrow.QueueRedraw();
    }
}

/// <summary>An arrow at the screen's edge pointing at the objective while it is out of view.</summary>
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
        var margin = 56f;
        if (!behind && p.X > margin && p.X < size.X - margin && p.Y > margin && p.Y < size.Y - margin) return;   // in view: the marker shows it
        var dir = (p - centre).Normalized();
        // where the ray from the centre leaves the screen (inset)
        var half = centre - new Vector2(margin, margin);
        var k = Mathf.Min(Mathf.Abs(dir.X) > 1e-4f ? half.X / Mathf.Abs(dir.X) : 1e9f, Mathf.Abs(dir.Y) > 1e-4f ? half.Y / Mathf.Abs(dir.Y) : 1e9f);
        var at = centre + dir * k;
        var side = new Vector2(-dir.Y, dir.X);
        DrawColoredPolygon(new[] { at + dir * 22, at - dir * 10 + side * 17, at - dir * 4, at - dir * 10 - side * 17 }, UiStyle.Ink);
        DrawColoredPolygon(new[] { at + dir * 17, at - dir * 7 + side * 13, at - dir * 2, at - dir * 7 - side * 13 }, UiStyle.Gold);
    }
}
