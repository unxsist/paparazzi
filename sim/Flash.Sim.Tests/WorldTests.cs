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
    public void TheCityIsFlatTheHillsRise()
    {
        var c = CountyGenerator.Generate(Def.Value, 4);
        Assert.Equal(0, c.Terrain.Height(Def.Value.Origin), 3);   // the hand-built street
        var ridge = c.Roads.First(r => r.Id.StartsWith("ridgeline"));
        Assert.True(ridge.Heights!.Max() > 60, $"Ridgeline Drive tops out at {ridge.Heights!.Max():0} m");
        var lodge = Def.Value.Landmarks.First(l => l.Id == "pine_ridge_lodge").At;
        Assert.True(c.Terrain.Natural(lodge) > 100, $"Pine Ridge lodge at {c.Terrain.Natural(lodge):0} m");
        Assert.All(c.Buildings.Where(b => b.Style == "shops"), b => Assert.True(b.Base < 1, $"a shop {b.Base:0.0} m up at {b.Centre}"));
    }

    [Fact]
    public void RoadsKeepTheirGradeAndFreewaysClearTheStreets()
    {
        var c = CountyGenerator.Generate(Def.Value, 4);
        foreach (var r in c.Roads.Where(r => r.Kind != RoadKind.Freeway))
            for (var i = 1; i < r.Points.Count; i++)
            {
                var run = Vec2.Distance(r.Points[i - 1], r.Points[i]);
                if (run < 1) continue;
                var grade = Math.Abs(r.HeightAt(i) - r.HeightAt(i - 1)) / run;
                Assert.True(grade < 0.25, $"{r.Id} climbs {grade:P0} at {r.Points[i]}");
            }
        // where a freeway crosses a street, one passes over the other
        var streets = c.Roads.Where(r => r.Kind is RoadKind.Street or RoadKind.Avenue or RoadKind.Boulevard).ToList();
        var checkedCrossings = 0;
        foreach (var f in c.Roads.Where(r => r.Kind == RoadKind.Freeway))
            for (var i = 0; i < f.Points.Count - 1; i++)
            {
                var fb = Box2.Of(new[] { f.Points[i], f.Points[i + 1] });
                foreach (var s in streets)
                    for (var j = 0; j < s.Points.Count - 1; j++)
                    {
                        if (!fb.Overlaps(Box2.Of(new[] { s.Points[j], s.Points[j + 1] }))) continue;
                        if (Cross(f.Points[i], f.Points[i + 1], s.Points[j], s.Points[j + 1]) is not { } at) continue;
                        var deck = f.HeightAt(i) + (f.HeightAt(i + 1) - f.HeightAt(i)) * at.T;
                        var under = s.HeightAt(j) + (s.HeightAt(j + 1) - s.HeightAt(j)) * at.U;
                        // grade-separated: the freeway over the street, or (in a cut through the hills) the street over it
                        Assert.True(Math.Abs(deck - under) > Terrain.Clearance - 1.5, $"{f.Id} and {s.Id} at {f.Points[i]}: {deck - under:0.0} m apart");
                        checkedCrossings++;
                    }
            }
        Assert.True(checkedCrossings > 20, $"only {checkedCrossings} crossings checked");
    }

    private static (double T, double U)? Cross(Vec2 a, Vec2 b, Vec2 c, Vec2 d)
    {
        var r = b - a; var q = d - c;
        var den = r.X * q.Z - r.Z * q.X;
        if (Math.Abs(den) < 1e-9) return null;
        var ac = c - a;
        var t = (ac.X * q.Z - ac.Z * q.X) / den;
        var u = (ac.X * r.Z - ac.Z * r.X) / den;
        return t is >= 0 and <= 1 && u is >= 0 and <= 1 ? (t, u) : null;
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
