using Flash.App;
using Flash.Npc;
using Flash.Sim.Story;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The mission screen (M, or the pad's View button; docs/art/concept/12_game_ui.png). Over the paused
/// county, four tabs along the top (Missions, Map, Photos, Collectibles; Q and E or the shoulders
/// step through them). Missions: a notebook on the left, the day on a gold tag, the main mission on
/// a paper card (whose face it is, what to do, how far, how far along, what it is about) and the
/// side jobs in rows (a star's face, the job, how far; pick one and the GPS leads there); the world
/// stays in view on the right, a little dimmed. Map: the county map. Photos: the album.
/// Collectibles: the moments caught of each star, the places been. Esc (or B) closes it.
/// </summary>
public partial class GameMenu : CanvasLayer
{
    public static GameMenu? Instance { get; private set; }
    public static bool IsOpen => Instance is { } m && m._root.Visible;
    /// <summary>The frame it closed (that Esc must not open the pause menu as well).</summary>
    public static ulong ClosedFrame { get; private set; }

    public Hud? Hud { get; set; }
    public StoryUi? Story { get; set; }
    public CountyMap? Map { get; set; }
    public ReviewScreen? Review { get; set; }

    public static readonly string[] Tabs = { "missions", "map", "photos", "collectibles" };
    private int _tab;
    private Control _root = null!, _dim = null!, _page = null!;
    private MenuTabs _bar = null!;
    private HintPill _close = null!;
    private bool _paused;
    private Input.MouseModeEnum _mouseBefore;
    private readonly Dictionary<string, PortraitStudio> _portraits = new();
    private readonly List<JobRow> _rows = new();
    private MissionCard? _card;

    public override void _Ready()
    {
        Instance = this;
        Layer = 40;
        ProcessMode = ProcessModeEnum.Always;
        _root = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_root);
        // the county stays in view: dark behind the notebook, lighter to the right, a shade under the tabs
        _dim = new Dimmer { MouseFilter = Control.MouseFilterEnum.Stop };
        _dim.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(_dim);
        _page = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        _page.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(_page);
        _bar = new MenuTabs { Names = Tabs.Select(t => Tr($"ui.menu.{t}").ToUpperInvariant()).ToArray() };
        _bar.SetAnchorsPreset(Control.LayoutPreset.CenterTop);
        _bar.OffsetLeft = -MenuTabs.Width / 2; _bar.OffsetRight = MenuTabs.Width / 2; _bar.OffsetTop = 22; _bar.OffsetBottom = 22 + MenuTabs.Tall;
        _bar.Picked += i => Show(i);
        _root.AddChild(_bar);
        _close = HudKit.Hint("ESC", "B", Tr("review.close"));
        _close.Clicked += Close;
        _close.SetAnchorsPreset(Control.LayoutPreset.BottomRight);
        _close.GrowHorizontal = Control.GrowDirection.Begin; _close.GrowVertical = Control.GrowDirection.Begin;
        _close.OffsetRight = -Hud.Margin; _close.OffsetBottom = -Hud.Margin; _close.OffsetLeft = -Hud.Margin; _close.OffsetTop = -Hud.Margin;
        _root.AddChild(_close);
        if (Map is not null) Map.Teleported += Close;
        Settings.Changed += OnSettings;
    }

    public override void _ExitTree()
    {
        Settings.Changed -= OnSettings;
        if (Instance == this) Instance = null;
    }

    private void OnSettings(string key)
    {
        if (key is not ("language" or "*")) return;
        _bar.Names = Tabs.Select(t => Tr($"ui.menu.{t}").ToUpperInvariant()).ToArray();
        _close.Caption = Tr("review.close");
    }

    public override void _Input(InputEvent e)
    {
        Glyphs.Feed(e);
        if (!_root.Visible) return;
        // Q and E (the shoulders on a pad) step through the tabs
        var step = e switch
        {
            InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.Q } => -1,
            InputEventKey { Pressed: true, Echo: false, PhysicalKeycode: Key.E } => 1,
            InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.LeftShoulder } => -1,
            InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.RightShoulder } => 1,
            _ => 0,
        };
        if (step != 0)
        {
            var next = _tab;
            do next = (next + step + Tabs.Length) % Tabs.Length; while (!Available(next));
            Show(next);
            GetViewport().SetInputAsHandled();
            return;
        }
        if (e is InputEventJoypadButton { Pressed: true, ButtonIndex: JoyButton.B }) { Close(); GetViewport().SetInputAsHandled(); return; }
        // the arrows find the mission card when nothing has the focus yet
        if (_card is not null && GetViewport().GuiGetFocusOwner() is null && (e.IsActionPressed("ui_down") || e.IsActionPressed("ui_up")))
        {
            _card.GrabFocus();
            GetViewport().SetInputAsHandled();
        }
    }

    // harness: --menu-selftest presses M, E, E, Q, Esc in turn and says what happened
    private int _selftest = OS.GetCmdlineUserArgs().Contains("--menu-selftest") ? 0 : -1;

    private void SelfTest()
    {
        static void Key(Key k) { Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = k, Keycode = k, Pressed = true }); Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = k, Keycode = k, Pressed = false }); }
        switch (++_selftest)
        {
            case 30: Input.ActionPress(global::Flash.App.Names.Of("map")); break;
            case 31: Input.ActionRelease(global::Flash.App.Names.Of("map")); break;
            case 33: _rows.FirstOrDefault()?.EmitSignal(BaseButton.SignalName.Pressed); break;
            case 34: Key(Godot.Key.E); break;
            case 38: Key(Godot.Key.E); break;
            case 42: Key(Godot.Key.Q); break;
            case 46: Input.ActionPress(global::Flash.App.Names.Of("pause")); break;
            case 47: Input.ActionRelease(global::Flash.App.Names.Of("pause")); break;
        }
        if (_selftest is 32 or 36 or 40 or 44 or 49 or 60)
            GD.Print($"menu selftest {_selftest}: open={IsOpen} tab={(_tab >= 0 ? Tabs[_tab] : "-")} paused={GetTree().Paused} hud={Hud?.Visible} map={Map?.Visible} photos={Review?.IsOpen}"
                + $" tracked={Flash.Story.MissionDirector.Instance?.Tracked ?? "-"} guide={Flash.Story.MissionDirector.Instance?.Guide} target={Flash.Story.MissionDirector.Instance?.Target}");
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("GameMenu.frame");
        if (_selftest >= 0) SelfTest();
        var g = Game.Instance;
        var menu = Input.IsActionJustPressed(global::Flash.App.Names.Of("map"));
        var photos = Input.IsActionJustPressed(global::Flash.App.Names.Of("review"));
        if (!_root.Visible)
        {
            // only in play, and not over the pause menu (which pauses the tree)
            if (!g.HasControl || GetTree().Paused || Engine.GetProcessFrames() == ClosedFrame) return;
            if (menu) Open("missions");
            else if (photos) Open("photos");
            return;
        }
        if (menu || Input.IsActionJustPressed(global::Flash.App.Names.Of("pause"))) { Close(); return; }
        if (photos) { if (Tabs[_tab] == "photos") Close(); else Show(Array.IndexOf(Tabs, "photos")); }
    }

    private bool Available(int tab) => Tabs[tab] switch { "map" => Map is not null && County.Instance?.Layout is not null, "photos" => Review is not null, _ => true };

    /// <summary>Opens on a tab ("missions", "map", "photos", "collectibles"). <paramref name="pause"/>: false for harness captures (they count frames on the tree).</summary>
    public void Open(string tab, bool pause = true)
    {
        var index = Math.Max(0, Array.IndexOf(Tabs, tab));
        if (!Available(index)) index = 0;
        if (!_root.Visible)
        {
            _root.Visible = true;
            _paused = pause;
            if (pause) GetTree().Paused = true;
            if (Hud is not null) Hud.Visible = false;
            if (Story is not null) Story.Visible = false;
            _mouseBefore = Input.MouseMode;
            Input.MouseMode = Input.MouseModeEnum.Visible;
            Flash.Audio.Sounds.Play("whoosh", -14, 1.3f);
            _tab = -1;
        }
        Show(index);
    }

    public void Close()
    {
        if (!_root.Visible) return;
        Map?.Show(false);
        Review?.Embed(false);
        _root.Visible = false;
        ClosedFrame = Engine.GetProcessFrames();
        if (Hud is not null) Hud.Visible = true;
        if (Story is not null) Story.Visible = true;
        Input.MouseMode = _mouseBefore;   // (the viewfinder holds the mouse while it is up)
        Flash.Audio.Sounds.Play("click", -10, 0.9f);
        // unpaused after this frame, so the same Esc does not open the pause menu too
        if (_paused) Callable.From(() => GetTree().Paused = false).CallDeferred();
    }

    private void Show(int tab)
    {
        if (tab == _tab || !Available(tab)) return;
        if (_tab >= 0) Flash.Audio.Sounds.Play("click", -12, 1.25f);
        _tab = tab;
        _bar.Selected = tab;
        foreach (var c in _page.GetChildren()) { _page.RemoveChild(c); c.QueueFree(); }
        _rows.Clear(); _card = null;
        var name = Tabs[tab];
        Map?.Show(name == "map");
        Review?.Embed(name == "photos");
        _dim.Visible = name is "missions" or "collectibles";
        if (name == "missions") BuildMissions();
        else if (name == "collectibles") BuildCollectibles();
    }

    // ---------------------------------------------------------------- portraits

    /// <summary>A person's (or a star's) face, rendered once and kept.</summary>
    private Texture2D? Portrait(string who)
    {
        var model = HudKit.ModelOf(who) ?? (Game.Instance.Content.Celebs.TryGetValue(who, out var cd) ? cd.Model : null);
        if (model is null) return null;
        if (!_portraits.TryGetValue(who, out var studio))
        {
            studio = new PortraitStudio { Name = $"Face_{who}", Model = model, Expression = "smile", Turn = 16, Rim = HudKit.Of(who), Pixels = 320 };
            AddChild(studio);
            _portraits[who] = studio;
        }
        return studio.GetTexture();
    }

    // ---------------------------------------------------------------- missions

    private void BuildMissions()
    {
        var g = Game.Instance;
        var book = g.Story;
        var director = Flash.Story.MissionDirector.Instance;
        var lou = Flash.Player.Player.Instance;
        var notebook = new Notebook();
        notebook.SetAnchorsPreset(Control.LayoutPreset.LeftWide);
        notebook.OffsetLeft = 50; notebook.OffsetRight = 50 + Notebook.Wide; notebook.OffsetTop = 96; notebook.OffsetBottom = -36;
        _page.AddChild(notebook);
        var col = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        col.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        col.OffsetLeft = 36; col.OffsetRight = -16; col.OffsetTop = 38; col.OffsetBottom = -16;
        col.AddThemeConstantOverride("separation", 10);
        notebook.AddChild(col);

        // the day on a gold tag, the reputations beside it
        var head = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; head.AddThemeConstantOverride("separation", 16);
        head.AddChild(Tag(Tr("ui.day").Replace("{0}", (g.Clock.Now.Day + 1).ToString()).ToUpperInvariant(), UiStyle.Gold, UiStyle.Ink));
        head.AddChild(new Control { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
        head.AddChild(Rep("star", UiStyle.Teal, Tr("ui.stat.respect"), book.Respected));
        head.AddChild(Rep("sparkle", new Color("#ff6b86"), Tr("ui.stat.sleaze"), book.Sleaze));
        col.AddChild(head);

        // the main mission
        var main = Section(Tr("ui.menu.main").ToUpperInvariant(), UiStyle.Gold, null, out var mainCol);
        col.AddChild(main);
        var mission = book.Current(g.Missions);
        var step = book.CurrentStep(g.Missions);
        var words = director?.Words ?? (null, null, null, null);
        _card = new MissionCard { Tracked = director?.Tracked is null };
        if (mission is not null)
        {
            var face = Flash.Story.MissionDirector.Face(mission, step);
            _card.Photo = Portrait(face);
            _card.Rim = HudKit.Of(face);
            _card.Title = Tr(mission.TitleKey);
            _card.Objective = words.Objective ?? "";
            _card.Metres = director?.Target is { } t && lou is not null ? (t - lou.GlobalPosition).Slide(Vector3.Up).Length() : null;
            _card.Progress = mission.Steps.Count == 0 ? 0 : (float)book.Step / mission.Steps.Count;
            var desc = $"story.{mission.Id}.desc";
            _card.Description = Tr(desc) is var d && d != desc ? d : "";
            _card.Tip = words.Tip;
        }
        else
        {
            _card.Title = Tr("ui.menu.no_mission");
            _card.Objective = Tr("story.act1.end");
        }
        _card.Pressed += () => { if (director is not null) director.Tracked = null; Retrack(); };
        mainCol.AddChild(_card);

        // the side jobs
        var jobs = Section(Tr("ui.menu.side").ToUpperInvariant(), UiStyle.Teal, "camera_fill", out var jobsCol);
        jobs.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        col.AddChild(jobs);
        var open = director?.OpenJobs ?? Array.Empty<Job>();
        if (open.Count == 0)
        {
            var none = new Label { Text = Tr("ui.menu.no_jobs"), LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 17, new Color(UiStyle.Cream, 0.6f)), AutowrapMode = TextServer.AutowrapMode.WordSmart, MouseFilter = Control.MouseFilterEnum.Ignore };
            jobsCol.AddChild(none);
        }
        else
        {
            var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, FollowFocus = true };
            jobsCol.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
            jobsCol.AddChild(scroll);
            var list = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill }; list.AddThemeConstantOverride("separation", 8);
            scroll.AddChild(list);
            foreach (var job in open.OrderBy(j => j.Kind == "sighting" ? 0 : 1).ThenBy(j => j.End.TotalSeconds))
            {
                var row = new JobRow { Id = job.Id, Photo = Portrait(job.Celeb), Rim = HudKit.Of(job.Celeb) };
                var celeb = g.Content.Celebs.TryGetValue(job.Celeb, out var cd) ? cd.Name.Get(g.Locale) : job.Celeb;
                if (job.Kind == "sighting")
                {
                    row.Title = Tr("ui.job.sighting_title").Replace("{celeb}", celeb);
                    row.Task = Tr("ui.job.sighting_task").Replace("{place}", director!.PlaceNameOf(job.Place));
                }
                else
                {
                    row.Title = job.Outlet is not null && g.Content.Outlets.TryGetValue(job.Outlet, out var o) ? o.Name.Get(g.Locale) : "";
                    row.Task = Tr("ui.job.brief_task").Replace("{celeb}", celeb).Replace("{category}", Tr($"ui.category.{job.Category}"));
                    row.Bonus = job.Bonus;
                }
                row.Until = Tr("ui.job.until").Replace("{0}", job.End.Clock);
                row.Metres = director!.JobSpot(job) is { } at && lou is not null ? (at - lou.GlobalPosition).Slide(Vector3.Up).Length() : null;
                row.Tracked = director.Tracked == job.Id;
                var id = job.Id;
                row.Pressed += () => { director.Tracked = director.Tracked == id ? null : id; Retrack(); };
                list.AddChild(row);
                _rows.Add(row);
            }
        }
        // a pad navigates by focus from the start; with the mouse nothing is lit until it points at something
        if (Glyphs.Pad) _card.CallDeferred(Control.MethodName.GrabFocus);
    }

    /// <summary>The radios and the card after a pick (the GPS follows on the next frame of play).</summary>
    private void Retrack()
    {
        var tracked = Flash.Story.MissionDirector.Instance?.Tracked;
        Flash.Audio.Sounds.Play("click", -8, tracked is null ? 1f : 1.2f);
        foreach (var r in _rows) r.Tracked = r.Id == tracked;
        if (_card is not null) _card.Tracked = tracked is null;
    }

    /// <summary>A coloured tag with dark words (the day).</summary>
    private static PanelContainer Tag(string text, Color bg, Color fg)
    {
        var tag = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        var sb = new StyleBoxFlat { BgColor = bg, AntiAliasing = true, ContentMarginLeft = 12, ContentMarginRight = 12, ContentMarginTop = 2, ContentMarginBottom = 2, ShadowColor = new Color(0, 0, 0, 0.3f), ShadowSize = 4, ShadowOffset = new Vector2(0, 2) };
        sb.SetCornerRadiusAll(7);
        tag.AddThemeStyleboxOverride("panel", sb);
        tag.AddChild(HudKit.Text(text, UiStyle.Anton, 20, fg));
        return tag;
    }

    /// <summary>A reputation, small: its glyph, its name, its value.</summary>
    private static HBoxContainer Rep(string glyph, Color colour, string name, int value)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        row.AddThemeConstantOverride("separation", 6);
        row.AddChild(new Icon { Glyph = glyph, Colour = colour, CustomMinimumSize = new Vector2(18, 18), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
        row.AddChild(HudKit.Text(name.ToUpperInvariant(), UiStyle.Anton, 15, new Color(UiStyle.Cream, 0.7f)));
        row.AddChild(HudKit.Text(value.ToString(), UiStyle.Nunito(900), 17, colour));
        return row;
    }

    /// <summary>A section of the notebook: a darker panel with a heading (an icon before it, perhaps).</summary>
    private static PanelContainer Section(string title, Color colour, string? glyph, out VBoxContainer column)
    {
        var panel = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        var sb = new StyleBoxFlat { BgColor = new Color(0.16f, 0.125f, 0.1f, 0.94f), AntiAliasing = true, BorderColor = new Color(1, 0.9f, 0.75f, 0.08f),
            ContentMarginLeft = 12, ContentMarginRight = 12, ContentMarginTop = 10, ContentMarginBottom = 12 };
        sb.SetCornerRadiusAll(14); sb.SetBorderWidthAll(1);
        panel.AddThemeStyleboxOverride("panel", sb);
        column = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; column.AddThemeConstantOverride("separation", 10);
        var head = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; head.AddThemeConstantOverride("separation", 10);
        if (glyph is not null) head.AddChild(new Icon { Glyph = glyph, Colour = colour, Inner = new Color(0.16f, 0.125f, 0.1f), CustomMinimumSize = new Vector2(28, 28), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
        head.AddChild(HudKit.Text(title, UiStyle.Anton, 26, colour));
        column.AddChild(head);
        panel.AddChild(column);
        return panel;
    }

    // ---------------------------------------------------------------- collectibles

    /// <summary>The moments a star can be caught in: their routine's, the sightings', the story's.</summary>
    private static List<string> MomentsOf(string celeb)
    {
        var g = Game.Instance;
        var list = new List<string>();
        void Add(string? m) { if (m is not null && g.Content.Moments.ContainsKey(m) && !list.Contains(m)) list.Add(m); }
        if (g.Content.Celebs.TryGetValue(celeb, out var def))
        {
            foreach (var r in def.Routine) Add(r.Moment);
            if (def.Routine.Any(r => r.Kind == "ride")) Add("arrival");
        }
        if (g.Jobs.Sightings.Moments.TryGetValue(celeb, out var seen)) foreach (var m in seen) Add(m);
        foreach (var s in g.Missions.Missions.SelectMany(m => m.Steps))
            if (s.Stage is { } st && st.Celeb == celeb) foreach (var m in st.Moments) Add(m);
        return list;
    }

    private void BuildCollectibles()
    {
        var g = Game.Instance;
        var notebook = new Notebook();
        notebook.SetAnchorsPreset(Control.LayoutPreset.LeftWide);
        notebook.OffsetLeft = 50; notebook.OffsetRight = 50 + 860; notebook.OffsetTop = 96; notebook.OffsetBottom = -36;
        _page.AddChild(notebook);
        var scroll = new ScrollContainer { HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled, FollowFocus = true };
        scroll.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        scroll.OffsetLeft = 36; scroll.OffsetRight = -14; scroll.OffsetTop = 38; scroll.OffsetBottom = -14;
        notebook.AddChild(scroll);
        var col = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill }; col.AddThemeConstantOverride("separation", 12);
        scroll.AddChild(col);

        // the moments: each star's, a photo for those caught, a lock for the rest
        var caught = 0; var all = 0;
        var stars = Section(Tr("ui.menu.moments").ToUpperInvariant(), UiStyle.Gold, "star", out var starsCol);
        col.AddChild(stars);
        foreach (var celeb in g.Content.Celebs.Values.OrderByDescending(c => c.Fame))
        {
            var moments = MomentsOf(celeb.Id);
            var shots = g.Album.Photos.Where(p => p.Score.SubjectId == celeb.Id && p.Score.MomentId is not null).GroupBy(p => p.Score.MomentId!).ToDictionary(x => x.Key, x => x.OrderByDescending(p => p.Score.Moment * p.Score.Quality).First());
            var got = moments.Count(shots.ContainsKey);
            caught += got; all += moments.Count;
            var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; row.AddThemeConstantOverride("separation", 14);
            var face = new Thumb { Photo = Portrait(celeb.Id), Rim = HudKit.Of(celeb.Id), CustomMinimumSize = new Vector2(84, 84), SizeFlagsVertical = Control.SizeFlags.ShrinkBegin };
            row.AddChild(face);
            var right = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore }; right.AddThemeConstantOverride("separation", 6);
            var name = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; name.AddThemeConstantOverride("separation", 10);
            name.AddChild(HudKit.Text(celeb.Name.Get(g.Locale), UiStyle.Nunito(900), 22, UiStyle.Cream));
            var count = HudKit.Text($"{got}/{moments.Count}", UiStyle.Nunito(900), 18, got == moments.Count ? UiStyle.Gold : new Color(UiStyle.Cream, 0.55f));
            count.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            name.AddChild(count);
            right.AddChild(name);
            var grid = new HFlowContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; grid.AddThemeConstantOverride("h_separation", 8); grid.AddThemeConstantOverride("v_separation", 8);
            foreach (var m in moments)
            {
                var tile = new MomentTile { Caption = Tr($"moment.{m}"), Photo = shots.TryGetValue(m, out var best) ? g.Pictures.GetValueOrDefault(best.Id) : null, Caught = shots.ContainsKey(m) };
                grid.AddChild(tile);
            }
            right.AddChild(grid);
            row.AddChild(right);
            starsCol.AddChild(row);
        }
        var head = (HBoxContainer)starsCol.GetChild(0);
        var total = HudKit.Text($"{caught}/{all}", UiStyle.Nunito(900), 20, UiStyle.Gold);
        total.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        head.AddChild(new Control { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
        head.AddChild(total);

        // the places: the county's landmarks, those been to named
        if (County.Instance?.Layout is { } layout)
        {
            var seen = layout.Landmarks.Count(l => g.Story.Flags.Contains($"seen:{l.Id}"));
            var places = Section(Tr("ui.menu.places").ToUpperInvariant(), UiStyle.Teal, "pin", out var placesCol);
            var ph = (HBoxContainer)placesCol.GetChild(0);
            ph.AddChild(new Control { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
            var pt = HudKit.Text($"{seen}/{layout.Landmarks.Count}", UiStyle.Nunito(900), 20, UiStyle.Teal);
            pt.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            ph.AddChild(pt);
            col.AddChild(places);
            var flow = new HFlowContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; flow.AddThemeConstantOverride("h_separation", 8); flow.AddThemeConstantOverride("v_separation", 8);
            foreach (var l in layout.Landmarks.OrderBy(l => g.Story.Flags.Contains($"seen:{l.Id}") ? 0 : 1).ThenBy(l => l.Name.Get(g.Locale)))
            {
                var been = g.Story.Flags.Contains($"seen:{l.Id}");
                var chip = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
                var sb = new StyleBoxFlat { BgColor = been ? new Color(UiStyle.Teal, 0.2f) : new Color(1, 1, 1, 0.04f), BorderColor = been ? new Color(UiStyle.Teal, 0.8f) : new Color(1, 1, 1, 0.1f), AntiAliasing = true,
                    ContentMarginLeft = 10, ContentMarginRight = 12, ContentMarginTop = 4, ContentMarginBottom = 4 };
                sb.SetCornerRadiusAll(12); sb.SetBorderWidthAll(1);
                chip.AddThemeStyleboxOverride("panel", sb);
                var cr = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore }; cr.AddThemeConstantOverride("separation", 6);
                cr.AddChild(new Icon { Glyph = been ? "check" : "lock", Colour = been ? UiStyle.Teal : new Color(UiStyle.Cream, 0.35f), Inner = new Color(0.16f, 0.125f, 0.1f), CustomMinimumSize = new Vector2(16, 16), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter });
                cr.AddChild(HudKit.Text(been ? l.Name.Get(g.Locale) : "? ? ?", UiStyle.Nunito(800), 15, been ? UiStyle.Cream : new Color(UiStyle.Cream, 0.35f)));
                chip.AddChild(cr);
                flow.AddChild(chip);
            }
            placesCol.AddChild(flow);
        }
    }
}

/// <summary>Over the county: dark on the left where the notebook is, lighter to the right, a shade under the tabs.</summary>
public partial class Dimmer : Control
{
    private static GradientTexture2D? _across, _down;

    public override void _Draw()
    {
        _across ??= Ramp(new Vector2(1, 0), 0.72f, 0.14f);
        _down ??= Ramp(new Vector2(0, 1), 0.45f, 0f);
        DrawTextureRect(_across, new Rect2(Vector2.Zero, Size), false);
        DrawTextureRect(_down, new Rect2(0, 0, Size.X, 180), false);
    }

    private static GradientTexture2D Ramp(Vector2 to, float from, float until)
    {
        var shade = new Color(0.06f, 0.045f, 0.035f);
        var g = new Gradient();
        g.SetColor(0, new Color(shade, from)); g.SetColor(1, new Color(shade, until));
        g.AddPoint(0.42f, new Color(shade, Mathf.Lerp(from, until, 0.55f)));
        return new GradientTexture2D { Gradient = g, FillFrom = Vector2.Zero, FillTo = to, Width = 256, Height = 256 };
    }
}

/// <summary>
/// The tabs: a dark bar with an icon and a name for each, the open one on a torn scrap of cream
/// paper; Q and E (LB and RB) on little ears at the ends. Clicked: the tab.
/// </summary>
public partial class MenuTabs : Control
{
    public const float Width = 1010, Tall = 112;
    private const float Ear = 74, BarTop = 12, BarH = 90;
    private static readonly string[] Glyph = { "clipboard", "map", "picture", "star" };
    private string[] _names = Array.Empty<string>();
    public string[] Names { get => _names; set { _names = value; QueueRedraw(); } }
    private int _selected;
    public int Selected { get => _selected; set { _selected = value; QueueRedraw(); } }
    private int _hover = -1;
    public event Action<int>? Picked;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Stop;
        TextureRepeat = TextureRepeatEnum.Enabled;
        Glyphs.Changed += QueueRedraw;
        MouseExited += () => { _hover = -1; QueueRedraw(); };
    }

    public override void _ExitTree() => Glyphs.Changed -= QueueRedraw;

    private float TabW => (Width - Ear * 2) / Math.Max(1, _names.Length);
    private Rect2 TabRect(int i) => new(Ear + i * TabW, BarTop, TabW, BarH);

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseMotion mm)
        {
            var h = -1;
            for (var i = 0; i < _names.Length; i++) if (TabRect(i).HasPoint(mm.Position)) h = i;
            if (h != _hover) { _hover = h; QueueRedraw(); }
        }
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } b)
        {
            for (var i = 0; i < _names.Length; i++) if (TabRect(i).HasPoint(b.Position)) { Picked?.Invoke(i); AcceptEvent(); }
            if (new Rect2(0, BarTop, Ear, BarH).HasPoint(b.Position)) Step(-1);
            if (new Rect2(Width - Ear, BarTop, Ear, BarH).HasPoint(b.Position)) Step(1);
        }
    }

    private void Step(int d) => Picked?.Invoke((_selected + d + _names.Length) % _names.Length);

    public override void _Draw()
    {
        var panel = new Color(0.1f, 0.08f, 0.066f, 0.95f);
        // the ears behind the bar's ends, each with its key
        foreach (var (x, key, pad) in new[] { (0f, "Q", "LB"), (Width - Ear - 18, "E", "RB") })
        {
            var ear = new StyleBoxFlat { BgColor = panel, AntiAliasing = true, BorderColor = new Color(1, 0.9f, 0.75f, 0.1f), ShadowColor = new Color(0, 0, 0, 0.35f), ShadowSize = 10, ShadowOffset = new Vector2(0, 4) };
            ear.SetCornerRadiusAll(16); ear.SetBorderWidthAll(1);
            DrawStyleBox(ear, new Rect2(x, BarTop + 12, Ear + 18, BarH - 24));
            var cx = x == 0 ? Ear * 0.46f : Width - Ear * 0.46f;
            Cap(new Vector2(cx, BarTop + BarH / 2), Glyphs.Pad ? pad : key);
        }
        // the bar
        var bar = new StyleBoxFlat { BgColor = panel, AntiAliasing = true, BorderColor = new Color(1, 0.9f, 0.75f, 0.12f), ShadowColor = new Color(0, 0, 0, 0.4f), ShadowSize = 14, ShadowOffset = new Vector2(0, 6) };
        bar.SetCornerRadiusAll(22); bar.SetBorderWidthAll(1);
        DrawStyleBox(bar, new Rect2(Ear, BarTop, Width - Ear * 2, BarH));
        for (var i = 1; i < _names.Length; i++)
            if (i != _selected && i - 1 != _selected)
                DrawLine(new Vector2(Ear + i * TabW, BarTop + 18), new Vector2(Ear + i * TabW, BarTop + BarH - 18), new Color(1, 0.9f, 0.75f, 0.12f), 1);
        for (var i = 0; i < _names.Length; i++)
        {
            var r = TabRect(i);
            var on = i == _selected;
            if (on) Scrap(r);
            else if (i == _hover) { var hb = new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.06f), AntiAliasing = true }; hb.SetCornerRadiusAll(16); DrawStyleBox(hb, r.Grow(-6)); }
            var ink = on ? UiStyle.Ink : new Color(UiStyle.Cream, i == _hover ? 1f : 0.82f);
            var iconBox = new Rect2(r.GetCenter().X - 21, r.Position.Y + (on ? 8 : 14), 42, 42);
            Icons.Draw(this, Glyph[i % Glyph.Length], iconBox, ink, on ? new Color("#f4e8d0") : panel);
            var font = UiStyle.Anton;
            var size = on ? 22 : 20;
            var w = font.GetStringSize(_names[i], HorizontalAlignment.Left, -1, size).X;
            DrawString(font, new Vector2(r.GetCenter().X - w / 2, r.Position.Y + (on ? 80 : 82)), _names[i], HorizontalAlignment.Left, -1, size, ink);
        }
    }

    /// <summary>The open tab: a scrap of cream paper, torn at the edges, a little crooked, a red misprint along its foot.</summary>
    private void Scrap(Rect2 r)
    {
        var rect = new Rect2(r.Position + new Vector2(6, -16), r.Size + new Vector2(-12, 26));
        var pts = Paper.Torn(rect, 11, 2.2f);
        var turn = Transform2D.Identity.Translated(-rect.GetCenter()).Rotated(-0.025f).Translated(rect.GetCenter());
        var shape = pts.Select(p => turn * p).ToArray();
        DrawColoredPolygon(shape.Select(p => p + new Vector2(0, 5)).ToArray(), new Color(0, 0, 0, 0.35f));
        DrawColoredPolygon(shape.Select(p => p + new Vector2(-2.5f, 2.5f)).ToArray(), new Color(UiStyle.Tabloid, 0.9f));
        Paper.Fill(this, shape, new Color("#f4e8d0"));
    }

    private void Cap(Vector2 c, string text)
    {
        var font = UiStyle.Nunito(900);
        var w = Mathf.Max(34, font.GetStringSize(text, HorizontalAlignment.Left, -1, 17).X + 18);
        var r = new Rect2(c - new Vector2(w / 2, 18), new Vector2(w, 36));
        var edge = new StyleBoxFlat { BgColor = new Color("#c4ab82"), AntiAliasing = true }; edge.SetCornerRadiusAll(8);
        DrawStyleBox(edge, r);
        var face = new StyleBoxFlat { BgColor = new Color("#fbf1dc"), AntiAliasing = true }; face.SetCornerRadiusAll(8);
        DrawStyleBox(face, new Rect2(r.Position, r.Size - new Vector2(0, 3)));
        var tw = font.GetStringSize(text, HorizontalAlignment.Left, -1, 17).X;
        DrawString(font, new Vector2(c.X - tw / 2, c.Y + 4.5f), text, HorizontalAlignment.Left, -1, 17, UiStyle.Ink);
    }
}

