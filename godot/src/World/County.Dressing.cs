using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// What makes the county look lived in from near and far (beyond the detailed districts' kit):
/// trees along the streets (palms on the boulevards and in the beach towns, the odd jacaranda),
/// trees in the parks and behind the houses, air conditioners and water towers on the city's
/// roofs, a soft contact shade round the foot of every building, and street lamps that light up
/// after dark with pools of light on the asphalt. Placed from the layout and hashes of the place,
/// so a street looks the same every time; one MultiMesh per kind per chunk.
/// </summary>
public partial class County
{
    /// <summary>Dressing in the detailed districts: hidden where the kit detail stands (it brings its own).</summary>
    private readonly Dictionary<(int, int), List<GeometryInstance3D>> _detailDressing = new();
    /// <summary>The lamps' glow: shown after dark (and, in the detailed districts, only where the kit's own lamps are not standing).</summary>
    private readonly List<(GeometryInstance3D Glow, (int, int) Key, bool Detail)> _nightLights = new();
    private readonly HashSet<(int, int)> _detailShown = new();
    private bool _nightOn;
    private Dictionary<(int, int), List<Vec2[]>>? _feet;
    private static ShaderMaterial? _palms, _contact, _bulbs, _pools;

    private static readonly HashSet<string> Commercial = new() { "shops", "eastside", "midrise", "towers", "desert_town" };
    private static readonly HashSet<string> Beachy = new() { "beach_town", "resort", "beach_houses" };

    private readonly record struct Dress(string Kind, Transform3D Xf, Color Colour);

