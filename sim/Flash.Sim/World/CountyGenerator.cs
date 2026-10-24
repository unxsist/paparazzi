using Flash.Sim.Core;

namespace Flash.Sim.World;

/// <summary>A road as generated: a dense polyline with its width, and its height at each point once graded (<see cref="Terrain"/>).</summary>
public sealed record Road(string Id, RoadKind Kind, double Width, IReadOnlyList<Vec2> Points, bool Closed, IReadOnlyList<double>? Heights = null)
{
    /// <summary>The road's height at point i (0 before grading).</summary>
    public double HeightAt(int i) => Heights is { } h ? h[i] : 0;
}

/// <summary>A building's footprint: centre, frontage w along <see cref="Along"/>, depth d, height h above its base (the lowest ground under it).</summary>
/// <param name="Asset">The kit building it is (detailed hoods), or null for a plain block.</param>
/// <param name="Front">Which way its front faces (toward its street); zero when it has none.</param>
public sealed record Building(Vec2 Centre, Vec2 Along, double W, double D, double H, string Style, string Colour, string Area, double Base = 0, string? Asset = null, Vec2 Front = default)
{
    public Vec2[] Corners => Geo.Rect(Centre, Along, W, D);
}

/// <param name="Level">The water's (or a pool's) surface height; 0 in the flat city.</param>
public sealed record Area(string Kind, string? Id, IReadOnlyList<Vec2> Polygon, double Level = 0);

public sealed record Hood(string Id, Content.LocText Name, string Style, IReadOnlyList<Vec2> Polygon);

public sealed record Landmark(string Id, Content.LocText Name, Vec2 At, double W, double D, double H, double RotationDeg, string Colour, double Base = 0)
{
    public Vec2 Along => new(Math.Cos(RotationDeg * Math.PI / 180), Math.Sin(RotationDeg * Math.PI / 180));
    public Vec2[] Corners => Geo.Rect(At, Along, W, D);
}

/// <summary>A mission place role and where this playthrough put it.</summary>
public sealed record Place(string Role, Vec2 At, string? Landmark);

/// <summary>A generated county: everything the game draws and the missions point at.</summary>
public sealed class CountyLayout
{
    public required ulong Seed { get; init; }
    public required int Version { get; init; }
    public required CountyDef Def { get; init; }
    public required Polygon Land { get; init; }
    public required List<Area> Areas { get; init; }
    public required List<Hood> Hoods { get; init; }
    public required List<Road> Roads { get; init; }
    public required List<Building> Buildings { get; init; }
    public required List<Landmark> Landmarks { get; init; }
    public required Dictionary<string, Place> Places { get; init; }
    /// <summary>The ground's height (hills, graded roads, overpasses).</summary>
    public required Terrain Terrain { get; init; }

    /// <summary>On land and not in the water (the sea, a lake, the marina).</summary>
    public bool IsLand(Vec2 p)
    {
        var land = Land.Contains(p) || Areas.Any(a => AreaDef.ExtraLand.Contains(a.Kind) && Geo.Inside(p, a.Polygon));
        return land && !Areas.Any(a => AreaDef.WaterKinds.Contains(a.Kind) && Geo.Inside(p, a.Polygon));
    }

    /// <summary>A short fingerprint of the layout (tests: same seed, same county).</summary>
    public ulong Fingerprint()
    {
        ulong h = 1469598103934665603UL;
        void Mix(double v) { h ^= (ulong)BitConverter.DoubleToInt64Bits(Math.Round(v, 3)); h *= 1099511628211UL; }
        foreach (var r in Roads) foreach (var p in r.Points) { Mix(p.X); Mix(p.Z); }
        foreach (var b in Buildings) { Mix(b.Centre.X); Mix(b.Centre.Z); Mix(b.W); Mix(b.D); Mix(b.H); Mix(b.Base); }
        foreach (var r in Roads) if (r.Heights is { } hs) foreach (var v in hs) Mix(v);
        return h;
    }
}

/// <summary>
/// Makes a county from its skeleton and a playthrough's seed. Deterministic: the same skeleton,
/// seed and <see cref="Version"/> always give the same county (the save keeps the seed and the
/// version). The skeleton decides the shape everyone knows; the seed decides the detail: block sizes
/// and which streets merge, lots and buildings, which mansion is whose, the estates' cul-de-sacs.
/// </summary>
public static class CountyGenerator
{
    /// <summary>Bump when the output for a given seed changes; old saves keep the version they were made with.</summary>
    public const int Version = 9;   // 2: terrain heights, graded roads, overpasses; 3: kit buildings in the detailed hoods; 4: streets stitched to the next road, the desert and Pine Ridge linked; 5: the shore out past the Coast Highway (a beach, not the sea, under it); 6: kit rows with side yards (houses), no parking lot in a residential block or over a road; 7: avenues 24 m with a median; 8: buildings clear of the sidewalks; 9: deep canopies stand back

    private const double SidewalkW = 3;