/// <summary>Paper: torn outlines and a fibre texture to fill them with (the cards, the open tab).</summary>
public static class Paper
{
    private static ImageTexture? _fibre;

    /// <summary>A soft paper grain (white, to be tinted): mottled, a few long fibres. Made once.</summary>
    public static ImageTexture Fibre
    {
        get
        {
            if (_fibre is not null) return _fibre;
            const int n = 256;
            var img = Image.CreateEmpty(n, n, false, Image.Format.Rgba8);
            var noise = new FastNoiseLite { Seed = 7, Frequency = 0.035f, FractalOctaves = 4 };
            var rng = new RandomNumberGenerator { Seed = 11 };
            var lum = new float[n * n];
            for (var y = 0; y < n; y++)
                for (var x = 0; x < n; x++)
                {
                    // tileable: the noise sampled on a torus
                    float a = x / (float)n * Mathf.Tau, b = y / (float)n * Mathf.Tau;
                    var v = noise.GetNoise3D(Mathf.Cos(a) * 40, Mathf.Sin(a) * 40, Mathf.Cos(b) * 40 + Mathf.Sin(b) * 17);
                    lum[y * n + x] = 0.955f + v * 0.05f + (rng.Randf() - 0.5f) * 0.018f;
                }
            for (var f = 0; f < 70; f++)
            {
                var p = new Vector2(rng.Randf() * n, rng.Randf() * n); var dir = Vector2.Right.Rotated(rng.Randf() * Mathf.Tau);
                var len = rng.RandfRange(6, 22); var dark = rng.Randf() < 0.5f ? -0.03f : 0.02f;
                for (var t = 0f; t < len; t += 0.7f)
                {
                    var q = p + dir * t; var xi = ((int)q.X % n + n) % n; var yi = ((int)q.Y % n + n) % n;
                    lum[yi * n + xi] += dark;
                    dir = dir.Rotated(rng.RandfRange(-0.15f, 0.15f));
                }
            }
            for (var i = 0; i < n * n; i++) { var l = Mathf.Clamp(lum[i], 0, 1); img.SetPixel(i % n, i / n, new Color(l, l, l, 1)); }
            img.GenerateMipmaps();
            return _fibre = ImageTexture.CreateFromImage(img);
        }
    }

