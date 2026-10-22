namespace Flash.Sim.World;

/// <summary>
/// The ground's height. The city is flat; the hills, the mountains, the headland and the island rise
/// from their outlines (a smooth rise from the edge, rolling noise on top, the same in every
/// playthrough). Roads get an even grade: they follow the land within their kind's steepest slope,
/// cutting and filling, and the land under and beside them is graded to the road. Freeways climb
/// over everything they cross (an overpass over a street, stacked over another freeway) and ramp
/// back down where nothing crosses. Lakes in the hills lie level.
/// </summary>
public sealed class Terrain
{
    /// <summary>The natural height grid's spacing.</summary>
    public const double Cell = 16;
    /// <summary>How high a freeway deck stands over what it crosses.</summary>
    public const double Clearance = 7.5;

    private readonly double[] _grid;
    private readonly byte[] _kind;   // which raised land each cell is in (an index into ReliefKinds + 1), 0 for the flat
    private readonly int _nx, _nz;
    /// <summary>The kinds of area that rise, in the order <see cref="ReliefAt"/> numbers them.</summary>
    public static readonly string[] ReliefKinds = { "hills", "mountains", "peninsula", "island" };
    private readonly SegmentIndex _profiled = new(48);

    private Terrain(int nx, int nz)
    {
        _nx = nx; _nz = nz;
        _grid = new double[nx * nz];
        _kind = new byte[nx * nz];
    }

    /// <summary>The land's own height, before the roads (bilinear in the grid).</summary>
    public double Natural(Vec2 p)
    {
        var gx = Math.Clamp(p.X / Cell, 0, _nx - 1.001);
        var gz = Math.Clamp(p.Z / Cell, 0, _nz - 1.001);
        int ix = (int)gx, iz = (int)gz;
        double fx = gx - ix, fz = gz - iz;
        double a = _grid[iz * _nx + ix], b = _grid[iz * _nx + ix + 1], c = _grid[(iz + 1) * _nx + ix], d = _grid[(iz + 1) * _nx + ix + 1];
        return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz;
    }

    /// <summary>Which raised land a point is in ("hills", "mountains"...), or null in the flat.</summary>
    public string? ReliefAt(Vec2 p)
    {
        var ix = Math.Clamp((int)Math.Round(p.X / Cell), 0, _nx - 1);
        var iz = Math.Clamp((int)Math.Round(p.Z / Cell), 0, _nz - 1);
        var k = _kind[iz * _nx + ix];
        return k == 0 ? null : ReliefKinds[k - 1];
    }

    /// <summary>The ground's height at a point: the natural land, graded to the roads near it.</summary>
    public double Height(Vec2 p)
    {
        var nat = Natural(p);
        double bestW = 0, bestH = nat, bestD = double.MaxValue;
        foreach (var s in _profiled.Near(p))
        {
            var (d, t) = Geo.SegmentDistance(p, s.A, s.B);
            if (d > s.Half + 22) continue;
            var rh = s.Ha + (s.Hb - s.Ha) * t;
            if (rh - nat > 1.5) continue;   // a bridge or a viaduct: no fill under it
            var w = d <= s.Half + 8 ? 1 : 1 - Smooth((d - s.Half - 8) / 14);
            if (w > bestW + 1e-6 || (Math.Abs(w - bestW) < 1e-6 && d < bestD)) { bestW = w; bestH = rh; bestD = d; }
        }
        return nat + (bestH - nat) * bestW;
    }

    private static double Smooth(double x) { x = Math.Clamp(x, 0, 1); return x * x * (3 - 2 * x); }

    /// <summary>Raised land per area kind: [peak metres, how far in from the edge it reaches full height].</summary>
    private static readonly Dictionary<string, (double Peak, double Ramp)> Relief = new()
    {
        ["hills"] = (150, 420), ["mountains"] = (420, 650), ["peninsula"] = (75, 280), ["island"] = (28, 160),
    };

