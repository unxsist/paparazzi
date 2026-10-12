using Flash.Sim.Core;
using Xunit;

namespace Flash.Tests;

public class RngTests
{
    [Fact]
    public void SameSeedSameSequence()
    {
        var a = new Rng(42); var b = new Rng(42);
        for (var i = 0; i < 100; i++) Assert.Equal(a.NextU64(), b.NextU64());
    }

    [Fact]
    public void DoublesStayInRange()
    {
        var r = new Rng(7);
        for (var i = 0; i < 10000; i++) { var d = r.NextDouble(); Assert.InRange(d, 0.0, 0.999999999999); }
        for (var i = 0; i < 1000; i++) Assert.InRange(r.Next(5), 0, 4);
    }

    [Fact]
    public void ForksAreIndependentAndDeterministic()
    {
        var a = new Rng(1).Fork("aria"); var b = new Rng(1).Fork("aria"); var c = new Rng(1).Fork("dirk");
        Assert.Equal(a.NextU64(), b.NextU64());
        Assert.NotEqual(a.NextU64(), c.NextU64());
    }
}

public class GameTimeTests
{
    [Fact]
    public void AddingSecondsRollsOverMidnight()
    {
        var t = GameTime.At(0, 23, 30).AddSeconds(3600);
        Assert.Equal(1, t.Day); Assert.Equal(0, t.Hour); Assert.Equal(30, t.Minute);
        Assert.Equal("day 2 00:30", t.ToString());
    }

    [Fact]
    public void HoursSinceSpansDays()
    {
        var a = GameTime.At(0, 22); var b = GameTime.At(1, 4);
        Assert.Equal(6, b.HoursSince(a), 6);
        Assert.Equal(-6, a.HoursSince(b), 6);
    }

    [Fact]
    public void ClockRunsAtSpeedAndPauses()
    {
        var c = new Clock(GameTime.At(0, 8));
        c.Advance(60); // one real minute = one game hour
        Assert.Equal(9, c.Now.Hour);
        c.Paused = true; c.Advance(600);
        Assert.Equal(9, c.Now.Hour);
    }

    [Fact]
    public void DaylightPeaksAtOneAndIsDarkAtNight()
    {
        var noon = new Clock(GameTime.At(0, 13)); Assert.InRange(noon.Daylight, 0.99, 1.0);
        var night = new Clock(GameTime.At(0, 2)); Assert.Equal(0, night.Daylight);
    }
}
