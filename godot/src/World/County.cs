using Flash.App;
using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// The county round the hand-built street (docs/DESIGN.md section 2): generated from its skeleton
/// (content/world/county.jsonc) and the playthrough's seed by the sim (Sim.World.CountyGenerator),
/// drawn here as a blockout: the flat ground, water and terrain colours; the hills and mountains as
/// terrain in 256 m chunks; the roads as ribbons at their graded heights, the freeways on decks over
/// the streets they cross, with pillars; buildings, landmarks and pillars as coloured blocks (one
/// MultiMesh per chunk); the landmarks named. Collision near Lou only. Lou cannot leave the land.
/// Same seed, same county.
/// </summary>
public partial class County : Node3D
{
    public static County? Instance { get; private set; }
    /// <summary>The visual layer the county's geometry is on (the street mirror leaves it out).</summary>
    public const uint Layer = 1u << 4;
    /// <summary>Where the detail, the traffic and the people gather round instead of Lou (a cutscene's camera far from him), or null.</summary>
    public static Vector3? FocusOverride { get; set; }
    /// <summary>The point the streamed things gather round: Lou, or a cutscene's camera.</summary>
    public static Vector3? Focus => FocusOverride ?? Flash.Player.Player.Instance?.GlobalPosition;
    public CountyLayout? Layout { get; private set; }
    /// <summary>The roads as a network (traffic, the GPS, the people on the sidewalks).</summary>
    public RoadGraph? Graph { get; private set; }
    public event Action? Rebuilt;

    private const float Chunk = 256;
    private const float TerrainStep = 8;
    private static readonly Shader Solid = GD.Load<Shader>("res://assets/shaders/blockout.gdshader");
    private static readonly Shader TwoSided = GD.Load<Shader>("res://assets/shaders/blockout_twosided.gdshader");
    private static readonly Shader Flat = GD.Load<Shader>("res://assets/shaders/blockout_flat.gdshader");
    /// <summary>Per chunk: block footprints (base, top) and loose triangles (terrain, decks), for collision.</summary>
    private readonly Dictionary<(int, int), List<(Vec2[] Corners, float Base, float Top)>> _solids = new();
    private readonly Dictionary<(int, int), List<Vector3>> _surfaces = new();
    private readonly Dictionary<(int, int), StaticBody3D> _colliders = new();
    private Node3D? _built;
    private Vec2 _origin;
    private List<Polygon> _detailHoods = new();
    private readonly Dictionary<(int, int), MultiMeshInstance3D> _detailBlocks = new();
    private Vector3 _lastOnLand;
    private double _collideIn;

    public Vector3 ToWorld(Vec2 p, float y = 0) => new((float)(p.X - _origin.X), y, (float)(p.Z - _origin.Z));
    public Vec2 ToCounty(Vector3 v) => new(v.X + _origin.X, v.Z + _origin.Z);
    private Vector2 Flat2(Vec2 p) => new((float)(p.X - _origin.X), (float)(p.Z - _origin.Z));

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

    /// <summary>The landmarks' floating names on or off (a film hides them).</summary>
    public void SetLabelsVisible(bool on)
    {
        if (_built is null) return;
        foreach (var l in _built.GetChildren().OfType<Label3D>()) l.Visible = on;
    }

    /// <summary>Everything drawn under a node onto the county's layer (the street mirror leaves it out).</summary>
    public static void OnLayer(Node root)
    {
        foreach (var g in root.FindChildren("*", "VisualInstance3D", true, false).OfType<VisualInstance3D>()) g.Layers = Layer;
    }

    /// <summary>(Re)makes the county for a seed: a new game gets a new one, a loaded game its own.</summary>
    public void Rebuild(ulong seed)
    {
        var started = Time.GetTicksMsec();
        _built?.QueueFree();
        _solids.Clear();
        _surfaces.Clear();
        _colliders.Clear();
        _greens = null;
        _streets = null;
        var def = CountyDef.Load(Path.Combine(Game.ContentDir(), "world", "county.jsonc"));
        Layout = CountyGenerator.Generate(def, seed);
        Graph = RoadGraph.Build(Layout);
        var generated = Time.GetTicksMsec() - started;
        _origin = def.Origin;
        _detailHoods = Layout.Hoods.Where(h => def.Neighbourhoods.FirstOrDefault(d => d.Id == h.Id)?.Detail == true).Select(h => new Polygon(h.Polygon)).ToList();
        _detailBlocks.Clear();
        _built = new Node3D { Name = $"Seed{seed}" };
        AddChild(_built);
        BuildSea();
        BuildGround();
        BuildTerrain();
        BuildRoads();
        BuildBlocks();
        BuildLabels();
        OnLayer(_built);
        _built.AddChild(new CountyDetail { Name = "Detail", County = this });
        _lastOnLand = Vector3.Zero;
        _collideIn = 0;
        GD.Print($"county: seed {seed}, {Layout.Roads.Count} roads, {Layout.Buildings.Count} buildings, {_solids.Count} chunks; generated in {generated} ms, built in {Time.GetTicksMsec() - started - generated} ms");
        Rebuilt?.Invoke();
    }