    /// <summary>The steepest grade per road kind.</summary>
    private static double Grade(RoadKind k) => k switch
    {
        RoadKind.Freeway => 0.06, RoadKind.Boulevard => 0.08, RoadKind.Avenue => 0.10, RoadKind.Street => 0.14, RoadKind.Channel => 0.04, _ => 0.18,
    };

    /// <summary>
    /// Builds the land from the areas, then grades every road (freeways first, then the rest by
    /// importance; a road meeting one already graded takes its height there) and returns the roads
    /// with their heights. Lakes in raised land get their level (<see cref="Area.Level"/>).
    /// </summary>
    public static Terrain Build(CountyDef def, List<Area> areas, List<Road> roads, out List<Road> graded)
    {
        var t = new Terrain((int)(def.Width / Cell) + 2, (int)(def.Height / Cell) + 2);
        var noise = new ValueNoise(0x5EEDF1A5);
        foreach (var a in areas.Where(a => Relief.ContainsKey(a.Kind)))
        {
            var (peak, ramp) = Relief[a.Kind];
            var poly = new Polygon(a.Polygon);
            var b = poly.Bounds;
            int x0 = Math.Max(0, (int)(b.MinX / Cell) - 1), x1 = Math.Min(t._nx - 1, (int)(b.MaxX / Cell) + 1);
            int z0 = Math.Max(0, (int)(b.MinZ / Cell) - 1), z1 = Math.Min(t._nz - 1, (int)(b.MaxZ / Cell) + 1);
            int w = x1 - x0 + 1, hgt = z1 - z0 + 1;
            // distance in from the edge for every cell inside: a chamfer distance transform (two passes)
            var dist = new double[w * hgt];
            var inside = new bool[w * hgt];
            for (var iz = 0; iz < hgt; iz++)
                for (var ix = 0; ix < w; ix++)
                {
                    inside[iz * w + ix] = poly.Contains(new Vec2((x0 + ix) * Cell, (z0 + iz) * Cell));
                    dist[iz * w + ix] = inside[iz * w + ix] ? double.MaxValue : 0;
                }
            const double D1 = Cell, D2 = Cell * 1.41421356;
            for (var iz = 0; iz < hgt; iz++)
                for (var ix = 0; ix < w; ix++)
                {
                    var k = iz * w + ix;
                    if (!inside[k]) continue;
                    var v = dist[k];
                    if (ix > 0) v = Math.Min(v, dist[k - 1] + D1); else v = Math.Min(v, D1);
                    if (iz > 0) v = Math.Min(v, dist[k - w] + D1); else v = Math.Min(v, D1);
                    if (ix > 0 && iz > 0) v = Math.Min(v, dist[k - w - 1] + D2);
                    if (ix < w - 1 && iz > 0) v = Math.Min(v, dist[k - w + 1] + D2);
                    dist[k] = v;
                }
            for (var iz = hgt - 1; iz >= 0; iz--)
                for (var ix = w - 1; ix >= 0; ix--)
                {
                    var k = iz * w + ix;
                    if (!inside[k]) continue;
                    var v = dist[k];
                    if (ix < w - 1) v = Math.Min(v, dist[k + 1] + D1); else v = Math.Min(v, D1);
                    if (iz < hgt - 1) v = Math.Min(v, dist[k + w] + D1); else v = Math.Min(v, D1);
                    if (ix < w - 1 && iz < hgt - 1) v = Math.Min(v, dist[k + w + 1] + D2);
                    if (ix > 0 && iz < hgt - 1) v = Math.Min(v, dist[k + w - 1] + D2);
                    dist[k] = v;
                }
            for (var iz = 0; iz < hgt; iz++)
                for (var ix = 0; ix < w; ix++)
                {
                    var k = iz * w + ix;
                    if (!inside[k]) continue;
                    double px = (x0 + ix) * Cell, pz = (z0 + iz) * Cell;
                    var rise = Smooth((dist[k] - Cell / 2) / ramp);
                    var rolling = 0.55 + 0.45 * noise.Fbm(px / 700, pz / 700, 4);
                    var gi = (z0 + iz) * t._nx + x0 + ix;
                    var hh = peak * rise * rolling;
                    if (hh >= t._grid[gi]) { t._grid[gi] = hh; t._kind[gi] = (byte)(Array.IndexOf(ReliefKinds, a.Kind) + 1); }
                }
        }
        // lakes in raised land lie level, and the land round them slopes down to the water
        for (var k = 0; k < areas.Count; k++)
        {
            var a = areas[k];
            if (!AreaDef.WaterKinds.Contains(a.Kind)) continue;
            var shores = a.Polygon.Select(t.Natural).OrderBy(v => v).ToList();
            if (shores[shores.Count / 5] < 0.5) continue;
            var level = shores[shores.Count / 5] - 0.5;   // a little under most of the shore
            areas[k] = a with { Level = level };
            var poly = new Polygon(a.Polygon);
            var b = poly.Bounds.Grow(90);
            for (var iz = Math.Max(0, (int)(b.MinZ / Cell)); iz <= Math.Min(t._nz - 1, (int)(b.MaxZ / Cell) + 1); iz++)
                for (var ix = Math.Max(0, (int)(b.MinX / Cell)); ix <= Math.Min(t._nx - 1, (int)(b.MaxX / Cell) + 1); ix++)
                {
                    var p = new Vec2(ix * Cell, iz * Cell);
                    ref var cell = ref t._grid[iz * t._nx + ix];
                    if (poly.Contains(p)) { cell = level - 1.2; continue; }
                    var edge = double.MaxValue;
                    for (int i = 0, j = a.Polygon.Count - 1; i < a.Polygon.Count; j = i++) edge = Math.Min(edge, Geo.DistanceToSegment(p, a.Polygon[j], a.Polygon[i]));
                    if (edge < 90) cell = level + 0.6 + (cell - level - 0.6) * Smooth(edge / 90);
                }
        }

        // the roads, most important first
        var order = roads.Select((r, i) => (r, i)).OrderByDescending(x => Priority(x.r.Kind)).ToList();
        var result = new Road[roads.Count];
        var others = new SegmentIndex(48);          // every road's centreline, for the freeways' crossings
        foreach (var r in roads) others.Add(r, null);
        var decks = new SegmentIndex(48);           // freeways already graded, for stacking
        foreach (var (r, i) in order)
        {
            var h = r.Kind == RoadKind.Freeway ? t.GradeFreeway(r, others, decks) : t.GradeRoad(r);
            var road = r with { Heights = h };
            result[i] = road;
            if (r.Kind == RoadKind.Freeway) decks.Add(road, h);
            t._profiled.Add(road, h);
        }
        graded = result.ToList();
        return t;
    }