    /// <summary>A rectangle's outline with torn edges (a point every <paramref name="step"/> px, nudged up to <paramref name="rough"/> px).</summary>
    public static Vector2[] Torn(Rect2 r, int seed, float rough = 1.8f, float step = 7)
    {
        var rng = new RandomNumberGenerator { Seed = (ulong)seed };
        var pts = new List<Vector2>();
        void Edge(Vector2 a, Vector2 b, Vector2 outward)
        {
            var len = a.DistanceTo(b); var k = Math.Max(2, (int)(len / step));
            for (var i = 0; i < k; i++)
            {
                var t = i / (float)k;
                var nudge = rng.RandfRange(-rough, rough) + (rng.Randf() < 0.05f ? -rough * 1.6f : 0);
                pts.Add(a.Lerp(b, t) + outward * nudge);
            }
        }
        var tl = r.Position + new Vector2(2, 1); var tr = new Vector2(r.End.X - 1, r.Position.Y + 2); var br = r.End - new Vector2(2, 1); var bl = new Vector2(r.Position.X + 1, r.End.Y - 2);
        Edge(tl, tr, Vector2.Up); Edge(tr, br, Vector2.Right); Edge(br, bl, Vector2.Down); Edge(bl, tl, Vector2.Left);
        return pts.ToArray();
    }