    /// <summary>
    /// The sidewalk either side of a road of this kind (the game's detailed districts draw these:
    /// godot CountyDetail.SidewalkWidth); buildings keep clear of the carriageway and of it.
    /// </summary>
    public static double Walk(RoadKind kind) => kind switch
    {
        RoadKind.Lane => 1.5, RoadKind.Street => 3, RoadKind.Avenue => 4, RoadKind.Boulevard => 6, RoadKind.Freeway => 2, RoadKind.Channel => 1, _ => 2.5,
    };

    public static CountyLayout Generate(CountyDef def, ulong seed)
    {
        var g = new Gen(def, new Rng(seed), seed);
        return g.Run();
    }

    private sealed class Gen
    {
        private readonly CountyDef _def;
        private readonly Rng _rng;
        private readonly ulong _seed;
        private readonly List<Road> _roads = new();
        private readonly List<Building> _buildings = new();
        private readonly List<Area> _areas = new();
        private readonly List<Hood> _hoods = new();
        private readonly List<Landmark> _landmarks = new();
        private readonly List<Box2> _keepOut;
        private readonly CorridorIndex _corridors = new(64);
        private readonly FootprintIndex _footprints = new(48);
        private Polygon _land = null!;
        private List<(Polygon Poly, string Kind)> _noBuild = new();

        public Gen(CountyDef def, Rng rng, ulong seed)
        {
            _def = def; _rng = rng; _seed = seed;
            _keepOut = def.KeepOut.Where(k => k.Length == 4).Select(k => new Box2(k[0], k[1], k[2], k[3])).ToList();
        }

        public CountyLayout Run()
        {
            // the land: the shore, closed round the map's north, east and south edges
            var coast = Geo.CatmullRom(_def.Coast, 25, false);
            var land = new List<Vec2>(coast) { new(_def.Width + 50, _def.Height + 50), new(_def.Width + 50, -50), new(-50, -50) };
            _land = new Polygon(land);
            foreach (var a in _def.Areas)
            {
                var pts = a.Smooth ? Geo.CatmullRom(a.Points, 25, true) : Geo.Densify(a.Points, 1000, true);
                if (pts.Count > 1 && pts[^1] == pts[0]) pts.RemoveAt(pts.Count - 1);
                _areas.Add(new Area(a.Kind, a.Id, pts));
            }
            _noBuild = _areas.Where(a => AreaDef.NoBuild.Contains(a.Kind)).Select(a => (new Polygon(a.Polygon), a.Kind)).ToList();
            foreach (var l in _def.Landmarks)
            {
                var lm = new Landmark(l.Id, l.Name, l.At, l.Size[0], l.Size[1], l.Size[2], l.Rotation, l.Colour);
                _landmarks.Add(lm);
                _footprints.Add(lm.Corners, 6);
            }

            AuthoredRoads();
            // every hood's streets first, then the lots: a later hood's streets must not cut an earlier one's buildings
            var lots = _def.Neighbourhoods.Select(Grid).ToList();
            Stitch();
            foreach (var fill in lots) fill();
            Frontages();
            var places = Places();
            // the land's height, then everything stands on it
            var terrain = Terrain.Build(_def, _areas, _roads, out var graded);
            double Lowest(Vec2[] corners, out double highest)
            {
                var hs = corners.Select(terrain.Height).ToArray();
                highest = hs.Max();
                return hs.Min();
            }
            for (var i = 0; i < _buildings.Count; i++)
            {
                var b = _buildings[i];
                var low = Lowest(b.Corners, out var high);
                _buildings[i] = b with { Base = low, H = b.H + (high - low) };
            }
            for (var i = 0; i < _landmarks.Count; i++)
            {
                var l = _landmarks[i];
                var low = Lowest(l.Corners, out var high);
                _landmarks[i] = l with { Base = low, H = l.H + (high - low) };
            }
            for (var i = 0; i < _areas.Count; i++)
                if (_areas[i].Kind == "pool") _areas[i] = _areas[i] with { Level = terrain.Height(Vec2.Lerp(_areas[i].Polygon[0], _areas[i].Polygon[2], 0.5)) };
            return new CountyLayout
            {
                Seed = _seed, Version = CountyGenerator.Version, Def = _def, Land = _land, Areas = _areas, Hoods = _hoods,
                Roads = graded, Buildings = _buildings, Landmarks = _landmarks, Places = places, Terrain = terrain,
            };
        }

        private bool InKeepOut(Vec2 p) => _keepOut.Any(k => k.Contains(p));

        private bool IsLand(Vec2 p)
        {
            var land = _land.Contains(p) || _areas.Any(a => AreaDef.ExtraLand.Contains(a.Kind) && Geo.Inside(p, a.Polygon));
            return land && !_areas.Any(a => AreaDef.WaterKinds.Contains(a.Kind) && Geo.Inside(p, a.Polygon));
        }

        private bool Buildable(Vec2 p) => IsLand(p) && !InKeepOut(p) && !_noBuild.Any(n => n.Poly.Contains(p));

