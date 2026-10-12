using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Economy;
using Flash.Sim.Photo;
using Xunit;

namespace Flash.Tests;

public class PhotoScorerTests
{
    private static readonly ContentDb Db = TestContent.Db;
    private static readonly GameTime Noon = GameTime.At(0, 12);

    private static SubjectInShot Good(string celeb = "aria_vale", string moment = "stumble") => new(
        celeb, moment, MomentPhase: 1, Coverage: 0.5, OffCentre: 0.1, Facing: 0.8, Visible: 1,
        FocusErrorM: 0, DepthOfFieldM: 1, BlurPx: 0, Light: 1, RivalsWhoShot: 0);

    private static ShotDescription Shot(params SubjectInShot[] subjects) => new(Noon, 50, 1.0 / 250, false, subjects);

    [Fact]
    public void PerfectShotScoresNearMax()
    {
        var s = PhotoScorer.Score(Shot(Good()), Db);
        Assert.Equal("aria_vale", s.SubjectId);
        Assert.InRange(s.Quality, 0.95, 1.0);
        Assert.InRange(s.Moment, 0.59, 0.61); // stumble value 0.6 at the peak
        Assert.Equal(1, s.Exclusivity);
    }

    [Fact]
    public void EmptyFrameHasNoSubject()
    {
        var s = PhotoScorer.Score(Shot(), Db);
        Assert.False(s.HasSubject); Assert.Equal(0, s.Quality);
    }

    [Theory]
    [InlineData(0.02, 0.1)]
    [InlineData(0.1, 0.2)]
    [InlineData(0.2, 0.35)]
    [InlineData(0.35, 0.8)]
    public void CoverageHelpsUntilTheFrameIsFull(double small, double large)
    {
        Assert.True(PhotoScorer.CoverageScore(small) <= PhotoScorer.CoverageScore(large));
    }

    [Fact]
    public void TinySubjectsAreIgnored()
    {
        var s = PhotoScorer.Score(Shot(Good() with { Coverage = 0.03 }), Db);
        Assert.False(s.HasSubject);
    }

    [Fact]
    public void OccludedSubjectsAreIgnored()
    {
        var s = PhotoScorer.Score(Shot(Good() with { Visible = 0.2 }), Db);
        Assert.False(s.HasSubject);
    }

    [Fact]
    public void FocusErrorBlurAndDarknessLowerQuality()
    {
        var baseQ = PhotoScorer.Score(Shot(Good()), Db).Quality;
        Assert.True(PhotoScorer.Score(Shot(Good() with { FocusErrorM = 1.5 }), Db).Quality < baseQ * 0.5);
        Assert.True(PhotoScorer.Score(Shot(Good() with { BlurPx = 8 }), Db).Quality < baseQ * 0.8);
        Assert.True(PhotoScorer.Score(Shot(Good() with { Light = 0.3 }), Db).Quality < baseQ * 0.7);
    }

    [Fact]
    public void FacingTheCameraBeatsTheBackOfAHead()
    {
        var front = PhotoScorer.Score(Shot(Good() with { Facing = 1 }), Db).Quality;
        var profile = PhotoScorer.Score(Shot(Good() with { Facing = 0 }), Db).Quality;
        var back = PhotoScorer.Score(Shot(Good() with { Facing = -1 }), Db).Quality;
        Assert.True(front > profile); Assert.True(profile > back); Assert.True(back > 0.3);
    }

    [Fact]
    public void RivalsCutExclusivity()
    {
        Assert.Equal(1, PhotoScorer.Score(Shot(Good()), Db).Exclusivity);
        var one = PhotoScorer.Score(Shot(Good() with { RivalsWhoShot = 1 }), Db).Exclusivity;
        var two = PhotoScorer.Score(Shot(Good() with { RivalsWhoShot = 2 }), Db).Exclusivity;
        Assert.InRange(one, 0.55, 0.65); Assert.True(two < one);
    }

    [Fact]
    public void PhoneShotsCostALittleExclusivityRivalsCostALot()
    {
        var phones = PhotoScorer.Score(Shot(Good() with { PhoneShots = 3 }), Db).Exclusivity;
        var rival = PhotoScorer.Score(Shot(Good() with { RivalsWhoShot = 1 }), Db).Exclusivity;
        Assert.InRange(phones, 0.8, 0.9);
        Assert.True(rival < phones);
        var mob = PhotoScorer.Score(Shot(Good() with { PhoneShots = 50 }), Db).Exclusivity;
        Assert.True(mob > 0.6); // capped: a mob of phones never ruins a pro shot
    }

