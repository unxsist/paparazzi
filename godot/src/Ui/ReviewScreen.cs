using Flash.App;
using Flash.Sim.Economy;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Ui;

/// <summary>The album: a film strip, the selected photo large, four bars, what each outlet would pay, sell buttons.</summary>
public partial class ReviewScreen : CanvasLayer
{
    private Control _root = null!;
    private TextureRect _big = null!;
    private Label _caption = null!;
    private VBoxContainer _bars = null!, _offers = null!;
    private HBoxContainer _strip = null!;
    private int _selected = -1;

    public override void _Ready()
    {
        Layer = 20;
        ProcessMode = ProcessModeEnum.Always;
        _root = new PanelContainer { Visible = false };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        var style = new StyleBoxFlat { BgColor = new Color(0.06f, 0.06f, 0.09f, 0.94f) };
        _root.AddThemeStyleboxOverride("panel", style);
        AddChild(_root);
        var margin = new MarginContainer();
        foreach (var side in new[] { "margin_left", "margin_right", "margin_top", "margin_bottom" }) margin.AddThemeConstantOverride(side, 32);
        _root.AddChild(margin);
        var column = new VBoxContainer(); column.AddThemeConstantOverride("separation", 16);
        margin.AddChild(column);

        var header = new HBoxContainer();
        var title = new Label { Text = Tr("review.title"), LabelSettings = new LabelSettings { FontSize = 34 }, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        header.AddChild(title);
        var close = new Button { Text = Tr("review.close") };
        close.Pressed += () => Toggle(false);
        header.AddChild(close);
        column.AddChild(header);

        var body = new HBoxContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill }; body.AddThemeConstantOverride("separation", 24);
        column.AddChild(body);
        var left = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, SizeFlagsStretchRatio = 3 };
        body.AddChild(left);
        _big = new TextureRect { ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered, SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        left.AddChild(_big);
        _caption = new Label { LabelSettings = new LabelSettings { FontSize = 24 }, AutowrapMode = TextServer.AutowrapMode.Word };
        left.AddChild(_caption);
        var right = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, SizeFlagsStretchRatio = 2 }; right.AddThemeConstantOverride("separation", 12);
        body.AddChild(right);
        _bars = new VBoxContainer(); _bars.AddThemeConstantOverride("separation", 8);
        right.AddChild(_bars);
        right.AddChild(new Label { Text = Tr("review.estimate"), LabelSettings = new LabelSettings { FontSize = 22 } });
        _offers = new VBoxContainer(); _offers.AddThemeConstantOverride("separation", 6);
        right.AddChild(_offers);

        var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 120), HorizontalScrollMode = ScrollContainer.ScrollMode.Auto, VerticalScrollMode = ScrollContainer.ScrollMode.Disabled };
        column.AddChild(scroll);
        _strip = new HBoxContainer(); _strip.AddThemeConstantOverride("separation", 8);
        scroll.AddChild(_strip);
    }

    public override void _Process(double delta)
    {
        if (Input.IsActionJustPressed("review")) Toggle(!_root.Visible);
        if (_root.Visible && Input.IsActionJustPressed("pause")) Toggle(false);
    }

    public void Toggle(bool open)
    {
        _root.Visible = open;
        GetTree().Paused = open;
        if (open)
        {
            Input.MouseMode = Input.MouseModeEnum.Visible;
            if (_selected < 0 && Game.Instance.Album.Photos.Count > 0) _selected = Game.Instance.Album.Photos[^1].Id;
            Rebuild();
        }
    }

    private void Rebuild()
    {
        var g = Game.Instance;
        foreach (var c in _strip.GetChildren()) c.QueueFree();
        foreach (var p in g.Album.Photos)
        {
            var id = p.Id;
            var btn = new TextureButton { TextureNormal = g.Pictures[id], IgnoreTextureSize = true, StretchMode = TextureButton.StretchModeEnum.KeepAspectCentered, CustomMinimumSize = new Vector2(176, 99) };
            btn.Modulate = id == _selected ? Colors.White : new Color(0.6f, 0.6f, 0.6f);
            btn.Pressed += () => { _selected = id; Rebuild(); };
            _strip.AddChild(btn);
        }
        foreach (var c in _bars.GetChildren()) c.QueueFree();
        foreach (var c in _offers.GetChildren()) c.QueueFree();
        var entry = g.Album.Photos.FirstOrDefault(p => p.Id == _selected);
        if (entry is null)
        {
            _big.Texture = null; _caption.Text = Tr("review.empty");
            return;
        }
        _big.Texture = g.Pictures[entry.Id];
        var s = entry.Score;
        _caption.Text = s.HasSubject ? Caption.For(s, g.Content, g.Locale) : Tr("review.nobody");
        Bar(Tr("review.moment"), s.Moment, new Color("#ff5a5f"));
        Bar(Tr("review.quality"), s.Quality, new Color("#4cc9f0"));
        Bar(Tr("review.exclusive"), s.Exclusivity, new Color("#ffd166"));
        Bar(Tr("review.story"), s.Story, new Color("#c77dff"));
        foreach (var (outlet, dollars) in PriceModel.EstimateAll(s, g.Content, g.Clock.Now))
        {
            var row = new HBoxContainer();
            row.AddChild(new Label { Text = outlet.Name.Get(g.Locale), SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, LabelSettings = new LabelSettings { FontSize = 20 } });
            var sell = new Button { Text = entry.Sold ? Tr("review.sold") : $"${dollars}", Disabled = entry.Sold || dollars <= 0, CustomMinimumSize = new Vector2(110, 0) };
            var id = entry.Id;
            sell.Pressed += () => { g.Sell(id, dollars); Rebuild(); };
            row.AddChild(sell);
            _offers.AddChild(row);
        }
    }

    private void Bar(string name, double value, Color colour)
    {
        var row = new HBoxContainer();
        row.AddChild(new Label { Text = name, CustomMinimumSize = new Vector2(130, 0), LabelSettings = new LabelSettings { FontSize = 20 } });
        var bar = new ProgressBar { MinValue = 0, MaxValue = 1, Value = value, ShowPercentage = false, SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, CustomMinimumSize = new Vector2(0, 22) };
        bar.AddThemeStyleboxOverride("fill", new StyleBoxFlat { BgColor = colour });
        bar.AddThemeStyleboxOverride("background", new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.08f) });
        row.AddChild(bar);
        row.AddChild(new Label { Text = $"{value * 100:0}", CustomMinimumSize = new Vector2(44, 0), HorizontalAlignment = HorizontalAlignment.Right, LabelSettings = new LabelSettings { FontSize = 20 } });
        _bars.AddChild(row);
    }
}