    /// <summary>Fills an outline with tinted paper (the item needs TextureRepeat on for the grain to tile).</summary>
    public static void Fill(CanvasItem ci, Vector2[] shape, Color tint)
    {
        var uvs = shape.Select(p => p / 256f).ToArray();
        ci.DrawColoredPolygon(shape, tint, uvs, Fibre);
    }
}

/// <summary>The notebook the missions are kept in: dark, a page edge behind it, spiral rings down its left side.</summary>
public partial class Notebook : Control
{
    public const float Wide = 592;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Stop;
        TextureRepeat = TextureRepeatEnum.Enabled;
        Resized += QueueRedraw;
    }

    public override void _Draw()
    {
        var size = Size;
        // the pages behind, a little up and to the left
        var back = new StyleBoxFlat { BgColor = new Color(0.2f, 0.16f, 0.13f, 0.95f), AntiAliasing = true };
        back.SetCornerRadiusAll(16);
        DrawStyleBox(back, new Rect2(new Vector2(-5, -8), size + new Vector2(-4, 0)));
        var body = new StyleBoxFlat { BgColor = new Color(0.085f, 0.066f, 0.054f, 0.96f), AntiAliasing = true, BorderColor = new Color(1, 0.9f, 0.75f, 0.1f), ShadowColor = new Color(0, 0, 0, 0.5f), ShadowSize = 24, ShadowOffset = new Vector2(4, 10) };
        body.SetCornerRadiusAll(18); body.SetBorderWidthAll(1);
        DrawStyleBox(body, new Rect2(Vector2.Zero, size));
        // a faint grain on the cover
        var cover = Paper.Torn(new Rect2(2, 2, size.X - 4, size.Y - 4), 3, 0, 40);
        DrawColoredPolygon(cover, new Color(0.25f, 0.2f, 0.16f, 0.12f), cover.Select(p => p / 256f).ToArray(), Paper.Fibre);
        // the spiral: a punched hole every few lines, the wire through it and round the spine
        var metal = new Color(0.8f, 0.77f, 0.72f, 0.95f);
        for (var y = 28f; y < size.Y - 22; y += 26)
        {
            DrawCircle(new Vector2(16, y), 4.5f, new Color(0.02f, 0.015f, 0.01f, 1));
            DrawPolyline(new[] { new Vector2(-6, y + 3), new Vector2(-5, y - 3), new Vector2(2, y - 6), new Vector2(10, y - 4), new Vector2(15, y) }, new Color(0, 0, 0, 0.5f), 4, true);
            DrawPolyline(new[] { new Vector2(-6, y + 3), new Vector2(-5, y - 3), new Vector2(2, y - 6), new Vector2(10, y - 4), new Vector2(15, y) }, metal, 2.4f, true);
            DrawLine(new Vector2(0, y - 5), new Vector2(6, y - 5.5f), new Color(1, 1, 1, 0.5f), 1, true);
        }
    }
}

