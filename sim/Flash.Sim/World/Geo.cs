namespace Flash.Sim.World;

/// <summary>A point or vector on the county's ground plane, in metres: X east, Z south.</summary>
public readonly record struct Vec2(double X, double Z)
{
    public static Vec2 operator +(Vec2 a, Vec2 b) => new(a.X + b.X, a.Z + b.Z);
    public static Vec2 operator -(Vec2 a, Vec2 b) => new(a.X - b.X, a.Z - b.Z);
    public static Vec2 operator *(Vec2 a, double k) => new(a.X * k, a.Z * k);
    public double Length => Math.Sqrt(X * X + Z * Z);
    public double Dot(Vec2 b) => X * b.X + Z * b.Z;
    public Vec2 Normalized() { var l = Length; return l > 1e-12 ? new Vec2(X / l, Z / l) : new Vec2(1, 0); }
    /// <summary>Turned a quarter to the left (X east, Z south: from east to north).</summary>
    public Vec2 Perp => new(Z, -X);
    public static double Distance(Vec2 a, Vec2 b) => (a - b).Length;
    public static Vec2 Lerp(Vec2 a, Vec2 b, double t) => a + (b - a) * t;
    public override string ToString() => $"({X:0.#}, {Z:0.#})";
}

/// <summary>An axis-aligned box on the ground plane.</summary>
public readonly record struct Box2(double MinX, double MinZ, double MaxX, double MaxZ)
{
    public bool Contains(Vec2 p) => p.X >= MinX && p.X <= MaxX && p.Z >= MinZ && p.Z <= MaxZ;
    public bool Overlaps(Box2 b) => MinX <= b.MaxX && b.MinX <= MaxX && MinZ <= b.MaxZ && b.MinZ <= MaxZ;
    public Box2 Grow(double m) => new(MinX - m, MinZ - m, MaxX + m, MaxZ + m);
    public static Box2 Of(IEnumerable<Vec2> pts)
    {
        double a = double.MaxValue, b = double.MaxValue, c = double.MinValue, d = double.MinValue;
        foreach (var p in pts) { a = Math.Min(a, p.X); b = Math.Min(b, p.Z); c = Math.Max(c, p.X); d = Math.Max(d, p.Z); }
        return new Box2(a, b, c, d);
    }
}

/// <summary>A closed polygon with its bounds, for quick inside tests.</summary>
public sealed class Polygon
{
    public IReadOnlyList<Vec2> Points { get; }
    public Box2 Bounds { get; }

    public Polygon(IReadOnlyList<Vec2> points)
    {
        Points = points;
        Bounds = Box2.Of(points);
    }

    public bool Contains(Vec2 p) => Bounds.Contains(p) && Geo.Inside(p, Points);
}

