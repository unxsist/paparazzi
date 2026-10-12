using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.Routine;
using Xunit;

namespace Flash.Tests;

public class RoutinePlannerTests
{
    [Fact]
    public void SameSeedSamePlan()
    {
        var db = TestContent.Db;
        var a = new RoutinePlanner(db.Celebs["aria_vale"], db, new Rng(5));
        var b = new RoutinePlanner(db.Celebs["aria_vale"], db, new Rng(5));
        for (var i = 0; i < 40; i++) Assert.Equal(a.Next(), b.Next());
    }

    [Fact]
    public void PlansLoopThroughGotoAndMoments()
    {
        var db = TestContent.Db;
        var p = new RoutinePlanner(db.Celebs["dirk_steelman"], db, new Rng(9));
        var kinds = new HashSet<StepKind>();
        var moments = new HashSet<string>();
        for (var i = 0; i < 60; i++) { var s = p.Next(); kinds.Add(s.Kind); if (s.MomentId is not null) moments.Add(s.MomentId); }
        Assert.Contains(StepKind.GoTo, kinds); Assert.Contains(StepKind.Moment, kinds);
        Assert.Contains("stumble", moments); // 45% chance, 60 steps: it happens
    }

    [Fact]
    public void RidesCarryTheirDestinationAndTimeAway()
    {
        var db = TestContent.Db;
        var p = new RoutinePlanner(db.Celebs["aria_vale"], db, new Rng(3));
        RoutineStep? ride = null;
        for (var i = 0; i < 80 && ride is null; i++) { var s = p.Next(); if (s.Kind == StepKind.Ride) ride = s; }
        Assert.NotNull(ride);
        Assert.False(string.IsNullOrEmpty(ride!.At));
        Assert.True(ride.Seconds >= 10);
    }

    [Fact]
    public void MomentDurationFallsBackToTheDefinition()
    {
        var db = TestContent.Db;
        var p = new RoutinePlanner(db.Celebs["dirk_steelman"], db, new Rng(1));
        RoutineStep? stumble = null;
        for (var i = 0; i < 100 && stumble is null; i++) { var s = p.Next(); if (s.MomentId == "stumble") stumble = s; }
        Assert.NotNull(stumble);
        Assert.Equal(db.Moments["stumble"].Duration, stumble!.Seconds);
    }
}

public class ContentTests
{
    [Fact]
    public void RepoContentIsValid()
    {
        var problems = TestContent.Db.Validate();
        Assert.True(problems.Count == 0, string.Join("\n", problems));
    }

    [Fact]
    public void FirstCastIsPresent()
    {
        var db = TestContent.Db;
        Assert.True(db.Celebs.Count >= 3);
        Assert.Equal("Aria Vale", db.Celebs["aria_vale"].Name.En);
        Assert.True(db.Outlets.Count >= 2);
        Assert.True(db.Lenses.ContainsKey("grandpa_compact"));
        Assert.True(db.Crowd.Count >= 6);
        Assert.Contains(db.Crowd.Values, c => c.Reaction == "flock");
    }
}

public class AlbumTests
{
    [Fact]
    public void ConfiscationTakesTheUnsold()
    {
        var album = new Album();
        var a = album.Add(PhotoScore.Empty(GameTime.At(0, 9), false));
        album.Add(PhotoScore.Empty(GameTime.At(0, 10), false));
        album.MarkSold(a.Id);
        Assert.Equal(1, album.Confiscate());
        Assert.Single(album.Photos); Assert.True(album.Photos[0].Sold);
    }
}
