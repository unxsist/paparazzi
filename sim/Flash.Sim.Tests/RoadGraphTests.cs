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
