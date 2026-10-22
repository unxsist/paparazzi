using System.Diagnostics;
using Flash.Sim.World;
using Xunit;

namespace Flash.Tests;

/// <summary>The county generator: the same seed is the same county; a new seed changes the detail, not the skeleton.</summary>
public class WorldTests
{
    private static readonly Lazy<CountyDef> Def = new(() => CountyDef.Load(Path.Combine(TestContent.Dir, "world", "county.jsonc")));

    [Fact]
    public void SkeletonIsValid() => Assert.Empty(Def.Value.Validate());

    [Fact]
    public void SameSeedSameCounty()
    {
        var a = CountyGenerator.Generate(Def.Value, 42);
        var b = CountyGenerator.Generate(Def.Value, 42);
        Assert.Equal(a.Fingerprint(), b.Fingerprint());
        Assert.Equal(a.Buildings.Count, b.Buildings.Count);
        Assert.Equal(a.Places.Keys.OrderBy(k => k), b.Places.Keys.OrderBy(k => k));
        foreach (var (role, place) in a.Places) Assert.Equal(place.At, b.Places[role].At);
    }

    [Fact]
    public void NewSeedNewDetailSameSkeleton()
    {
        var a = CountyGenerator.Generate(Def.Value, 1);
        var b = CountyGenerator.Generate(Def.Value, 2);
        Assert.NotEqual(a.Fingerprint(), b.Fingerprint());
        // landmarks and the authored freeways stay where they are
        Assert.Equal(a.Landmarks.Select(l => l.At), b.Landmarks.Select(l => l.At));
        var fa = a.Roads.Where(r => r.Kind == RoadKind.Freeway).Select(r => r.Points[0]).ToList();
        var fb = b.Roads.Where(r => r.Kind == RoadKind.Freeway).Select(r => r.Points[0]).ToList();
        Assert.Equal(fa, fb);
    }

    [Fact]
    public void NothingInTheWaterOnTheRoadsOrOverTheStreet()
    {
        var c = CountyGenerator.Generate(Def.Value, 7);
        var keepOut = Def.Value.KeepOut.Select(k => new Box2(k[0], k[1], k[2], k[3])).ToList();
        foreach (var b in c.Buildings)
        {
            Assert.True(c.IsLand(b.Centre), $"building in the water at {b.Centre}");
            Assert.DoesNotContain(keepOut, k => k.Contains(b.Centre));
        }
        foreach (var r in c.Roads)
            foreach (var p in r.Points)
                Assert.DoesNotContain(keepOut, k => k.Contains(p) && r.Kind != RoadKind.Freeway);
        // a sample of buildings against every road's corridor
        var segs = c.Roads.SelectMany(r => r.Points.Zip(r.Points.Skip(1), (a, b) => (a, b, r.Width / 2))).ToList();
        foreach (var b in c.Buildings.Where((_, i) => i % 25 == 0))
            foreach (var (a, e, half) in segs)
                Assert.True(Geo.DistanceToSegment(b.Centre, a, e) > half, $"building on a road at {b.Centre}");
    }

    [Fact]
    public void EveryRoleHasAPlace()
    {
        var c = CountyGenerator.Generate(Def.Value, 3);
        foreach (var r in Def.Value.SeededRoles) Assert.True(c.Places.ContainsKey(r.Role), $"no place for {r.Role}");
        foreach (var l in Def.Value.Landmarks) Assert.Contains(c.Places.Values, p => p.Landmark == l.Id);
        var seeded = Def.Value.SeededRoles.Select(r => c.Places[r.Role].At).ToList();
        Assert.Equal(seeded.Count, seeded.Distinct().Count());
        Assert.True(c.Places.ContainsKey("home"));
    }

    [Fact]
    public void QuickEnoughToMakeAtLoad()
    {
        CountyGenerator.Generate(Def.Value, 5);   // warm up
        var sw = Stopwatch.StartNew();
        var c = CountyGenerator.Generate(Def.Value, 6);
        Assert.True(sw.ElapsedMilliseconds < 3000, $"took {sw.ElapsedMilliseconds} ms");
        Assert.True(c.Buildings.Count > 3000, $"only {c.Buildings.Count} buildings");
    }
}
