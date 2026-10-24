using Flash.App;
using Flash.Sim.Economy;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The album as a tabloid front page, the mission screen's Photos tab (GameMenu; P opens it there):
/// the best-paying outlet's masthead, the caption as the headline, the photo, an EXCLUSIVE tag, a
/// SOLD stamp. Beside it the score and the offers; below, the film strip.
/// </summary>
public partial class ReviewScreen : CanvasLayer
{
    private Control _root = null!;
    private Label _masthead = null!, _dateline = null!, _headline = null!, _stamp = null!, _exclusive = null!;
    private TextureRect _photo = null!;
    private VBoxContainer _bars = null!, _offers = null!;
    private Control _scoreCard = null!, _offersTitle = null!;
    private HBoxContainer _strip = null!;
    private int _selected = -1;

    public override void _Ready()
    {
        Layer = 20;
        ProcessMode = ProcessModeEnum.Always;
        _root = new Control { Visible = false };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_root);
        var dim = new ColorRect { Color = new Color(0.07f, 0.06f, 0.05f, 0.9f) };
        dim.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(dim);

        // under the mission screen's tabs, over its Close
        var margin = new MarginContainer();
        margin.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        foreach (var (m, px) in new[] { ("margin_left", 36), ("margin_right", 36), ("margin_top", 146), ("margin_bottom", 92) }) margin.AddThemeConstantOverride(m, px);
        _root.AddChild(margin);
        var column = new VBoxContainer(); column.AddThemeConstantOverride("separation", 12);
        margin.AddChild(column);