    // ---------------------------------------------------------------- the look

    private static Color C(string html) => Color.FromHtml(html);

    private static readonly Dictionary<string, (Color Colour, float Y)> Grounds = new()
    {
        ["land"] = (C("#e6d6b6"), -0.100f),
        ["hills"] = (C("#bdb47c"), -0.090f), ["mountains"] = (C("#8a9262"), -0.090f), ["desert"] = (C("#e8cc96"), -0.090f),
        ["peninsula"] = (C("#c6bc86"), -0.090f), ["island"] = (C("#cfe0a0"), -0.090f), ["beach"] = (C("#f4dba2"), -0.090f),
        ["park"] = (C("#9cc276"), -0.080f), ["golf"] = (C("#92c86e"), -0.080f), ["cemetery"] = (C("#a8c48a"), -0.080f),
        ["airport"] = (C("#cfc9bd"), -0.080f), ["port"] = (C("#bdb8b0"), -0.080f), ["oilfield"] = (C("#cdbd98"), -0.080f),
        ["dry_lake"] = (C("#f1e6d0"), -0.080f), ["track"] = (C("#c19f72"), -0.080f), ["stadium"] = (C("#ddd6c8"), -0.080f),
        ["lot"] = (C("#dccfb4"), -0.080f),
        ["hood"] = (C("#f1e8d8"), -0.070f),
        ["parking"] = (C("#86818b"), -0.060f),
        ["lake"] = (C("#4fa3c4"), -0.050f), ["marina"] = (C("#4a9fc0"), -0.050f), ["harbour"] = (C("#4a9fc0"), -0.050f),
        ["pool"] = (C("#72cfe4"), -0.040f),
    };

    /// <summary>Colour per road kind, its lift over the graded height, and its sidewalks' width.</summary>
    private static readonly Dictionary<RoadKind, (Color Colour, float Lift, float Kerb)> Roads = new()
    {
        [RoadKind.Channel] = (C("#cfc8ba"), 0.02f, 0),
        [RoadKind.Lane] = (C("#8d8790"), 0.03f, 0),
        [RoadKind.Street] = (C("#77727b"), 0.04f, 2.5f),
        [RoadKind.Avenue] = (C("#6d6871"), 0.05f, 3.5f),
        [RoadKind.Boulevard] = (C("#625d66"), 0.06f, 6f),
        [RoadKind.Freeway] = (C("#585460"), 0.08f, 0),
    };
    private static readonly Color Sidewalk = C("#e2d3b8");
    private static readonly Color FreewayEdge = C("#d68c3a");
    private static readonly Color Concrete = C("#c4bcb0");

    private ShaderMaterial FlatMaterial() => new() { Shader = Flat };

    private static ShaderMaterial? _plants;

    private static ShaderMaterial CutMaterial(Shader shader)
    {
        var m = new ShaderMaterial { Shader = shader };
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
        var pts = poly.Select(Flat2).ToArray();
        var idx = Geometry2D.TriangulatePolygon(pts);
        if (idx.Length == 0) { GD.PushWarning($"county: a polygon of {pts.Length} points did not triangulate"); return; }
        foreach (var i in idx)
        {
            st.SetColor(colour); st.SetNormal(Vector3.Up);
            st.AddVertex(new Vector3(pts[i].X, y, pts[i].Y));
        }
    }