        private void AddRoad(string id, RoadKind kind, double width, List<Vec2> pts, bool closed, bool clipKeepOut)
        {
            if (!clipKeepOut || _keepOut.Count == 0) { Commit(id, kind, width, pts, closed); return; }
            // split where the line runs through a keep-out (the hand-built street carries on there),
            // each piece running right up to the keep-out's edge
            var run = new List<Vec2>();
            var part = 0;
            for (var i = 0; i < pts.Count; i++)
            {
                var p = pts[i];
                var inside = InKeepOut(p);
                if (i > 0 && inside != InKeepOut(pts[i - 1]))
                {
                    var edge = Crossing(pts[i - 1], p);
                    if (inside) { run.Add(edge); if (run.Count > 1) Commit($"{id}.{part++}", kind, width, run, false); run = new(); }
                    else run.Add(edge);
                }
                if (!inside) run.Add(p);
            }
            if (run.Count > 1) Commit(part == 0 ? id : $"{id}.{part}", kind, width, run, closed && part == 0);
        }

        /// <summary>
        /// Streets that stop just short of another road (a grid's edge facing the next neighbourhood's)
        /// carry on to meet it, so the city is one network (traffic, routes). Only straight on (within
        /// 55 degrees of the street's own heading), up to 75 m (an authored road, 140), over land,
        /// round landmarks and parks.
        /// </summary>
        private void Stitch()
        {
            bool Joinable(Road r) => r.Kind is not (RoadKind.Freeway or RoadKind.Channel);
            // a grid's streets are one group (its id before the first dot): an end on its own grid's edge street still looks outward
            static string Group(Road r) => r.Id.Split('.')[0];
            for (var ri = 0; ri < _roads.Count; ri++)
            {
                var road = _roads[ri];
                if (!Joinable(road) || road.Closed || road.Points.Count < 2 || road.Id.Contains(".estate")) continue;   // a driveway ends at its house
                var pts = road.Points.ToList();
                var changed = false;
                var reach = _def.Neighbourhoods.Any(h => road.Id.StartsWith(h.Id + ".")) ? 75.0 : 140;   // a grid street, or an authored road
                foreach (var atStart in new[] { true, false })
                {
                    var end = atStart ? pts[0] : pts[^1];
                    var inner = atStart ? pts[1] : pts[^2];
                    var heading = (end - inner).Normalized();
                    (Vec2 To, double D)? best = null;
                    var joined = false;
                    foreach (var other in _roads)
                    {
                        if (ReferenceEquals(other, road) || !Joinable(other)) continue;
                        for (var i = 0; i < other.Points.Count - 1; i++)
                        {
                            var (d, tt) = Geo.SegmentDistance(end, other.Points[i], other.Points[i + 1]);
                            if (d < other.Width / 2 + road.Width / 2 + 4) { if (Group(other) != Group(road)) { joined = true; break; } continue; }
                            if (d > reach || (best is { } bb && d >= bb.D)) continue;
                            var to = Vec2.Lerp(other.Points[i], other.Points[i + 1], tt);
                            if ((to - end).Normalized().Dot(heading) < Math.Cos(55 * Math.PI / 180)) continue;
                            best = (to, d);
                        }
                        if (joined) break;
                    }
                    if (joined || best is not { } b) continue;
                    var link = Geo.Densify(new List<Vec2> { end, b.To }, 10, false);
                    if (link.Any(p => !IsLand(p) || InKeepOut(p)) || CrossesNoBuild(end, b.To) || CrossesLandmark(end, b.To, road.Width)) continue;
                    if (atStart) { link.Reverse(); pts.InsertRange(0, link.Take(link.Count - 1)); }
                    else pts.AddRange(link.Skip(1));
                    _corridors.Add(link, road.Width / 2 + Walk(road.Kind));
                    changed = true;
                }
                if (changed) _roads[ri] = road with { Points = pts };
            }
        }

        /// <summary>Where the segment a-b crosses a keep-out's edge (one end in, one out).</summary>
        private Vec2 Crossing(Vec2 a, Vec2 b)
        {
            var aIn = InKeepOut(a);
            double lo = 0, hi = 1;
            for (var k = 0; k < 24; k++)
            {
                var m = (lo + hi) / 2;
                if (InKeepOut(Vec2.Lerp(a, b, m)) == aIn) lo = m; else hi = m;
            }
            return Vec2.Lerp(a, b, aIn ? hi : lo);
        }

        private void Commit(string id, RoadKind kind, double width, List<Vec2> pts, bool closed)
        {
            _roads.Add(new Road(id, kind, width, pts, closed));
            _corridors.Add(pts, width / 2 + Walk(kind));
        }

