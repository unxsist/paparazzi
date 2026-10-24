using Flash.App;
using Flash.Sim.World;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The county map, the mission screen's Map tab (GameMenu): the whole county drawn from its layout,
/// the landmarks named, Lou's position and heading. Scroll to zoom, drag to look around, click to go
/// there (the blockout's quick way round a county this size: he lands on the nearest road).
/// </summary>
public partial class CountyMap : CanvasLayer
{
    private Control _canvas = null!;
    private Control _lou = null!;
    private Label _help = null!;
    private ArrayMesh? _ground;
    private double _scale = 0.15;            // pixels per metre
    private Vector2 _centre;                 // the county point in the middle of the screen
    private bool _dragging, _dragged;
    private Vector2 _dragFrom;

    public bool IsOpen => Visible;
    /// <summary>A click took Lou somewhere (the mission screen closes).</summary>
    public event Action? Teleported;

    /// <summary>The input actions the map and the blockout's turbo use (added here: they are new to the project's map).</summary>
    public static void EnsureActions()
    {
        void Add(string action, params InputEvent[] events)
        {
            if (InputMap.HasAction(action)) return;
            InputMap.AddAction(action);
            foreach (var e in events) InputMap.ActionAddEvent(action, e);
        }
        Add("map", new InputEventKey { PhysicalKeycode = Key.M }, new InputEventJoypadButton { ButtonIndex = JoyButton.Back });
        Add("turbo", new InputEventKey { PhysicalKeycode = Key.T });
    }

