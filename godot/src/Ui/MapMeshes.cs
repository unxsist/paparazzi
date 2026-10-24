using Flash.Sim.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The county as 2D triangle meshes in county metres, built once per county: the ground (land,
/// areas, neighbourhoods, water), the roads as ribbons of their real width, the buildings. The big
/// map and the minimap draw them scaled and turned: a few draws for the whole county.
/// </summary>
public static class MapMeshes
{
    public static readonly Dictionary<string, Color> AreaColours = new()
    {
        ["hills"] = new("#c4bd86"), ["mountains"] = new("#a99d78"), ["desert"] = new("#ecd3a0"), ["island"] = new("#d3e3a6"),
        ["peninsula"] = new("#cdc48e"), ["lake"] = new("#5fb4d0"), ["marina"] = new("#4fa9c8"), ["harbour"] = new("#4fa9c8"),
        ["park"] = new("#b2cf8c"), ["golf"] = new("#a9d68a"), ["cemetery"] = new("#b5cf98"), ["airport"] = new("#dcd6ca"),
        ["port"] = new("#cfcac2"), ["oilfield"] = new("#d9c9a6"), ["dry_lake"] = new("#f4ead6"), ["track"] = new("#c9a77a"),
        ["stadium"] = new("#e8e2d4"), ["lot"] = new("#e8dcc4"), ["pool"] = new("#7ed3e6"), ["beach"] = new("#f4dba2"),
    };

    public static readonly Color Sea = new("#4fa9c8");

    public static readonly Dictionary<RoadKind, Color> RoadColours = new()
    {
        [RoadKind.Channel] = new("#c8c2b4"), [RoadKind.Lane] = new("#ffffff"), [RoadKind.Street] = new("#ffffff"),
        [RoadKind.Avenue] = new("#fff6e4"), [RoadKind.Boulevard] = new("#ffd9a0"), [RoadKind.Freeway] = new("#f2a444"),
    };

    private static CountyLayout? _for;
    private static ArrayMesh? _ground, _roads, _buildings;

    public static ArrayMesh Ground(CountyLayout layout) { Ensure(layout); return _ground!; }
    public static ArrayMesh Roads(CountyLayout layout) { Ensure(layout); return _roads!; }
    public static ArrayMesh Buildings(CountyLayout layout) { Ensure(layout); return _buildings!; }

    private static Vector2 V(Vec2 p) => new((float)p.X, (float)p.Z);

    private static void Ensure(CountyLayout layout)
    {
        if (_for == layout) return;
        _for = layout;
        // the ground
        var verts = new List<Vector2>(); var colours = new List<Color>();
        void Poly(IReadOnlyList<Vec2> poly, Color c)
        {
            var pts = poly.Select(V).ToArray();
            foreach (var i in Geometry2D.TriangulatePolygon(pts)) { verts.Add(pts[i]); colours.Add(c); }
        }
        Poly(layout.Land.Points, new Color("#efe3c8"));
        foreach (var a in layout.Areas.Where(a => !AreaDef.WaterKinds.Contains(a.Kind) && a.Kind != "pool"))
            Poly(a.Polygon, AreaColours.GetValueOrDefault(a.Kind, Colors.Gray));
        foreach (var h in layout.Hoods) Poly(h.Polygon, new Color("#e9dcc2"));   // a warm beige the white streets stand out on
        foreach (var a in layout.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind) || a.Kind == "pool"))
            Poly(a.Polygon, AreaColours.GetValueOrDefault(a.Kind, Sea));
        _ground = Mesh2D(verts, colours);
        // the roads: a ribbon each, an edge colour under the fill; freeways last, on top
        verts = new(); colours = new();
        void Ribbon(IReadOnlyList<Vec2> pts, double half, Color c)
        {
            for (var i = 0; i < pts.Count - 1; i++)
            {
                var a = V(pts[i]); var b = V(pts[i + 1]);
                var d = (b - a).Normalized();
                var n = new Vector2(-d.Y, d.X) * (float)half;
                var ext = d * (float)half * 0.5f;
                verts.AddRange(new[] { a - n - ext, a + n - ext, b + n + ext, a - n - ext, b + n + ext, b - n + ext });
                for (var k = 0; k < 6; k++) colours.Add(c);
            }
        }
        foreach (var kind in new[] { RoadKind.Channel, RoadKind.Lane, RoadKind.Street, RoadKind.Avenue, RoadKind.Boulevard, RoadKind.Freeway })
        {
            var roads = layout.Roads.Where(r => r.Kind == kind).ToList();
            foreach (var r in roads) Ribbon(r.Points, Math.Max(3.5, r.Width / 2) + 2.2, new Color("#cdbfa6"));
            foreach (var r in roads) Ribbon(r.Points, Math.Max(3.5, r.Width / 2), RoadColours[kind]);
        }
        foreach (var h in layout.Def.HandBuilt)
        {
            Ribbon(h.Points, h.Width / 2 + 2.2, new Color("#cdbfa6"));
            Ribbon(h.Points, h.Width / 2, RoadColours[h.Kind]);
        }
        _roads = Mesh2D(verts, colours);
        // the buildings
        verts = new(); colours = new();
        foreach (var b in layout.Buildings)
        {
            var c = b.Corners.Select(V).ToArray();
            var col = new Color(b.Colour).Lerp(new Color("#b7a48a"), 0.45f);
            verts.AddRange(new[] { c[0], c[1], c[2], c[0], c[2], c[3] });
            for (var k = 0; k < 6; k++) colours.Add(col);
        }
        foreach (var l in layout.Landmarks)
        {
            var c = l.Corners.Select(V).ToArray();
            var col = new Color(l.Colour).Lerp(new Color("#c88e6a"), 0.3f);
            verts.AddRange(new[] { c[0], c[1], c[2], c[0], c[2], c[3] });
            for (var k = 0; k < 6; k++) colours.Add(col);
        }
        _buildings = Mesh2D(verts, colours);
    }

    private static ArrayMesh Mesh2D(List<Vector2> verts, List<Color> colours)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = verts.ToArray();
        arrays[(int)Mesh.ArrayType.Color] = colours.ToArray();
        var mesh = new ArrayMesh();
        if (verts.Count > 0) mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh;
    }
}