        private void AuthoredRoads()
        {
            foreach (var r in _def.Roads)
            {
                var pts = r.Smooth ? Geo.CatmullRom(r.Points, 10, r.Closed) : Geo.Densify(r.Points, 40, r.Closed);
                AddRoad(r.Id, r.Kind, r.Width > 0 ? r.Width : DefaultWidth(r.Kind), pts, r.Closed, r.ClipKeepOut);
            }
            foreach (var s in _def.Switchbacks)
            {
                var rng = _rng.Fork("switchback:" + s.Id);
                var d = s.To - s.From;
                var n = d.Normalized().Perp;
                var ctrl = new List<Vec2> { s.From };
                for (var i = 1; i < s.Turns; i++)
                {
                    var side = i % 2 == 1 ? 1 : -1;
                    ctrl.Add(s.From + d * ((double)i / s.Turns) + n * (side * s.Amplitude * rng.Range(0.7, 1.1)));
                }
                ctrl.Add(s.To);
                AddRoad(s.Id, s.Kind, s.Width, Geo.CatmullRom(ctrl, 8, false), false, true);
            }
            // estates: cul-de-sacs off the roads that ask for them, a mansion at each end
            foreach (var r in _def.Roads.Where(r => r.Estates > 0))
            {
                var road = _roads.FirstOrDefault(x => x.Id == r.Id || x.Id.StartsWith(r.Id + "."));
                if (road is null || road.Points.Count < 4) continue;
                var rng = _rng.Fork("estates:" + r.Id);
                var areas = _areas.Where(a => a.Kind == r.EstatesIn).Select(a => new Polygon(a.Polygon)).ToList();
                var made = 0;
                for (var attempt = 0; attempt < r.Estates * 6 && made < r.Estates; attempt++)
                {
                    var j = 1 + rng.Next(road.Points.Count - 2);
                    var p = road.Points[j];
                    var t = (road.Points[j + 1] - road.Points[j - 1]).Normalized();
                    var side = rng.Chance(0.5) ? 1 : -1;
                    var len = rng.Range(110, 260);
                    var end = p + t.Perp * (side * len) + t * rng.Range(-40, 40);
                    if (!areas.Any(a => a.Contains(end)) || !Buildable(end) || _corridors.Clearance(end) < 30) continue;
                    var mid = Vec2.Lerp(p, end, 0.5) + t * rng.Range(-35, 35);
                    var lane = Geo.CatmullRom(new List<Vec2> { p, mid, end }, 8, false);
                    // the house sits past the turning circle, square to the drive
                    var dir = (end - mid).Normalized();
                    var house = end + dir * 26;
                    var w = rng.Range(28, 40); var dd = rng.Range(18, 26);
                    var corners = Geo.Rect(house, dir.Perp, w, dd);
                    // the drive must miss the other estates' houses too (a later cul-de-sac ran through an earlier mansion)
                    if (!corners.All(Buildable) || !_footprints.Free(corners, 8) || !_corridors.Clear(corners, 2)) continue;
                    if (lane.Zip(lane.Skip(1)).Any(seg => !_footprints.Free(Geo.Rect(Vec2.Lerp(seg.First, seg.Second, 0.5), (seg.Second - seg.First).Normalized(), Vec2.Distance(seg.First, seg.Second) + 1, 9), 0))) continue;
                    Commit($"{r.Id}.estate{made}", RoadKind.Lane, 8, lane, false);
                    var style = _def.Styles.GetValueOrDefault("mansion") ?? new StyleDef();
                    _buildings.Add(new Building(house, dir.Perp, w, dd, rng.Range(style.Height[0], style.Height[1]), "mansion", rng.Pick(style.Colours), r.EstatesIn ?? ""));
                    _footprints.Add(corners, 8);
                    var pool = Geo.Rect(house + dir * (dd / 2 + 8), dir.Perp, w * 0.45, 7);
                    _areas.Add(new Area("pool", null, pool));
                    made++;
                }
            }
        }

        private static double DefaultWidth(RoadKind k) => k switch
        {
            RoadKind.Freeway => 30, RoadKind.Boulevard => 28, RoadKind.Avenue => 18, RoadKind.Street => 12, RoadKind.Channel => 22, _ => 8,
        };

        /// <summary>A grid street would run through a landmark (they are fixed, the streets are seeded): it stops there instead.</summary>
        private bool CrossesLandmark(Vec2 a, Vec2 b, double width)
        {
            // the landmark's own rectangle (a circle round it cut off the avenue in front of Rosa's when avenues grew to 24 m)
            foreach (var l in _landmarks)
            {
                if (Geo.DistanceToSegment(l.At, a, b) > Math.Sqrt(l.W * l.W + l.D * l.D) / 2 + width / 2 + 2) continue;
                var u = l.Along.Normalized(); var v = u.Perp;
                var len = Vec2.Distance(a, b);
                for (var t = 0.0; t <= len; t += 1.0)
                {
                    var p = Vec2.Lerp(a, b, len < 1e-9 ? 0 : t / len) - l.At;
                    if (Math.Abs(p.Dot(u)) < l.W / 2 + width / 2 + 1 && Math.Abs(p.Dot(v)) < l.D / 2 + width / 2 + 1) return true;
                }
            }
            return false;
        }

        /// <summary>A grid street would run through a park, the airport or the water.</summary>
        private bool CrossesNoBuild(Vec2 a, Vec2 b)
        {
            for (var k = 0; k <= 4; k++)
            {
                var p = Vec2.Lerp(a, b, k / 4.0);
                foreach (var (poly, kind) in _noBuild)
                    if (kind is not ("lot" or "oilfield") && poly.Contains(p)) return true;
            }
            return false;
        }