    private void BuildDressing()
    {
        var started = Time.GetTicksMsec();
        var layout = Layout!;
        var t = layout.Terrain;
        var items = new Dictionary<((int, int) Key, bool Detail), List<Dress>>();
        void Add(string kind, Vector3 at, Basis basis, Color colour, bool detail)
        {
            var key = (KeyOf(at), detail);
            if (!items.TryGetValue(key, out var list)) items[key] = list = new();
            list.Add(new Dress(kind, new Transform3D(basis, at), colour));
        }
        var keepOut = layout.Def.KeepOut.Where(k => k.Length == 4).Select(k => new Box2(k[0] - 6, k[1] - 6, k[2] + 6, k[3] + 6)).ToList();
        var hoods = layout.Hoods.Select(h => (Poly: new Polygon(h.Polygon), h.Style)).ToList();
        string? StyleAt(Vec2 p) => hoods.FirstOrDefault(h => h.Poly.Contains(p)).Style;
        Color Leaf(double r) => C("#ffffff").Lerp(C("#d8e8b0"), (float)r * 0.6f);

        // along the roads: trees on the sidewalks, lamps
        foreach (var road in layout.Roads)
        {
            if (road.Kind == RoadKind.Channel || road.Points.Count < 2) continue;
            var (_, _, kerb) = Roads[road.Kind];
            var freeway = road.Kind == RoadKind.Freeway;
            var spacing = road.Kind switch { RoadKind.Boulevard => 15.0, RoadKind.Avenue => 14.0, RoadKind.Street => 16.0, _ => 24.0 };
            var lampEvery = freeway ? 48.0 : 36.0;
            var s0 = Rand(Stable(road.Id), 0, 3) * spacing;
            double walked = 0, nextTree = s0, nextLamp = s0 * 0.7;
            var lampSide = 1;
            string? style = null;
            for (var i = 0; i < road.Points.Count - 1; i++)
            {
                var a = road.Points[i]; var b = road.Points[i + 1];
                var len = Vec2.Distance(a, b);
                if (len < 0.01) continue;
                var dir = (b - a) * (1 / len);
                var side = dir.Perp;
                for (; nextTree < walked + len || nextLamp < walked + len;)
                {
                    var tree = nextTree <= nextLamp;
                    var s = tree ? nextTree : nextLamp;
                    var f = (s - walked) / len;
                    var p = Vec2.Lerp(a, b, f);
                    var h = road.HeightAt(i) + (road.HeightAt(i + 1) - road.HeightAt(i)) * f;
                    var raised = h - t.Height(p) > 1.5;
                    if (tree) nextTree += spacing; else nextLamp += lampEvery;
                    if (raised && !freeway) continue;
                    if (keepOut.Any(k => k.Contains(p))) continue;
                    style ??= StyleAt(p);
                    var offset = road.Width / 2 + (kerb > 0 ? kerb * 0.6 : 2.2);
                    if (!tree)
                    {
                        // a lamp on one side and then the other: its post on the sidewalk, the head out over
                        // the road's edge, after dark its glow and a pool of light under it
                        lampSide = -lampSide;
                        var q = p + side * (lampSide * (road.Width / 2 + (kerb > 0 ? kerb * 0.25 : 1)));
                        var y = (float)(freeway ? h : t.Height(q)) + (freeway ? 10f : 6.2f);
                        var detail = InDetail(q);
                        if (!InFoot(q, 0.5))
                        {
                            var toRoad = side * -lampSide;
                            var turn = new Basis(Vector3.Up, Mathf.Atan2(-(float)toRoad.Z, (float)toRoad.X));
                            if (freeway)   // a tall post on the deck's edge
                                Add("post", ToWorld(q - toRoad * 1.4, (float)h), turn * Basis.FromScale(new Vector3(1, 1.6f, 1)), Colors.White with { A = 0.5f }, false);
                            else
                            {
                                var foot = q - toRoad * 1.1;
                                Add("post", ToWorld(foot, (float)t.Height(foot) + (detail ? 0.15f : 0)), turn, Colors.White with { A = 0.5f }, detail);
                            }
                        }
                        Add("bulb", ToWorld(q, y), Basis.Identity, Colors.White, detail);
                        var pool = p + side * (lampSide * road.Width * 0.3);
                        Add("pool", ToWorld(pool, (float)h + 0.09f), Basis.FromScale(new Vector3(14, 1, 14)), Colors.White, detail);
                        continue;
                    }
                    if (freeway || road.Kind == RoadKind.Lane && style is null) continue;   // no trees on the freeways, few up the hill lanes
                    foreach (var sd in new[] { -1, 1 })
                    {
                        var q = p + side * (sd * offset);
                        var r = Rand((long)Math.Round(q.X), (long)Math.Round(q.Z), 11);
                        var commercial = style is not null && Commercial.Contains(style);
                        if (r < (commercial ? 0.4 : 0.14)) continue;
                        if (InFoot(q, 1.2) || NearOtherRoad(q, road, 5)) continue;
                        var palm = road.Kind == RoadKind.Boulevard || style is not null && Beachy.Contains(style) || style == "desert_town";
                        var ground = (float)t.Height(q) + (InDetail(q) ? 0.15f : 0);
                        var turn = new Basis(Vector3.Up, (float)(r * Mathf.Tau));
                        var scale = 0.8f + (float)Rand((long)q.X, (long)q.Z, 12) * 0.45f;
                        var jacaranda = !palm && Rand((long)q.X, (long)q.Z, 13) < 0.09;
                        var tint = jacaranda ? C("#c9a6f2") : Leaf(Rand((long)q.X, (long)q.Z, 14));
                        Add(palm ? "palm" : "tree", ToWorld(q, ground), turn * Basis.FromScale(Vector3.One * (palm ? scale * 1.05f : scale)), tint with { A = 0.5f }, InDetail(q));
                    }
                }
                walked += len;
            }
        }

        // the parks and the cemetery: trees scattered on the grass
        foreach (var area in layout.Areas.Where(a => a.Kind is "park" or "cemetery" or "golf"))
        {
            var box = Box2.Of(area.Polygon);
            var step = area.Kind == "golf" ? 30.0 : 17.0;
            for (var x = box.MinX; x < box.MaxX; x += step)
                for (var z = box.MinZ; z < box.MaxZ; z += step)
                {
                    var jx = (Rand((long)x, (long)z, 21) - 0.5) * step; var jz = (Rand((long)x, (long)z, 22) - 0.5) * step;
                    var q = new Vec2(x + jx, z + jz);
                    if (Rand((long)x, (long)z, 23) < 0.35 || !Geo.Inside(q, area.Polygon) || UnderARoad(q, null) || InFoot(q, 2)) continue;
                    var scale = 0.9f + (float)Rand((long)x, (long)z, 24) * 0.6f;
                    var pine = area.Kind == "cemetery" && Rand((long)x, (long)z, 25) < 0.5;
                    Add(pine ? "pine" : "tree", ToWorld(q, (float)t.Height(q)), new Basis(Vector3.Up, (float)(Rand((long)x, (long)z, 26) * Mathf.Tau)) * Basis.FromScale(Vector3.One * (pine ? scale * 0.7f : scale)), Leaf(Rand((long)x, (long)z, 27)) with { A = 0.5f }, InDetail(q));
                }
        }

        // the open land between the neighbourhoods: scrub, now and then an oak; in the suburbs' open
        // lawns a tree here and there; never in the city, a park or a lot, on the beach or up the
        // wild hills (they have their own)
        var boxes = layout.Areas.Select(a => (Box: Box2.Of(a.Polygon), a.Polygon)).ToList();
        const double cell = 26;
        for (var x = 0.0; x < layout.Def.Width; x += cell)
            for (var z = 0.0; z < layout.Def.Height; z += cell)
            {
                long ix = (long)(x / cell), iz = (long)(z / cell);
                var r = Rand(ix, iz, 51);
                if (r > 0.3) continue;
                var q = new Vec2(x + (Rand(ix, iz, 52) - 0.5) * cell, z + (Rand(ix, iz, 53) - 0.5) * cell);
                if (StyleAt(q) is { } hood)
                {
                    if (r > 0.13 || Commercial.Contains(hood) || UnderARoad(q, null) || InFoot(q, 2.5) || boxes.Any(b => b.Box.Contains(q) && Geo.Inside(q, b.Polygon))) continue;
                    var palmy = Beachy.Contains(hood) && r < 0.05;
                    Add(palmy ? "palm" : "tree", ToWorld(q, (float)t.Height(q)), new Basis(Vector3.Up, (float)(Rand(ix, iz, 54) * Mathf.Tau)) * Basis.FromScale(Vector3.One * (0.9f + (float)Rand(ix, iz, 55) * 0.6f)), Leaf(Rand(ix, iz, 56)) with { A = 0.5f }, InDetail(q));
                    continue;
                }
                if (t.ReliefAt(q) is not null || t.Height(q) > 0.3 || !layout.IsLand(q)) continue;
                if (boxes.Any(b => b.Box.Contains(q) && Geo.Inside(q, b.Polygon)) || UnderARoad(q, null) || InFoot(q, 3)) continue;
                if (!layout.IsLand(q + new Vec2(75, 0)) || !layout.IsLand(q - new Vec2(75, 0)) || !layout.IsLand(q + new Vec2(0, 75)) || !layout.IsLand(q - new Vec2(0, 75))) continue;   // the beach
                var turn = new Basis(Vector3.Up, (float)(Rand(ix, iz, 54) * Mathf.Tau));
                var size = (float)Rand(ix, iz, 55);
                var at = ToWorld(q, (float)t.Height(q) - 0.1f);
                if (r < 0.05)
                    Add("tree", at, turn * Basis.FromScale(new Vector3(1.1f, 0.85f, 1.1f) * (0.8f + size * 0.5f)), C("#cfd6b8").Lerp(C("#e8eccf"), size) with { A = 0.5f }, InDetail(q));
                else
                {
                    var s = 1.4f + 2f * size;
                    Add("shrub", at, turn * Basis.FromScale(new Vector3(s, s * 0.8f, s)), C("#e8dcb0").Lerp(C("#f2fff0"), (float)Rand(ix, iz, 56)) with { A = 0.5f }, InDetail(q));
                }
            }

        // the buildings: a shade round their foot; trees in the back gardens; the city's roofs dressed
        foreach (var bld in layout.Buildings)
        {
            var centre = bld.Centre;
            if (keepOut.Any(k => k.Contains(centre))) continue;
            var angle = Mathf.Atan2(-(float)bld.Along.Z, (float)bld.Along.X);
            var detail = bld.Asset is not null && InDetail(centre);
            Add("contact", ToWorld(centre, (float)bld.Base + 0.04f), new Basis(Vector3.Up, angle) * Basis.FromScale(new Vector3((float)bld.W + 3.2f, 1, (float)bld.D + 3.2f)), Colors.White, false);
            var r = Rand((long)centre.X, (long)centre.Z, 31);
            if (Houses.Contains(bld.Style))
            {
                // a tree or two in the garden behind
                var front = bld.Front == default ? bld.Along.Perp : bld.Front;
                for (var k = 0; k < 2; k++)
                {
                    var rk = k == 0 ? r : Rand((long)centre.X, (long)centre.Z, 35);
                    if (rk > (k == 0 ? 0.8 : 0.45)) continue;
                    var back = centre - front.Normalized() * (bld.D / 2 + 3.5 + k * 5) + bld.Along.Normalized() * ((rk - 0.5) * bld.W * 0.7);
                    if (InFoot(back, 1) || UnderARoad(back, null)) continue;
                    var palm = Beachy.Contains(bld.Style) && rk < 0.3;
                    Add(palm ? "palm" : "tree", ToWorld(back, (float)t.Height(back)), new Basis(Vector3.Up, (float)(rk * 40)) * Basis.FromScale(Vector3.One * (0.85f + (float)rk * 0.6f)), Leaf(rk) with { A = 0.5f }, false);
                }
                continue;
            }
            if (bld.H < 7) continue;
            // the roof: an air conditioner or three, sometimes a water tower
            var roof = (float)(bld.Base + bld.H) - 0.06f;
            var u = bld.Along.Normalized(); var v = u.Perp;
            var units = 1 + (int)(r * 3);
            for (var k = 0; k < units; k++)
            {
                var ra = Rand((long)centre.X + k * 7, (long)centre.Z, 32); var rb = Rand((long)centre.X, (long)centre.Z + k * 7, 33);
                var at = centre + u * ((ra - 0.5) * (bld.W - 3)) + v * ((rb - 0.5) * (bld.D - 3));
                Add("aircon", ToWorld(at, roof), new Basis(Vector3.Up, angle + (k % 2) * Mathf.Pi / 2), Colors.White with { A = 0.5f }, detail);
            }
            if (bld.Style is "eastside" or "midrise" or "shops" && Rand((long)centre.X, (long)centre.Z, 34) < 0.22 && bld.W > 8 && bld.D > 8)
            {
                var at = centre + u * (bld.W * 0.22) - v * (bld.D * 0.18);
                Add("tower", ToWorld(at, roof), new Basis(Vector3.Up, angle), Colors.White with { A = 0.5f }, detail);
            }
        }
        foreach (var l in layout.Landmarks)
        {
            if (layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Built == false) continue;
            var angle = Mathf.Atan2(-(float)l.Along.Z, (float)l.Along.X);
            Add("contact", ToWorld(l.At, (float)l.Base + 0.04f), new Basis(Vector3.Up, angle) * Basis.FromScale(new Vector3((float)l.W + 4, 1, (float)l.D + 4)), Colors.White, false);
        }

        // the beach: umbrellas over towels in clusters (busy stretches and quiet ones), and a
        // lifeguard's hut every quarter kilometre, its ramp toward the sea
        var shore = Geo.CatmullRom(layout.Def.Coast, 12, false);
        var docks = layout.Areas.Where(a => a.Kind is "port" or "harbour").Select(a => a.Polygon).ToList();
        bool Sand(Vec2 q) => layout.IsLand(q) && t.Height(q) < 1.2 && !UnderARoad(q, null) && !InFoot(q, 1.5)
            && !docks.Any(d => Geo.Inside(q, d)) && !keepOut.Any(k => k.Contains(q));
        double along = 0, nextHut = 120;
        for (var i = 0; i < shore.Count - 1; i++)
        {
            Vec2 a = shore[i], b = shore[i + 1];
            var len = Vec2.Distance(a, b);
            if (len < 0.01) continue;
            var n = ((b - a) * (1 / len)).Perp;
            var mid = Vec2.Lerp(a, b, 0.5);
            if (!layout.IsLand(mid + n * 10)) n = n * -1;   // up the beach
            var busy = 0.5 + 0.5 * Math.Sin(along / 170 + 1.3);
            for (var k = 0; k < 3; k++)
            {
                var r = Rand((long)Math.Round(mid.X * 3) + k, (long)Math.Round(mid.Z), 41);
                if (r > busy * 0.9) continue;
                var q = Vec2.Lerp(a, b, Rand((long)mid.X, (long)mid.Z + k, 42)) + n * (10 + 30 * Rand((long)mid.X + k, (long)mid.Z, 43));
                if (!Sand(q)) continue;
                var v = (int)(Rand((long)q.X, (long)q.Z, 44) * 3) % 3;
                Add($"umbrella{v}", ToWorld(q, (float)t.Height(q) - 0.05f), new Basis(Vector3.Up, (float)(r * 97)), Colors.White with { A = 0.5f }, false);
            }
            if (along >= nextHut)
            {
                nextHut += 260;
                var q = mid + n * 22;
                var sea = n * -1;
                if (Sand(q)) Add("hut", ToWorld(q, (float)t.Height(q) - 0.05f), new Basis(Vector3.Up, Mathf.Atan2((float)sea.X, (float)sea.Z)), Colors.White with { A = 0.5f }, false);
            }
            along += len;
        }

        // one MultiMesh per kind per chunk
        var meshes = new Dictionary<string, (Mesh Mesh, Material Material, bool Shadow, float Range, bool Colours)>
        {
            ["tree"] = (Flora.Tree.Value, _plants ??= CutMaterial(Solid), true, 2400, true),
            ["palm"] = (Flora.Palm.Value, _palms ??= CutMaterial(TwoSided), true, 2400, true),
            ["pine"] = (Flora.Pine.Value, _plants ??= CutMaterial(Solid), true, 1700, true),
            ["shrub"] = (Flora.Shrub.Value, _plants ??= CutMaterial(Solid), true, 1800, true),
            ["post"] = (Flora.LampPost.Value, _plants ??= CutMaterial(Solid), true, 900, true),
            ["aircon"] = (Flora.AirCon.Value, _plants ??= CutMaterial(Solid), true, 800, true),
            ["tower"] = (Flora.WaterTower.Value, _plants ??= CutMaterial(Solid), true, 1200, true),
            ["umbrella0"] = (Flora.Umbrella[0].Value, _plants ??= CutMaterial(Solid), true, 900, true),
            ["umbrella1"] = (Flora.Umbrella[1].Value, _plants ??= CutMaterial(Solid), true, 900, true),
            ["umbrella2"] = (Flora.Umbrella[2].Value, _plants ??= CutMaterial(Solid), true, 900, true),
            ["hut"] = (Flora.Hut.Value, _plants ??= CutMaterial(Solid), true, 1500, true),
            ["contact"] = (new PlaneMesh { Size = Vector2.One }, _contact ??= new ShaderMaterial { Shader = GD.Load<Shader>("res://assets/shaders/contact.gdshader") }, false, 1100, false),
            ["bulb"] = (new QuadMesh { Size = new Vector2(1.3f, 1.3f) }, _bulbs ??= Glow(true, 2.4f), false, 4000, false),
            ["pool"] = (new PlaneMesh { Size = Vector2.One }, _pools ??= Glow(false, 0.35f), false, 700, false),
        };
        var count = 0;
        foreach (var ((key, detail), list) in items)
            foreach (var group in list.GroupBy(d => d.Kind))
            {
                var (mesh, material, shadow, range, colours) = meshes[group.Key];
                var arr = group.ToList();
                var o = new Vector3(key.Item1 * Chunk, 0, key.Item2 * Chunk);
                var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = colours, Mesh = mesh, InstanceCount = arr.Count };
                for (var k = 0; k < arr.Count; k++)
                {
                    mm.SetInstanceTransform(k, arr[k].Xf with { Origin = arr[k].Xf.Origin - o });
                    if (colours) mm.SetInstanceColor(k, arr[k].Colour);
                }
                var inst = new MultiMeshInstance3D
                {
                    Name = $"{group.Key}_{key.Item1}_{key.Item2}", Multimesh = mm, Position = o, MaterialOverride = material, VisibilityRangeEnd = range,
                    CastShadow = shadow ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
                };
                if (group.Key is "tree" or "palm" or "pine" or "shrub" or "aircon" or "tower") inst.SetMeta(Flash.Look.Cutaway.Meta, true);
                _built!.AddChild(inst);
                if (group.Key is "bulb" or "pool") { _nightLights.Add((inst, key, detail)); inst.Visible = false; }
                else if (detail)
                {
                    if (!_detailDressing.TryGetValue(key, out var dl)) _detailDressing[key] = dl = new();
                    dl.Add(inst);
                }
                count += arr.Count;
            }
        GD.Print($"county dressing: {count} pieces in {Time.GetTicksMsec() - started} ms");
    }

    /// <summary>A string's hash that is the same in every run (string.GetHashCode is not).</summary>
    private static long Stable(string s)
    {
        ulong h = 1469598103934665603UL;
        foreach (var ch in s) { h ^= ch; h *= 1099511628211UL; }
        return (long)(h >> 1);
    }

    private static ShaderMaterial Glow(bool billboard, float intensity)
    {
        var m = new ShaderMaterial { Shader = GD.Load<Shader>("res://assets/shaders/lamp_glow.gdshader") };
        m.SetShaderParameter("billboard", billboard);
        m.SetShaderParameter("intensity", intensity);
        return m;
    }

    /// <summary>Inside (or within <paramref name="margin"/> m of) a building's or landmark's footprint.</summary>
    private bool InFoot(Vec2 p, double margin)
    {
        if (_feet is null)
        {
            _feet = new();
            void Put(Vec2[] corners)
            {
                var b = Box2.Of(corners);
                for (var x = (int)Math.Floor(b.MinX / 32); x <= (int)Math.Floor(b.MaxX / 32); x++)
                    for (var z = (int)Math.Floor(b.MinZ / 32); z <= (int)Math.Floor(b.MaxZ / 32); z++)
                    {
                        if (!_feet.TryGetValue((x, z), out var l)) _feet[(x, z)] = l = new();
                        l.Add(corners);
                    }
            }
            foreach (var b in Layout!.Buildings) Put(b.Corners);
            foreach (var l in Layout.Landmarks) Put(l.Corners);
        }
        if (!_feet.TryGetValue(((int)Math.Floor(p.X / 32), (int)Math.Floor(p.Z / 32)), out var list)) return false;
        foreach (var c in list)
        {
            if (Geo.Inside(p, c)) return true;
            for (var i = 0; i < c.Length; i++)
                if (Geo.DistanceToSegment(p, c[i], c[(i + 1) % c.Length]) < margin) return true;
        }
        return false;
    }

    /// <summary>The lamps light up as the windows do.</summary>
    private void UpdateNightLights()
    {
        // on as the sun goes down (not in the golden hour: its light is the sun's)
        var on = Flash.Look.TimeOfDay.LampsOn > 0.45f;
        if (on == _nightOn) return;
        _nightOn = on;
        foreach (var (glow, key, detail) in _nightLights)
            if (IsInstanceValid(glow)) glow.Visible = on && !(detail && _detailShown.Contains(key));
    }

    /// <summary>The kit detail stands (or no longer stands) in a chunk: its own lamps take over from the glow there.</summary>
    private void NightLightsForDetail((int, int) key, bool shown)
    {
        if (shown) _detailShown.Add(key); else _detailShown.Remove(key);
        foreach (var (glow, k, detail) in _nightLights)
            if (detail && k == key && IsInstanceValid(glow)) glow.Visible = _nightOn && !shown;
    }
}