    public override void _Ready()
    {
        Layer = 30;
        ProcessMode = ProcessModeEnum.Always;
        Visible = false;
        _canvas = new Control { MouseFilter = Control.MouseFilterEnum.Stop };
        _canvas.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        _canvas.Draw += DrawMap;
        _canvas.GuiInput += OnInput;
        AddChild(_canvas);
        _lou = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        _lou.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        _lou.Draw += DrawLou;
        AddChild(_lou);
        var title = new Label { Text = Tr("ui.map.title"), Position = new Vector2(Hud.Margin, 26), LabelSettings = UiStyle.Text(UiStyle.Anton, 40, UiStyle.Cream, 10, UiStyle.Ink) };
        AddChild(title);
        // how it works, on a dark pill bottom left (Close is bottom right)
        var helpPill = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        helpPill.AddThemeStyleboxOverride("panel", HudKit.Pill(radius: 15, padX: 14, padY: 9));
        _help = new Label { Text = Tr("ui.map.help"), LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 17, UiStyle.Cream), MouseFilter = Control.MouseFilterEnum.Ignore };
        helpPill.AddChild(_help);
        helpPill.SetAnchorsPreset(Control.LayoutPreset.BottomLeft);
        helpPill.GrowVertical = Control.GrowDirection.Begin;
        helpPill.OffsetLeft = Hud.Margin; helpPill.OffsetBottom = -Hud.Margin; helpPill.OffsetTop = -Hud.Margin;
        AddChild(helpPill);
        if (County.Instance is { } c) c.Rebuilt += () => { _ground = null; _canvas.QueueRedraw(); };
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountyMap.frame");
        if (!Visible) return;
        // the stick and the arrow keys look around too
        var pan = Input.GetVector(global::Flash.App.Names.Of("move_left"), global::Flash.App.Names.Of("move_right"), global::Flash.App.Names.Of("move_forward"), global::Flash.App.Names.Of("move_back"));
        if (pan.LengthSquared() > 0.01f) { _centre += pan * (float)(delta * 600 / _scale * 0.25); _canvas.QueueRedraw(); }
        _lou.QueueRedraw();
    }

    /// <summary>Shown or hidden by the mission screen (which pauses the game round it).</summary>
    public void Show(bool open)
    {
        if (open == Visible) return;
        if (open && County.Instance?.Layout is null) return;
        if (open)
        {
            Visible = true;
            var lou = Flash.Player.Player.Instance;
            var county = County.Instance!;
            _centre = lou is not null ? ToV(county.ToCounty(lou.GlobalPosition)) : ToV(county.Layout!.Def.Origin);
            var size = _canvas.Size;
            _scale = Mathf.Min(size.X / (float)county.Layout!.Def.Width, size.Y / (float)county.Layout.Def.Height) * 2.2;
            _help.Text = Tr("ui.map.help");
            _canvas.QueueRedraw();
            Input.MouseMode = Input.MouseModeEnum.Visible;
        }
        else Visible = false;
    }

    private static Vector2 ToV(Vec2 p) => new((float)p.X, (float)p.Z);
    private Vector2 Screen(Vec2 p) => (ToV(p) - _centre) * (float)_scale + _canvas.Size / 2;
    private Vector2 Screen(Vector2 p) => (p - _centre) * (float)_scale + _canvas.Size / 2;
    private Vector2 CountyAt(Vector2 screen) => (screen - _canvas.Size / 2) / (float)_scale + _centre;

    private void OnInput(InputEvent e)
    {
        switch (e)
        {
            case InputEventMouseButton { ButtonIndex: MouseButton.WheelUp or MouseButton.WheelDown, Pressed: true } wheel:
            {
                var before = CountyAt(wheel.Position);
                _scale = Math.Clamp(_scale * (wheel.ButtonIndex == MouseButton.WheelUp ? 1.25 : 0.8), 0.05, 4);
                _centre += before - CountyAt(wheel.Position);
                _canvas.QueueRedraw();
                break;
            }
            case InputEventMouseButton { ButtonIndex: MouseButton.Left } b:
                if (b.Pressed) { _dragging = true; _dragged = false; _dragFrom = b.Position; }
                else
                {
                    _dragging = false;
                    if (!_dragged) GoTo(CountyAt(b.Position));
                }
                break;
            case InputEventMouseMotion m when _dragging:
                if (m.Position.DistanceTo(_dragFrom) > 4) _dragged = true;
                if (_dragged) { _centre -= m.Relative / (float)_scale; _canvas.QueueRedraw(); }
                break;
        }
    }

    /// <summary>Lou (and his bike) to the nearest road to that county point.</summary>
    private void GoTo(Vector2 countyPoint)
    {
        var lou = Flash.Player.Player.Instance;
        if (lou is null) return;
        County.Instance!.Teleport(lou, new Vec2(countyPoint.X, countyPoint.Y));
        Teleported?.Invoke();
    }

    private static readonly Dictionary<string, Color> AreaColours = new()
    {
        ["hills"] = new("#c4bd86"), ["mountains"] = new("#a99d78"), ["desert"] = new("#ecd3a0"), ["island"] = new("#d3e3a6"),
        ["peninsula"] = new("#cdc48e"), ["lake"] = new("#5fb4d0"), ["marina"] = new("#4fa9c8"), ["harbour"] = new("#4fa9c8"),
        ["park"] = new("#b2cf8c"), ["golf"] = new("#a9d68a"), ["cemetery"] = new("#b5cf98"), ["airport"] = new("#dcd6ca"),
        ["port"] = new("#cfcac2"), ["oilfield"] = new("#d9c9a6"), ["dry_lake"] = new("#f4ead6"), ["track"] = new("#c9a77a"),
        ["stadium"] = new("#e8e2d4"), ["lot"] = new("#e8dcc4"), ["pool"] = new("#7ed3e6"), ["beach"] = new("#f4dba2"),
    };

    /// <summary>The land, the areas and the hoods as one triangle mesh in county metres (drawn scaled).</summary>
    private ArrayMesh Ground(CountyLayout layout)
    {
        var verts = new List<Vector2>(); var colours = new List<Color>();
        void Poly(IReadOnlyList<Vec2> poly, Color c)
        {
            var pts = poly.Select(ToV).ToArray();
            foreach (var i in Geometry2D.TriangulatePolygon(pts)) { verts.Add(pts[i]); colours.Add(c); }
        }
        Poly(layout.Land.Points, new Color("#efe3c8"));
        foreach (var a in layout.Areas.Where(a => !AreaDef.WaterKinds.Contains(a.Kind) && a.Kind != "pool"))
            Poly(a.Polygon, AreaColours.GetValueOrDefault(a.Kind, Colors.Gray));
        foreach (var h in layout.Hoods) Poly(h.Polygon, new Color("#f7f0e2"));
        foreach (var a in layout.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind) || a.Kind == "pool"))
            Poly(a.Polygon, AreaColours[a.Kind]);
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = verts.ToArray();
        arrays[(int)Mesh.ArrayType.Color] = colours.ToArray();
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh;
    }

    private void DrawMap()
    {
        var layout = County.Instance?.Layout;
        if (layout is null) return;
        var size = _canvas.Size;
        _canvas.DrawRect(new Rect2(Vector2.Zero, size), new Color("#4fa9c8"));
        _ground ??= Ground(layout);
        var xf = new Transform2D(0, new Vector2((float)_scale, (float)_scale), 0, size / 2 - _centre * (float)_scale);
        _canvas.DrawSetTransformMatrix(xf);
        _canvas.DrawMesh(_ground, null);
        _canvas.DrawSetTransformMatrix(Transform2D.Identity);
        var roadColours = new Dictionary<RoadKind, Color>
        {
            [RoadKind.Channel] = new("#c8c2b4"), [RoadKind.Lane] = new("#ffffff"), [RoadKind.Street] = new("#ffffff"),
            [RoadKind.Avenue] = new("#fff6e4"), [RoadKind.Boulevard] = new("#ffd9a0"), [RoadKind.Freeway] = new("#f2a444"),
        };
        var view = new Rect2(CountyAt(Vector2.Zero), size / (float)_scale).Grow(200);
        foreach (var kind in Enum.GetValues<RoadKind>())
            foreach (var r in layout.Roads.Where(r => r.Kind == kind))
            {
                var pts = r.Points.Select(Screen).ToArray();
                var width = Mathf.Max(kind == RoadKind.Freeway ? 3f : kind >= RoadKind.Avenue ? 2f : 1f, (float)(r.Width * _scale));
                if (!view.Intersects(new Rect2(ToV(r.Points[0]), Vector2.Zero).Expand(ToV(r.Points[^1])).Grow(3000))) continue;
                _canvas.DrawPolyline(pts, roadColours[kind], width, true);
            }
        if (_scale > 0.6)
            foreach (var b in layout.Buildings)
            {
                if (!view.HasPoint(ToV(b.Centre))) continue;
                _canvas.DrawColoredPolygon(b.Corners.Select(Screen).ToArray(), new Color(b.Colour));
            }
        var font = UiStyle.Nunito(900);
        foreach (var l in layout.Landmarks)
        {
            var p = Screen(l.At);
            _canvas.DrawCircle(p, 5, UiStyle.Tabloid);
            _canvas.DrawCircle(p, 2.5f, UiStyle.Cream);
            var name = l.Name.Get(Game.Instance.Locale);
            _canvas.DrawStringOutline(font, p + new Vector2(8, 5), name, HorizontalAlignment.Left, -1, 14, 5, UiStyle.Ink);
            _canvas.DrawString(font, p + new Vector2(8, 5), name, HorizontalAlignment.Left, -1, 14, UiStyle.Cream);
        }
        foreach (var h in layout.Hoods)
        {
            var c = h.Polygon.Aggregate(Vector2.Zero, (s, v) => s + ToV(v)) / h.Polygon.Count;
            var name = h.Name.Get(Game.Instance.Locale).ToUpperInvariant();
            _canvas.DrawStringOutline(UiStyle.Anton, Screen(c) - new Vector2(80, 0), name, HorizontalAlignment.Center, 160, 18, 6, new Color(1, 1, 1, 0.8f));
            _canvas.DrawString(UiStyle.Anton, Screen(c) - new Vector2(80, 0), name, HorizontalAlignment.Center, 160, 18, new Color("#6a5038"));
        }
    }

    private void DrawLou()
    {
        var lou = Flash.Player.Player.Instance;
        var county = County.Instance;
        if (lou is null || county?.Layout is null) return;
        if (Flash.Story.MissionDirector.Instance is { } director)
            foreach (var (at, job) in director.SightingSpots())
            {
                // the day's sightings: a gold star and who it is
                var sp = Screen(county.ToCounty(at));
                var pts = new Vector2[10];
                for (var i = 0; i < 10; i++) pts[i] = sp + new Vector2(0, -(i % 2 == 0 ? 13f : 5.5f)).Rotated(i * Mathf.Pi / 5);
                _lou.DrawCircle(sp, 15, UiStyle.Ink);
                _lou.DrawColoredPolygon(pts, UiStyle.Gold);
                var text = director.JobLine(job);
                _lou.DrawStringOutline(UiStyle.Nunito(900), sp + new Vector2(18, 6), text, HorizontalAlignment.Left, -1, 16, 6, UiStyle.Ink);
                _lou.DrawString(UiStyle.Nunito(900), sp + new Vector2(18, 6), text, HorizontalAlignment.Left, -1, 16, UiStyle.Gold);
            }
        if (Flash.Story.MissionDirector.Instance?.Target is { } target)
        {
            // the objective: a pin, and the way there along the roads (or a line, without one)
            var pin = Screen(county.ToCounty(target));
            if (Flash.Story.MissionDirector.Instance.Route is { Count: > 1 } route)
            {
                var pts = route.Select(Screen).ToArray();
                _lou.DrawPolyline(pts, UiStyle.Ink, 7, true);
                _lou.DrawPolyline(pts, new Color("#ff4f6d"), 4, true);
            }
            else _lou.DrawDashedLine(Screen(county.ToCounty(lou.GlobalPosition)), pin, new Color(UiStyle.Tabloid, 0.8f), 3, 10);
            _lou.DrawCircle(pin + new Vector2(0, -22), 13, UiStyle.Ink);
            _lou.DrawColoredPolygon(new[] { pin, pin + new Vector2(-9, -18), pin + new Vector2(9, -18) }, UiStyle.Ink);
            _lou.DrawCircle(pin + new Vector2(0, -22), 10, UiStyle.Tabloid);
            _lou.DrawCircle(pin + new Vector2(0, -22), 4, UiStyle.Cream);
        }
        var p = Screen(county.ToCounty(lou.GlobalPosition));
        var f = new Vector2(lou.Facing.X, lou.Facing.Z).Normalized();
        var side = new Vector2(-f.Y, f.X);
        _lou.DrawColoredPolygon(new[] { p + f * 13, p - f * 8 + side * 8, p - f * 4, p - f * 8 - side * 8 }, UiStyle.Ink);
        _lou.DrawColoredPolygon(new[] { p + f * 10, p - f * 6 + side * 6, p - f * 3, p - f * 6 - side * 6 }, UiStyle.Gold);
    }
}
