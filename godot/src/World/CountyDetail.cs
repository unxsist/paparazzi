using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// The detailed districts (Starlight and Eastside, docs/PLAN.md county step 3) close up. Their
/// streets are built once, for real: asphalt with lane lines, raised sidewalks with kerbs (Lou steps
/// up them), crosswalks at the junctions, Sunset's planted median. Near Lou the kit buildings, the
/// street furniture and the parked cars stream in chunk by chunk as batched MultiMeshes (KitBatch),
/// and the chunk's blockout blocks hide; further off the blocks stand in. Placement is fixed by the
/// layout and hashes of the place, so a street looks the same every time you come back.
/// </summary>
public partial class CountyDetail : Node3D
{
    public County County { get; init; } = null!;

    /// <summary>Chunks whose nearest point is this close to Lou are detailed; they go again past <see cref="Far"/>.</summary>
    private const float Near = 190, Far = 280;
    private const float Kerb = 0.15f;

    private readonly record struct Item(string Asset, Transform3D Xf);
    private readonly Dictionary<(int, int), List<Item>> _items = new();
    private readonly Dictionary<(int, int), Node3D> _loaded = new();
    private double _checkIn;

    private static readonly string[] Cars = { "car_sedan", "car_taxi", "car_suv", "car_convertible", "van_delivery" };

    public override void _Ready()
    {
        var started = Time.GetTicksMsec();
        var layout = County.Layout!;
        foreach (var b in layout.Buildings)
            if (b.Asset is not null && County.InDetail(b.Centre))
                Put(b.Asset, County.ToWorld(b.Centre, (float)b.Base), b.Front);
        BuildStreets(layout);
        // every model merged now, on the title screen, not the first time Lou rides past one
        foreach (var asset in _items.Values.SelectMany(l => l).Select(i => i.Asset).Distinct().ToList()) KitBatch.Parts(asset);
        GD.Print($"county detail: {_items.Values.Sum(l => l.Count)} pieces in {_items.Count} chunks, streets in {Time.GetTicksMsec() - started} ms");
    }

    /// <summary>
    /// Detail streams in cells of the county's chunk size: one MultiMesh per model per cell. (Bigger
    /// cells were fewer MultiMeshes but more draws: a cell that wide reaches into every shadow split.)
    /// </summary>
    private const float Cell = County.ChunkSize;
    private static (int, int) CellOf(Vector3 w) => ((int)Mathf.Floor(w.X / Cell), (int)Mathf.Floor(w.Z / Cell));
    private static IEnumerable<(int, int)> ChunksOf((int, int) cell) { yield return cell; }

    /// <summary>Small street furniture: no shadow (dozens of draws in every shadow pass for a few dark pixels).</summary>
    private static readonly HashSet<string> Small = new() { "trash_can_metal", "fire_hydrant", "newspaper_box", "parking_meter", "bollard", "mailbox", "street_sign", "bike_rack" };

    private void Put(string asset, Vector3 at, Vec2 front)
    {
        var f = front == default ? new Vec2(0, -1) : front;
        var basis = new Basis(Vector3.Up, Mathf.Atan2(-(float)f.X, -(float)f.Z));
        var key = CellOf(at);
        if (!_items.TryGetValue(key, out var list)) _items[key] = list = new();
        list.Add(new Item(asset, new Transform3D(basis, at)));
    }