/// <summary>A face (or a photo) in a little cream frame, rounded, a warm sky behind a portrait.</summary>
public partial class Thumb : Control
{
    public Texture2D? Photo { get; set; }
    public Color Rim { get; set; } = UiStyle.Gold;
    /// <summary>A portrait (a sky behind it) or a photo.</summary>
    public bool Face { get; set; } = true;

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; if (Face) SetProcess(true); }

    // the portrait renders over its first frames
    private int _frames;
    public override void _Process(double delta) { if (++_frames < 20) QueueRedraw(); else SetProcess(false); }

    public override void _Draw()
    {
        var r = new Rect2(Vector2.Zero, Size);
        var frame = new StyleBoxFlat { BgColor = new Color("#f6ecd9"), AntiAliasing = true, ShadowColor = new Color(0, 0, 0, 0.35f), ShadowSize = 5, ShadowOffset = new Vector2(0, 2) };
        frame.SetCornerRadiusAll(9);
        DrawStyleBox(frame, r);
        var inner = r.Grow(-3);
        if (Face) Sky.Draw(this, inner, Rim);
        if (Photo is not null)
        {
            var src = Face ? new Rect2(Photo.GetSize() * new Vector2(0.09f, 0.01f), Photo.GetSize() * 0.82f) : new Rect2(Vector2.Zero, Photo.GetSize());
            DrawTextureRectRegion(Photo, inner, src);
        }
    }
}

