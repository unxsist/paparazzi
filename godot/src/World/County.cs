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
    private List<Polygon> _detailHoods = new(), _residentialHoods = new();
    private readonly Dictionary<(int, int), MultiMeshInstance3D> _detailBlocks = new();
    private Vector3 _lastOnLand;
    private double _collideIn;

    public Vector3 ToWorld(Vec2 p, float y = 0) => new((float)(p.X - _origin.X), y, (float)(p.Z - _origin.Z));
    public Vec2 ToCounty(Vector3 v) => new(v.X + _origin.X, v.Z + _origin.Z);
    private Vector2 Flat2(Vec2 p) => new((float)(p.X - _origin.X), (float)(p.Z - _origin.Z));

    public override void _Ready()
    {
        // the county is static or moved per frame (detail streaming, the hole's twins): never
        // interpolated between physics ticks (a chunk streamed in would slide from where it was)
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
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
        _detailDressing.Clear();
        _nightLights.Clear();
        _ranged.Clear();
        _detailShown.Clear();
        _nightOn = false;
        _feet = null;
        _surfaces.Clear();
        _colliders.Clear();
        _greens = null;
        _hoodGrounds = null;
        _streets = null;
        _crossings = null;
        var def = CountyDef.Load(Path.Combine(Game.ContentDir(), "world", "county.jsonc"));
        Layout = CountyGenerator.Generate(def, seed);
        Graph = RoadGraph.Build(Layout);
        var generated = Time.GetTicksMsec() - started;
        _origin = def.Origin;
        _detailHoods = Layout.Hoods.Where(h => def.Neighbourhoods.FirstOrDefault(d => d.Id == h.Id)?.Detail == true).Select(h => new Polygon(h.Polygon)).ToList();
        _residentialHoods = Layout.Hoods.Where(h => def.Styles.TryGetValue(h.Style, out var st) && st.Residential).Select(h => new Polygon(h.Polygon)).ToList();
        _detailBlocks.Clear();
        _built = new Node3D { Name = $"Seed{seed}" };
        AddChild(_built);
        BuildSea();
        BuildGround();
        BuildTerrain();
        BuildBackdrop();
        BuildRoads();
        BuildBlocks();
        BuildDressing();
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
        ["land"] = (C("#d9cf9f") with { A = 0.9f }, -0.100f),   // (alpha 0.9: wild land, golden grass and scrub in the shader)
        ["hills"] = (C("#bdb47c"), -0.090f), ["mountains"] = (C("#8a9262"), -0.090f), ["desert"] = (C("#e8cc96"), -0.090f),
        ["peninsula"] = (C("#c6bc86"), -0.090f), ["island"] = (C("#cfe0a0"), -0.090f), ["beach"] = (C("#f4dba2"), -0.090f),
        ["park"] = (C("#9cc276"), -0.080f), ["golf"] = (C("#92c86e"), -0.080f), ["cemetery"] = (C("#a8c48a"), -0.080f),
        ["airport"] = (C("#cfc9bd"), -0.080f), ["port"] = (C("#bdb8b0"), -0.080f), ["oilfield"] = (C("#cdbd98"), -0.080f),
        ["dry_lake"] = (C("#f1e6d0"), -0.080f), ["track"] = (C("#c19f72"), -0.080f), ["stadium"] = (C("#ddd6c8"), -0.080f),
        ["lot"] = (C("#dccfb4"), -0.080f),
        ["hood"] = (C("#f1e8d8"), -0.070f),
        ["parking"] = (C("#86818b"), -0.040f),
        ["lake"] = (C("#4fa3c4"), -0.050f), ["marina"] = (C("#4a9fc0"), -0.050f), ["harbour"] = (C("#4a9fc0"), -0.050f),
        ["pool"] = (C("#72cfe4"), -0.040f),
    };

    private static readonly Dictionary<string, Color> HoodGround = new()
    {
        ["suburb"] = C("#a4c27a"), ["houses"] = C("#a8c47e"), ["resort"] = C("#acc785"),
        // the city's (alpha 0.5): concrete the shader breaks up with lots' asphalt and lawns (the beach
        // towns too: their empty lots read as plain sand); the desert town's open ground is scrub (0.9)
        ["beach_town"] = C("#d9d0b8") with { A = 0.5f }, ["desert_town"] = C("#dcc89a") with { A = 0.9f }, ["shops"] = C("#d8cfbf") with { A = 0.5f }, ["eastside"] = C("#d4c9b6") with { A = 0.5f },
        ["midrise"] = C("#d0c8bb") with { A = 0.5f }, ["junction"] = C("#d6ccb8") with { A = 0.5f }, ["towers"] = C("#cbc5bc") with { A = 0.5f },
    };

    /// <summary>Colour per road kind, its lift over the graded height, and its sidewalks' width.</summary>
    private static readonly Dictionary<RoadKind, (Color Colour, float Lift, float Kerb)> Roads = new()
    {
        // (alpha 0.7: asphalt, 0.6: paving, to the road shader; the colours as the districts' asphalt)
        [RoadKind.Channel] = (C("#cfc8ba") with { A = 0.6f }, 0.02f, 0),
        [RoadKind.Lane] = (C("#7b7472") with { A = 0.7f }, 0.03f, 0),
        [RoadKind.Street] = (C("#6a6360") with { A = 0.7f }, 0.04f, 2.5f),
        [RoadKind.Avenue] = (C("#635c59") with { A = 0.7f }, 0.05f, 3.5f),
        [RoadKind.Boulevard] = (C("#5f5853") with { A = 0.7f }, 0.06f, 6f),
        [RoadKind.Freeway] = (C("#57514f") with { A = 0.7f }, 0.08f, 0),
    };
    private static readonly Color Sidewalk = C("#e2d3b8") with { A = 0.6f };
    /// <summary>A freeway's shoulder: pale concrete (paving), its edge line painted on it.</summary>
    private static readonly Color FreewayEdge = C("#b9b1a5") with { A = 0.6f };
    private static readonly Color Concrete = C("#c4bcb0");

    private ShaderMaterial FlatMaterial() => new() { Shader = Flat };

    /// <summary>The roads' material: the flat shader with the asphalt and paving textures (alpha 0.7 and 0.6 in the vertex colours).</summary>
    private ShaderMaterial RoadMaterial()
    {
        var m = FlatMaterial();
        m.SetShaderParameter("road_detail", true);
        foreach (var (param, name) in new[] { ("asphalt", "asphalt_albedo"), ("paving", "sidewalk_albedo") })
        {
            var path = $"res://assets/textures/{name}.png";
            if (!ResourceLoader.Exists(path)) continue;
            var tex = GD.Load<Texture2D>(path);
            var img = tex.GetImage();
            if (img.IsCompressed()) img.Decompress();
            img.Resize(1, 1, Image.Interpolation.Bilinear);
            var mean = img.GetPixel(0, 0).SrgbToLinear();
            m.SetShaderParameter($"{param}_tex", tex);
            m.SetShaderParameter($"{param}_mean", new Vector3(mean.R, mean.G, mean.B));
        }
        return m;
    }

    private static ShaderMaterial? _plants;

    /// <summary>Trees, palms, posts, umbrellas: never cut by the see-through hole (only buildings open up).</summary>
    private static readonly ShaderMaterial Uncut = new() { Shader = Solid };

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
        var c = C("#2f86b0");
        foreach (var (x, z) in new[] { (-1f, -1f), (1f, -1f), (1f, 1f), (-1f, -1f), (1f, 1f), (-1f, 1f) })
        {
            st.SetColor(c); st.SetNormal(Vector3.Up);
            st.AddVertex(centre + new Vector3(x * size.X / 2, 0, z * size.Y / 2));
        }
        _built!.AddChild(new MeshInstance3D { Name = "Sea", Mesh = st.Commit(), MaterialOverride = WaterMaterial, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        BuildSurf(-0.34f);
    }

    private static readonly Lazy<ShaderMaterial> Water = new(() => new ShaderMaterial { Shader = GD.Load<Shader>("res://assets/shaders/water.gdshader") });
    private static ShaderMaterial WaterMaterial => Water.Value;

    /// <summary>Surf along the coast: a strip from the water's edge 40 m out to sea, foam and the shallows' turquoise.</summary>
    private void BuildSurf(float y)
    {
        var coast = Geo.CatmullRom(Layout!.Def.Coast, 12, false);
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        for (var i = 0; i < coast.Count - 1; i++)
        {
            Vec2 a = coast[i], b = coast[i + 1];
            var dir = (b - a).Normalized();
            var n = dir.Perp;
            if (Layout.IsLand(Vec2.Lerp(a, b, 0.5) + n * 10)) n = n * -1;   // out to sea
            var w = 40.0;
            var pa = ToWorld(a, y); var pb = ToWorld(b, y);
            var qa = ToWorld(a + n * w, y); var qb = ToWorld(b + n * w, y);
            // a little up the beach too, under the sand's edge
            pa = ToWorld(a - n * 3, y); pb = ToWorld(b - n * 3, y);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(0, 0)); st.AddVertex(pa);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(1, 0)); st.AddVertex(pb);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(1, 1)); st.AddVertex(qb);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(0, 0)); st.AddVertex(pa);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(1, 1)); st.AddVertex(qb);
            st.SetNormal(Vector3.Up); st.SetUV(new Vector2(0, 1)); st.AddVertex(qa);
        }
        _built!.AddChild(new MeshInstance3D
        {
            Name = "Surf", Mesh = st.Commit(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = new ShaderMaterial { Shader = GD.Load<Shader>("res://assets/shaders/foam.gdshader") },
        });
    }

    /// <summary>The sand along the shore: from the water's edge some 60 m up the beach, under the Coast Highway's seaward side.</summary>
    private void Beach(SurfaceTool st)
    {
        var coast = Geo.CatmullRom(Layout!.Def.Coast, 12, false);
        var sand = Grounds["beach"].Colour;
        var y = Grounds["land"].Y + 0.01f;   // over the land, under the areas and the hoods
        var docks = Layout.Areas.Where(a => a.Kind is "port" or "harbour").Select(a => a.Polygon).ToList();
        for (var i = 0; i < coast.Count - 1; i++)
        {
            Vec2 a = coast[i], b = coast[i + 1];
            var n = (b - a).Normalized().Perp;
            if (!Layout.IsLand(Vec2.Lerp(a, b, 0.5) + n * 10)) n = n * -1;   // up the beach
            if (docks.Any(d => Geo.Inside(Vec2.Lerp(a, b, 0.5) + n * 20, d))) continue;   // the port's quays are concrete
            Vector3 P(Vec2 v) => ToWorld(v, y);
            Vector3 pa = P(a - n * 2), pb = P(b - n * 2), qa = P(a + n * 62), qb = P(b + n * 62);
            // clockwise seen from above (Godot's front face), or the sand is lit from underneath
            var tris = (pb - pa).Cross(qb - pa).Y < 0 ? new[] { pa, pb, qb, pa, qb, qa } : new[] { pa, qb, pb, pa, qa, qb };
            foreach (var v in tris) { st.SetColor(sand); st.SetNormal(Vector3.Up); st.AddVertex(v); }
        }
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
        Beach(st);
        // the neighbourhoods' own ground: lawns where people live, warm paving where they shop and work
        // each at its own height (2 mm apart): where two overlap, one is on top, not both flickering
        for (var i = 0; i < Layout.Hoods.Count; i++)
            Polygon(st, Layout.Hoods[i].Polygon, HoodGround.GetValueOrDefault(Layout.Hoods[i].Style, hc), hy + i * 0.002f);
        foreach (var a in Layout.Areas.Where(a => a.Kind == "parking")) Polygon(st, a.Polygon, Grounds["parking"].Colour, Grounds["parking"].Y);
        var ground = FlatMaterial();
        ground.SetShaderParameter("ground_detail", true);
        _built!.AddChild(new MeshInstance3D { Name = "Ground", Mesh = st.Commit(), MaterialOverride = ground, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        // the lakes, the marina and the pools: water, with waves
        var water = new SurfaceTool();
        water.Begin(Mesh.PrimitiveType.Triangles);
        foreach (var a in Layout.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind) || a.Kind == "pool"))
            Polygon(water, a.Polygon, Grounds[a.Kind].Colour, a.Level > 0.01 ? (float)a.Level + 0.05f : Grounds[a.Kind].Y);
        _built.AddChild(new MeshInstance3D { Name = "Water", Mesh = water.Commit(), MaterialOverride = WaterMaterial, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    public const float ChunkSize = Chunk;
    public static (int, int) KeyOf(Vector3 w) => ((int)Mathf.Floor(w.X / Chunk), (int)Mathf.Floor(w.Z / Chunk));

    /// <summary>Inside a district drawn in full detail near Lou (Starlight, Eastside).</summary>
    /// <summary>In a neighbourhood where people live rather than shop (its style says so: houses, the Valley).</summary>
    public bool Residential(Vec2 p)
    {
        foreach (var h in _residentialHoods) if (h.Contains(p)) return true;
        return false;
    }

    public bool InDetail(Vec2 p)
    {
        // a plain loop: called for every walker every frame (LINQ's closure and enumerator were garbage)
        foreach (var h in _detailHoods) if (h.Contains(p)) return true;
        return false;
    }

    /// <summary>Collision triangles for a chunk (the detail layer's sidewalks); they join the chunk's body when it is next made.</summary>
    public void AddSurfaces((int, int) key, IEnumerable<Vector3> triangles) => Surfaces(key).AddRange(triangles);

    /// <summary>The detail layer has (or no longer has) a chunk's kit buildings: their blocks hide (or show).</summary>
    public void SetDetailShown((int, int) key, bool shown)
    {
        if (_detailBlocks.TryGetValue(key, out var blocks) && GodotObject.IsInstanceValid(blocks)) blocks.Visible = !shown;
        if (_detailDressing.TryGetValue(key, out var dressing))
            foreach (var d in dressing) if (GodotObject.IsInstanceValid(d)) d.Visible = !shown;
        NightLightsForDetail(key, shown);
    }

    /// <summary>A road other than <paramref name="self"/> runs within <paramref name="margin"/> m of its edge here (junctions: no props).</summary>
    public bool NearOtherRoad(Vec2 p, Road self, double margin)
    {
        UnderARoad(p, self);   // builds the index
        if (!_streets!.TryGetValue(((int)Math.Floor(p.X / 64), (int)Math.Floor(p.Z / 64)), out var near)) return false;
        foreach (var s in near)
            if (s.Id != self.Id && Geo.DistanceToSegment(p, s.A, s.B) < s.Half + margin) return true;
        return false;
    }

    private List<Vector3> Surfaces((int, int) key)
    {
        if (!_surfaces.TryGetValue(key, out var list)) _surfaces[key] = list = new();
        return list;
    }

    /// <summary>The ground's colour on the raised land: by land, parks and the cemetery on it, rock on the steep, snow up top.</summary>
    private List<(Box2 Box, IReadOnlyList<Vec2> Poly, Color Colour)>? _greens, _hoodGrounds;

    private Color TerrainColour(Vec2 p, float h, float slope)
    {
        var kind = Layout!.Terrain.ReliefAt(p) ?? "land";
        var c = Grounds.TryGetValue(kind, out var g) ? g.Colour : Grounds["land"].Colour;
        _greens ??= Layout.Areas.Where(a => a.Kind is "park" or "cemetery" or "golf").Select(a => (Box2.Of(a.Polygon), a.Polygon, Grounds[a.Kind].Colour)).ToList();
        // a neighbourhood up in the hills (the Valley) has its own ground there too: lawns, not wild
        // grass (and a park in it is a park)
        _hoodGrounds ??= Layout.Hoods.Where(h => HoodGround.ContainsKey(h.Style)).Select(h => (Box2.Of(h.Polygon), h.Polygon, HoodGround[h.Style] with { A = 1 })).ToList();
        foreach (var (box, poly, colour) in _hoodGrounds)
            if (box.Contains(p) && Geo.Inside(p, poly)) { c = colour; break; }
        foreach (var (box, poly, colour) in _greens)
            if (box.Contains(p) && Geo.Inside(p, poly)) { c = colour; break; }
        c = c.Lerp(C("#8a7f66"), Mathf.Clamp((slope - 0.35f) * 1.6f, 0, 0.6f));          // steep: bare rock
        if (kind == "mountains") c = c.Lerp(C("#f4f0e6"), Mathf.Clamp((h - 330) / 70, 0, 0.85f));   // snow on the tops
        return c;
    }

    /// <summary>
    /// Beyond the county's edges inland, mountains to the horizon: a ring of ridges from the map's
    /// edge out some 2.5 km, rising from the land's own height there to peaks of up to a kilometre,
    /// so a wide shot or a long lens ends on a skyline, not on the edge of the world. Never walked on.
    /// </summary>
    private void BuildBackdrop()
    {
        var def = Layout!.Def;
        var t = Layout.Terrain;
        double w = def.Width, h = def.Height;
        // the edge inland, from the coast's north-west end round to its south-east end
        var path = new List<Vec2> { new(def.Coast[0].X - 10, def.Coast[0].Z), new(-10, -10), new(w + 10, -10), new(w + 10, h + 10), new(def.Coast[^1].X, h + 10) };
        var line = Geo.Densify(path, 70, false);
        double[] outs = { 0, 150, 450, 900, 1500, 2300, 3200, 4200 };
        var total = 0.0;
        for (var i = 1; i < line.Count; i++) total += Vec2.Distance(line[i - 1], line[i]);
        // peaks and saddles along the range, low where it runs down into the sea at either end
        double Ridge(double s) => (180 + 420 * Fbm(s / 1500, 3) + 320 * Math.Pow(Fbm(s / 520 + 9, 5), 2)) * Smooth(s / 1800) * Smooth((total - s) / 1800);
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var rows = new List<Vector3[]>();
        double along = 0;
        for (var i = 0; i < line.Count; i++)
        {
            if (i > 0) along += Vec2.Distance(line[i - 1], line[i]);
            var prev = line[Math.Max(i - 1, 0)]; var next = line[Math.Min(i + 1, line.Count - 1)];
            var dir = (next - prev).Normalized();
            var outward = dir.Perp;
            if (outward.X * (line[i].X - w / 2) + outward.Z * (line[i].Z - h / 2) < 0) outward = outward * -1;   // away from the county's middle
            var edge = Math.Max(0, t.Height(line[i] - outward * 30));
            var ridge = Ridge(along);
            var row = new Vector3[outs.Length];
            for (var k = 0; k < outs.Length; k++)
            {
                var d = outs[k];
                // flat for the first 150 m (the freeways run out over it), then foothills up to the ridge
                // two kilometres out, and down a little behind it
                var rise = Math.Pow(Smooth((d - 150) / 2300), 1.3) * (1 - 0.35 * Smooth((d - 2800) / 1400));
                var y = edge + Math.Max(0, ridge - edge) * rise + 60 * (Fbm(along / 210 + k * 3.1, 7) - 0.5) * Smooth((d - 150) / 500);
                row[k] = ToWorld(line[i] + outward * d, (float)y - 1);
            }
            rows.Add(row);
        }
        Color Paint(float y, float slope)
        {
            var c = Grounds["mountains"].Colour.Lerp(Grounds["hills"].Colour, Mathf.Clamp(1 - y / 300, 0, 1) * 0.6f);
            return c.Lerp(C("#8a7f66"), Mathf.Clamp((slope - 0.3f) * 1.4f, 0, 0.55f)) with { A = 1 };
        }
        for (var i = 0; i < rows.Count - 1; i++)
            for (var k = 0; k < outs.Length - 1; k++)
            {
                Vector3 a = rows[i][k], b = rows[i][k + 1], c = rows[i + 1][k], d = rows[i + 1][k + 1];
                foreach (var (p, q0, r0) in new[] { (a, b, d), (a, d, c) })
                {
                    var (q, r) = (q0, r0);
                    // clockwise from above (Godot's front face), its normal up
                    if ((q - p).Cross(r - p).Y > 0) (q, r) = (r, q);
                    var n = -(q - p).Cross(r - p).Normalized();
                    var col = Paint((p.Y + q.Y + r.Y) / 3, 1 - n.Y);
                    foreach (var v in new[] { p, q, r }) { st.SetColor(col); st.SetNormal(n); st.AddVertex(v); }
                }
            }
        var material = new ShaderMaterial { Shader = TwoSided };
        material.SetShaderParameter("ground_detail", true);
        material.SetShaderParameter("haze_range", new Vector2(1200, 6500));
        _hazed.Add((material, 0.8f));
        _built!.AddChild(new MeshInstance3D { Name = "Backdrop", Mesh = st.Commit(), MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    /// <summary>What is drawn only so far in play (the dressing, the hills' trees, the blocks), and how far.</summary>
    private readonly List<(GeometryInstance3D Geometry, float Range)> _ranged = new();

    /// <summary>The trees, the props and the hills' plants (the perf test hides them for a step).</summary>
    public IEnumerable<Node3D> Dressing() => _ranged.Select(r => r.Geometry)
        .Where(g => GodotObject.IsInstanceValid(g) && !g.Name.ToString().StartsWith("Blocks") && !g.Name.ToString().StartsWith("DetailBlocks") && !g.Name.ToString().StartsWith("Terrain"))
        .Concat(_nightLights.Select(l => l.Glow)).Cast<Node3D>();

    /// <summary>A cutscene's wide shots over the county: everything drawn two and a half times as far; back for play.</summary>
    public void SetWide(bool wide)
    {
        foreach (var (g, r) in _ranged)
            if (GodotObject.IsInstanceValid(g)) g.VisibilityRangeEnd = wide ? r * 2.5f : r;
    }

    /// <summary>The far land's materials and how much of the horizon's haze they take at most (set each frame from the sky).</summary>
    private readonly List<(ShaderMaterial Material, float Amount)> _hazed = new();
    private Color _hazeWas;

    private void UpdateHaze()
    {
        var c = Flash.Look.TimeOfDay.Horizon;
        if (c == _hazeWas) return;
        _hazeWas = c;
        foreach (var (m, a) in _hazed) m.SetShaderParameter("haze_color", c with { A = a });
    }

    private static double Smooth(double x) { x = Math.Clamp(x, 0, 1); return x * x * (3 - 2 * x); }

    /// <summary>Smooth noise along a line, 0..1, a few octaves.</summary>
    private static double Fbm(double x, int salt)
    {
        double v = 0, a = 0.5, f = 1;
        for (var o = 0; o < 4; o++)
        {
            var xi = Math.Floor(x * f);
            var u = x * f - xi;
            u = u * u * (3 - 2 * u);
            v += a * (Rand((long)xi, o, salt) * (1 - u) + Rand((long)xi + 1, o, salt) * u);
            a *= 0.5; f *= 2.1;
        }
        return v / 0.9375;
    }

    /// <summary>The raised land, chunk by chunk, at 8 m; its triangles kept for collision.</summary>
    private void BuildTerrain()
    {
        var t = Layout!.Terrain;
        var material = CutMaterial(TwoSided);
        material.SetShaderParameter("ground_detail", true);
        material.SetShaderParameter("haze_range", new Vector2(1500, 6000));
        _hazed.Add((material, 0.55f));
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
                CastShadow = GeometryInstance3D.ShadowCastingSetting.On, VisibilityRangeEnd = 3000,
            };
            _ranged.Add((chunk, 3000));
            chunk.SetMeta(Flash.Look.Cutaway.Meta, true);   // a hillside between the camera and Lou opens up too
            _built!.AddChild(chunk);
            Vegetation(key, o);
            built++;
        }
    }

    private static readonly Lazy<Mesh> Pine = new(() => Flora.Pine.Value);
    private static readonly Lazy<Mesh> Bush = new(() => Flora.Shrub.Value);

    /// <summary>
    /// Pines on the mountains, round bushes and oaks on the hills: one per 16 m cell at most, jittered,
    /// kept off the roads; the same in every playthrough (hashed from the place, not the seed).
    /// </summary>
    private void Vegetation((int, int) key, Vector3 o)
    {
        var t = Layout!.Terrain;
        var pines = new List<Transform3D>(); var bushes = new List<Transform3D>();
        var pineCols = new List<Color>(); var bushCols = new List<Color>();
        var oaks = new List<Transform3D>(); var oakCols = new List<Color>();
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
                var chance = kind switch { "mountains" => 0.55, "hills" => 0.3, "peninsula" => 0.22, "island" => 0.14, _ => 0 };
                if (R(3) > chance) continue;
                var ground = (float)t.Height(p);
                if (ground < 2 || !Layout.IsLand(p) || UnderARoad(p, null) || Math.Abs(t.Natural(p) - ground) > 0.5) continue;
                var size = 0.7f + (float)R(4) * 0.7f;
                var turn = new Basis(Vector3.Up, (float)R(5) * Mathf.Tau);
                if (kind == "mountains" && ground > 40)
                {
                    pines.Add(new Transform3D(turn * Basis.FromScale(Vector3.One * size), local with { Y = ground - 0.3f }));
                    pineCols.Add(C("#d6dccb").Lerp(Colors.White, (float)R(6)));   // the mesh has its colours; a tint per tree
                }
                else if (R(7) < 0.3)
                {
                    // a live oak, dark and round, standing over the grass
                    oaks.Add(new Transform3D(turn * Basis.FromScale(new Vector3(1.1f, 0.85f, 1.1f) * (0.8f + size * 0.5f)), local with { Y = ground - 0.2f }));
                    oakCols.Add(C("#cfd6b8").Lerp(C("#e8eccf"), (float)R(6)));
                }
                else
                {
                    var r = 1.6f + 2.2f * size;
                    bushes.Add(new Transform3D(turn * Basis.FromScale(new Vector3(r, r * 0.8f, r)), local with { Y = ground - 0.1f }));
                    bushCols.Add(C("#e8dcb0").Lerp(C("#f2fff0"), (float)R(6)));
                }
            }
        void Emit(string name, Mesh mesh, List<Transform3D> xf, List<Color> cols)
        {
            if (xf.Count == 0) return;
            var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, Mesh = mesh, InstanceCount = xf.Count };
            for (var k = 0; k < xf.Count; k++) { mm.SetInstanceTransform(k, xf[k]); mm.SetInstanceColor(k, cols[k]); }
            var inst = new MultiMeshInstance3D { Name = $"{name}_{key.Item1}_{key.Item2}", Multimesh = mm, Position = o, MaterialOverride = Uncut, VisibilityRangeEnd = 1500 };
            _ranged.Add((inst, 1500));
            _built!.AddChild(inst);
        }
        Emit("Pines", Pine.Value, pines, pineCols);
        Emit("Bushes", Bush.Value, bushes, bushCols);
        Emit("Oaks", Flora.Tree.Value, oaks, oakCols);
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
        // the detailed districts draw their own streets (CountyDetail); decks stay blockout, and so do the
        // freeways and channels at grade through them (CountyDetail has no freeways: they went missing)
        runs = runs.SelectMany(run => run.Up || run.Road.Kind is RoadKind.Freeway or RoadKind.Channel ? new[] { run } : SplitByDetail(run))
            .Where(run => run.Up || run.Road.Kind is RoadKind.Freeway or RoadKind.Channel || !InDetail(run.Road.Points[run.Idx[run.Idx.Count / 2]])).ToList();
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
                if (kind == RoadKind.Channel)
                {
                    // the Wash stops where a street crosses it (the street goes over at grade: drawn
                    // through the crossing, the concrete lay over the asphalt and the sidewalks)
                    foreach (var (cp, cy) in ClearOfStreets(road, pts, ys))
                    {
                        Ribbon(st, cp, cy, (float)road.Width / 2, colour, false);
                        Ribbon(st, cp, cy.Select(v => v + 0.01f).ToList(), 2.2f, C("#5aa8c8"), false);
                    }
                    continue;
                }
                if (kind == RoadKind.Freeway) Ribbon(st, pts, ys.Select(v => v - 0.002f).ToList(), (float)road.Width / 2 + 1.2f, FreewayEdge, closed);
                Ribbon(st, pts, ys, (float)road.Width / 2, colour, closed);
                // the paint (stopping short of every junction): lane lines on the freeways, the avenues
                // and the boulevards, a yellow centre line on the streets
                bool Clear(Vector2 w) => !NearOtherRoad(ToCounty(new Vector3(w.X, 0, w.Y)), road, 3);
                if (kind == RoadKind.Freeway)
                {
                    Dashes(st, pts, ys, clear: Clear);
                    // the solid edge lines along the shoulders
                    var edge = (float)road.Width / 2 - 0.6f;
                    Dashes(st, pts, ys, new[] { -edge, edge }, C("#efe7d4"), 4, 4.05f, 0.12f, Clear);
                }
                else if (kind is RoadKind.Avenue or RoadKind.Boulevard) Dashes(st, pts, ys, new[] { -(float)road.Width / 4, 0f, (float)road.Width / 4 }, C("#efe7d4"), 12, 4, 0.14f, Clear);
                else if (kind == RoadKind.Street) Dashes(st, pts, ys, new[] { 0f }, C("#e9c35a"), 9, 4, 0.13f, Clear);
            }
        _built!.AddChild(new MeshInstance3D { Name = "Roads", Mesh = st.Commit(), MaterialOverride = RoadMaterial(), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        // cut by the see-through hole over Lou (the cars on the cut part go with it: CountyTraffic)
        var decks = new MeshInstance3D { Name = "Decks", Mesh = deck.Commit(), MaterialOverride = CutMaterial(TwoSided), CastShadow = GeometryInstance3D.ShadowCastingSetting.On };
        decks.SetMeta(Flash.Look.Cutaway.Meta, true);
        _built.AddChild(decks);
    }

    /// <summary>
    /// A channel's polyline (world x, z) in pieces, cut where an at-grade road crosses it: around
    /// each crossing, as far along the channel as the road's carriageway and sidewalks (plus a
    /// metre) reach at that angle. Roads alongside it do not cut it.
    /// </summary>
    private List<(List<Vector2> Pts, List<float> Ys)> ClearOfStreets(Road channel, List<Vector2> pts, List<float> ys)
    {
        var t = Layout!.Terrain;
        if (_crossings is null)
        {
            // the at-grade road segments, in 64 m cells
            _crossings = new();
            foreach (var r in Layout.Roads)
            {
                if (r.Kind is RoadKind.Channel or RoadKind.Freeway) continue;
                for (var i = 0; i < r.Points.Count - 1; i++)
                {
                    if (r.HeightAt(i) - t.Height(r.Points[i]) > 1.5) continue;   // a bridge over it
                    var reach = r.Width / 2 + Roads[r.Kind].Kerb;
                    var box = Box2.Of(new[] { r.Points[i], r.Points[i + 1] });
                    for (var x = (int)Math.Floor(box.MinX / 64); x <= (int)Math.Floor(box.MaxX / 64); x++)
                        for (var z = (int)Math.Floor(box.MinZ / 64); z <= (int)Math.Floor(box.MaxZ / 64); z++)
                        {
                            if (!_crossings.TryGetValue((x, z), out var list)) _crossings[(x, z)] = list = new();
                            list.Add((r.Points[i], r.Points[i + 1], reach));
                        }
                }
            }
        }
        // the channel's arc length at each point, and the stretches to leave out
        var arc = new List<float> { 0 };
        for (var i = 1; i < pts.Count; i++) arc.Add(arc[^1] + pts[i - 1].DistanceTo(pts[i]));
        var cuts = new List<(float From, float To)>();
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var a = ToCounty(new Vector3(pts[i].X, 0, pts[i].Y)); var b = ToCounty(new Vector3(pts[i + 1].X, 0, pts[i + 1].Y));
            var box = Box2.Of(new[] { a, b });
            var seen = new HashSet<(Vec2, Vec2)>();
            for (var x = (int)Math.Floor(box.MinX / 64); x <= (int)Math.Floor(box.MaxX / 64); x++)
                for (var z = (int)Math.Floor(box.MinZ / 64); z <= (int)Math.Floor(box.MaxZ / 64); z++)
                {
                    if (!_crossings.TryGetValue((x, z), out var list)) continue;
                    foreach (var (c, d, reach) in list)
                    {
                        if (!seen.Add((c, d)) || Cross(a, b, c, d) is not { } tt) continue;
                        var u = (b - a).Normalized(); var v = (d - c).Normalized();
                        var sin = Math.Max(0.25, Math.Abs(u.X * v.Z - u.Z * v.X));
                        var cos = Math.Abs(u.Dot(v));
                        var half = (reach + 1) / sin + channel.Width / 2 * cos / sin;
                        var at = arc[i] + (float)(tt * Vec2.Distance(a, b));
                        cuts.Add((at - (float)half, at + (float)half));
                    }
                }
        }
        bool Cut(float sAt) { foreach (var (f, to) in cuts) if (sAt > f && sAt < to) return true; return false; }
        var pieces = new List<(List<Vector2>, List<float>)>();
        List<Vector2>? cur = null; List<float>? cy = null;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = arc[i + 1] - arc[i];
            var n = Math.Max(1, (int)Math.Ceiling(len / 2));
            for (var k = 0; k <= n; k++)
            {
                if (k == n && i < pts.Count - 2) continue;   // (the next segment starts here)
                var f = k / (float)n;
                if (Cut(arc[i] + len * f)) { if (cur is { Count: > 1 }) pieces.Add((cur, cy!)); cur = null; continue; }
                if (cur is null) { cur = new(); cy = new(); }
                cur.Add(pts[i].Lerp(pts[i + 1], f)); cy!.Add(Mathf.Lerp(ys[i], ys[i + 1], f));
            }
        }
        if (cur is { Count: > 1 }) pieces.Add((cur, cy!));
        return pieces;
    }

    /// <summary>Where segment a-b crosses segment c-d, as a fraction along a-b, or null.</summary>
    private static double? Cross(Vec2 a, Vec2 b, Vec2 c, Vec2 d)
    {
        var r = b - a; var q = d - c;
        var den = r.X * q.Z - r.Z * q.X;
        if (Math.Abs(den) < 1e-9) return null;
        var ac = c - a;
        var t = (ac.X * q.Z - ac.Z * q.X) / den;
        var u = (ac.X * r.Z - ac.Z * r.X) / den;
        return t is >= 0 and <= 1 && u is >= 0 and <= 1 ? t : null;
    }

    private Dictionary<(int, int), List<(Vec2 A, Vec2 B, double Reach)>>? _crossings;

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
    private static void Dashes(SurfaceTool st, IReadOnlyList<Vector2> line, IReadOnlyList<float> ys, float[]? offsets = null, Color? colour = null, float every = 15, float dash = 6, float width = 0.18f, Func<Vector2, bool>? clear = null)
    {
        var paint = colour ?? C("#f4ecd8");
        offsets ??= new[] { -5f, 5f };
        double carried = 0;
        for (var i = 0; i < line.Count - 1; i++)
        {
            var a = line[i]; var b = line[i + 1];
            var len = a.DistanceTo(b);
            if (len < 1e-3) continue;
            var dir = (b - a) / len;
            var side = new Vector2(-dir.Y, dir.X);
            for (var s = carried; s < len; s += every)
                foreach (var off in offsets)
                {
                    var e = Mathf.Min(len, (float)s + dash);
                    if (clear is not null && (!clear(a + dir * (float)s + side * off) || !clear(a + dir * e + side * off))) continue;
                    var y0 = Mathf.Lerp(ys[i], ys[i + 1], (float)s / len) + 0.025f; var y1 = Mathf.Lerp(ys[i], ys[i + 1], e / len) + 0.025f;
                    Ribbon(st, new[] { a + dir * (float)s + side * off, a + dir * e + side * off }, new[] { y0, y1 }, width, paint, false);
                }
            carried = (carried - len) % every;
            if (carried < 0) carried += every;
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
            {
                if (l.Id == "ferris_wheel")
                {
                    // not a block: the wheel itself, its axle across the pier
                    var wheel = new MeshInstance3D
                    {
                        Name = "FerrisWheel", Mesh = Flora.FerrisWheel.Value, MaterialOverride = _plants ??= CutMaterial(Solid),
                        Position = ToWorld(l.At, (float)l.Base + 1.95f), Rotation = new Vector3(0, Mathf.Atan2(-(float)l.Along.Z, (float)l.Along.X), 0),   // on the pier's deck
                    };
                    wheel.SetMeta(Flash.Look.Cutaway.Meta, true);
                    _built!.AddChild(wheel);
                    continue;
                }
                // a kit building close up in a detailed district (CountyDetail): the block stands in further off
                var kit = Layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Kit;
                Add(l.At, l.Along, l.W, l.D, l.H, l.Base, l.Colour, kit is not null && InDetail(l.At));
            }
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
            VisibilityRangeEnd = 2000, VisibilityRangeEndMargin = 200, VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Disabled,
        };
        _ranged.Add((inst, 2000));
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
            var def = Layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id);
            if (def?.Built == false) continue;
            // a kit shopfront (Rosa's, Benny's) carries its own sign: its name floats over it only from further off
            var signed = def?.Kit is not null && InDetail(l.At);
            _built!.AddChild(new Label3D
            {
                VisibilityRangeBegin = signed ? 70 : 0,
                Name = $"Label_{l.Id}", Text = l.Name.Get(locale), Position = ToWorld(l.At, (float)(l.Base + l.H) + 4),
                Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, FixedSize = true, PixelSize = 0.0009f, FontSize = 40,
                OutlineSize = 10, Modulate = new Color("#fff4dc"), OutlineModulate = new Color(0.17f, 0.11f, 0.08f, 0.9f),
                Font = Flash.Ui.UiStyle.Nunito(900), NoDepthTest = true, VisibilityRangeEnd = 900, RenderPriority = 10,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        }
    }

    // ---------------------------------------------------------------- near Lou: collision, the shore

    public override void _Process(double delta) { UpdateNightLights(); UpdateHaze(); }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("county physics");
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
    public (Vec2 At, double Height) NearestRoad(Vec2 p, bool streetsOnly = false)
    {
        var best = p; var bestH = 0.0; var bestD = double.MaxValue;
        var t0 = Layout!.Terrain;
        foreach (var r in Layout!.Roads)
            for (var i = 0; i < r.Points.Count - 1; i++)
            {
                // (streets only: no freeway, channel or lane, nothing raised on a deck)
                if (streetsOnly && (r.Kind is RoadKind.Freeway or RoadKind.Channel or RoadKind.Lane || r.HeightAt(i) - t0.Height(r.Points[i]) > 1.5)) continue;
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