    // ---------------------------------------------------------------- streaming

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("detail stream");
        var lou = Flash.Player.Player.Instance;
        if (lou is null) return;
        _checkIn -= delta;
        if (_checkIn <= 0)
        {
            _checkIn = 0.25;
            var at = County.Focus ?? lou.GlobalPosition;
            foreach (var key in _loaded.Keys.Where(k => Distance(k, at) > Far).ToList())
            {
                _loaded[key].QueueFree();
                _loaded.Remove(key);
                foreach (var chunk in ChunksOf(key)) County.SetDetailShown(chunk, false);
            }
            // the nearest wanted chunk first, one a frame (a chunk is a few dozen MultiMeshes)
            _pending = _items.Keys.Where(k => !_loaded.ContainsKey(k) && Distance(k, at) < Near).OrderBy(k => Distance(k, at)).ToList();
        }
        if (_pending.Count > 0)
        {
            var key = _pending[0];
            _pending.RemoveAt(0);
            if (!_loaded.ContainsKey(key)) Load(key);
        }
    }

    private List<(int, int)> _pending = new();

    /// <summary>From a point to the nearest point of a cell, on the ground.</summary>
    private static float Distance((int, int) key, Vector3 at)
    {
        var s = Cell;
        var x = Mathf.Clamp(at.X, key.Item1 * s, (key.Item1 + 1) * s);
        var z = Mathf.Clamp(at.Z, key.Item2 * s, (key.Item2 + 1) * s);
        return new Vector2(at.X - x, at.Z - z).Length();
    }

    /// <summary>Loads everything at once (harness captures).</summary>
    public void LoadAllNear(Vector3 at)
    {
        foreach (var key in _items.Keys.Where(k => !_loaded.ContainsKey(k) && Distance(k, at) < Near)) Load(key);
    }

    private void Load((int, int) key)
    {
        using var timer = Flash.App.Perf.Time("detail cell");
        var node = new Node3D { Name = $"Cell_{key.Item1}_{key.Item2}" };
        var o = new Vector3(key.Item1 * Cell, 0, key.Item2 * Cell);
        node.Position = o;
        foreach (var group in _items[key].GroupBy(i => i.Asset))
        {
            var parts = KitBatch.Parts(group.Key);
            if (parts is null) continue;
            var list = group.ToList();
            foreach (var part in parts)
            {
                var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = part.Mesh, InstanceCount = list.Count };
                for (var i = 0; i < list.Count; i++)
                    mm.SetInstanceTransform(i, new Transform3D(list[i].Xf.Basis, list[i].Xf.Origin - o) * part.Local);
                var inst = new MultiMeshInstance3D { Name = group.Key, Multimesh = mm, Layers = County.Layer };
                if (Small.Contains(group.Key)) inst.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                inst.SetMeta(Flash.Look.Cutaway.Meta, true);
                node.AddChild(inst);
            }
        }
        AddChild(node);
        _loaded[key] = node;
        foreach (var chunk in ChunksOf(key)) County.SetDetailShown(chunk, true);
    }

    // ---------------------------------------------------------------- streets

    private static Color C(string html) => Color.FromHtml(html);
    private readonly Dictionary<((int, int) Key, string Material), SurfaceTool> _tools = new();
    private readonly Dictionary<string, Material> _materials = new();

    private SurfaceTool Tool((int, int) key, string material)
    {
        if (_tools.TryGetValue((key, material), out var st)) return st;
        st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        return _tools[(key, material)] = st;
    }

    private void Tri(string material, Vector3 a, Vector3 b, Vector3 c, Vector3 normal, List<Vector3>? collide = null)
    {
        var st = Tool(CellOf((a + b + c) / 3), material);
        foreach (var v in new[] { a, b, c }) { st.SetNormal(normal); st.SetUV(new Vector2(v.X, v.Z) / 4); st.AddVertex(v); }
        collide?.AddRange(new[] { a, b, c });
    }

    private void Quad(string material, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, List<Vector3>? collide = null)
    {
        Tri(material, a, b, c, normal, collide);
        Tri(material, a, c, d, normal, collide);
    }

    /// <summary>A run of a road inside a detailed district, at grade.</summary>
    private readonly record struct Run(Road Road, List<int> Idx);

    private List<Run> DetailRuns(CountyLayout layout)
    {
        var runs = new List<Run>();
        foreach (var road in layout.Roads.Where(r => r.Kind is not (RoadKind.Freeway or RoadKind.Channel)))
        {
            var cur = new List<int>();
            for (var i = 0; i < road.Points.Count; i++)
            {
                var p = road.Points[i];
                var ok = County.InDetail(p) && road.HeightAt(i) - layout.Terrain.Height(p) < 1.5;
                if (ok) cur.Add(i);
                else { if (cur.Count > 0) { cur.Add(i); if (cur.Count > 1) runs.Add(new Run(road, cur)); } cur = new List<int>(); if (i + 1 < road.Points.Count && County.InDetail(road.Points[i + 1])) cur.Add(i); }
            }
            if (cur.Count > 1) runs.Add(new Run(road, cur));
        }
        return runs;
    }

    /// <summary>Offsets of a polyline at a distance either side (mitred), at the given heights.</summary>
    private static (Vector3[] Left, Vector3[] Right) Offsets(IReadOnlyList<Vector2> p, IReadOnlyList<float> y, float d)
    {
        var n = p.Count;
        var l = new Vector3[n]; var r = new Vector3[n];
        for (var i = 0; i < n; i++)
        {
            var din = (p[i] - p[Math.Max(0, i - 1)]).Normalized(); var dout = (p[Math.Min(n - 1, i + 1)] - p[i]).Normalized();
            if (din == Vector2.Zero) din = dout;
            if (dout == Vector2.Zero) dout = din;
            var t = (din + dout).Normalized();
            if (t == Vector2.Zero) t = dout;
            var normal = new Vector2(-t.Y, t.X);
            var m = d / Mathf.Max(0.45f, t.Dot(dout));
            var a = p[i] + normal * m; var b = p[i] - normal * m;
            l[i] = new Vector3(a.X, y[i], a.Y); r[i] = new Vector3(b.X, y[i], b.Y);
        }
        return (l, r);
    }

    private static readonly Dictionary<RoadKind, float> SidewalkWidth = new() { [RoadKind.Lane] = 1.5f, [RoadKind.Street] = 3f, [RoadKind.Avenue] = 4f, [RoadKind.Boulevard] = 6f };

    private void BuildStreets(CountyLayout layout)
    {
        _materials["asphalt"] = Surfaces.Plain("asphalt", C("#5f5853"));
        _materials["sidewalk"] = Surfaces.Plain("concrete", C("#d8ccb4"));
        _materials["kerb"] = Surfaces.Plain("concrete", C("#bdb3a2"));
        _materials["paint"] = Surfaces.Plain("paint", C("#f2efe6"));
        _materials["median"] = Surfaces.Plain("soil", C("#6f5a45"));
        var collide = new List<Vector3>();
        var runs = DetailRuns(layout);
        foreach (var run in runs)
        {
            var road = run.Road;
            var pts = run.Idx.Select(i => new Vector2((float)(road.Points[i].X - layout.Def.Origin.X), (float)(road.Points[i].Z - layout.Def.Origin.Z))).ToList();
            var ys = run.Idx.Select(i => (float)road.HeightAt(i)).ToList();
            var half = (float)road.Width / 2;
            var walk = SidewalkWidth.GetValueOrDefault(road.Kind, 2.5f);
            var (rl, rr) = Offsets(pts, ys.Select(v => v + 0.02f).ToList(), half);
            var (kl, kr) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), half);
            var (ol, or) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), half + walk);
            for (var i = 0; i < pts.Count - 1; i++)
            {
                Quad("asphalt", rl[i], rr[i], rr[i + 1], rl[i + 1], Vector3.Up);
                // sidewalks, their tops and kerbs collide (Lou steps up them)
                Quad("sidewalk", kl[i], ol[i], ol[i + 1], kl[i + 1], Vector3.Up, collide);
                Quad("sidewalk", kr[i], or[i], or[i + 1], kr[i + 1], Vector3.Up, collide);
                Quad("kerb", rl[i], rl[i + 1], kl[i + 1], kl[i], Vector3.Up, collide);
                Quad("kerb", rr[i], rr[i + 1], kr[i + 1], kr[i], Vector3.Up, collide);
                var down = new Vector3(0, -Kerb - 0.06f, 0);
                Quad("kerb", ol[i], ol[i + 1], ol[i + 1] + down, ol[i] + down, Vector3.Up);
                Quad("kerb", or[i], or[i + 1], or[i + 1] + down, or[i] + down, Vector3.Up);
            }
            if (road.Kind == RoadKind.Boulevard) Median(road, run, pts, ys, collide);
            else if (road.Kind is RoadKind.Street or RoadKind.Avenue) CentreLine(pts, ys);
            Furniture(layout, road, run, pts, ys, half, walk);
        }
        Crosswalks(layout, runs);
        foreach (var lot in layout.Areas.Where(a => a.Kind == "parking" && County.InDetail(a.Polygon[0]))) ParkingLot(layout, lot);
        foreach (var ((key, material), st) in _tools)
        {
            st.GenerateTangents();
            AddChild(new MeshInstance3D
            {
                Name = $"Street_{material}_{key.Item1}_{key.Item2}", Mesh = st.Commit(), MaterialOverride = _materials[material],
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, VisibilityRangeEnd = 900, Layers = County.Layer,
            });
        }
        _tools.Clear();
        foreach (var g in collide.Select((v, i) => (v, i)).GroupBy(x => County.KeyOf(collide[x.i - x.i % 3])))
            County.AddSurfaces(g.Key, g.Select(x => x.v));
    }

    /// <summary>A dashed white line down the middle: 3 m painted, 6 m gap.</summary>
    private void CentreLine(List<Vector2> pts, List<float> ys)
    {
        double carried = 0;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var a = pts[i]; var b = pts[i + 1];
            var len = a.DistanceTo(b);
            if (len < 1e-3) continue;
            var dir = (b - a) / len; var side = new Vector2(-dir.Y, dir.X) * 0.08f;
            for (var s = carried; s < len; s += 9)
            {
                var e = Mathf.Min(len, (float)s + 3);
                var p0 = a + dir * (float)s; var p1 = a + dir * e;
                var y0 = Mathf.Lerp(ys[i], ys[i + 1], (float)s / len) + 0.035f; var y1 = Mathf.Lerp(ys[i], ys[i + 1], e / len) + 0.035f;
                Quad("paint", new Vector3(p0.X + side.X, y0, p0.Y + side.Y), new Vector3(p0.X - side.X, y0, p0.Y - side.Y),
                    new Vector3(p1.X - side.X, y1, p1.Y - side.Y), new Vector3(p1.X + side.X, y1, p1.Y + side.Y), Vector3.Up);
            }
            carried = (carried - len) % 9;
            if (carried < 0) carried += 9;
        }
    }

    /// <summary>Sunset's planted median: a raised strip of soil down the middle with palms.</summary>
    private void Median(Road road, Run run, List<Vector2> pts, List<float> ys, List<Vector3> collide)
    {
        var (ml, mr) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), 2);
        var (bl, br) = Offsets(pts, ys.Select(v => v + 0.02f).ToList(), 2);
        for (var i = 0; i < pts.Count - 1; i++)
        {
            Quad("median", ml[i], mr[i], mr[i + 1], ml[i + 1], Vector3.Up, collide);
            Quad("kerb", bl[i], bl[i + 1], ml[i + 1], ml[i], Vector3.Up, collide);
            Quad("kerb", br[i], br[i + 1], mr[i + 1], mr[i], Vector3.Up, collide);
        }
    }

    /// <summary>Zebra stripes across a road either side of where a detailed road crosses it.</summary>
    private void Crosswalks(CountyLayout layout, List<Run> runs)
    {
        var origin = layout.Def.Origin;
        foreach (var run in runs)
        {
            var road = run.Road;
            if (road.Kind == RoadKind.Lane) continue;
            for (var k = 0; k < run.Idx.Count - 1; k++)
            {
                var a = road.Points[run.Idx[k]]; var b = road.Points[run.Idx[k + 1]];
                foreach (var other in runs)
                {
                    if (other.Road.Id == road.Id || other.Road.Kind == RoadKind.Lane) continue;
                    for (var j = 0; j < other.Idx.Count - 1; j++)
                    {
                        var c = other.Road.Points[other.Idx[j]]; var d = other.Road.Points[other.Idx[j + 1]];
                        if (Cross(a, b, c, d) is not { } t) continue;
                        var at = Vec2.Lerp(a, b, t);
                        var dir = (b - a).Normalized();
                        var y = (float)(road.HeightAt(run.Idx[k]) + (road.HeightAt(run.Idx[k + 1]) - road.HeightAt(run.Idx[k])) * t) + 0.04f;
                        var back = other.Road.Width / 2 + SidewalkWidth.GetValueOrDefault(other.Road.Kind, 2.5f) + 1.2;
                        foreach (var sign in new[] { -1.0, 1.0 })
                        {
                            var centre = at + dir * (sign * (back + 1.6));
                            if (!County.InDetail(centre)) continue;
                            // bars along the road, across its width
                            var across = dir.Perp;
                            for (var o = -road.Width / 2 + 0.8; o < road.Width / 2 - 0.4; o += 1.3)
                            {
                                var m = centre + across * o;
                                var p0 = m - dir * 1.4 - across * 0.3; var p1 = m + dir * 1.4 - across * 0.3;
                                var p2 = m + dir * 1.4 + across * 0.3; var p3 = m - dir * 1.4 + across * 0.3;
                                Vector3 V(Vec2 p) => new((float)(p.X - origin.X), y, (float)(p.Z - origin.Z));
                                Quad("paint", V(p0), V(p1), V(p2), V(p3), Vector3.Up);
                            }
                        }
                    }
                }
            }
        }
    }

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

    /// <summary>Stalls painted along the lot's long sides and down its middle, about six in ten with a car.</summary>
    private void ParkingLot(CountyLayout layout, Area lot)
    {
        var o = layout.Def.Origin;
        Vec2 a = lot.Polygon[0], b = lot.Polygon[1], d = lot.Polygon[3];
        var along = b - a; var across = d - a;
        if (along.Length < across.Length) (along, across) = (across, along);
        var u = along.Normalized(); var v = across.Normalized();
        double lenU = along.Length, lenV = across.Length;
        var y = (float)layout.Terrain.Height(a) + 0.03f;
        Vector3 W(Vec2 p, float lift = 0) => new((float)(p.X - o.X), y + lift, (float)(p.Z - o.Z));
        var rows = new List<(double V, int Facing)> { (2.8, 1), (lenV - 2.8, -1) };
        if (lenV > 34) { rows.Add((lenV / 2 - 2.8, -1)); rows.Add((lenV / 2 + 2.8, 1)); }
        var start = lot.Polygon.Count > 0 ? (long)(a.X * 7 + a.Z * 13) : 0;
        foreach (var (rv, facing) in rows)
            for (double x = 1.5; x + 2.6 < lenU - 1.5; x += 2.7)
            {
                var c = a + u * (x + 1.35) + v * rv;
                // the stall's lines
                foreach (var side in new[] { -1.35, 1.35 })
                {
                    var p0 = c + u * side - v * (2.7 * facing); var p1 = c + u * side + v * (2.7 * facing);
                    var w2 = u * 0.06;
                    Quad("paint", W(p0 - w2, 0.005f), W(p1 - w2, 0.005f), W(p1 + w2, 0.005f), W(p0 + w2, 0.005f), Vector3.Up);
                }
                var cell = (long)(x / 2.7);
                if (Rand(start, cell, (int)(rv * 10)) < 0.6)
                    Put(Cars[(int)(Rand(start, cell, 99 + (int)rv) * Cars.Length) % Cars.Length], W(c), v * (-facing));
            }
    }

    // ---------------------------------------------------------------- street furniture and parked cars

    private static double Rand(long x, long z, int salt)
    {
        unchecked
        {
            var h = (ulong)x * 0x9E3779B97F4A7C15UL ^ (ulong)z * 0xC2B2AE3D27D4EB4FUL ^ (ulong)salt * 0x165667B19E3779F9UL;
            h ^= h >> 31; h *= 0xBF58476D1CE4E5B9UL; h ^= h >> 27; h *= 0x94D049BB133111EBUL; h ^= h >> 31;
            return (h >> 11) * (1.0 / (1UL << 53));
        }
    }

    /// <summary>
    /// Along a detailed street, by its kind: palms, jacarandas and lamps on the sidewalks, bins,
    /// hydrants and news boxes, parked cars at the kerb; none at the junctions or over the hand-built street.
    /// </summary>
    private void Furniture(CountyLayout layout, Road road, Run run, List<Vector2> pts, List<float> ys, float half, float walk)
    {
        var keepOut = layout.Def.KeepOut.Select(k => new Box2(k[0] - 8, k[1] - 8, k[2] + 8, k[3] + 8)).ToList();
        // spacings in 2 m cells: trees, lamps, parked cars (0: none)
        var (trees, treeEvery, lampEvery, carEvery) = road.Kind switch
        {
            RoadKind.Boulevard => (new[] { "palm_medium" }, 12, 16, 0),
            RoadKind.Avenue => (new[] { "jacaranda", "palm_medium" }, 11, 15, 4),
            RoadKind.Street => (new[] { "jacaranda", "palm_medium" }, 13, 17, 3),
            _ => (Array.Empty<string>(), 0, 20, 0),
        };
        var idHash = road.Id.Aggregate(17L, (h, ch) => h * 31 + ch);
        double s = 0;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = pts[i].DistanceTo(pts[i + 1]);
            if (len < 1e-3) continue;
            var dir = (pts[i + 1] - pts[i]) / len;
            var normal = new Vector2(-dir.Y, dir.X);
            for (var step = Math.Ceiling(s / 2) * 2 - s; step < len; step += 2)
            {
                var cell = (long)Math.Round((s + step) / 2);   // which 2 m cell along the run
                var p2 = pts[i] + dir * (float)step;
                var y = Mathf.Lerp(ys[i], ys[i + 1], (float)step / len);
                var county = new Vec2(p2.X + layout.Def.Origin.X, p2.Y + layout.Def.Origin.Z);
                if (keepOut.Any(k => k.Contains(county))) continue;
                if (road.Kind == RoadKind.Boulevard && cell % 8 == 0 && !County.NearOtherRoad(county, road, 4))
                    Put(Rand(idHash, cell, 1) < 0.5 ? "palm_tall" : "palm_skinny", new Vector3(p2.X, y + Kerb, p2.Y), new Vec2(dir.X, dir.Y));   // the median
                foreach (var side in new[] { -1, 1 })
                {
                    var off = normal * side;
                    Vec2 C2(float d) => new(p2.X + off.X * d + layout.Def.Origin.X, p2.Y + off.Y * d + layout.Def.Origin.Z);
                    Vector3 W(float d, float lift) => new(p2.X + off.X * d, y + lift, p2.Y + off.Y * d);
                    var facing = new Vec2(-off.X, -off.Y);   // toward the road
                    var walkSpot = half + walk * 0.25f;
                    bool Every(int n, int shift) => n > 0 && (cell + (side > 0 ? shift : 0)) % n == 0;
                    if (County.NearOtherRoad(C2(walkSpot), road, 6)) continue;
                    if (trees.Length > 0 && Every(treeEvery, treeEvery / 2))
                        Put(trees[(int)(Rand(idHash, cell, 2 + side) * trees.Length) % trees.Length], W(walkSpot, Kerb), facing);
                    else if (Every(lampEvery, lampEvery / 2))
                        Put("lamp_ornate", W(half + 0.6f, Kerb), facing);
                    else if (Every(23, 11) && Rand(idHash, cell, 5 + side) < 0.6)
                        Put(Rand(idHash, cell, 7) < 0.6 ? "trash_can_metal" : "newspaper_box", W(half + 1.0f, Kerb), facing);
                    else if (road.Kind == RoadKind.Street && Every(35, 17))
                        Put("fire_hydrant", W(half + 0.5f, Kerb), facing);
                    // parked cars along the kerb, pointing the way the traffic goes on that side
                    if (carEvery > 0 && Every(carEvery, 1) && Rand(idHash, cell, 11 + side) < 0.45 && !County.NearOtherRoad(C2(half - 1.3f), road, 9))
                        Put(Cars[(int)(Rand(idHash, cell, 13 + side) * Cars.Length) % Cars.Length], W(half - 1.25f, 0.02f), new Vec2(dir.X * side, dir.Y * side));
                }
            }
            s += len;
        }
    }
}