    [Fact]
    public void HiddenMomentsAndPeakTimingRaiseMoment()
    {
        var peak = PhotoScorer.Score(Shot(Good()), Db).Moment;
        var early = PhotoScorer.Score(Shot(Good() with { MomentPhase = 0 }), Db).Moment;
        var hidden = PhotoScorer.Score(Shot(Good() with { Hidden = true }), Db).Moment;
        Assert.True(early < peak); Assert.True(hidden > peak);
    }

    [Fact]
    public void BestSubjectWins()
    {
        var s = PhotoScorer.Score(Shot(Good("kiki_belmont", "walking"), Good("dirk_steelman", "stumble")), Db);
        Assert.Equal("dirk_steelman", s.SubjectId);
    }

    [Fact]
    public void CompanionMomentsCarryStoryAndCaptionNames()
    {
        var s = PhotoScorer.Score(Shot(Good() with { MomentId = "kiss", CompanionId = "dirk_steelman" }), Db);
        Assert.InRange(s.Story, 0.9, 1.0);
        Assert.Equal("Aria Vale caught kissing Dirk Steelman", Caption.For(s, Db));
        Assert.Equal("Aria Vale betrapt terwijl die Dirk Steelman kust", Caption.For(s, Db, "nl"));
    }
}

public class PriceModelTests
{
    private static readonly ContentDb Db = TestContent.Db;
    private static readonly GameTime Noon = GameTime.At(0, 12);

    private static PhotoScore Photo(string moment, double quality = 0.8, bool flash = false) =>
        PhotoScorer.Score(new ShotDescription(Noon, 50, 1.0 / 250, flash, new[] {
            new SubjectInShot("aria_vale", moment, 1, 0.5, 0.1, 0.9, 1, 0, 1, 0, quality >= 0.8 ? 1 : 0.5, 0) }), Db);

    [Fact]
    public void TabloidPaysMoreForAStumbleGlossyMoreForAPose()
    {
        var stumble = Photo("stumble"); var pose = Photo("pose");
        var tabloid = Db.Outlets["daily_exposure"]; var glossy = Db.Outlets["glimmer"];
        Assert.True(PriceModel.Estimate(stumble, tabloid, Db, Noon) > PriceModel.Estimate(stumble, glossy, Db, Noon));
        Assert.True(PriceModel.Estimate(pose, glossy, Db, Noon) > PriceModel.Estimate(pose, tabloid, Db, Noon));
    }

    [Fact]
    public void FreshnessHalvesAfterTheHalfLife()
    {
        var p = Photo("stumble"); var m = Db.Moments["stumble"];
        Assert.Equal(1, PriceModel.Freshness(p, m, Noon), 6);
        Assert.Equal(0.5, PriceModel.Freshness(p, m, Noon.AddSeconds(m.DecayHalfLifeHours * 3600)), 3);
        Assert.Equal(0.25, PriceModel.Freshness(p, m, Noon.AddSeconds(m.DecayHalfLifeHours * 3600), weight: 2), 3);
    }

    [Fact]
    public void GlossyHatesFlash()
    {
        var glossy = Db.Outlets["glimmer"];
        Assert.True(PriceModel.Estimate(Photo("pose", flash: true), glossy, Db, Noon) < PriceModel.Estimate(Photo("pose"), glossy, Db, Noon) * 0.5);
    }

    [Fact]
    public void EarlyGamePricesAreInTheRightBallpark()
    {
        // A kid's first decent stumble shot of a star: tens to a few hundred dollars, not thousands.
        var best = PriceModel.EstimateAll(Photo("stumble"), Db, Noon)[0];
        Assert.InRange(best.Dollars, 40, 400);
        var stroll = PriceModel.EstimateAll(Photo("walking"), Db, Noon)[0];
        Assert.InRange(stroll.Dollars, 5, 80);
        Assert.True(best.Dollars > stroll.Dollars * 2);
    }

    [Fact]
    public void NoSubjectNoMoney()
    {
        var empty = PhotoScore.Empty(Noon, false);
        Assert.All(PriceModel.EstimateAll(empty, Db, Noon), e => Assert.Equal(0, e.Dollars));
    }
}
