using Godot;

namespace Flash.World;

/// <summary>
/// The county's dressing as low-poly meshes with their colours in the vertices, made once and drawn
/// as MultiMeshes by the thousand: a round street tree (a trunk and a lumpy canopy), a palm (a
/// curved ringed trunk and drooping fronds), a pine in tiers, a shrub, a rooftop water tower, an air
/// conditioner, a beach umbrella over its towel, a lifeguard's hut. Instance colours tint them (and
/// their alpha tells the blockout shader: no facade).
/// </summary>
public static class Flora
{
    public static readonly Lazy<ArrayMesh> Tree = new(MakeTree);
    public static readonly Lazy<ArrayMesh> Palm = new(MakePalm);
    public static readonly Lazy<ArrayMesh> Pine = new(MakePine);
    public static readonly Lazy<ArrayMesh> WaterTower = new(MakeWaterTower);
    public static readonly Lazy<ArrayMesh> AirCon = new(MakeAirCon);
    /// <summary>A shrub or a low oak on the hills: lumps sitting on the ground, about a metre across at scale 1.</summary>
    public static readonly Lazy<ArrayMesh> Shrub = new(MakeShrub);
    /// <summary>Beach umbrellas, striped white and a colour, each over a towel; three of them.</summary>
    public static readonly Lazy<ArrayMesh>[] Umbrella =
    {
        new(() => MakeUmbrella(C("#e8553f"), C("#3f8fe0"))), new(() => MakeUmbrella(C("#2fb5a8"), C("#f2c232"))), new(() => MakeUmbrella(C("#f2c232"), C("#ff7bc2"))),
    };
    /// <summary>The pier's Ferris wheel: two pink rims on spokes, gondolas, an A-frame either side; its axle along Z, about 28 m tall.</summary>
    public static readonly Lazy<ArrayMesh> FerrisWheel = new(MakeFerrisWheel);
    /// <summary>A street lamp's post, its arm and head reaching out along +X (the head 1.1 m out, about 6.2 m up).</summary>
    public static readonly Lazy<ArrayMesh> LampPost = new(MakeLampPost);
    /// <summary>A lifeguard's hut on its legs, its ramp toward the sea (+Z).</summary>
    public static readonly Lazy<ArrayMesh> Hut = new(MakeHut);