        /// <summary>A neighbourhood's grid: jittered block sizes, some blocks merged, streets clipped to the outline; returns the step that fills its blocks with lots.</summary>
        private Action Grid(HoodDef h)
        {
            var rng = _rng.Fork("hood:" + h.Id);
            var polyPts = Geo.CatmullRom(h.Points, 30, true);
            polyPts.RemoveAt(polyPts.Count - 1);
            var poly = new Polygon(polyPts);
            _hoods.Add(new Hood(h.Id, h.Name, h.Style, polyPts));
            var a = h.Angle * Math.PI / 180;
            var u = new Vec2(Math.Cos(a), Math.Sin(a));
            var w = new Vec2(-Math.Sin(a), Math.Cos(a));
            var o = polyPts[0];
            double umin = double.MaxValue, umax = double.MinValue, wmin = double.MaxValue, wmax = double.MinValue;
            foreach (var p in polyPts)
            {
                var du = (p - o).Dot(u); var dw = (p - o).Dot(w);
                umin = Math.Min(umin, du); umax = Math.Max(umax, du); wmin = Math.Min(wmin, dw); wmax = Math.Max(wmax, dw);
            }
            List<double> Lines(double min, double max, double step)
            {
                var res = new List<double>();
                for (var x = min - rng.Range(0, step); x < max + step; x += step * rng.Range(1 - h.Jitter, 1 + h.Jitter)) res.Add(x);
                return res;
            }
            var us = Lines(umin, umax, h.Block[0]);
            var ws = Lines(wmin, wmax, h.Block[1]);
            Vec2 At(double uu, double ww) => o + u * uu + w * ww;
            var avOffU = rng.Next(Math.Max(1, h.AvenueEvery));
            var avOffW = rng.Next(Math.Max(1, h.AvenueEvery));
            bool AvU(int i) => h.AvenueEvery > 0 && (i + avOffU) % h.AvenueEvery == 0;
            bool AvW(int j) => h.AvenueEvery > 0 && (j + avOffW) % h.AvenueEvery == 0;
            // merges: a cell joined to its neighbour along u drops the street between them (not avenues)
            var mergedU = new HashSet<(int, int)>();   // (i, j): no street on line u[i] between w[j] and w[j+1]
            for (var i = 1; i < us.Count - 1; i++)
                for (var j = 0; j < ws.Count - 1; j++)
                    if (!AvU(i) && rng.Chance(h.Merge)) mergedU.Add((i, j));
            bool Inside(Vec2 p) => poly.Contains(p) && IsLand(p) && !InKeepOut(p);
            // the streets: each grid line, edge by edge, kept where both ends are inside
            void Line(bool alongW, int index, double fixedC, List<double> cross, double width, RoadKind kind)
            {
                var run = new List<Vec2>();
                void Flush() { if (run.Count > 1) Commit($"{h.Id}.{(alongW ? "u" : "w")}{index}.{_roads.Count}", kind, width, run, false); run = new(); }
                for (var k = 0; k < cross.Count - 1; k++)
                {
                    Vec2 p0 = alongW ? At(fixedC, cross[k]) : At(cross[k], fixedC);
                    Vec2 p1 = alongW ? At(fixedC, cross[k + 1]) : At(cross[k + 1], fixedC);
                    var keep = Inside(p0) && Inside(p1) && !(alongW && mergedU.Contains((index, k))) && !CrossesNoBuild(p0, p1) && !CrossesLandmark(p0, p1, width);
                    if (!keep) { Flush(); continue; }
                    if (run.Count == 0) run.Add(p0);
                    run.Add(p1);
                }
                Flush();
            }
            for (var i = 0; i < us.Count; i++) Line(true, i, us[i], ws, AvU(i) ? h.Avenue : h.Street, AvU(i) ? RoadKind.Avenue : RoadKind.Street);
            for (var j = 0; j < ws.Count; j++) Line(false, j, ws[j], us, AvW(j) ? h.Avenue : h.Street, AvW(j) ? RoadKind.Avenue : RoadKind.Street);

            // the blocks and their lots, once every hood has its streets
            var style = _def.Styles.GetValueOrDefault(h.Style) ?? new StyleDef();
            return () =>
            {
                for (var i = 0; i < us.Count - 1; i++)
                {
                    for (var j = 0; j < ws.Count - 1; j++)
                    {
                        if (mergedU.Contains((i, j))) continue;   // this cell continues from the previous one
                        var i1 = i + 1;
                        while (i1 < us.Count - 1 && mergedU.Contains((i1, j))) i1++;
                        var hu0 = AvU(i) ? h.Avenue / 2 + Walk(RoadKind.Avenue) : h.Street / 2 + SidewalkW;
                        var hu1 = AvU(i1) ? h.Avenue / 2 + Walk(RoadKind.Avenue) : h.Street / 2 + SidewalkW;
                        var hw0 = AvW(j) ? h.Avenue / 2 + Walk(RoadKind.Avenue) : h.Street / 2 + SidewalkW;
                        var hw1 = AvW(j + 1) ? h.Avenue / 2 + Walk(RoadKind.Avenue) : h.Street / 2 + SidewalkW;
                        double bu0 = us[i] + hu0, bu1 = us[i1] - hu1, bw0 = ws[j] + hw0, bw1 = ws[j + 1] - hw1;
                        if (bu1 - bu0 < 12 || bw1 - bw0 < 12) continue;
                        // the block must be in the hood and on land; its lots are kept clear of the keep-outs one by one
                        if (!new[] { At(bu0, bw0), At(bu1, bw0), At(bu1, bw1), At(bu0, bw1) }.All(p => poly.Contains(p) && IsLand(p))) continue;
                        Block(rng, style, h, At, u, w, bu0, bu1, bw0, bw1);
                    }
                }
            };
        }