    private static int Priority(RoadKind k) => k switch
    {
        RoadKind.Freeway => 5, RoadKind.Boulevard => 4, RoadKind.Avenue => 3, RoadKind.Street => 2, RoadKind.Lane => 1, _ => 0,
    };

    private static double[] Cumulative(IReadOnlyList<Vec2> pts)
    {
        var s = new double[pts.Count];
        for (var i = 1; i < pts.Count; i++) s[i] = s[i - 1] + Vec2.Distance(pts[i - 1], pts[i]);
        return s;
    }

    private static double[] MovingAverage(double[] h, double[] s, double window)
    {
        var res = new double[h.Length];
        int lo = 0, hi = 0;
        double sum = 0;
        for (var i = 0; i < h.Length; i++)
        {
            while (hi < h.Length && s[hi] - s[i] <= window / 2) sum += h[hi++];
            while (s[i] - s[lo] > window / 2) sum -= h[lo++];
            res[i] = sum / (hi - lo);
        }
        return res;
    }

    /// <summary>
    /// Within the grade both ways (cuts and fills), pinned points kept. Between pins the road stays
    /// inside the band the grade allows from every pin; where two pins are too far apart in height for
    /// the grade (a short road up a steep hill) it climbs evenly between them instead of in one jump.
    /// </summary>
    private static void LimitGrade(double[] h, double[] s, double g, bool[]? pinned)
    {
        var pins = pinned is null ? new List<int>() : Enumerable.Range(0, h.Length).Where(i => pinned[i]).ToList();
        var held = pinned is null ? null : (bool[])pinned.Clone();   // pins, and points on an even climb between conflicting pins
        if (pins.Count > 0)
        {
            for (var i = 0; i < h.Length; i++)
            {
                if (pinned![i]) continue;
                double lower = double.MinValue, upper = double.MaxValue;
                foreach (var p in pins)
                {
                    var run = Math.Abs(s[i] - s[p]);
                    lower = Math.Max(lower, h[p] - g * run);
                    upper = Math.Min(upper, h[p] + g * run);
                }
                if (lower <= upper) { h[i] = Math.Clamp(h[i], lower, upper); continue; }
                // no grade fits: an even climb between the pins either side
                int before = pins.LastOrDefault(p => p < i, -1), after = pins.FirstOrDefault(p => p > i, -1);
                if (before < 0 || after < 0) { h[i] = Math.Clamp(h[i], Math.Min(lower, upper), Math.Max(lower, upper)); continue; }
                var t = (s[i] - s[before]) / Math.Max(1e-6, s[after] - s[before]);
                h[i] = h[before] + (h[after] - h[before]) * t;
                held![i] = true;
            }
        }
        for (var pass = 0; pass < 3; pass++)
        {
            for (var i = 1; i < h.Length; i++)
                if (held?[i] != true) h[i] = Math.Clamp(h[i], h[i - 1] - g * (s[i] - s[i - 1]), h[i - 1] + g * (s[i] - s[i - 1]));
            for (var i = h.Length - 2; i >= 0; i--)
                if (held?[i] != true) h[i] = Math.Clamp(h[i], h[i + 1] - g * (s[i + 1] - s[i]), h[i + 1] + g * (s[i + 1] - s[i]));
        }
    }