    private static ArrayMesh MakeUmbrella(Color stripe, Color towel)
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        Tube(st, Vector3.Zero, new Vector3(0.12f, 2.35f, 0.05f), 0.04f, 0.035f, 4, C("#efe8dc"));
        const int sides = 8;
        var apex = new Vector3(0.12f, 2.5f, 0.05f);
        for (var i = 0; i < sides; i++)
        {
            float t0 = i * Mathf.Tau / sides, t1 = (i + 1) * Mathf.Tau / sides;
            var p0 = apex + new Vector3(Mathf.Cos(t0) * 1.25f, -0.45f, Mathf.Sin(t0) * 1.25f);
            var p1 = apex + new Vector3(Mathf.Cos(t1) * 1.25f, -0.45f, Mathf.Sin(t1) * 1.25f);
            var c = i % 2 == 0 ? stripe : C("#fbf6ec");
            Tri(st, p0, apex, p1, c, c, c);
            Tri(st, p0, p1, apex - Vector3.Up * 0.05f, c.Darkened(0.35f), c.Darkened(0.35f), c.Darkened(0.35f));   // its shaded underside
        }
        // the towel beside it, flat on the sand
        Vector3[] q = { new(0.4f, 0.03f, -0.4f), new(1.3f, 0.03f, -0.4f), new(1.3f, 0.03f, 1.4f), new(0.4f, 0.03f, 1.4f) };
        Tri(st, q[0], q[2], q[1], towel, towel, towel);
        Tri(st, q[0], q[3], q[2], towel, towel, towel);
        return Commit(st);
    }

    private static ArrayMesh MakeLampPost()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var paint = C("#3d4a45");
        Tube(st, Vector3.Zero, new Vector3(0, 6.3f, 0), 0.1f, 0.07f, 6, paint);
        Tube(st, new Vector3(0, 6.05f, 0), new Vector3(1.15f, 6.35f, 0), 0.05f, 0.045f, 4, paint);
        Box(st, new Vector3(1.1f, 6.08f, 0), new Vector3(0.32f, 0, 0.17f), 0.2f, paint, C("#4a5852"));
        return Commit(st);
    }

    private static ArrayMesh MakeFerrisWheel()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        const float r = 12.5f, hub = 14.5f;
        var centre = new Vector3(0, hub, 0);
        var pink = C("#e55aa0"); var white = C("#f6efe6"); var steel = C("#d9d4cc");
        const int n = 28;
        foreach (var z in new[] { -1.3f, 1.3f })
        {
            for (var i = 0; i < n; i++)
            {
                float a0 = i * Mathf.Tau / n, a1 = (i + 1) * Mathf.Tau / n;
                Tube(st, centre + new Vector3(Mathf.Cos(a0) * r, Mathf.Sin(a0) * r, z), centre + new Vector3(Mathf.Cos(a1) * r, Mathf.Sin(a1) * r, z), 0.28f, 0.28f, 5, pink);
            }
            for (var i = 0; i < 14; i++)
            {
                var a = i * Mathf.Tau / 14;
                Tube(st, centre + new Vector3(0, 0, z), centre + new Vector3(Mathf.Cos(a) * r, Mathf.Sin(a) * r, z), 0.09f, 0.09f, 4, white);
            }
            // the A-frame
            Tube(st, new Vector3(-7.5f, 0, z * 1.6f), centre + new Vector3(0, 0, z * 1.2f), 0.4f, 0.3f, 5, steel);
            Tube(st, new Vector3(7.5f, 0, z * 1.6f), centre + new Vector3(0, 0, z * 1.2f), 0.4f, 0.3f, 5, steel);
        }
        Tube(st, centre + new Vector3(0, 0, -2.2f), centre + new Vector3(0, 0, 2.2f), 0.9f, 0.9f, 8, white);   // the hub
        Color[] cabins = { C("#3f8fe0"), C("#f2c232"), C("#2fb5a8"), C("#ff7bc2") };
        for (var i = 0; i < 14; i++)
        {
            var a = (i + 0.5f) * Mathf.Tau / 14;
            var at = centre + new Vector3(Mathf.Cos(a) * r, Mathf.Sin(a) * r - 1.9f, 0);   // hanging under the rim
            Box(st, at, new Vector3(0.8f, 0, 0.9f), 1.5f, cabins[i % 4], white);
        }
        return Commit(st);
    }

    private static void Box(SurfaceTool st, Vector3 at, Vector3 half, float height, Color side, Color top)
    {
        var b = new[] { at + new Vector3(-half.X, 0, -half.Z), at + new Vector3(half.X, 0, -half.Z), at + new Vector3(half.X, 0, half.Z), at + new Vector3(-half.X, 0, half.Z) };
        var up = Vector3.Up * height;
        for (var i = 0; i < 4; i++)
        {
            var a0 = b[i]; var a1 = b[(i + 1) % 4];
            Tri(st, a0, a1 + up, a1, side, side, side);
            Tri(st, a0, a0 + up, a1 + up, side, side, side);
        }
        Tri(st, b[0] + up, b[2] + up, b[1] + up, top, top, top);
        Tri(st, b[0] + up, b[3] + up, b[2] + up, top, top, top);
    }

    private static ArrayMesh MakeHut()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var wood = C("#c9a77a");
        foreach (var (x, z) in new[] { (-1.1f, -0.9f), (1.1f, -0.9f), (1.1f, 0.9f), (-1.1f, 0.9f) })
            Tube(st, new Vector3(x, 0, z), new Vector3(x, 1.7f, z), 0.08f, 0.08f, 4, wood);
        Box(st, new Vector3(0, 1.6f, 0), new Vector3(1.3f, 0, 1.1f), 0.15f, wood, wood);   // the deck
        Box(st, new Vector3(0, 1.75f, -0.15f), new Vector3(1.0f, 0, 0.8f), 1.8f, C("#8fd0e8"), C("#8fd0e8"));
        Box(st, new Vector3(0, 3.55f, -0.15f), new Vector3(1.25f, 0, 1.05f), 0.22f, C("#e0473f"), C("#f2efe8"));   // the roof
        // the ramp down to the sand, toward the sea
        Vector3 r0 = new(-0.45f, 1.7f, 1.1f), r1 = new(0.45f, 1.7f, 1.1f), r2 = new(0.45f, 0.02f, 3.6f), r3 = new(-0.45f, 0.02f, 3.6f);
        Tri(st, r0, r1, r2, wood, wood, wood); Tri(st, r0, r2, r3, wood, wood, wood);
        Tri(st, r0, r2, r1, wood, wood, wood); Tri(st, r0, r3, r2, wood, wood, wood);
        return Commit(st);
    }

    private static ArrayMesh MakeShrub()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        Blob(st, new Vector3(0, 0.55f, 0), new Vector3(1f, 0.7f, 1f), C("#9aa65a"), C("#56622f"), 11);
        Blob(st, new Vector3(0.55f, 0.4f, 0.3f), new Vector3(0.65f, 0.5f, 0.65f), C("#8f9c52"), C("#525d2c"), 12);
        Blob(st, new Vector3(-0.45f, 0.45f, -0.35f), new Vector3(0.6f, 0.5f, 0.6f), C("#a2ac60"), C("#5a6531"), 13);
        return Commit(st);
    }

    private static Color C(string html) => Color.FromHtml(html);

    private static void Tri(SurfaceTool st, Vector3 a, Vector3 b, Vector3 c, Color ca, Color cb, Color cc)
    {
        var n = (b - a).Cross(c - a).Normalized();
        st.SetNormal(n); st.SetColor(ca); st.AddVertex(a);
        st.SetNormal(n); st.SetColor(cb); st.AddVertex(b);
        st.SetNormal(n); st.SetColor(cc); st.AddVertex(c);
    }

    /// <summary>A tapered n-sided tube from <paramref name="a"/> to <paramref name="b"/>.</summary>
    private static void Tube(SurfaceTool st, Vector3 a, Vector3 b, float ra, float rb, int sides, Color colour, Color? ring = null)
    {
        var up = (b - a).Normalized();
        var side = up.Cross(Mathf.Abs(up.Y) > 0.9f ? Vector3.Right : Vector3.Up).Normalized();
        var fwd = up.Cross(side);
        for (var i = 0; i < sides; i++)
        {
            float t0 = i * Mathf.Tau / sides, t1 = (i + 1) * Mathf.Tau / sides;
            Vector3 d0 = side * Mathf.Cos(t0) + fwd * Mathf.Sin(t0), d1 = side * Mathf.Cos(t1) + fwd * Mathf.Sin(t1);
            Vector3 p0 = a + d0 * ra, p1 = a + d1 * ra, q0 = b + d0 * rb, q1 = b + d1 * rb;
            var top = ring ?? colour;
            st.SetNormal(d0); st.SetColor(colour); st.AddVertex(p0);
            st.SetNormal(d1); st.SetColor(colour); st.AddVertex(p1);
            st.SetNormal(d1); st.SetColor(top); st.AddVertex(q1);
            st.SetNormal(d0); st.SetColor(colour); st.AddVertex(p0);
            st.SetNormal(d1); st.SetColor(top); st.AddVertex(q1);
            st.SetNormal(d0); st.SetColor(top); st.AddVertex(q0);
        }
    }

    /// <summary>A lumpy blob: an icosphere pushed in and out by a hash, lighter on top.</summary>
    private static void Blob(SurfaceTool st, Vector3 c, Vector3 r, Color top, Color bottom, int seed)
    {
        var t = (1 + Mathf.Sqrt(5)) / 2;
        var v = new List<Vector3>
        {
            new(-1, t, 0), new(1, t, 0), new(-1, -t, 0), new(1, -t, 0), new(0, -1, t), new(0, 1, t),
            new(0, -1, -t), new(0, 1, -t), new(t, 0, -1), new(t, 0, 1), new(-t, 0, -1), new(-t, 0, 1),
        };
        var f = new List<(int, int, int)>
        {
            (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
            (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
        };
        // one subdivision
        var mids = new Dictionary<(int, int), int>();
        int Mid(int a, int b)
        {
            var k = a < b ? (a, b) : (b, a);
            if (mids.TryGetValue(k, out var m)) return m;
            v.Add((v[a] + v[b]) / 2);
            return mids[k] = v.Count - 1;
        }
        var faces = new List<(int, int, int)>();
        foreach (var (a, b, cc) in f)
        {
            int ab = Mid(a, b), bc = Mid(b, cc), ca = Mid(cc, a);
            faces.AddRange(new[] { (a, ab, ca), (b, bc, ab), (cc, ca, bc), (ab, bc, ca) });
        }
        var pts = v.Select((p, i) =>
        {
            var n = p.Normalized();
            var bump = 0.82f + 0.36f * Mathf.Abs(Mathf.Sin(i * 12.9898f + seed * 78.233f) * 43758.5453f % 1f);
            return c + new Vector3(n.X * r.X, n.Y * r.Y, n.Z * r.Z) * bump;
        }).ToList();
        foreach (var (a, b, cc) in faces)
        {
            Color Col(int i) => bottom.Lerp(top, Mathf.Clamp(((pts[i].Y - c.Y) / r.Y + 1) / 2, 0, 1));
            Tri(st, pts[a], pts[b], pts[cc], Col(a), Col(b), Col(cc));
        }
    }

    private static ArrayMesh Commit(SurfaceTool st) { st.Index(); return st.Commit(); }

    private static ArrayMesh MakeTree()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        Tube(st, Vector3.Zero, new Vector3(0.1f, 2.6f, 0), 0.24f, 0.15f, 6, C("#6e5038"));
        Tube(st, new Vector3(0.05f, 1.9f, 0), new Vector3(0.9f, 3.0f, 0.3f), 0.1f, 0.06f, 5, C("#6e5038"));
        Blob(st, new Vector3(0.1f, 3.9f, 0), new Vector3(2.1f, 1.7f, 2.1f), C("#86b552"), C("#4a7434"), 1);
        Blob(st, new Vector3(1.1f, 3.4f, 0.5f), new Vector3(1.4f, 1.2f, 1.4f), C("#7aac4c"), C("#466e31"), 2);
        Blob(st, new Vector3(-0.8f, 3.5f, -0.6f), new Vector3(1.5f, 1.25f, 1.5f), C("#80b04f"), C("#486f32"), 3);
        return Commit(st);
    }

    private static ArrayMesh MakePalm()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        // a ringed trunk with a lean
        Vector3 prev = Vector3.Zero;
        for (var i = 1; i <= 8; i++)
        {
            var y = i * 1.25f;
            var p = new Vector3(0.05f * y * y / 10f, y, 0);
            Tube(st, prev, p, 0.3f - 0.012f * i, 0.29f - 0.012f * (i + 1), 6, C("#8c6c4c"), C("#a3835f"));
            prev = p;
        }
        var top = prev;
        Blob(st, top + new Vector3(0, -0.2f, 0), new Vector3(0.55f, 0.45f, 0.55f), C("#6b5a30"), C("#4a3d22"), 7);
        // fronds: drooping strips
        for (var k = 0; k < 9; k++)
        {
            var a = k * Mathf.Tau / 9 + 0.3f;
            var dir = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
            var side = new Vector3(-dir.Z, 0, dir.X);
            var len = 3.4f + (k % 3) * 0.4f;
            var pts = new List<Vector3>();
            for (var s = 0; s <= 4; s++)
            {
                var u = s / 4f;
                pts.Add(top + dir * (len * u) + Vector3.Up * (0.6f * u - 2.0f * u * u));
            }
            for (var s = 0; s < 4; s++)
            {
                var w0 = 0.55f * Mathf.Sin(Mathf.Pi * (s / 4f + 0.08f)); var w1 = 0.55f * Mathf.Sin(Mathf.Pi * ((s + 1) / 4f + 0.02f));
                Color c0 = C("#5d9a3e"), c1 = C("#4e8836");
                Tri(st, pts[s] - side * w0, pts[s] + side * w0, pts[s + 1] + side * w1, c0, c0, c1);
                Tri(st, pts[s] - side * w0, pts[s + 1] + side * w1, pts[s + 1] - side * w1, c0, c1, c1);
            }
        }
        return Commit(st);
    }

    private static ArrayMesh MakePine()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        Tube(st, Vector3.Zero, new Vector3(0, 2.5f, 0), 0.3f, 0.2f, 6, C("#5c4230"));
        // three tiers of cones, each a little smaller and higher
        for (var tier = 0; tier < 3; tier++)
        {
            var y0 = 1.6f + tier * 2.4f; var r = 2.6f - tier * 0.65f; var h = 3.6f - tier * 0.4f;
            var apex = new Vector3(0, y0 + h, 0);
            const int sides = 9;
            for (var i = 0; i < sides; i++)
            {
                float t0 = i * Mathf.Tau / sides, t1 = (i + 1) * Mathf.Tau / sides;
                var p0 = new Vector3(Mathf.Cos(t0) * r, y0, Mathf.Sin(t0) * r);
                var p1 = new Vector3(Mathf.Cos(t1) * r, y0, Mathf.Sin(t1) * r);
                Tri(st, p0, apex, p1, C("#2f5a30"), C("#4c7c3c"), C("#2f5a30"));
                Tri(st, p0, p1, new Vector3(0, y0 + 0.4f, 0), C("#23452a"), C("#23452a"), C("#23452a"));
            }
        }
        return Commit(st);
    }

    private static ArrayMesh MakeWaterTower()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        foreach (var (x, z) in new[] { (-0.9f, -0.9f), (0.9f, -0.9f), (0.9f, 0.9f), (-0.9f, 0.9f) })
            Tube(st, new Vector3(x, 0, z), new Vector3(x * 0.9f, 1.4f, z * 0.9f), 0.09f, 0.08f, 4, C("#4a3b30"));
        Tube(st, new Vector3(0, 1.4f, 0), new Vector3(0, 3.8f, 0), 1.35f, 1.35f, 10, C("#9c6f47"), C("#b07f53"));
        // the conical lid
        const int sides = 10;
        var apex = new Vector3(0, 4.7f, 0);
        for (var i = 0; i < sides; i++)
        {
            float t0 = i * Mathf.Tau / sides, t1 = (i + 1) * Mathf.Tau / sides;
            var p0 = new Vector3(Mathf.Cos(t0) * 1.45f, 3.8f, Mathf.Sin(t0) * 1.45f);
            var p1 = new Vector3(Mathf.Cos(t1) * 1.45f, 3.8f, Mathf.Sin(t1) * 1.45f);
            Tri(st, p0, apex, p1, C("#5b4436"), C("#6d5242"), C("#5b4436"));
        }
        return Commit(st);
    }

    private static ArrayMesh MakeAirCon()
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var c = C("#c9c6bf"); var top = C("#e2dfd8");
        Vector3 h = new(0.9f, 0, 0.65f);
        var y = 0.9f;
        var b = new[] { new Vector3(-h.X, 0, -h.Z), new Vector3(h.X, 0, -h.Z), new Vector3(h.X, 0, h.Z), new Vector3(-h.X, 0, h.Z) };
        for (var i = 0; i < 4; i++)
        {
            var a0 = b[i]; var a1 = b[(i + 1) % 4];
            Tri(st, a0, a1 + Vector3.Up * y, a1, c, c, c);
            Tri(st, a0, a0 + Vector3.Up * y, a1 + Vector3.Up * y, c, c, c);
        }
        Tri(st, b[0] + Vector3.Up * y, b[2] + Vector3.Up * y, b[1] + Vector3.Up * y, top, top, top);
        Tri(st, b[0] + Vector3.Up * y, b[3] + Vector3.Up * y, b[2] + Vector3.Up * y, top, top, top);
        // the fan on top
        Tube(st, new Vector3(0.3f, y, 0), new Vector3(0.3f, y + 0.12f, 0), 0.4f, 0.4f, 8, C("#6c6a66"));
        return Commit(st);
    }
}