        /// <summary>A block's lots: one row facing each long side (two back to back), or one row in a shallow block.</summary>
        private void Block(Rng rng, StyleDef style, HoodDef h, Func<double, double, Vec2> at, Vec2 u, Vec2 w, double u0, double u1, double w0, double w1)
        {
            var depthMax = style.Depth[1] + style.Setback;
            var rows = new List<(double Front, int Facing)>();   // facing +1: the street is at w0 (the row's front), -1 at w1
            if (w1 - w0 >= 2 * (style.Depth[0] + style.Setback) + 4) { rows.Add((w0, 1)); rows.Add((w1, -1)); }
            else rows.Add((w0, 1));
            var rowDepth = rows.Count == 2 ? Math.Min(depthMax, (w1 - w0 - 4) / 2) : Math.Min(depthMax, w1 - w0);
            if (style.Kit.Count > 0)
            {
                // kit blocks are lined on all four sides: the long rows, then the short ends between them
                foreach (var (front, facing) in rows) KitRow(rng, style, h, at, u, w, u0, u1, front, facing);
                var depth = style.Kit.Max(k => k.Depth) + style.Setback;
                if (rows.Count == 2 && w1 - w0 - 2 * depth > 8)
                {
                    Vec2 Swapped(double along, double across) => at(across, along);
                    KitRow(rng, style, h, Swapped, w, u, w0 + depth, w1 - depth, u0, 1);
                    KitRow(rng, style, h, Swapped, w, u, w0 + depth, w1 - depth, u1, -1);
                    // the middle of the block: a parking lot behind the shops (houses keep their back yards)
                    if (!style.Parking) return;
                    double pu0 = u0 + depth + 2, pu1 = u1 - depth - 2, pw0 = w0 + depth + 2, pw1 = w1 - depth - 2;
                    var lot = new[] { at(pu0, pw0), at(pu1, pw0), at(pu1, pw1), at(pu0, pw1) };
                    if (pu1 - pu0 > 20 && pw1 - pw0 > 16 && !lot.Any(InKeepOut) && !_keepOut.Any(k => k.Overlaps(Box2.Of(lot))) && _corridors.Clear(lot, 1.0))
                        _areas.Add(new Area("parking", h.Id, lot));
                }
                return;
            }
            foreach (var (front, facing) in rows)
            {
                var x = u0 + rng.Range(0, 2);
                while (x < u1 - style.Lot[0] * 0.6)
                {
                    var lot = Math.Min(rng.Range(style.Lot[0], style.Lot[1]), u1 - x);
                    if (u1 - (x + lot) < style.Lot[0] * 0.6) lot = u1 - x;
                    var gap = rng.Range(style.Gap[0], style.Gap[1]);
                    var bw = lot - gap;
                    var bd = Math.Min(rowDepth - style.Setback, rng.Range(style.Depth[0], style.Depth[1]));
                    if (bw > 4 && bd > 4 && rng.Chance(style.Fill))
                    {
                        var cw = front + facing * (style.Setback + bd / 2);
                        var c = at(x + lot / 2, cw);
                        var corners = Geo.Rect(c, u, bw, bd);
                        // (a block's own lots may touch: shops share walls)
                        if (corners.All(Buildable) && _corridors.Clear(corners, Math.Min(1.0, style.Setback * 0.5)) && _footprints.Free(corners, 0))
                        {
                            var hgt = rng.Range(style.Height[0], style.Height[1]);
                            if (style.Tall > 0 && rng.Chance(style.Tall)) hgt *= rng.Range(1.4, 2.2);   // the odd taller one
                            _buildings.Add(new Building(c, u, bw, bd, hgt, h.Style, rng.Pick(style.Colours), h.Id, Front: w * -facing));
                            _footprints.Add(corners, 0);
                        }
                    }
                    x += lot;
                }
            }
        }