/// <summary>
/// The warm evening a portrait is shot against (the title's polaroids): dusk orange into pink, the
/// person's colour at the foot, a few soft lights out of focus.
/// </summary>
public static class Sky
{
    private static readonly Dictionary<Color, GradientTexture2D> Ramps = new();

    public static void Draw(CanvasItem ci, Rect2 r, Color rim)
    {
        if (!Ramps.TryGetValue(rim, out var tex))
        {
            var g = new Gradient();
            g.SetColor(0, new Color("#ffb46b")); g.SetColor(1, rim.Lerp(new Color("#6a3470"), 0.5f));
            g.AddPoint(0.5f, new Color("#f07f86"));
            Ramps[rim] = tex = new GradientTexture2D { Gradient = g, FillFrom = new Vector2(0.5f, 0), FillTo = new Vector2(0.5f, 1), Width = 8, Height = 64 };
        }
        ci.DrawTextureRect(tex, r, false);
        var rng = new RandomNumberGenerator { Seed = (ulong)(rim.ToRgba32() ^ 0x5eed) };
        for (var i = 0; i < 7; i++)
        {
            var c = new Vector2(r.Position.X + rng.RandfRange(0, r.Size.X), r.Position.Y + rng.RandfRange(0, r.Size.Y * 0.6f));
            ci.DrawCircle(c, rng.RandfRange(0.05f, 0.13f) * r.Size.X, new Color(1, rng.RandfRange(0.8f, 1f), rng.RandfRange(0.65f, 0.95f), rng.RandfRange(0.1f, 0.24f)));
        }
    }
}

/// <summary>
/// The main mission on a scrap of paper: a polaroid of whose mission it is taped on, a red pushpin,
/// the title, the objective, how far (a red pin), a line for how far along, what it is about.
/// Pressed: the GPS goes back to it from a side job.
/// </summary>
public partial class MissionCard : PanelContainer
{
    public Texture2D? Photo { get; set; }
    public Color Rim { get; set; } = UiStyle.Gold;
    public string Title { get; set; } = "";
    public string Objective { get; set; } = "";
    public string Description { get; set; } = "";
    public string? Tip { get; set; }
    public float? Metres { get; set; }
    public float Progress { get; set; }
    /// <summary>Clicked, or Space / Enter / A on it.</summary>
    public event Action? Pressed;
    private bool _tracked = true;
    /// <summary>The GPS leads to the mission (not to a side job): the pin is red.</summary>
    public bool Tracked { get => _tracked; set { _tracked = value; if (_pin is not null) _pin.Colour = value ? new Color("#e8333a") : new Color(UiStyle.Ink, 0.35f); QueueRedraw(); } }
    private Icon? _pin;
    private Vector2[]? _shape;
    private const float PhotoW = 176;