    private double[] GradeRoad(Road r)
    {
        var s = Cumulative(r.Points);
        var h = MovingAverage(r.Points.Select(Natural).ToArray(), s, r.Kind >= RoadKind.Avenue ? 80 : 40);
        // where it meets a road already graded, it takes that road's height
        var pinned = new bool[h.Length];
        for (var i = 0; i < h.Length; i++)
            foreach (var seg in _profiled.Near(r.Points[i]))
            {
                if (seg.Road.Kind == RoadKind.Freeway) continue;   // freeways cross over, they do not meet
                var (d, tt) = Geo.SegmentDistance(r.Points[i], seg.A, seg.B);
                if (d > (seg.Half + r.Width / 2) * 0.9) continue;
                h[i] = seg.Ha + (seg.Hb - seg.Ha) * tt;
                pinned[i] = true;
                break;
            }
        LimitGrade(h, s, Grade(r.Kind), pinned);
        return h;
    }

    private double[] GradeFreeway(Road r, SegmentIndex others, SegmentIndex decks)
    {
        var s = Cumulative(r.Points);
        // through the hills a freeway runs low, in cuts, rather than over the tops
        var h = MovingAverage(r.Points.Select(p => Natural(p) * 0.45).ToArray(), s, 240);
        LimitGrade(h, s, Grade(RoadKind.Freeway), null);
        // over what it crosses: streets, and freeways graded before it (stacked a level higher)
        var need = new double[h.Length];
        for (var i = 0; i < h.Length; i++)
        {
            var p = r.Points[i];
            foreach (var seg in others.Near(p))
            {
                if (ReferenceEquals(seg.Road, r) || seg.Road.Id == r.Id || seg.Road.Kind == RoadKind.Freeway) continue;
                if (Geo.SegmentDistance(p, seg.A, seg.B).D >= seg.Half + r.Width / 2 + 6) continue;
                // over the street, unless the freeway runs in a cut deep enough for the street to bridge it
                if (h[i] > Natural(p) - Clearance) need[i] = Math.Max(need[i], Natural(p) + Clearance);
                break;
            }
            foreach (var seg in decks.Near(p))
            {
                if (seg.Road.Id == r.Id) continue;
                var (d, tt) = Geo.SegmentDistance(p, seg.A, seg.B);
                if (d < seg.Half + r.Width / 2 + 6) need[i] = Math.Max(need[i], seg.Ha + (seg.Hb - seg.Ha) * tt + Clearance);
            }
        }
        for (var i = 0; i < h.Length; i++) h[i] = Math.Max(h[i], need[i]);
        // ramps: never drop faster than the grade away from a deck
        var g = Grade(RoadKind.Freeway);
        for (var i = 1; i < h.Length; i++) h[i] = Math.Max(h[i], h[i - 1] - g * (s[i] - s[i - 1]));
        for (var i = h.Length - 2; i >= 0; i--) h[i] = Math.Max(h[i], h[i + 1] - g * (s[i + 1] - s[i]));
        return h;
    }