        /// <summary>A row of kit buildings, wall to wall in their own widths, corner pieces at the ends; the leftover left as a gap.</summary>
        private void KitRow(Rng rng, StyleDef style, HoodDef h, Func<double, double, Vec2> at, Vec2 u, Vec2 w, double u0, double u1, double front, int facing)
        {
            var corners = style.Kit.Where(k => k.Corner).ToList();
            var middles = style.Kit.Where(k => !k.Corner).ToList();
            if (middles.Count == 0) middles = style.Kit;
            KitPiece Pick(List<KitPiece> from)
            {
                var total = from.Sum(k => k.Weight);
                var r = rng.Range(0, total);
                foreach (var k in from) { r -= k.Weight; if (r <= 0) return k; }
                return from[^1];
            }
            var row = new List<KitPiece>();
            var gaps = new List<double>();   // after each piece (side yards; 0 wall to wall)
            double Gap() => style.KitGap is { } g ? rng.Range(g[0], g[1]) : 0;
            var length = u1 - u0;
            var used = 0.0;
            if (corners.Count > 0 && length > corners.Min(k => k.Width) * 2 + 8) { var c = Pick(corners); row.Add(c); used += c.Width; gaps.Add(Gap()); used += gaps[^1]; }
            var endCorner = corners.Count > 0 && row.Count == 1 ? Pick(corners) : null;
            var reserve = endCorner?.Width ?? 0;
            for (var tries = 0; tries < 40; tries++)
            {
                var gap = Gap();
                var fits = middles.Where(k => used + k.Width + reserve <= length).ToList();
                if (fits.Count == 0) break;
                var k = Pick(fits);
                row.Add(k); used += k.Width;
                if (used + gap + reserve > length) { gaps.Add(0); break; }
                gaps.Add(gap); used += gap;
            }
            if (endCorner is not null) { row.Add(endCorner); used += endCorner.Width; gaps.Add(0); }
            var x = u0 + (length - used) / 2;   // centred, the spare split between the ends
            for (var i = 0; i < row.Count; i++)
            {
                var k = row[i];
                // a deep canopy or marquee stays over the sidewalk: the building stands back by what it would reach past it
                var back = Math.Max(0, k.Overhang - (SidewalkW + style.Setback - 0.4));
                var cw = front + facing * (style.Setback + back + k.Depth / 2);
                var c = at(x + k.Width / 2, cw);
                var corners4 = Geo.Rect(c, u, k.Width - 0.05, k.Depth);
                // (the corridors include the sidewalks now: a row's front stands its setback behind them)
                if (rng.Chance(style.Fill) && corners4.All(Buildable) && _corridors.Clear(corners4, Math.Min(0.3, style.Setback * 0.5)) && _footprints.Free(corners4, 0))
                {
                    // the corner piece at the row's far end turns to face the cross street there (its side then runs along the street)
                    var front4 = i == row.Count - 1 && k.Corner && row.Count > 1 ? u : w * -facing;
                    _buildings.Add(new Building(c, u, k.Width, k.Depth, k.Height, h.Style, rng.Pick(style.Colours), h.Id, Asset: k.Asset, Front: front4));
                    _footprints.Add(corners4, 0);
                }
                x += k.Width + gaps[i];
            }
        }

        /// <summary>Buildings along both sides of the organic roads that ask for them (the hills' and the coast's streets).</summary>
        private void Frontages()
        {
            foreach (var r in _def.Roads.Where(r => r.Frontage is not null))
            {
                var style = _def.Styles[r.Frontage!];
                var rng = _rng.Fork("frontage:" + r.Id);
                foreach (var road in _roads.Where(x => x.Id == r.Id || x.Id.StartsWith(r.Id + ".") && !x.Id.Contains("estate")))
                {
                    var pts = road.Points;
                    var cum = new double[pts.Count];
                    for (var k = 1; k < pts.Count; k++) cum[k] = cum[k - 1] + Vec2.Distance(pts[k - 1], pts[k]);
                    var s = rng.Range(0, 6);
                    var seg = 0;
                    while (s < cum[^1] - 4)
                    {
                        while (seg < pts.Count - 2 && cum[seg + 1] < s) seg++;
                        var t = (s - cum[seg]) / Math.Max(1e-6, cum[seg + 1] - cum[seg]);
                        var p = Vec2.Lerp(pts[seg], pts[seg + 1], t);
                        var dir = (pts[seg + 1] - pts[seg]).Normalized();
                        var lot = rng.Range(style.Lot[0], style.Lot[1]);
                        foreach (var side in new[] { -1, 1 })
                        {
                            if (!rng.Chance(style.Fill)) continue;
                            var bd = rng.Range(style.Depth[0], style.Depth[1]);
                            var c = p + dir.Perp * (side * (road.Width / 2 + Walk(road.Kind) + style.Setback + bd / 2));
                            var bw = lot - rng.Range(style.Gap[0], style.Gap[1]);
                            var corners = Geo.Rect(c, dir, bw, bd);
                            if (corners.All(Buildable) && _corridors.Clear(corners, 1.0) && _footprints.Free(corners, 1))
                            {
                                _buildings.Add(new Building(c, dir, bw, bd, rng.Range(style.Height[0], style.Height[1]), r.Frontage!, rng.Pick(style.Colours), r.Id, Front: dir.Perp * -side));
                                _footprints.Add(corners, 1);
                            }
                        }
                        s += lot + rng.Range(1, 4);
                    }
                }
            }
        }