public static class Geo
{
    /// <summary>
    /// A centripetal Catmull-Rom curve through the control points, sampled about every
    /// <paramref name="step"/> metres. Centripetal (not the uniform kind): unevenly spaced points
    /// never make it loop or overshoot. Closed curves come back to the first point.
    /// </summary>
    public static List<Vec2> CatmullRom(IReadOnlyList<Vec2> ctrl, double step, bool closed)
    {
        if (ctrl.Count < 2) return ctrl.ToList();
        var p = new List<Vec2>();
        if (closed) { p.Add(ctrl[^1]); p.AddRange(ctrl); p.Add(ctrl[0]); p.Add(ctrl[1]); }
        else { p.Add(ctrl[0] * 2 - ctrl[1]); p.AddRange(ctrl); p.Add(ctrl[^1] * 2 - ctrl[^2]); }
        var res = new List<Vec2>();
        for (var i = 1; i < p.Count - 2; i++)
        {
            Vec2 p0 = p[i - 1], p1 = p[i], p2 = p[i + 1], p3 = p[i + 2];
            double Knot(Vec2 a, Vec2 b) => Math.Max(1e-6, Math.Sqrt(Vec2.Distance(a, b)));
            double t0 = 0, t1 = t0 + Knot(p0, p1), t2 = t1 + Knot(p1, p2), t3 = t2 + Knot(p2, p3);
            var n = Math.Max(2, (int)(Vec2.Distance(p1, p2) / step));
            for (var k = 0; k < n; k++)
            {
                var t = t1 + (t2 - t1) * k / n;
                var a1 = p0 * ((t1 - t) / (t1 - t0)) + p1 * ((t - t0) / (t1 - t0));
                var a2 = p1 * ((t2 - t) / (t2 - t1)) + p2 * ((t - t1) / (t2 - t1));
                var a3 = p2 * ((t3 - t) / (t3 - t2)) + p3 * ((t - t2) / (t3 - t2));
                var b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0));
                var b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1));
                res.Add(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)));
            }
        }
        res.Add(closed ? res[0] : ctrl[^1]);
        return res;
    }

    /// <summary>Straight segments through the points, split about every <paramref name="step"/> metres.</summary>
    public static List<Vec2> Densify(IReadOnlyList<Vec2> pts, double step, bool closed)
    {
        var res = new List<Vec2>();
        var n = closed ? pts.Count : pts.Count - 1;
        for (var i = 0; i < n; i++)
        {
            Vec2 a = pts[i], b = pts[(i + 1) % pts.Count];
            var k = Math.Max(1, (int)(Vec2.Distance(a, b) / step));
            for (var j = 0; j < k; j++) res.Add(Vec2.Lerp(a, b, (double)j / k));
        }
        res.Add(closed ? pts[0] : pts[^1]);
        return res;
    }

    /// <summary>Even-odd point in polygon.</summary>
    public static bool Inside(Vec2 p, IReadOnlyList<Vec2> poly)
    {
        var c = false;
        for (int i = 0, j = poly.Count - 1; i < poly.Count; j = i++)
        {
            Vec2 a = poly[i], b = poly[j];
            if ((a.Z > p.Z) != (b.Z > p.Z) && p.X < (b.X - a.X) * (p.Z - a.Z) / (b.Z - a.Z) + a.X) c = !c;
        }
        return c;
    }

    /// <summary>Distance from p to segment a-b, and where along it (0 at a, 1 at b) the nearest point is.</summary>
    public static (double D, double T) SegmentDistance(Vec2 p, Vec2 a, Vec2 b)
    {
        var ab = b - a;
        var l2 = ab.Dot(ab);
        var t = l2 > 1e-12 ? Math.Clamp((p - a).Dot(ab) / l2, 0, 1) : 0;
        return ((p - (a + ab * t)).Length, t);
    }

    public static double DistanceToSegment(Vec2 p, Vec2 a, Vec2 b)
    {
        var ab = b - a;
        var l2 = ab.Dot(ab);
        var t = l2 > 1e-12 ? Math.Clamp((p - a).Dot(ab) / l2, 0, 1) : 0;
        return (p - (a + ab * t)).Length;
    }

    /// <summary>The parts of segment a-b inside the polygon, as parameter intervals of the segment (0..1).</summary>
    public static List<(double T0, double T1)> ClipSegment(Vec2 a, Vec2 b, IReadOnlyList<Vec2> poly)
    {
        var ts = new List<double> { 0, 1 };
        var d = b - a;
        for (int i = 0, j = poly.Count - 1; i < poly.Count; j = i++)
        {
            Vec2 c = poly[j], e = poly[i] - poly[j];
            var den = d.X * e.Z - d.Z * e.X;
            if (Math.Abs(den) < 1e-12) continue;
            var ac = c - a;
            var t = (ac.X * e.Z - ac.Z * e.X) / den;
            var u = (ac.X * d.Z - ac.Z * d.X) / den;
            if (t > 0 && t < 1 && u >= 0 && u <= 1) ts.Add(t);
        }
        ts.Sort();
        var res = new List<(double, double)>();
        for (var i = 0; i < ts.Count - 1; i++)
        {
            if (ts[i + 1] - ts[i] < 1e-9) continue;
            if (Inside(Vec2.Lerp(a, b, (ts[i] + ts[i + 1]) / 2), poly)) res.Add((ts[i], ts[i + 1]));
        }
        return res;
    }

    public static double Length(IReadOnlyList<Vec2> pts)
    {
        var l = 0.0;
        for (var i = 1; i < pts.Count; i++) l += Vec2.Distance(pts[i - 1], pts[i]);
        return l;
    }

    /// <summary>The four corners of a rectangle centred on c, w along the direction <paramref name="along"/>, d across.</summary>
    public static Vec2[] Rect(Vec2 c, Vec2 along, double w, double d)
    {
        var u = along.Normalized();
        var v = u.Perp;
        return new[] { c - u * (w / 2) - v * (d / 2), c + u * (w / 2) - v * (d / 2), c + u * (w / 2) + v * (d / 2), c - u * (w / 2) + v * (d / 2) };
    }
}