        var body = new HBoxContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill }; body.AddThemeConstantOverride("separation", 28);
        column.AddChild(body);

        // ---- the front page ----
        var page = new PanelContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, SizeFlagsStretchRatio = 3 };
        var paper = UiStyle.Box(UiStyle.Paper, 6, 22);
        paper.ShadowSize = 18; paper.ShadowColor = new Color(0, 0, 0, 0.45f); paper.ShadowOffset = new Vector2(4, 8);
        page.AddThemeStyleboxOverride("panel", paper);
        body.AddChild(page);
        var pcol = new VBoxContainer(); pcol.AddThemeConstantOverride("separation", 6);
        page.AddChild(pcol);
        _masthead = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 46, UiStyle.Tabloid), HorizontalAlignment = HorizontalAlignment.Center };
        pcol.AddChild(_masthead);
        pcol.AddChild(Rule(3));
        _dateline = new Label { LabelSettings = UiStyle.Text(UiStyle.Mono, 14, UiStyle.Ink), HorizontalAlignment = HorizontalAlignment.Center };
        pcol.AddChild(_dateline);
        pcol.AddChild(Rule(1));
        _headline = new Label { LabelSettings = UiStyle.Text(UiStyle.Anton, 32, UiStyle.Ink), AutowrapMode = TextServer.AutowrapMode.WordSmart, HorizontalAlignment = HorizontalAlignment.Center };
        pcol.AddChild(_headline);
        var photoBox = new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 180) };
        pcol.AddChild(photoBox);
        _photo = new TextureRect { ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered };
        _photo.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        photoBox.AddChild(_photo);
        _exclusive = new Label { Text = Tr("review.exclusive_tag"), LabelSettings = UiStyle.Text(UiStyle.Anton, 26, Colors.White) };
        var tag = new PanelContainer { Position = new Vector2(8, 8) };
        tag.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Tabloid, 2, 10));
        tag.AddChild(_exclusive);
        photoBox.AddChild(tag);
        _stamp = new Label { Text = Tr("review.sold_stamp"), LabelSettings = UiStyle.Text(UiStyle.Anton, 110, new Color(UiStyle.Tabloid, 0.85f), 10, new Color(UiStyle.Paper, 0.6f)), Visible = false, RotationDegrees = -14 };
        _stamp.SetAnchorsPreset(Control.LayoutPreset.Center);
        _stamp.Position = new Vector2(-150, -70);
        photoBox.AddChild(_stamp);

        // ---- score and offers ----
        var side = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, SizeFlagsStretchRatio = 2 }; side.AddThemeConstantOverride("separation", 16);
        body.AddChild(side);
        var scoreCard = new PanelContainer();
        scoreCard.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Cream, 16, 20));
        _bars = new VBoxContainer(); _bars.AddThemeConstantOverride("separation", 10);
        scoreCard.AddChild(_bars);
        side.AddChild(scoreCard);
        _scoreCard = scoreCard;
        _offersTitle = new Label { Text = Tr("review.offers").ToUpperInvariant(), LabelSettings = UiStyle.Text(UiStyle.Anton, 28, UiStyle.Gold) };
        side.AddChild(_offersTitle);
        _offers = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill }; _offers.AddThemeConstantOverride("separation", 10);
        // the offers scroll when there are many (the column must leave the film strip on the screen)
        var offersScroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, FollowFocus = true };
        offersScroll.AddChild(_offers);
        side.AddChild(offersScroll);

        // ---- film strip ----
        // (the film strip must stay on the screen: the new photos are picked there)
        var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 112), HorizontalScrollMode = ScrollContainer.ScrollMode.Auto, VerticalScrollMode = ScrollContainer.ScrollMode.Disabled };
        scroll.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        column.AddChild(scroll);
        _strip = new HBoxContainer(); _strip.AddThemeConstantOverride("separation", 14);
        scroll.AddChild(_strip);
    }

    private static Control Rule(int thickness) => new ColorRect { Color = UiStyle.Ink, CustomMinimumSize = new Vector2(0, thickness) };

    public bool IsOpen => _root.Visible;

    /// <summary>The album on the mission screen (it opens there: GameMenu.Open("photos")).</summary>
    public void Toggle(bool open)
    {
        if (open) GameMenu.Instance?.Open("photos");
        else GameMenu.Instance?.Close();
    }

    /// <summary>Shown or hidden by the mission screen (which pauses the game round it).</summary>
    public void Embed(bool open)
    {
        if (open == _root.Visible) return;
        _root.Visible = open;
        if (!open) return;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        // the newest photo not sold yet (the one just taken), else the newest: picking it only the
        // first time left the album on the first photo, already sold, with the new one hard to find
        var photos = Game.Instance.Album.Photos;
        if (photos.Count > 0)
            _selected = (photos.LastOrDefault(p => !p.Sold && p.Score.HasSubject) ?? photos.LastOrDefault(p => !p.Sold) ?? photos[^1]).Id;
        Rebuild();
    }

    public override void _Input(InputEvent e)
    {
        // the arrows (the pad's d-pad and stick) step along the film strip
        if (!_root.Visible) return;
        var step = e.IsActionPressed("ui_left") ? -1 : e.IsActionPressed("ui_right") ? 1 : 0;
        if (step == 0) return;
        var photos = Game.Instance.Album.Photos;
        var i = photos.ToList().FindIndex(p => p.Id == _selected);
        if (photos.Count == 0) return;
        i = Math.Clamp(i + step, 0, photos.Count - 1);
        if (photos[i].Id == _selected) return;
        _selected = photos[i].Id;
        Flash.Audio.Sounds.Play("click", -14, 1.2f);
        Rebuild();
        GetViewport().SetInputAsHandled();
    }

    private void Rebuild()
    {
        var g = Game.Instance;
        foreach (var c in _strip.GetChildren()) c.QueueFree();
        foreach (var p in g.Album.Photos)
        {
            var id = p.Id;
            var frame = new PanelContainer();
            frame.AddThemeStyleboxOverride("panel", UiStyle.Box(id == _selected ? UiStyle.Gold : UiStyle.Cream, 3, 6));
            var btn = new TextureButton { TextureNormal = g.Pictures[id], IgnoreTextureSize = true, StretchMode = TextureButton.StretchModeEnum.KeepAspectCovered, CustomMinimumSize = new Vector2(160, 90) };
            btn.Pressed += () => { _selected = id; Rebuild(); };
            frame.AddChild(btn);
            if (p.Sold) frame.Modulate = new Color(1, 1, 1, 0.55f);
            _strip.AddChild(frame);
            if (id == _selected) Callable.From(() => { if (IsInstanceValid(frame)) (_strip.GetParent() as ScrollContainer)?.EnsureControlVisible(frame); }).CallDeferred();
        }
        foreach (var c in _bars.GetChildren()) c.QueueFree();
        foreach (var c in _offers.GetChildren()) c.QueueFree();
        var entry = g.Album.Photos.FirstOrDefault(p => p.Id == _selected);
        _scoreCard.Visible = _offersTitle.Visible = entry is not null;
        _dateline.Text = $"{Tr("ui.day").Replace("{0}", (g.Clock.Now.Day + 1).ToString()).ToUpperInvariant()} · {g.Clock.Now.Clock} · {Tr("review.tagline").ToUpperInvariant()}";
        if (entry is null)
        {
            _masthead.Text = "THE DAILY EXPOSURE"; _headline.Text = Tr("review.empty").ToUpperInvariant();
            _photo.Texture = null; _stamp.Visible = false; _exclusive.GetParent<Control>().Visible = false;
            return;
        }
        var s = entry.Score;
        var offers = PriceModel.EstimateAll(s, g.Content, g.Clock.Now, Flash.Story.MissionDirector.Here);   // Benny's only at his counter
        _masthead.Text = offers.Count > 0 ? offers[0].Outlet.Name.Get(g.Locale).ToUpperInvariant() : "";
        _headline.Text = (s.HasSubject ? Caption.For(s, g.Content, g.Locale) : Tr("review.nobody")).ToUpperInvariant();
        _photo.Texture = g.Pictures[entry.Id];
        _stamp.Visible = entry.Sold;
        _exclusive.GetParent<Control>().Visible = s.HasSubject && s.Exclusivity > 0.99;
        Bar(Tr("review.moment"), s.Moment, new Color("#e5484d"));
        Bar(Tr("review.quality"), s.Quality, new Color("#2f9fd6"));
        Bar(Tr("review.exclusive"), s.Exclusivity, UiStyle.Gold);
        Bar(Tr("review.story"), s.Story, new Color("#9b5de5"));
        foreach (var (outlet, dollars) in offers)
        {
            var card = new PanelContainer();
            card.AddThemeStyleboxOverride("panel", UiStyle.Box(UiStyle.Cream, 14, 16));
            var row = new HBoxContainer(); row.AddThemeConstantOverride("separation", 14);
            var text = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            text.AddChild(new Label { Text = outlet.Name.Get(g.Locale) + (outlet.At is not null ? $"  ·  {Tr("ui.outlet.counter")}" : ""), LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 20, UiStyle.Ink) });
            text.AddChild(new Label { Text = outlet.Blurb.Get(g.Locale), LabelSettings = UiStyle.Text(UiStyle.Nunito(600), 14, new Color(UiStyle.Ink, 0.7f)), AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(240, 0) });
            row.AddChild(text);
            var price = new Label { Text = $"${dollars}", LabelSettings = UiStyle.Text(UiStyle.Anton, 34, dollars > 0 ? UiStyle.Ink : new Color(UiStyle.Ink, 0.3f)), VerticalAlignment = VerticalAlignment.Center };
            row.AddChild(price);
            var sell = new Button { Text = entry.Sold ? Tr("review.sold") : Tr("review.sell_short"), Disabled = entry.Sold || dollars <= 0, CustomMinimumSize = new Vector2(96, 0) };
            sell.AddThemeStyleboxOverride("normal", UiStyle.Box(UiStyle.Tabloid, 12, 14));
            sell.AddThemeStyleboxOverride("hover", UiStyle.Box(new Color("#ef3b43"), 12, 14));
            sell.AddThemeStyleboxOverride("pressed", UiStyle.Box(UiStyle.Ink, 12, 14));
            sell.AddThemeStyleboxOverride("disabled", UiStyle.Box(new Color(UiStyle.Ink, 0.15f), 12, 14));
            sell.AddThemeFontOverride("font", UiStyle.Anton); sell.AddThemeFontSizeOverride("font_size", 24);
            sell.AddThemeColorOverride("font_color", Colors.White);
            sell.AddThemeColorOverride("font_disabled_color", new Color(UiStyle.Ink, 0.5f));
            var id = entry.Id;
            var outletId = outlet.Id;
            sell.Pressed += () => { g.Sell(id, outletId, dollars); Flash.Audio.Sounds.Play("stamp", -4); Rebuild(); };
            row.AddChild(sell);
            card.AddChild(row);
            _offers.AddChild(card);
        }
    }

    private void Bar(string name, double value, Color colour)
    {
        var row = new HBoxContainer(); row.AddThemeConstantOverride("separation", 12);
        row.AddChild(new Label { Text = name.ToUpperInvariant(), CustomMinimumSize = new Vector2(130, 0), LabelSettings = UiStyle.Text(UiStyle.Anton, 20, UiStyle.Ink) });
        var bar = new ProgressBar { MinValue = 0, MaxValue = 1, Value = value, ShowPercentage = false, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 18), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        bar.AddThemeStyleboxOverride("fill", UiStyle.Box(colour, 9, 0));
        bar.AddThemeStyleboxOverride("background", UiStyle.Box(new Color(UiStyle.Ink, 0.1f), 9, 0));
        row.AddChild(bar);
        row.AddChild(new Label { Text = $"{value * 100:0}", CustomMinimumSize = new Vector2(44, 0), HorizontalAlignment = HorizontalAlignment.Right, LabelSettings = UiStyle.Text(UiStyle.Mono, 18, UiStyle.Ink) });
        _bars.AddChild(row);
    }
}