        /// <summary>Every landmark's roles, then the seeded ones (a star's mansion...), each on a different building.</summary>
        private Dictionary<string, Place> Places()
        {
            var places = new Dictionary<string, Place>();
            foreach (var l in _def.Landmarks)
                foreach (var role in l.Roles.Count > 0 ? l.Roles : new List<string> { l.Id })
                    places[role] = new Place(role, l.At, l.Id);
            var taken = new HashSet<Building>();
            var rng = _rng.Fork("places");
            foreach (var s in _def.SeededRoles)
            {
                var pool = _buildings.Where(b => b.Style == s.Style && (s.Hood is null || b.Area == s.Hood) && !taken.Contains(b)).ToList();
                if (pool.Count == 0) continue;
                var b = rng.Pick(pool);
                taken.Add(b);
                places[s.Role] = new Place(s.Role, b.Centre, null);
            }
            return places;
        }
    }

    /// <summary>Road centrelines with half-widths, bucketed for clearance tests.</summary>
    private sealed class CorridorIndex
    {
        private readonly double _cell;
        private readonly Dictionary<(int, int), List<(Vec2 A, Vec2 B, double Half)>> _cells = new();
        public CorridorIndex(double cell) => _cell = cell;

        public void Add(IReadOnlyList<Vec2> pts, double half)
        {
            for (var i = 0; i < pts.Count - 1; i++)
            {
                Vec2 a = pts[i], b = pts[i + 1];
                var r = half + 2;
                for (var cx = (int)Math.Floor((Math.Min(a.X, b.X) - r) / _cell); cx <= (int)Math.Floor((Math.Max(a.X, b.X) + r) / _cell); cx++)
                    for (var cz = (int)Math.Floor((Math.Min(a.Z, b.Z) - r) / _cell); cz <= (int)Math.Floor((Math.Max(a.Z, b.Z) + r) / _cell); cz++)
                    {
                        if (!_cells.TryGetValue((cx, cz), out var list)) _cells[(cx, cz)] = list = new();
                        list.Add((a, b, half));
                    }
            }
        }

        /// <summary>Metres from p to the nearest road's edge (negative: on a road), capped at one cell.</summary>
        public double Clearance(Vec2 p)
        {
            var best = _cell;
            if (_cells.TryGetValue(((int)Math.Floor(p.X / _cell), (int)Math.Floor(p.Z / _cell)), out var list))
                foreach (var (a, b, half) in list) best = Math.Min(best, Geo.DistanceToSegment(p, a, b) - half);
            return best;
        }

        public bool Clear(Vec2[] corners, double margin)
        {
            foreach (var c in corners) if (Clearance(c) < margin) return false;
            for (var i = 0; i < corners.Length; i++)
                if (Clearance(Vec2.Lerp(corners[i], corners[(i + 1) % corners.Length], 0.5)) < margin) return false;
            return Clearance(Vec2.Lerp(corners[0], corners[2], 0.5)) >= margin;
        }

    }

    /// <summary>Footprints already placed (convex quads), bucketed for overlap tests.</summary>
    private sealed class FootprintIndex
    {
        private readonly double _cell;
        private readonly Dictionary<(int, int), List<Vec2[]>> _cells = new();
        public FootprintIndex(double cell) => _cell = cell;

        private IEnumerable<(int, int)> Cells(Vec2[] corners, double margin)
        {
            var b = Box2.Of(corners).Grow(margin);
            for (var cx = (int)Math.Floor(b.MinX / _cell); cx <= (int)Math.Floor(b.MaxX / _cell); cx++)
                for (var cz = (int)Math.Floor(b.MinZ / _cell); cz <= (int)Math.Floor(b.MaxZ / _cell); cz++)
                    yield return (cx, cz);
        }

        public void Add(Vec2[] corners, double margin)
        {
            foreach (var c in Cells(corners, margin))
            {
                if (!_cells.TryGetValue(c, out var list)) _cells[c] = list = new();
                list.Add(corners);
            }
        }

        public bool Free(Vec2[] corners, double margin)
        {
            foreach (var c in Cells(corners, margin))
                if (_cells.TryGetValue(c, out var list))
                    foreach (var other in list)
                        if (Overlap(corners, other, margin)) return false;
            return true;
        }

        /// <summary>Separating axes: two convex quads overlap unless some edge normal keeps them more than <paramref name="margin"/> apart.</summary>
        private static bool Overlap(Vec2[] a, Vec2[] b, double margin)
        {
            foreach (var poly in new[] { a, b })
                for (var i = 0; i < poly.Length; i++)
                {
                    var axis = (poly[(i + 1) % poly.Length] - poly[i]).Perp.Normalized();
                    double amin = double.MaxValue, amax = double.MinValue, bmin = double.MaxValue, bmax = double.MinValue;
                    foreach (var p in a) { var d = p.Dot(axis); amin = Math.Min(amin, d); amax = Math.Max(amax, d); }
                    foreach (var p in b) { var d = p.Dot(axis); bmin = Math.Min(bmin, d); bmax = Math.Max(bmax, d); }
                    if (amax + margin <= bmin || bmax + margin <= amin) return false;
                }
            return true;
        }
    }
}