    /// <summary>The flat ground: land, areas, hoods; lakes and pools at their own level (in the hills too).</summary>
    private void BuildGround()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var (lc, ly) = Grounds["land"];
        Polygon(st, Layout!.Land.Points, lc, ly);
        foreach (var a in Layout.Areas.Where(a => !AreaDef.WaterKinds.Contains(a.Kind) && a.Kind is not ("pool" or "parking")).OrderBy(a => Grounds.TryGetValue(a.Kind, out var gy) ? gy.Y : -0.05f))
            if (Grounds.TryGetValue(a.Kind, out var g)) Polygon(st, a.Polygon, g.Colour, g.Y);
        var (hc, hy) = Grounds["hood"];
        foreach (var h in Layout.Hoods) Polygon(st, h.Polygon, hc, hy);
        foreach (var a in Layout.Areas.Where(a => a.Kind == "parking")) Polygon(st, a.Polygon, Grounds["parking"].Colour, Grounds["parking"].Y);
        foreach (var a in Layout.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind) || a.Kind == "pool"))
            Polygon(st, a.Polygon, Grounds[a.Kind].Colour, a.Level > 0.01 ? (float)a.Level + 0.05f : Grounds[a.Kind].Y);
        _built!.AddChild(new MeshInstance3D { Name = "Ground", Mesh = st.Commit(), MaterialOverride = FlatMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    public const float ChunkSize = Chunk;
    public static (int, int) KeyOf(Vector3 w) => ((int)Mathf.Floor(w.X / Chunk), (int)Mathf.Floor(w.Z / Chunk));

    /// <summary>Inside a district drawn in full detail near Lou (Starlight, Eastside).</summary>
    public bool InDetail(Vec2 p) => _detailHoods.Any(h => h.Contains(p));

    /// <summary>Collision triangles for a chunk (the detail layer's sidewalks); they join the chunk's body when it is next made.</summary>
    public void AddSurfaces((int, int) key, IEnumerable<Vector3> triangles) => Surfaces(key).AddRange(triangles);

    /// <summary>The detail layer has (or no longer has) a chunk's kit buildings: their blocks hide (or show).</summary>
    public void SetDetailShown((int, int) key, bool shown)
    {
        if (_detailBlocks.TryGetValue(key, out var blocks) && GodotObject.IsInstanceValid(blocks)) blocks.Visible = !shown;
    }

    /// <summary>A road other than <paramref name="self"/> runs within <paramref name="margin"/> m of its edge here (junctions: no props).</summary>
    public bool NearOtherRoad(Vec2 p, Road self, double margin)
    {
        UnderARoad(p, self);   // builds the index
        return _streets!.TryGetValue(((int)Math.Floor(p.X / 64), (int)Math.Floor(p.Z / 64)), out var near)
            && near.Any(s => s.Id != self.Id && Geo.DistanceToSegment(p, s.A, s.B) < s.Half + margin);
    }

    private List<Vector3> Surfaces((int, int) key)
    {
        if (!_surfaces.TryGetValue(key, out var list)) _surfaces[key] = list = new();
        return list;
    }

    /// <summary>The ground's colour on the raised land: by land, parks and the cemetery on it, rock on the steep, snow up top.</summary>
    private List<(Box2 Box, IReadOnlyList<Vec2> Poly, Color Colour)>? _greens;

    private Color TerrainColour(Vec2 p, float h, float slope)
    {
        var kind = Layout!.Terrain.ReliefAt(p) ?? "land";
        var c = Grounds.TryGetValue(kind, out var g) ? g.Colour : Grounds["land"].Colour;
        _greens ??= Layout.Areas.Where(a => a.Kind is "park" or "cemetery" or "golf").Select(a => (Box2.Of(a.Polygon), a.Polygon, Grounds[a.Kind].Colour)).ToList();
        foreach (var (box, poly, colour) in _greens)
            if (box.Contains(p) && Geo.Inside(p, poly)) { c = colour; break; }
        c = c.Lerp(C("#8a7f66"), Mathf.Clamp((slope - 0.35f) * 1.6f, 0, 0.6f));          // steep: bare rock
        if (kind == "mountains") c = c.Lerp(C("#f4f0e6"), Mathf.Clamp((h - 330) / 70, 0, 0.85f));   // snow on the tops
        return c;
    }

    /// <summary>The raised land, chunk by chunk, at 8 m; its triangles kept for collision.</summary>
    private void BuildTerrain()
    {
        var t = Layout!.Terrain;
        var material = CutMaterial(TwoSided);
        var n = (int)(Chunk / TerrainStep);
        var keys = new HashSet<(int, int)>();
        foreach (var a in Layout.Areas.Where(a => Terrain.ReliefKinds.Contains(a.Kind)))
        {
            var b = Box2.Of(a.Polygon);
            var lo = KeyOf(ToWorld(new Vec2(b.MinX, b.MinZ))); var hi = KeyOf(ToWorld(new Vec2(b.MaxX, b.MaxZ)));
            for (var x = lo.Item1; x <= hi.Item1; x++) for (var z = lo.Item2; z <= hi.Item2; z++) keys.Add((x, z));
        }
        var built = 0;
        foreach (var key in keys)
        {
            var o = new Vector3(key.Item1 * Chunk, 0, key.Item2 * Chunk);
            var heights = new float[(n + 3) * (n + 3)];   // a ring of one extra sample all round, for the normals
            var any = false;
            for (var j = -1; j <= n + 1; j++)
                for (var i = -1; i <= n + 1; i++)
                {
                    var p = ToCounty(o + new Vector3(i * TerrainStep, 0, j * TerrainStep));
                    var h = (float)t.Height(p);
                    heights[(j + 1) * (n + 3) + i + 1] = h;
                    if (h > 0.05f) any = true;
                }
            if (!any) continue;
            float H(int i, int j) => heights[(j + 1) * (n + 3) + i + 1];
            var st = new SurfaceTool();
            st.Begin(Mesh.PrimitiveType.Triangles);
            var verts = new Vector3[(n + 1) * (n + 1)];
            for (var j = 0; j <= n; j++)
                for (var i = 0; i <= n; i++)
                {
                    var h = H(i, j);
                    var normal = new Vector3(H(i - 1, j) - H(i + 1, j), 2 * TerrainStep, H(i, j - 1) - H(i, j + 1)).Normalized();
                    var local = new Vector3(i * TerrainStep, h - 0.02f, j * TerrainStep);
                    verts[j * (n + 1) + i] = local;
                    st.SetNormal(normal);
                    st.SetColor(TerrainColour(ToCounty(o + local), h, 1 - normal.Y));
                    st.AddVertex(local);
                }
            var faces = Surfaces(key);
            for (var j = 0; j < n; j++)
                for (var i = 0; i < n; i++)
                {
                    int a = j * (n + 1) + i, b = a + 1, c = a + n + 1, d = c + 1;
                    foreach (var k in new[] { a, b, c, b, d, c }) { st.AddIndex(k); faces.Add(o + verts[k]); }
                }
            var chunk = new MeshInstance3D
            {
                Name = $"Terrain_{key.Item1}_{key.Item2}", Mesh = st.Commit(), Position = o, MaterialOverride = material,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.On, VisibilityRangeEnd = 2600,
            };
            chunk.SetMeta(Flash.Look.Cutaway.Meta, true);   // a hillside between the camera and Lou opens up too
            _built!.AddChild(chunk);
            Vegetation(key, o);
            built++;
        }
    }

    private static readonly Lazy<Mesh> Pine = new(() => new CylinderMesh { TopRadius = 0, BottomRadius = 2.6f, Height = 10, RadialSegments = 7, Rings = 1 });
    private static readonly Lazy<Mesh> Bush = new(() => new SphereMesh { Radius = 1, Height = 1.4f, RadialSegments = 8, Rings = 4 });

    /// <summary>
    /// Pines on the mountains, round bushes and oaks on the hills: one per 16 m cell at most, jittered,
    /// kept off the roads; the same in every playthrough (hashed from the place, not the seed).
    /// </summary>
    private void Vegetation((int, int) key, Vector3 o)
    {
        var t = Layout!.Terrain;
        var pines = new List<Transform3D>(); var bushes = new List<Transform3D>();
        var pineCols = new List<Color>(); var bushCols = new List<Color>();
        const float step = 16;
        for (var j = 0; j < Chunk / step; j++)
            for (var i = 0; i < Chunk / step; i++)
            {
                long cx = key.Item1 * 16L + i, cz = key.Item2 * 16L + j;
                double R(int salt) => Rand(cx, cz, salt);
                var jitter = new Vector3((float)(R(1) - 0.5) * step, 0, (float)(R(2) - 0.5) * step);
                var local = new Vector3(i * step + step / 2, 0, j * step + step / 2) + jitter;
                var p = ToCounty(o + local);
                var kind = t.ReliefAt(p);
                var chance = kind switch { "mountains" => 0.42, "hills" => 0.16, "peninsula" => 0.12, "island" => 0.08, _ => 0 };
                if (R(3) > chance) continue;
                var ground = (float)t.Height(p);
                if (ground < 2 || !Layout.IsLand(p) || UnderARoad(p, null) || Math.Abs(t.Natural(p) - ground) > 0.5) continue;
                var size = 0.7f + (float)R(4) * 0.7f;
                var turn = new Basis(Vector3.Up, (float)R(5) * Mathf.Tau);
                if (kind == "mountains" && ground > 40)
                {
                    pines.Add(new Transform3D(turn * Basis.FromScale(Vector3.One * size), local with { Y = ground + 5 * size - 0.5f }));
                    pineCols.Add(C("#3f5a34").Lerp(C("#56703e"), (float)R(6)));
                }
                else
                {
                    var r = 1.6f + 2.2f * size;
                    bushes.Add(new Transform3D(turn * Basis.FromScale(new Vector3(r, r * 0.75f, r)), local with { Y = ground + r * 0.35f }));
                    bushCols.Add(C("#6f7a3e").Lerp(C("#8a8a4a"), (float)R(6)));
                }
            }
        void Emit(string name, Mesh mesh, List<Transform3D> xf, List<Color> cols)
        {
            if (xf.Count == 0) return;
            var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, Mesh = mesh, InstanceCount = xf.Count };
            for (var k = 0; k < xf.Count; k++) { mm.SetInstanceTransform(k, xf[k]); mm.SetInstanceColor(k, cols[k]); }
            var inst = new MultiMeshInstance3D { Name = $"{name}_{key.Item1}_{key.Item2}", Multimesh = mm, Position = o, MaterialOverride = _plants ??= CutMaterial(Solid), VisibilityRangeEnd = 1600 };
            inst.SetMeta(Flash.Look.Cutaway.Meta, true);
            _built!.AddChild(inst);
        }
        Emit("Pines", Pine.Value, pines, pineCols);
        Emit("Bushes", Bush.Value, bushes, bushCols);
    }

    /// <summary>A fixed hash of a cell and a salt into 0..1.</summary>
    private static double Rand(long x, long z, int salt)
    {
        unchecked
        {
            var h = (ulong)x * 0x9E3779B97F4A7C15UL ^ (ulong)z * 0xC2B2AE3D27D4EB4FUL ^ (ulong)salt * 0x165667B19E3779F9UL;
            h ^= h >> 31; h *= 0xBF58476D1CE4E5B9UL; h ^= h >> 27; h *= 0x94D049BB133111EBUL; h ^= h >> 31;
            return (h >> 11) * (1.0 / (1UL << 53));
        }
    }

    /// <summary>A strip along a polyline at its heights, mitred at the joints; its corners returned for walls.</summary>
    private static (Vector3[] Left, Vector3[] Right) Ribbon(SurfaceTool st, IReadOnlyList<Vector2> p, IReadOnlyList<float> y, float half, Color colour, bool closed, List<Vector3>? faces = null)
    {
        var n = p.Count;
        var l = new Vector3[n]; var r = new Vector3[n];
        if (n < 2) return (l, r);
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
            var a = p[i] + normal * mitre; var b = p[i] - normal * mitre;
            l[i] = new Vector3(a.X, y[i], a.Y); r[i] = new Vector3(b.X, y[i], b.Y);
        }
        var segs = closed ? n : n - 1;
        for (var i = 0; i < segs; i++)
        {
            var j = (i + 1) % n;
            foreach (var v in new[] { l[i], r[i], r[j], l[i], r[j], l[j] })
            {
                st.SetColor(colour); st.SetNormal(Vector3.Up);
                st.AddVertex(v);
                faces?.Add(v);
            }
        }
        return (l, r);
    }

    /// <summary>A vertical band hanging below (negative height) or standing on (positive) an edge.</summary>
    private static void Wall(SurfaceTool st, IReadOnlyList<Vector3> edge, float height, Color colour, List<Vector3>? faces = null)
    {
        for (var i = 0; i < edge.Count - 1; i++)
        {
            var a = edge[i]; var b = edge[i + 1];
            var a2 = a + Vector3.Up * height; var b2 = b + Vector3.Up * height;
            var side = (b - a).Cross(Vector3.Up).Normalized();
            foreach (var v in new[] { a, b, b2, a, b2, a2 })
            {
                st.SetColor(colour); st.SetNormal(side);
                st.AddVertex(v);
                faces?.Add(v);
            }
        }
    }

    /// <summary>The roads: at grade in one mesh; the freeways' raised stretches as decks (girders, railings, pillars) that the see-through hole cuts.</summary>
    private void BuildRoads()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var deck = new SurfaceTool();
        deck.Begin(Mesh.PrimitiveType.Triangles);
        var t = Layout!.Terrain;
        // each road in runs: at grade (in the flat mesh) or raised over the ground (a bridge, a viaduct: decks)
        _pillars.Clear();
        var runs = Layout.Roads.SelectMany(road =>
        {
            var raised = road.Points.Select((p, i) => road.HeightAt(i) - t.Height(p) > 1.5).ToArray();
            var list = new List<(Road Road, List<int> Idx, bool Up)>();
            var i0 = 0;
            while (i0 < road.Points.Count - 1 || (i0 == 0 && road.Points.Count == 1))
            {
                var up = raised[i0];
                var i1 = i0;
                while (i1 < road.Points.Count - 1 && raised[i1 + 1] == up) i1++;
                var from = Math.Max(0, i0 - 1); var to = Math.Min(road.Points.Count - 1, i1 + 1);
                list.Add((road, Enumerable.Range(from, to - from + 1).ToList(), up));
                i0 = i1 + 1;
            }
            return list;
        }).ToList();
        bool Whole((Road Road, List<int> Idx, bool Up) run) => run.Idx.Count == run.Road.Points.Count;
        // the detailed districts draw their own streets (CountyDetail); decks stay blockout
        runs = runs.SelectMany(run => run.Up ? new[] { run } : SplitByDetail(run)).Where(run => run.Up || !InDetail(run.Road.Points[run.Idx[run.Idx.Count / 2]])).ToList();
        // sidewalks first (under every road kind), then the carriageways, then the freeways
        foreach (var run in runs.Where(r => !r.Up && r.Road.Kind != RoadKind.Freeway))
        {
            var (_, _, kerb) = Roads[run.Road.Kind];
            if (kerb > 0) Ribbon(st, run.Idx.Select(i => Flat2(run.Road.Points[i])).ToList(), run.Idx.Select(i => (float)run.Road.HeightAt(i) + 0.01f).ToList(), (float)run.Road.Width / 2 + kerb, Sidewalk, run.Road.Closed && Whole(run));
        }
        foreach (var kind in Enum.GetValues<RoadKind>())
            foreach (var run in runs.Where(r => r.Road.Kind == kind))
            {
                var road = run.Road;
                var pts = run.Idx.Select(i => Flat2(road.Points[i])).ToList();
                var (colour, lift, kerb) = Roads[kind];
                var ys = run.Idx.Select(i => (float)road.HeightAt(i) + lift).ToList();
                var closed = road.Closed && Whole(run);
                if (run.Up) { Deck(deck, road, run.Idx, pts, ys); continue; }
                if (kind == RoadKind.Freeway) Ribbon(st, pts, ys.Select(v => v - 0.002f).ToList(), (float)road.Width / 2 + 1.2f, FreewayEdge, closed);
                Ribbon(st, pts, ys, (float)road.Width / 2, colour, closed);
                if (kind == RoadKind.Channel) Ribbon(st, pts, ys.Select(v => v + 0.01f).ToList(), 2.2f, C("#5aa8c8"), closed);
                if (kind == RoadKind.Freeway) Dashes(st, pts, ys);
            }
        _built!.AddChild(new MeshInstance3D { Name = "Roads", Mesh = st.Commit(), MaterialOverride = FlatMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        var decks = new MeshInstance3D { Name = "Decks", Mesh = deck.Commit(), MaterialOverride = CutMaterial(TwoSided), CastShadow = GeometryInstance3D.ShadowCastingSetting.On };
        decks.SetMeta(Flash.Look.Cutaway.Meta, true);
        _built.AddChild(decks);
    }

    /// <summary>A run cut where it enters or leaves a detailed district.</summary>
    private IEnumerable<(Road Road, List<int> Idx, bool Up)> SplitByDetail((Road Road, List<int> Idx, bool Up) run)
    {
        var cur = new List<int>();
        bool? state = null;
        foreach (var i in run.Idx)
        {
            var d = InDetail(run.Road.Points[i]);
            if (state is { } st && st != d) { cur.Add(i); yield return (run.Road, cur, false); cur = new List<int>(); }
            cur.Add(i);
            state = d;
        }
        if (cur.Count > 1) yield return (run.Road, cur, false);
    }

    private static List<float> Heights(Road road, float lift) => road.Points.Select((_, i) => (float)road.HeightAt(i) + lift).ToList();

    private readonly List<(Vec2 At, float Top, float Ground, float Size)> _pillars = new();

    /// <summary>A raised road (a freeway's viaduct, a street's bridge): the deck and its edge, girders under it, railings on it; pillars every 30 m that miss the roads below.</summary>
    private void Deck(SurfaceTool st, Road road, List<int> idx, List<Vector2> pts, List<float> ys)
    {
        var (colour, _, kerb) = Roads[road.Kind];
        var half = (float)road.Width / 2;
        var edge = road.Kind == RoadKind.Freeway ? 1.2f : kerb;
        var edgeColour = road.Kind == RoadKind.Freeway ? FreewayEdge : Sidewalk;
        var collide = new List<Vector3>();
        Ribbon(st, pts, ys.Select(v => v - 0.002f).ToList(), half + edge, edgeColour, false, collide);
        Ribbon(st, pts, ys, half, colour, false);
        if (road.Kind == RoadKind.Freeway) Dashes(st, pts, ys);
        var edges = new SurfaceTool();
        edges.Begin(Mesh.PrimitiveType.Triangles);   // only for the edge line (the walls hang from it)
        var (el, er) = Ribbon(edges, pts, ys, half + edge, edgeColour, false);
        Wall(st, el, -1.6f, Concrete); Wall(st, er, -1.6f, Concrete);
        Wall(st, el, 0.9f, Concrete, collide); Wall(st, er, 0.9f, Concrete, collide);
        // the deck's collision, by chunk
        for (var k = 0; k < collide.Count; k += 3)
            Surfaces(KeyOf(collide[k])).AddRange(new[] { collide[k], collide[k + 1], collide[k + 2] });
        // pillars
        double carried = 15;
        for (var k = 0; k < idx.Count - 1; k++)
        {
            var a = road.Points[idx[k]]; var b = road.Points[idx[k + 1]];
            var len = Vec2.Distance(a, b);
            if (len < 1e-6) continue;
            for (var s = carried; s < len; s += 30)
            {
                var p = Vec2.Lerp(a, b, s / len);
                var top = (float)(road.HeightAt(idx[k]) + (road.HeightAt(idx[k + 1]) - road.HeightAt(idx[k])) * (s / len)) - 1.6f;
                var ground = (float)Layout!.Terrain.Height(p);
                if (top - ground > 2 && !UnderARoad(p, road)) _pillars.Add((p, top, ground, road.Kind == RoadKind.Freeway ? 2.6f : 1.6f));
            }
            carried = (carried - len) % 30;
            if (carried < 0) carried += 30;
        }
    }

    private Dictionary<(int, int), List<(Vec2 A, Vec2 B, double Half, string Id)>>? _streets;

    /// <summary>A pillar here would stand in a street (or on a sidewalk) under the deck.</summary>
    private bool UnderARoad(Vec2 p, Road? self)
    {
        if (_streets is null)
        {
            _streets = new();
            foreach (var r in Layout!.Roads)
                for (var i = 0; i < r.Points.Count - 1; i++)
                {
                    var key = ((int)Math.Floor(r.Points[i].X / 64), (int)Math.Floor(r.Points[i].Z / 64));
                    for (var dx = -1; dx <= 1; dx++) for (var dz = -1; dz <= 1; dz++)
                    {
                        var k = (key.Item1 + dx, key.Item2 + dz);
                        if (!_streets.TryGetValue(k, out var list)) _streets[k] = list = new();
                        list.Add((r.Points[i], r.Points[i + 1], r.Width / 2 + (r.Kind >= RoadKind.Street ? 6 : 3), r.Id));
                    }
                }
        }
        return _streets.TryGetValue(((int)Math.Floor(p.X / 64), (int)Math.Floor(p.Z / 64)), out var near)
            && near.Any(s => s.Id != self?.Id && Geo.DistanceToSegment(p, s.A, s.B) < s.Half + 1.5);
    }

    /// <summary>The freeways' lane dashes: 6 m painted, 9 m gap, either side of the middle.</summary>
    private static void Dashes(SurfaceTool st, IReadOnlyList<Vector2> line, IReadOnlyList<float> ys)
    {
        var paint = C("#f4ecd8");
        double carried = 0;
        for (var i = 0; i < line.Count - 1; i++)
        {
            var a = line[i]; var b = line[i + 1];
            var len = a.DistanceTo(b);
            if (len < 1e-3) continue;
            var dir = (b - a) / len;
            var side = new Vector2(-dir.Y, dir.X);
            for (var s = carried; s < len; s += 15)
                foreach (var off in new[] { -5f, 5f })
                {
                    var e = Mathf.Min(len, (float)s + 6);
                    var y0 = Mathf.Lerp(ys[i], ys[i + 1], (float)s / len) + 0.02f; var y1 = Mathf.Lerp(ys[i], ys[i + 1], e / len) + 0.02f;
                    Ribbon(st, new[] { a + dir * (float)s + side * off, a + dir * e + side * off }, new[] { y0, y1 }, 0.18f, paint, false);
                }
            carried = (carried - len) % 15;
            if (carried < 0) carried += 15;
        }
    }

    /// <summary>Buildings, landmarks and the freeways' pillars as boxes, one MultiMesh per chunk; their footprints kept for collision.</summary>
    /// <summary>The styles that are houses (bigger windows, one or two floors) rather than city blocks.</summary>
    private static readonly HashSet<string> Houses = new() { "suburb", "houses", "estate_houses", "beach_houses", "cabins", "mansion" };

    private void BuildBlocks()
    {
        var items = new Dictionary<(int, int), List<(Transform3D T, Color C)>>();
        var detailItems = new Dictionary<(int, int), List<(Transform3D T, Color C)>>();
        // the instance colour's alpha tells the blockout shader the facade: 1 a city block, 0.9 a house, 0.5 none (a pillar)
        void Add(Vec2 centre, Vec2 along, double w, double d, double h, double bottom, string colour, bool detail = false, float facade = 1)
        {
            var pos = ToWorld(centre, (float)(bottom + h / 2) - 0.06f);
            var angle = Mathf.Atan2(-(float)along.Z, (float)along.X);
            var basis = new Basis(Vector3.Up, angle) * Basis.FromScale(new Vector3((float)w, (float)h, (float)d));
            var key = KeyOf(pos);
            var into = detail ? detailItems : items;
            if (!into.TryGetValue(key, out var list)) into[key] = list = new();
            list.Add((new Transform3D(basis, pos), C(colour) with { A = facade }));
            if (!_solids.TryGetValue(key, out var solids)) _solids[key] = solids = new();
            solids.Add((Geo.Rect(centre, along, w, d), (float)bottom - 0.1f, (float)(bottom + h)));
        }
        foreach (var b in Layout!.Buildings)
            Add(b.Centre, b.Along, b.W, b.D, b.H, b.Base, b.Colour, b.Asset is not null && InDetail(b.Centre), Houses.Contains(b.Style) ? 0.9f : 1f);
        foreach (var l in Layout.Landmarks)
            if (Layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Built != false)
                Add(l.At, l.Along, l.W, l.D, l.H, l.Base, l.Colour);
        foreach (var (at, top, ground, size) in _pillars) Add(at, new Vec2(1, 0), size, size, top - ground + 0.2, ground - 0.1, "#b8b0a4", facade: 0.5f);
        var box = new BoxMesh { Size = Vector3.One };
        var material = CutMaterial(Solid);
        material.SetShaderParameter("facade", true);
        foreach (var (key, list) in detailItems)
            _detailBlocks[key] = Batch($"DetailBlocks_{key.Item1}_{key.Item2}", key, list, box, material);
        foreach (var (key, list) in items) Batch($"Blocks_{key.Item1}_{key.Item2}", key, list, box, material);
    }

    private MultiMeshInstance3D Batch(string name, (int, int) key, List<(Transform3D T, Color C)> list, Mesh box, Material material)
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
            Name = name, Multimesh = mm, Position = o, MaterialOverride = material,
            VisibilityRangeEnd = 1400, VisibilityRangeEndMargin = 100, VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Disabled,
        };
        inst.SetMeta(Flash.Look.Cutaway.Meta, true);
        _built!.AddChild(inst);
        return inst;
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
                Name = $"Label_{l.Id}", Text = l.Name.Get(locale), Position = ToWorld(l.At, (float)(l.Base + l.H) + 4),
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
        _collideIn = 0.1;
        RefreshCollision(lou.GlobalPosition, all: false);   // one chunk at a time while riding: no spike crossing a chunk line
    }

    /// <summary>
    /// The chunks round a point get collision (blocks, terrain, decks), the far ones lose it. Call
    /// after a teleport (all at once); riding, the nearest missing chunk each call (Lou's own first,
    /// and the ones he heads into are a chunk's width ahead of him).
    /// </summary>
    public void RefreshCollision(Vector3 at, bool all = true)
    {
        var k = KeyOf(at);
        var want = new HashSet<(int, int)>();
        for (var dx = -1; dx <= 1; dx++) for (var dz = -1; dz <= 1; dz++) want.Add((k.Item1 + dx, k.Item2 + dz));
        foreach (var key in _colliders.Keys.Where(c => !want.Contains(c) && Mathf.Max(Mathf.Abs(c.Item1 - k.Item1), Mathf.Abs(c.Item2 - k.Item2)) > 2).ToList())
        {
            _colliders[key].QueueFree();
            _colliders.Remove(key);
        }
        var missing = want.Where(key => !_colliders.ContainsKey(key))
            .OrderBy(key => new Vector2((key.Item1 + 0.5f) * Chunk - at.X, (key.Item2 + 0.5f) * Chunk - at.Z).Length()).ToList();
        if (!all && missing.Count > 1) missing = missing.Take(1).ToList();
        using var timer = Flash.App.Perf.Time("collision chunk");
        foreach (var key in missing)
        {
            var faces = new List<Vector3>();
            if (_solids.TryGetValue(key, out var solids))
                foreach (var (corners, bottom, top) in solids)
                {
                    var b = corners.Select(c => ToWorld(c, bottom)).ToArray();
                    var t = corners.Select(c => ToWorld(c, top)).ToArray();
                    for (var i = 0; i < 4; i++)
                    {
                        var j = (i + 1) % 4;
                        faces.AddRange(new[] { b[i], b[j], t[j], b[i], t[j], t[i] });
                    }
                    faces.AddRange(new[] { t[0], t[1], t[2], t[0], t[2], t[3] });
                }
            if (_surfaces.TryGetValue(key, out var loose)) faces.AddRange(loose);
            if (faces.Count == 0) continue;
            var shape = new ConcavePolygonShape3D { BackfaceCollision = true };
            shape.SetFaces(faces.ToArray());
            var body = new StaticBody3D { Name = $"Solid_{key.Item1}_{key.Item2}", CollisionLayer = 1, CollisionMask = 0 };
            body.AddChild(new CollisionShape3D { Shape = shape });
            _built!.AddChild(body);
            _colliders[key] = body;
        }
    }

    /// <summary>The nearest point on a road to a county point, and the road's height there (where a teleport lands).</summary>
    public (Vec2 At, double Height) NearestRoad(Vec2 p)
    {
        var best = p; var bestH = 0.0; var bestD = double.MaxValue;
        foreach (var r in Layout!.Roads)
            for (var i = 0; i < r.Points.Count - 1; i++)
            {
                var (d, t) = Geo.SegmentDistance(p, r.Points[i], r.Points[i + 1]);
                if (d >= bestD) continue;
                bestD = d;
                best = Vec2.Lerp(r.Points[i], r.Points[i + 1], t);
                bestH = r.HeightAt(i) + (r.HeightAt(i + 1) - r.HeightAt(i)) * t;
            }
        return (best, bestH);
    }

    /// <summary>Lou (and his bike) onto the nearest road to a county point.</summary>
    public void Teleport(Flash.Player.Player lou, Vec2 countyPoint)
    {
        var (road, h) = NearestRoad(countyPoint);
        var at = ToWorld(road, (float)h + 0.4f);
        RefreshCollision(at);
        lou.GlobalPosition = at;
        lou.Velocity = Vector3.Zero;
        lou.ResetPhysicsInterpolation();
        if (lou.Rig is { } rig) rig.GlobalPosition = lou.GlobalPosition;
        _lastOnLand = at;
    }
}
