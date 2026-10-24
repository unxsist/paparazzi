using System.Diagnostics;
using Flash.Sim.World;
using Xunit;

namespace Flash.Tests;

/// <summary>The road network: roads join where they meet at the same height, the city is one network, routes find their way.</summary>
public class RoadGraphTests
{
    private static readonly Lazy<CountyLayout> Layout = new(() => CountyGenerator.Generate(CountyDef.Load(Path.Combine(TestContent.Dir, "world", "county.jsonc")), 1));
    private static readonly Lazy<RoadGraph> Graph = new(() => RoadGraph.Build(Layout.Value));

    [Fact]
    public void JunctionsJoinRoadsOfOneHeight()
    {
        var g = Graph.Value;
        Assert.True(g.Nodes.Count > 500, $"{g.Nodes.Count} nodes");
        foreach (var n in g.Nodes)
            foreach (var e in n.Edges.Select(id => g.Edges[id]))
            {
                var h = e.A == n.Id ? e.Heights[0] : e.Heights[^1];
                Assert.True(Math.Abs(h - n.Height) <= RoadGraph.JoinHeight + 0.01, $"edge {e.Road.Id} meets node {n.Id} {Math.Abs(h - n.Height):0.0} m off");
            }
    }

    [Fact]
    public void LandmarksStandClearOfTheRoads()
    {
        // a landmark's block on a road showed as a building in the street (the Hotel Coronado on Isla Dorada)
        var layout = Layout.Value;
        var bad = new List<string>();
        foreach (var l in layout.Landmarks)
        {
            if (layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id) is not { Built: true } || l.Id == "ferris_wheel") continue;
            var on = RoadsUnder(layout, l, l.At);
            if (on.Count == 0) continue;
            // the nearest clear spot (for the content: a spiral out in 5 m steps)
            Vec2? clear = null;
            for (var r = 5.0; r <= 300 && clear is null; r += 5)
                for (var a = 0.0; a < Math.PI * 2 && clear is null; a += 5 / r)
                {
                    var p = l.At + new Vec2(Math.Cos(a), Math.Sin(a)) * r;
                    if (layout.IsLand(p) && RoadsUnder(layout, l, p).Count == 0) clear = p;
                }
            bad.Add($"{l.Id} on {string.Join(", ", on)} (clear at {(clear is { } c ? $"[{c.X:0}, {c.Z:0}]" : "none within 300 m")})");
        }
        Assert.True(bad.Count == 0, string.Join("; ", bad));
    }

    [Fact]
    public void EveryPlaceHasAStreetAtItsDoor()
    {
        // a landmark that cut its own street off (Rosa's, on the avenue it stopped) stood in an empty lot
        var layout = Layout.Value;
        var bad = new List<string>();
        var hoods = layout.Hoods.Select(h => new Polygon(h.Polygon)).ToList();
        foreach (var place in layout.Places.Values)
        {
            if (!hoods.Any(h => h.Contains(place.At))) continue;   // (a sign on a hillside, the dry lake: off the streets by design)
            // (shop-sized places: a studio lot or a stadium has its own drives inside)
            var lm = place.Landmark is { } id ? layout.Landmarks.FirstOrDefault(l => l.Id == id) : null;
            if (lm is not null && Math.Max(lm.W, lm.D) > 40) continue;
            var reach = lm is not null ? Math.Max(lm.W, lm.D) / 2 + 30 : 40;
            var near = layout.Roads.Where(r => r.Kind is not (RoadKind.Freeway or RoadKind.Channel))
                .Min(r => Enumerable.Range(0, r.Points.Count - 1).Min(i => Geo.DistanceToSegment(place.At, r.Points[i], r.Points[i + 1])));
            if (near > reach && layout.Def.Landmarks.FirstOrDefault(d => d.Id == place.Landmark)?.Built != false) bad.Add($"{place.Role} ({near:0} m)");
        }
        Assert.True(bad.Count == 0, string.Join("; ", bad));
    }

    [Fact]
    public void BuildingsStandClearOfTheRoads()
    {
        // a building over a road's carriageway or its sidewalk stood in the street
        var layout = Layout.Value;
        var grid = new Dictionary<(int, int), List<(Vec2 A, Vec2 B, double Half, string Id)>>();
        foreach (var r in layout.Roads)
        {
            if (r.Kind == RoadKind.Channel) continue;
            for (var i = 0; i < r.Points.Count - 1; i++)
            {
                if (r.HeightAt(i) - layout.Terrain.Height(r.Points[i]) > 4) continue;   // decks pass over
                var box = Box2.Of(new[] { r.Points[i], r.Points[i + 1] }).Grow(r.Width / 2 + 40);
                for (var x = (int)Math.Floor(box.MinX / 64); x <= (int)Math.Floor(box.MaxX / 64); x++)
                    for (var z = (int)Math.Floor(box.MinZ / 64); z <= (int)Math.Floor(box.MaxZ / 64); z++)
                    {
                        if (!grid.TryGetValue((x, z), out var list)) grid[(x, z)] = list = new();
                        list.Add((r.Points[i], r.Points[i + 1], r.Width / 2 + Walk(r.Kind), r.Id));
                    }
            }
        }
        var bad = new List<string>();
        foreach (var b in layout.Buildings)
        {
            var u = b.Along.Normalized(); var v = u.Perp;
            if (!grid.TryGetValue(((int)Math.Floor(b.Centre.X / 64), (int)Math.Floor(b.Centre.Z / 64)), out var near)) continue;
            foreach (var (a, c, half, id) in near)
            {
                // the footprint's corners and middle against the carriageway (half a metre of slack)
                var pts = Geo.Rect(b.Centre, u, b.W, b.D).Append(b.Centre);
                if (pts.Any(p => Geo.DistanceToSegment(p, a, c) < half - 0.5)) { bad.Add($"{b.Asset ?? b.Style} at [{b.Centre.X:0}, {b.Centre.Z:0}] on {id}"); break; }
            }
        }
        Assert.True(bad.Count == 0, $"{bad.Count} buildings on roads: {string.Join("; ", bad.Take(25))}");
    }

    /// <summary>The detailed districts' sidewalk width by road kind (godot CountyDetail.SidewalkWidth), less a little slack.</summary>
    private static double Walk(RoadKind k) => k switch { RoadKind.Lane => 1.0, RoadKind.Street => 2.5, RoadKind.Avenue => 3.5, RoadKind.Boulevard => 5.5, _ => 0 };

    /// <summary>The roads a landmark's footprint at <paramref name="at"/> lies on (not those passing high over it).</summary>
    private static List<string> RoadsUnder(CountyLayout layout, Landmark l, Vec2 at)
    {
        var u = l.Along.Normalized(); var v = u.Perp;
        var on = new List<string>();
        foreach (var r in layout.Roads)
        {
            if (r.Kind == RoadKind.Channel) continue;
            var hit = false;
            for (var i = 0; i < r.Points.Count - 1 && !hit; i++)
            {
                if (Geo.SegmentDistance(at, r.Points[i], r.Points[i + 1]).Item1 > Math.Max(l.W, l.D) + r.Width) continue;
                if (r.HeightAt(i) - layout.Terrain.Height(r.Points[i]) > l.H + 2) continue;   // a raised road passes over a low landmark
                var len = Vec2.Distance(r.Points[i], r.Points[i + 1]);
                for (var t = 0.0; t <= len && !hit; t += 1.5)
                {
                    var p = Vec2.Lerp(r.Points[i], r.Points[i + 1], len < 1e-6 ? 0 : t / len) - at;
                    var reach = r.Width / 2 + Walk(r.Kind) * 0.9;   // (its sidewalk too)
                    hit = Math.Abs(p.Dot(u)) < l.W / 2 + reach && Math.Abs(p.Dot(v)) < l.D / 2 + reach;
                }
            }
            if (hit) on.Add(r.Id);
        }
        return on;
    }

    [Fact]
    public void FreewaysPassOverTheStreets()
    {
        // a deck crossing a street is no junction: no freeway node joins a street more than 3 m below it
        var g = Graph.Value;
        foreach (var n in g.Nodes)
        {
            var kinds = n.Edges.Select(id => g.Edges[id].Road.Kind).ToHashSet();
            if (!kinds.Contains(RoadKind.Freeway) || kinds.Count == 1) continue;
            var heights = n.Edges.Select(id => g.Edges[id]).Select(e => e.A == n.Id ? e.Heights[0] : e.Heights[^1]).ToList();
            Assert.True(heights.Max() - heights.Min() <= RoadGraph.JoinHeight + 0.01);
        }
    }

    [Fact]
    public void TheCityIsOneNetwork()
    {
        var g = Graph.Value;
        var streets = g.Edges.Where(e => e.Road.Kind is RoadKind.Street or RoadKind.Avenue or RoadKind.Boulevard).ToList();
        var biggest = g.Nodes.Select(n => n.Id).Select(g.Reachable).OrderByDescending(r => r.Count).First();
        var connected = streets.Where(e => biggest.Contains(e.A)).Sum(e => e.Length);
        Assert.True(connected / streets.Sum(e => e.Length) > 0.85, $"{connected / streets.Sum(e => e.Length):P0} of the street length is in the main network");
    }

    [Fact]
    public void RoutesGoFromHomeToTheGrand()
    {
        var layout = Layout.Value;
        var route = Graph.Value.Route(layout.Places["home"].At, layout.Places["the_grand"].At);
        Assert.NotNull(route);
        var length = Geo.Length(route!);
        var straight = Vec2.Distance(layout.Places["home"].At, layout.Places["the_grand"].At);
        Assert.InRange(length, straight * 0.95, straight * 2.5);
        for (var i = 1; i < route!.Count; i++) Assert.True(Vec2.Distance(route[i - 1], route[i]) < 400, "the route has no jumps");
    }

    [Fact]
    public void LanesDriveOnTheRight()
    {
        var e = Graph.Value.Edges.First(x => x.Road.Kind == RoadKind.Street && x.Length > 40);
        var (centre, _, dir) = e.At(e.Length / 2);
        var (lane, _, travel) = e.Lane(e.Length / 2, 0, forward: true);
        var right = new Vec2(-dir.Z, dir.X);
        Assert.True((lane - centre).Dot(right) > 1, "the forward lane is right of the centreline");
        Assert.True(travel.Dot(dir) > 0.99);
        var (back, _, _) = e.Lane(e.Length / 2, 0, forward: false);
        Assert.True((back - centre).Dot(right) < -1);
    }

    [Fact]
    public void QuickEnoughToBuildAtLoad()
    {
        var sw = Stopwatch.StartNew();
        RoadGraph.Build(Layout.Value);
        Assert.True(sw.ElapsedMilliseconds < 2500, $"{sw.ElapsedMilliseconds} ms");
    }
}