    public override void _Ready()
    {
        FocusMode = FocusModeEnum.All;
        MouseFilter = MouseFilterEnum.Stop;
        TextureRepeat = TextureRepeatEnum.Enabled;
        MouseDefaultCursorShape = CursorShape.PointingHand;
        var pad = new StyleBoxEmpty { ContentMarginLeft = 22, ContentMarginRight = 26, ContentMarginTop = 22, ContentMarginBottom = 22 };
        AddThemeStyleboxOverride("panel", pad);
        RotationDegrees = -1.1f;
        // the polaroid beside the title, the objective, how far and how far along; what it is about across the foot
        var stack = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore }; stack.AddThemeConstantOverride("separation", 6);
        AddChild(stack);
        var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore }; row.AddThemeConstantOverride("separation", 18);
        stack.AddChild(row);
        var holder = new Control { CustomMinimumSize = new Vector2(PhotoW, 196), MouseFilter = MouseFilterEnum.Ignore, SizeFlagsVertical = SizeFlags.ShrinkBegin };
        holder.AddChild(new TapedPhoto { Photo = Photo, Rim = Rim, Position = new Vector2(2, 4), Size = new Vector2(PhotoW - 6, 190), RotationDegrees = -4.5f, PivotOffset = new Vector2(PhotoW / 2, 95) });
        row.AddChild(holder);
        var col = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill, MouseFilter = MouseFilterEnum.Ignore }; col.AddThemeConstantOverride("separation", 2);
        row.AddChild(col);
        var full = Notebook.Wide - 36 - 16 - 24 - 48;
        var width = full - PhotoW - 18;
        Label Words(string text, Font font, int size, Color colour, float w, int spacing = -3)
        {
            var settings = UiStyle.Text(font, size, colour);
            settings.LineSpacing = spacing;
            return new Label { Text = text, LabelSettings = settings, AutowrapMode = TextServer.AutowrapMode.WordSmart, CustomMinimumSize = new Vector2(w, 0), MouseFilter = MouseFilterEnum.Ignore };
        }
        col.AddChild(Words(Title, UiStyle.Anton, 42, UiStyle.Ink, width, -6));
        col.AddChild(Words(Objective, UiStyle.Nunito(700), 21, new Color(UiStyle.Ink, 0.92f), width));
        if (Metres is { } m)
        {
            var far = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore }; far.AddThemeConstantOverride("separation", 10);
            _pin = new Icon { Glyph = "pin", Colour = new Color("#e8333a"), Inner = new Color("#f3e6cd"), CustomMinimumSize = new Vector2(24, 30), SizeFlagsVertical = SizeFlags.ShrinkCenter };
            far.AddChild(_pin);
            far.AddChild(HudKit.Text(m >= 1000 ? $"{m / 1000:0.0} km" : $"{m:0} m", UiStyle.Nunito(800), 25, UiStyle.Ink));
            col.AddChild(new Control { CustomMinimumSize = new Vector2(0, 6), MouseFilter = MouseFilterEnum.Ignore });
            col.AddChild(far);
            Tracked = _tracked;
        }
        col.AddChild(new ProgressLine { Value = Progress, CustomMinimumSize = new Vector2(width, 18) });
        if (Description.Length > 0) stack.AddChild(Words(Description, UiStyle.Nunito(600), 17, new Color(UiStyle.Ink, 0.86f), full));
        if (Tip is not null)
        {
            var tip = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore }; tip.AddThemeConstantOverride("separation", 8);
            var tag = HudKit.Text(Tr("ui.tip"), UiStyle.Anton, 15, UiStyle.Tabloid);
            tag.SizeFlagsVertical = SizeFlags.ShrinkBegin;
            tip.AddChild(tag);
            tip.AddChild(Words(Tip, UiStyle.Nunito(700), 14, new Color(UiStyle.Ink, 0.62f), full - 40, -2));
            stack.AddChild(tip);
        }
        Resized += () => { _shape = null; PivotOffset = Size / 2; QueueRedraw(); };
        FocusEntered += QueueRedraw; FocusExited += QueueRedraw;
        MouseEntered += () => GrabFocus();
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left } || e.IsActionPressed("ui_accept")) { Pressed?.Invoke(); AcceptEvent(); }
    }

    public override void _Draw()
    {
        _shape ??= Paper.Torn(new Rect2(Vector2.Zero, Size), 5, 1.6f);
        DrawColoredPolygon(_shape.Select(p => p + new Vector2(3, 6)).ToArray(), new Color(0, 0, 0, 0.32f));
        Paper.Fill(this, _shape, new Color("#f3e6cd"));
        // a crease and a darker corner, like it was folded into a pocket
        DrawLine(new Vector2(Size.X * 0.36f, 4), new Vector2(Size.X * 0.34f, Size.Y - 4), new Color(0.45f, 0.36f, 0.24f, 0.06f), 2);
        DrawColoredPolygon(new[] { new Vector2(Size.X - 46, Size.Y - 2), new Vector2(Size.X - 2, Size.Y - 2), new Vector2(Size.X - 2, Size.Y - 40) }, new Color(0.5f, 0.38f, 0.22f, 0.12f));
        if (HasFocus()) DrawPolyline(_shape.Append(_shape[0]).ToArray(), new Color(UiStyle.Gold, 0.95f), 3, true);
        // the pushpin, top right
        var pin = new Vector2(Size.X - 30, 16);
        DrawLine(pin + new Vector2(1, 2), pin + new Vector2(5, 14), new Color(0, 0, 0, 0.35f), 2.5f, true);
        DrawCircle(pin + new Vector2(2, 4), 10, new Color(0, 0, 0, 0.25f));
        DrawCircle(pin, 10, new Color("#d42a31"));
        DrawCircle(pin + new Vector2(0, -2), 7, new Color("#ef4a4f"));
        DrawCircle(pin + new Vector2(-3, -4), 2.6f, new Color(1, 1, 1, 0.55f));
    }
}

/// <summary>A polaroid taped to the card: a white frame, deeper at the foot, a face in it, a strip of tape over the top.</summary>
public partial class TapedPhoto : Control
{
    public Texture2D? Photo { get; set; }
    public Color Rim { get; set; } = UiStyle.Gold;
    private int _frames;

    public override void _Ready() => MouseFilter = MouseFilterEnum.Ignore;
    public override void _Process(double delta) { if (++_frames < 20) QueueRedraw(); else SetProcess(false); }

    public override void _Draw()
    {
        var r = new Rect2(Vector2.Zero, Size);
        var frame = new StyleBoxFlat { BgColor = new Color("#fbf7ee"), AntiAliasing = true, ShadowColor = new Color(0, 0, 0, 0.35f), ShadowSize = 8, ShadowOffset = new Vector2(2, 5) };
        frame.SetCornerRadiusAll(3);
        DrawStyleBox(frame, r);
        var pic = new Rect2(10, 10, Size.X - 20, Size.X - 20);
        Sky.Draw(this, pic, Rim);
        if (Photo is not null) DrawTextureRectRegion(Photo, pic, new Rect2(Photo.GetSize() * new Vector2(0.06f, 0f), Photo.GetSize() * 0.88f));
        DrawRect(pic, new Color(0, 0, 0, 0.12f), false, 1);
        // the tape
        var tape = new Rect2(Size.X / 2 - 34, -12, 68, 26);
        DrawSetTransform(tape.GetCenter(), 0.06f, Vector2.One);
        DrawRect(new Rect2(-tape.Size / 2, tape.Size), new Color(0.93f, 0.88f, 0.74f, 0.82f));
        DrawRect(new Rect2(-tape.Size / 2, new Vector2(tape.Size.X, 3)), new Color(1, 1, 1, 0.25f));
        DrawSetTransform(Vector2.Zero, 0, Vector2.One);
    }
}

