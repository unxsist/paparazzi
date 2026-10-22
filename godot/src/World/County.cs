using Flash.App;
using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// The county round the hand-built street (docs/DESIGN.md section 2): generated from its skeleton
/// (content/world/county.jsonc) and the playthrough's seed by the sim (Sim.World.CountyGenerator),
/// drawn here as a blockout: ground, water and terrain colours, the roads as ribbons, the buildings
/// and landmarks as coloured blocks in 256 m chunks (one draw each), the landmarks named. Collision
/// for the blocks near Lou only. Lou cannot leave the land. Same seed, same county.
/// </summary>
public partial class County : Node3D
{
    public static County? Instance { get; private set; }
    public CountyLayout? Layout { get; private set; }
    public event Action? Rebuilt;

    private const float Chunk = 256;
    private static readonly Shader Solid = GD.Load<Shader>("res://assets/shaders/blockout.gdshader");
    private static readonly Shader Flat = GD.Load<Shader>("res://assets/shaders/blockout_flat.gdshader");
    private readonly Dictionary<(int, int), List<(Vec2[] Corners, float H)>> _solids = new();
    private readonly Dictionary<(int, int), StaticBody3D> _colliders = new();
    private Node3D? _built;
    private Vec2 _origin;
    private Vector3 _lastOnLand;
    private double _collideIn;

    public Vector3 ToWorld(Vec2 p, float y = 0) => new((float)(p.X - _origin.X), y, (float)(p.Z - _origin.Z));
    public Vec2 ToCounty(Vector3 v) => new(v.X + _origin.X, v.Z + _origin.Z);

    public override void _Ready()
    {
        Instance = this;
        Game.Instance.CountySeedChanged += Rebuild;
        Rebuild(Game.Instance.CountySeed);
    }

    public override void _ExitTree()
    {
        Game.Instance.CountySeedChanged -= Rebuild;
        if (Instance == this) Instance = null;
    }

    /// <summary>(Re)makes the county for a seed: a new game gets a new one, a loaded game its own.</summary>
    public void Rebuild(ulong seed)
    {
        var started = Time.GetTicksMsec();
        _built?.QueueFree();
        _solids.Clear();
        _colliders.Clear();
        var def = CountyDef.Load(Path.Combine(Game.ContentDir(), "world", "county.jsonc"));
        Layout = CountyGenerator.Generate(def, seed);
        _origin = def.Origin;
        _built = new Node3D { Name = $"Seed{seed}" };
        AddChild(_built);
        BuildSea();
        BuildGround();
        BuildRoads();
        BuildBlocks();
        BuildLabels();
        _lastOnLand = Vector3.Zero;
        _collideIn = 0;
        GD.Print($"county: seed {seed}, {Layout.Roads.Count} roads, {Layout.Buildings.Count} buildings, {_solids.Count} chunks in {Time.GetTicksMsec() - started} ms");
        Rebuilt?.Invoke();
    }

    // ---------------------------------------------------------------- the look

    private static Color C(string html) => Color.FromHtml(html);

    private static readonly Dictionary<string, (Color Colour, float Y)> Grounds = new()
    {
        ["land"] = (C("#e6d6b6"), -0.060f),
        ["hills"] = (C("#bdb47c"), -0.056f), ["mountains"] = (C("#9d9270"), -0.056f), ["desert"] = (C("#e8cc96"), -0.056f),
        ["peninsula"] = (C("#c6bc86"), -0.056f), ["island"] = (C("#cfe0a0"), -0.056f), ["beach"] = (C("#f4dba2"), -0.056f),
        ["park"] = (C("#9cc276"), -0.052f), ["golf"] = (C("#92c86e"), -0.052f), ["cemetery"] = (C("#a8c48a"), -0.052f),
        ["airport"] = (C("#cfc9bd"), -0.052f), ["port"] = (C("#bdb8b0"), -0.052f), ["oilfield"] = (C("#cdbd98"), -0.052f),
        ["dry_lake"] = (C("#f1e6d0"), -0.052f), ["track"] = (C("#c19f72"), -0.052f), ["stadium"] = (C("#ddd6c8"), -0.052f),
        ["lot"] = (C("#dccfb4"), -0.052f),
        ["hood"] = (C("#f1e8d8"), -0.048f),
        ["lake"] = (C("#4fa3c4"), -0.044f), ["marina"] = (C("#4a9fc0"), -0.044f), ["harbour"] = (C("#4a9fc0"), -0.044f),
        ["pool"] = (C("#72cfe4"), -0.040f),
    };

