using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.Story;
using Flash.Sim.World;
using Xunit;

namespace Flash.Tests;

/// <summary>The daily jobs: valid content, the same day the same jobs, briefs answered by the right sale.</summary>
public class JobTests
{
    private static readonly Lazy<JobDefs> Defs = new(() => JobDefs.Load(TestContent.Dir));

    [Fact]
    public void TheJobsHoldTogether()
    {
        var places = CountyGenerator.Generate(CountyDef.Load(Path.Combine(TestContent.Dir, "world", "county.jsonc")), 1).Places;
        var strings = StringTable.Load(Path.Combine(TestContent.Dir, "strings")).Keys.ToHashSet();
        Assert.Empty(Defs.Value.Validate(TestContent.Db, places, strings));
    }

    [Fact]
    public void ADayOffersTheSameJobsEveryTime()
    {
        var a = JobBoard.ForDay(Defs.Value, TestContent.Db, 42, 3);
        var b = JobBoard.ForDay(Defs.Value, TestContent.Db, 42, 3);
        Assert.Equal(a.Select(j => (j.Id, j.Celeb, j.Place, j.Start)), b.Select(j => (j.Id, j.Celeb, j.Place, j.Start)));
        var other = JobBoard.ForDay(Defs.Value, TestContent.Db, 42, 4);
        Assert.NotEqual(a.Select(j => (j.Celeb, j.Place, j.Start.SecondsOfDay)), other.Select(j => (j.Celeb, j.Place, j.Start.SecondsOfDay)));
        Assert.Equal(Defs.Value.BriefsPerDay + Defs.Value.Sightings.PerDay, a.Count);
        Assert.All(a.Where(j => j.Kind == "sighting"), j => Assert.True(j.End > j.Start && j.Moments!.Count > 0));
    }

    [Fact]
    public void ABriefWantsItsOutletItsStarAndItsKindOfMoment()
    {
        var brief = JobBoard.ForDay(Defs.Value, TestContent.Db, 7, 1).First(j => j.Kind == "brief");
        var during = brief.Start.AddSeconds(600);
        var right = new PhotoScore(brief.Celeb, "pose", null, brief.Category!, 0.5, 0.8, 1, 0.2, false, during, new Dictionary<string, double>());
        Assert.True(brief.Answers(brief.Outlet!, right, during));
        Assert.False(brief.Answers("bennys", right, during));
        Assert.False(brief.Answers(brief.Outlet!, right with { Category = brief.Category == "scandal" ? "glamour" : "scandal" }, during));
        Assert.False(brief.Answers(brief.Outlet!, right, brief.End.AddSeconds(1)));
        var open = JobBoard.Open(Defs.Value, TestContent.Db, 7, during, new HashSet<string>());
        Assert.Contains(open, j => j.Id == brief.Id);
        Assert.DoesNotContain(JobBoard.Open(Defs.Value, TestContent.Db, 7, during, new HashSet<string> { brief.Id }), j => j.Id == brief.Id);
    }
}