/// <summary>How far along the mission is: a thin line, the done part red.</summary>
public partial class ProgressLine : Control
{
    public float Value { get; set; }

    public override void _Ready() => MouseFilter = MouseFilterEnum.Ignore;

    public override void _Draw()
    {
        var y = Size.Y / 2;
        DrawLine(new Vector2(0, y), new Vector2(Size.X, y), new Color(UiStyle.Ink, 0.16f), 3, true);
        var x = Mathf.Max(26, Size.X * Mathf.Clamp(Value, 0, 1));
        DrawLine(new Vector2(0, y), new Vector2(x, y), UiStyle.Tabloid, 4, true);
    }
}

/// <summary>A side job: a radio (filled when the GPS follows it), the star's face, the job and what to do, how far.</summary>
public partial class JobRow : Button
{
    public string Id { get; set; } = "";
    public Texture2D? Photo { get; set; }
    public Color Rim { get; set; } = UiStyle.Gold;
    public string Title { get; set; } = "";
    public string Task { get; set; } = "";
    public string Until { get; set; } = "";
    public int Bonus { get; set; }
    public float? Metres { get; set; }
    private bool _tracked;
    public bool Tracked { get => _tracked; set { _tracked = value; QueueRedraw(); } }

    public override void _Ready()
    {
        Flat = true;
        FocusMode = FocusModeEnum.All;
        MouseDefaultCursorShape = CursorShape.PointingHand;
        foreach (var s in new[] { "normal", "hover", "pressed", "focus", "hover_pressed", "disabled" }) AddThemeStyleboxOverride(s, new StyleBoxEmpty());
        CustomMinimumSize = new Vector2(0, 84);
        var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        row.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        row.OffsetLeft = 46; row.OffsetRight = -14; row.OffsetTop = 9; row.OffsetBottom = -9;
        row.AddThemeConstantOverride("separation", 13);
        AddChild(row);
        row.AddChild(new Thumb { Photo = Photo, Rim = Rim, CustomMinimumSize = new Vector2(64, 64), SizeFlagsVertical = SizeFlags.ShrinkCenter });
        var col = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill, Alignment = BoxContainer.AlignmentMode.Center, MouseFilter = MouseFilterEnum.Ignore };
        col.AddThemeConstantOverride("separation", 0);
        var title = HudKit.Text(Title, UiStyle.Nunito(800), 20, UiStyle.Cream);
        title.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis; title.ClipText = true;
        col.AddChild(title);
        var task = new Label { Text = Task, LabelSettings = UiStyle.Text(UiStyle.Nunito(600), 15, new Color(UiStyle.Cream, 0.78f)), AutowrapMode = TextServer.AutowrapMode.WordSmart, MaxLinesVisible = 2, MouseFilter = MouseFilterEnum.Ignore };
        task.AddThemeConstantOverride("line_spacing", -3);
        col.AddChild(task);
        row.AddChild(col);
        var far = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.Center, CustomMinimumSize = new Vector2(96, 0) };
        far.AddThemeConstantOverride("separation", 0);
        var dist = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore, Alignment = BoxContainer.AlignmentMode.End }; dist.AddThemeConstantOverride("separation", 7);
        dist.AddChild(new Icon { Glyph = "pin", Colour = UiStyle.Gold, Inner = new Color(0.2f, 0.16f, 0.13f), CustomMinimumSize = new Vector2(18, 22), SizeFlagsVertical = SizeFlags.ShrinkCenter });
        dist.AddChild(HudKit.Text(Metres is { } m ? (m >= 1000 ? $"{m / 1000:0.0} km" : $"{m:0} m") : "–", UiStyle.Nunito(700), 18, UiStyle.Cream));
        far.AddChild(dist);
        if (Bonus > 0) far.AddChild(HudKit.Text($"+${Bonus}", UiStyle.Nunito(900), 15, UiStyle.Gold, HorizontalAlignment.Right));
        far.AddChild(HudKit.Text(Until, UiStyle.Nunito(600), 13, new Color(UiStyle.Cream, 0.5f), HorizontalAlignment.Right));
        row.AddChild(far);
        FocusEntered += QueueRedraw; FocusExited += QueueRedraw;
        MouseEntered += () => { GrabFocus(); };
    }

    public override void _Draw()
    {
        var on = HasFocus();
        var box = new StyleBoxFlat { BgColor = on ? new Color(0.22f, 0.18f, 0.15f, 0.98f) : new Color(0.12f, 0.095f, 0.08f, 0.92f), AntiAliasing = true,
            BorderColor = on ? new Color(UiStyle.Gold, 0.85f) : _tracked ? new Color(UiStyle.Gold, 0.45f) : new Color(1, 0.9f, 0.75f, 0.08f) };
        box.SetCornerRadiusAll(12); box.SetBorderWidthAll(on ? 2 : 1);
        DrawStyleBox(box, new Rect2(Vector2.Zero, Size));
        var c = new Vector2(24, Size.Y / 2);
        DrawArc(c, 11, 0, Mathf.Tau, 32, _tracked ? UiStyle.Gold : new Color(UiStyle.Cream, 0.85f), 2.2f, true);
        if (_tracked) DrawCircle(c, 6, UiStyle.Gold);
    }
}

/// <summary>A moment to catch: the best photo of it, or a dark tile with a lock; its name under it.</summary>
public partial class MomentTile : Control
{
    public string Caption { get; set; } = "";
    public Texture2D? Photo { get; set; }
    public bool Caught { get; set; }

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; CustomMinimumSize = new Vector2(112, 98); }

    public override void _Draw()
    {
        var pic = new Rect2(0, 0, 112, 70);
        var frame = new StyleBoxFlat { BgColor = Caught ? new Color("#f6ecd9") : new Color(1, 1, 1, 0.05f), AntiAliasing = true, BorderColor = Caught ? new Color("#f6ecd9") : new Color(1, 1, 1, 0.12f) };
        frame.SetCornerRadiusAll(8); frame.SetBorderWidthAll(1);
        DrawStyleBox(frame, pic);
        if (Caught && Photo is not null) DrawTextureRectRegion(Photo, pic.Grow(-3), new Rect2(Vector2.Zero, Photo.GetSize()));
        else if (Caught) Icons.Draw(this, "check", new Rect2(pic.GetCenter() - new Vector2(16, 16), new Vector2(32, 32)), UiStyle.Teal);
        else Icons.Draw(this, "lock", new Rect2(pic.GetCenter() - new Vector2(13, 14), new Vector2(26, 26)), new Color(UiStyle.Cream, 0.3f), new Color(0.12f, 0.1f, 0.08f));
        if (Caught) { DrawCircle(new Vector2(pic.End.X - 10, 10), 9, UiStyle.Gold); Icons.Draw(this, "check", new Rect2(pic.End.X - 17, 3, 14, 14), UiStyle.Ink); }
        var font = UiStyle.Nunito(800);
        var w = font.GetStringSize(Caption, HorizontalAlignment.Left, -1, 14).X;
        DrawString(font, new Vector2(Mathf.Max(0, (112 - w) / 2), 90), Caption, HorizontalAlignment.Left, 112, 14, Caught ? UiStyle.Cream : new Color(UiStyle.Cream, 0.5f));
    }
}