    private static readonly Dictionary<RoadKind, (Color Colour, float Y, float Kerb)> Roads = new()
    {
        [RoadKind.Channel] = (C("#cfc8ba"), -0.036f, 0),
        [RoadKind.Lane] = (C("#8d8790"), -0.032f, 0),
        [RoadKind.Street] = (C("#77727b"), -0.030f, 2.5f),
        [RoadKind.Avenue] = (C("#6d6871"), -0.027f, 3.5f),
        [RoadKind.Boulevard] = (C("#625d66"), -0.024f, 6f),
        [RoadKind.Freeway] = (C("#585460"), -0.020f, 0),
    };
    private static readonly Color Sidewalk = C("#e2d3b8");
    private static readonly Color FreewayEdge = C("#d68c3a");

    private ShaderMaterial FlatMaterial() => new() { Shader = Flat };

    private ShaderMaterial SolidMaterial()
    {
        var m = new ShaderMaterial { Shader = Solid };
        m.SetShaderParameter("cutaway", true);
        return m;
    }

    private void BuildSea()
    {
        var size = new Vector2((float)Layout!.Def.Width + 6000, (float)Layout.Def.Height + 6000);
        var centre = ToWorld(new Vec2(Layout.Def.Width / 2, Layout.Def.Height / 2), -0.4f);
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var c = C("#4a9fc4");
        foreach (var (x, z) in new[] { (-1f, -1f), (1f, -1f), (1f, 1f), (-1f, -1f), (1f, 1f), (-1f, 1f) })
        {
            st.SetColor(c); st.SetNormal(Vector3.Up);
            st.AddVertex(centre + new Vector3(x * size.X / 2, 0, z * size.Y / 2));
        }
        _built!.AddChild(new MeshInstance3D { Name = "Sea", Mesh = st.Commit(), MaterialOverride = FlatMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    private void Polygon(SurfaceTool st, IReadOnlyList<Vec2> poly, Color colour, float y)
    {
        var pts = poly.Select(p => new Vector2((float)(p.X - _origin.X), (float)(p.Z - _origin.Z))).ToArray();
        var idx = Geometry2D.TriangulatePolygon(pts);
        if (idx.Length == 0) { GD.PushWarning($"county: a polygon of {pts.Length} points did not triangulate"); return; }
        foreach (var i in idx)
        {
            st.SetColor(colour); st.SetNormal(Vector3.Up);
            st.AddVertex(new Vector3(pts[i].X, y, pts[i].Y));
        }
    }

    private void BuildGround()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var (lc, ly) = Grounds["land"];
        Polygon(st, Layout!.Land.Points, lc, ly);
        foreach (var a in Layout.Areas.OrderBy(a => Grounds.TryGetValue(a.Kind, out var gy) ? gy.Y : -0.05f))
            if (Grounds.TryGetValue(a.Kind, out var g)) Polygon(st, a.Polygon, g.Colour, g.Y);
        var (hc, hy) = Grounds["hood"];
        foreach (var h in Layout.Hoods) Polygon(st, h.Polygon, hc, hy);
        // water drawn again over the hoods' fill (a hood's outline may run into a marina)
        foreach (var a in Layout.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind) || a.Kind == "pool"))
            Polygon(st, a.Polygon, Grounds[a.Kind].Colour, Grounds[a.Kind].Y + 0.002f);
        _built!.AddChild(new MeshInstance3D { Name = "Ground", Mesh = st.Commit(), MaterialOverride = FlatMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    /// <summary>A flat strip along a polyline, mitred at the joints.</summary>
    private void Ribbon(SurfaceTool st, IReadOnlyList<Vec2> line, float half, float y, Color colour, bool closed)
    {
        var p = line.Select(v => new Vector2((float)(v.X - _origin.X), (float)(v.Z - _origin.Z))).ToList();
        if (closed && p.Count > 2 && p[0].DistanceTo(p[^1]) < 0.01f) p.RemoveAt(p.Count - 1);
        var n = p.Count;
        if (n < 2) return;
        var l = new Vector2[n]; var r = new Vector2[n];
        for (var i = 0; i < n; i++)
        {
            Vector2 prev = closed ? p[(i - 1 + n) % n] : p[Math.Max(0, i - 1)];
            Vector2 next = closed ? p[(i + 1) % n] : p[Math.Min(n - 1, i + 1)];
            var din = (p[i] - prev).Normalized(); var dout = (next - p[i]).Normalized();
            if (din == Vector2.Zero) din = dout;
            if (dout == Vector2.Zero) dout = din;
            var t = (din + dout).Normalized();
            if (t == Vector2.Zero) t = dout;
            var normal = new Vector2(-t.Y, t.X);
            var mitre = half / Mathf.Max(0.45f, t.Dot(dout));
            l[i] = p[i] + normal * mitre; r[i] = p[i] - normal * mitre;
        }
        var segs = closed ? n : n - 1;
        for (var i = 0; i < segs; i++)
        {
            var j = (i + 1) % n;
            foreach (var v in new[] { l[i], r[i], r[j], l[i], r[j], l[j] })
            {
                st.SetColor(colour); st.SetNormal(Vector3.Up);
                st.AddVertex(new Vector3(v.X, y, v.Y));
            }
        }
    }

    private void BuildRoads()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        // sidewalks first (under every road kind), then the carriageways, then the freeways' edges and dashes
        foreach (var road in Layout!.Roads)
        {
            var (_, y, kerb) = Roads[road.Kind];
            if (kerb > 0) Ribbon(st, road.Points, (float)road.Width / 2 + kerb, -0.038f, Sidewalk, road.Closed);
        }
        foreach (var kind in Enum.GetValues<RoadKind>())
            foreach (var road in Layout.Roads.Where(r => r.Kind == kind))
            {
                var (colour, y, _) = Roads[kind];
                if (kind == RoadKind.Freeway) Ribbon(st, road.Points, (float)road.Width / 2 + 1.2f, y - 0.001f, FreewayEdge, road.Closed);
                Ribbon(st, road.Points, (float)road.Width / 2, y, colour, road.Closed);
                if (kind == RoadKind.Channel) Ribbon(st, road.Points, 2.2f, y + 0.002f, C("#5aa8c8"), road.Closed);
            }
        foreach (var road in Layout.Roads.Where(r => r.Kind == RoadKind.Freeway)) Dashes(st, road.Points, -0.018f);
        _built!.AddChild(new MeshInstance3D { Name = "Roads", Mesh = st.Commit(), MaterialOverride = FlatMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    /// <summary>The freeways' lane dashes: 6 m painted, 9 m gap, either side of the middle.</summary>
    private void Dashes(SurfaceTool st, IReadOnlyList<Vec2> line, float y)
    {
        var paint = C("#f4ecd8");
        double carried = 0;
        for (var i = 0; i < line.Count - 1; i++)
        {
            var a = line[i]; var b = line[i + 1];
            var len = Vec2.Distance(a, b);
            var dir = (b - a).Normalized();
            for (var s = carried; s < len; s += 15)
                foreach (var off in new[] { -5.0, 5.0 })
                {
                    var start = a + dir * s + dir.Perp * off;
                    var end = a + dir * Math.Min(len, s + 6) + dir.Perp * off;
                    Ribbon(st, new[] { start, end }, 0.18f, y, paint, false);
                }
            carried = (carried - len) % 15;
            if (carried < 0) carried += 15;
        }
    }

    private static (int, int) KeyOf(Vector3 w) => ((int)Mathf.Floor(w.X / Chunk), (int)Mathf.Floor(w.Z / Chunk));

    /// <summary>Buildings and landmarks as boxes, one MultiMesh per chunk; their footprints kept for collision.</summary>
    private void BuildBlocks()
    {
        var items = new Dictionary<(int, int), List<(Transform3D T, Color C)>>();
        void Add(Vec2 centre, Vec2 along, double w, double d, double h, string colour)
        {
            var pos = ToWorld(centre, (float)h / 2 - 0.06f);
            var angle = Mathf.Atan2(-(float)along.Z, (float)along.X);
            var basis = new Basis(Vector3.Up, angle) * Basis.FromScale(new Vector3((float)w, (float)h, (float)d));
            var key = KeyOf(pos);
            if (!items.TryGetValue(key, out var list)) items[key] = list = new();
            list.Add((new Transform3D(basis, pos), C(colour)));
            if (!_solids.TryGetValue(key, out var solids)) _solids[key] = solids = new();
            solids.Add((Geo.Rect(centre, along, w, d), (float)h));
        }
        foreach (var b in Layout!.Buildings) Add(b.Centre, b.Along, b.W, b.D, b.H, b.Colour);
        foreach (var l in Layout.Landmarks)
            if (Layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Built != false)
                Add(l.At, l.Along, l.W, l.D, l.H, l.Colour);
        var box = new BoxMesh { Size = Vector3.One };
        var material = SolidMaterial();
        foreach (var (key, list) in items)
        {
            var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, Mesh = box, InstanceCount = list.Count };
            var o = new Vector3(key.Item1 * Chunk, 0, key.Item2 * Chunk);
            for (var i = 0; i < list.Count; i++)
            {
                mm.SetInstanceTransform(i, new Transform3D(list[i].T.Basis, list[i].T.Origin - o));
                mm.SetInstanceColor(i, list[i].C);
            }
            var inst = new MultiMeshInstance3D
            {
                Name = $"Blocks_{key.Item1}_{key.Item2}", Multimesh = mm, Position = o, MaterialOverride = material,
                VisibilityRangeEnd = 1400, VisibilityRangeEndMargin = 100, VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Disabled,
            };
            inst.SetMeta(Flash.Look.Cutaway.Meta, true);
            _built!.AddChild(inst);
        }
    }

    /// <summary>The landmarks' names over them, readable from the street camera and the viewfinder.</summary>
    private void BuildLabels()
    {
        var locale = Game.Instance.Locale;
        foreach (var l in Layout!.Landmarks)
        {
            if (Layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Built == false) continue;
            _built!.AddChild(new Label3D
            {
                Name = $"Label_{l.Id}", Text = l.Name.Get(locale), Position = ToWorld(l.At, (float)l.H + 4),
                Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, FixedSize = true, PixelSize = 0.0009f, FontSize = 40,
                OutlineSize = 10, Modulate = new Color("#fff4dc"), OutlineModulate = new Color(0.17f, 0.11f, 0.08f, 0.9f),
                Font = Flash.Ui.UiStyle.Nunito(900), NoDepthTest = true, VisibilityRangeEnd = 900, RenderPriority = 10,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        }
    }

    // ---------------------------------------------------------------- near Lou: collision, the shore

    public override void _PhysicsProcess(double delta)
    {
        var lou = Flash.Player.Player.Instance;
        if (Layout is null || lou is null) return;
        // the land's edge: the sea and the lakes stop him where he stood
        var here = ToCounty(lou.GlobalPosition);
        if (Layout.IsLand(here)) _lastOnLand = lou.GlobalPosition;
        else if (_lastOnLand != Vector3.Zero)
        {
            lou.GlobalPosition = _lastOnLand;
            lou.Velocity = Vector3.Zero;
        }
        _collideIn -= delta;
        if (_collideIn > 0) return;
        _collideIn = 0.4;
        // the blocks within reach get collision, the far ones lose it
        var k = KeyOf(lou.GlobalPosition);
        var want = new HashSet<(int, int)>();
        for (var dx = -1; dx <= 1; dx++) for (var dz = -1; dz <= 1; dz++) want.Add((k.Item1 + dx, k.Item2 + dz));
        foreach (var key in _colliders.Keys.Where(c => !want.Contains(c)).ToList())
        {
            _colliders[key].QueueFree();
            _colliders.Remove(key);
        }
        foreach (var key in want)
        {
            if (_colliders.ContainsKey(key) || !_solids.TryGetValue(key, out var solids)) continue;
            var faces = new List<Vector3>();
            foreach (var (corners, h) in solids)
            {
                var b = corners.Select(c => ToWorld(c, -0.1f)).ToArray();
                var t = corners.Select(c => ToWorld(c, h)).ToArray();
                for (var i = 0; i < 4; i++)
                {
                    var j = (i + 1) % 4;
                    faces.AddRange(new[] { b[i], b[j], t[j], b[i], t[j], t[i] });
                }
                faces.AddRange(new[] { t[0], t[1], t[2], t[0], t[2], t[3] });
            }
            var shape = new ConcavePolygonShape3D { BackfaceCollision = true };
            shape.SetFaces(faces.ToArray());
            var body = new StaticBody3D { Name = $"Solid_{key.Item1}_{key.Item2}", CollisionLayer = 1, CollisionMask = 0 };
            body.AddChild(new CollisionShape3D { Shape = shape });
            _built!.AddChild(body);
            _colliders[key] = body;
        }
    }

    /// <summary>The nearest point on a road to a county point (where a teleport lands).</summary>
    public Vec2 NearestRoad(Vec2 p)
    {
        var best = p; var bestD = double.MaxValue;
        foreach (var r in Layout!.Roads)
            for (var i = 0; i < r.Points.Count - 1; i++)
            {
                var a = r.Points[i]; var b = r.Points[i + 1];
                var ab = b - a; var l2 = ab.Dot(ab);
                var t = l2 > 1e-9 ? Math.Clamp((p - a).Dot(ab) / l2, 0, 1) : 0;
                var q = a + ab * t;
                var d = Vec2.Distance(p, q);
                if (d < bestD) { bestD = d; best = q; }
            }
        return best;
    }
}