    /// <summary>Road centreline segments (with heights when graded), bucketed.</summary>
    private sealed class SegmentIndex
    {
        public readonly record struct Seg(Road Road, Vec2 A, Vec2 B, double Half, double Ha, double Hb);
        private readonly double _cell;
        private readonly Dictionary<(int, int), List<Seg>> _cells = new();
        public SegmentIndex(double cell) => _cell = cell;

        public void Add(Road r, double[]? heights)
        {
            for (var i = 0; i < r.Points.Count - 1; i++)
            {
                Vec2 a = r.Points[i], b = r.Points[i + 1];
                var seg = new Seg(r, a, b, r.Width / 2, heights?[i] ?? 0, heights?[i + 1] ?? 0);
                var m = r.Width / 2 + 24;
                for (var cx = (int)Math.Floor((Math.Min(a.X, b.X) - m) / _cell); cx <= (int)Math.Floor((Math.Max(a.X, b.X) + m) / _cell); cx++)
                    for (var cz = (int)Math.Floor((Math.Min(a.Z, b.Z) - m) / _cell); cz <= (int)Math.Floor((Math.Max(a.Z, b.Z) + m) / _cell); cz++)
                    {
                        if (!_cells.TryGetValue((cx, cz), out var list)) _cells[(cx, cz)] = list = new();
                        list.Add(seg);
                    }
            }
        }

        public List<Seg> Near(Vec2 p) => _cells.TryGetValue(((int)Math.Floor(p.X / _cell), (int)Math.Floor(p.Z / _cell)), out var l) ? l : Empty;
        private static readonly List<Seg> Empty = new();
    }
}

/// <summary>Smooth value noise with octaves; seeded, the same on every platform.</summary>
public sealed class ValueNoise
{
    private readonly ulong _seed;
    public ValueNoise(ulong seed) => _seed = seed;

    private double Lattice(long x, long z)
    {
        var h = (ulong)(x * 73856093L) ^ (ulong)(z * 19349663L) ^ _seed;
        h ^= h >> 33; h *= 0xff51afd7ed558ccdUL; h ^= h >> 33; h *= 0xc4ceb9fe1a85ec53UL; h ^= h >> 33;
        return (h >> 11) * (1.0 / (1UL << 53));
    }

    public double Sample(double x, double z)
    {
        long ix = (long)Math.Floor(x), iz = (long)Math.Floor(z);
        double fx = x - ix, fz = z - iz;
        fx = fx * fx * (3 - 2 * fx); fz = fz * fz * (3 - 2 * fz);
        var a = Lattice(ix, iz); var b = Lattice(ix + 1, iz); var c = Lattice(ix, iz + 1); var d = Lattice(ix + 1, iz + 1);
        return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz;
    }

    /// <summary>0..1, octaves of half the size and half the weight.</summary>
    public double Fbm(double x, double z, int octaves)
    {
        double sum = 0, weight = 1, total = 0;
        for (var o = 0; o < octaves; o++)
        {
            sum += Sample(x, z) * weight;
            total += weight;
            weight *= 0.5; x *= 2.03; z *= 2.03;
        }
        return sum / total;
    }
}
