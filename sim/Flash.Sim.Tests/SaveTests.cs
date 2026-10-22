using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.Save;
using Xunit;

namespace Flash.Tests;

public class SaveTests
{
    [Fact]
    public void RoundTripsTheClockMoneyCameraAndAlbum()
    {
        var album = new Album();
        var shot = new PhotoScore("aria_vale", "kiss", "bodyguard", "romance", 0.8, 0.9, 1, 0.7, true, GameTime.At(1, 14, 5),
            new Dictionary<string, double> { ["coverage"] = 0.4, ["focus"] = 1 });
        album.Add(shot);
        album.Add(PhotoScore.Empty(GameTime.At(1, 15), false));
        album.MarkSold(1);
        var saved = new SaveState(SaveState.CurrentVersion, GameTime.At(1, 16, 30), 340, "zoom_70_200", album.Photos.ToList());

        var loaded = SaveState.FromJson(saved.ToJson());

        Assert.NotNull(loaded);
        Assert.Equal(saved.Now, loaded!.Now);
        Assert.Equal(340, loaded.Money);
        Assert.Equal("zoom_70_200", loaded.LensId);
        Assert.Equal(2, loaded.Photos.Count);
        Assert.True(loaded.Photos[0].Sold);
        Assert.Equal("kiss", loaded.Photos[0].Score.MomentId);
        Assert.Equal(0.4, loaded.Photos[0].Score.Detail["coverage"]);
        Assert.Equal(GameTime.At(1, 14, 5), loaded.Photos[0].Score.TakenAt);
        Assert.False(loaded.Photos[1].Score.HasSubject);
    }

    [Fact]
    public void RestoredAlbumContinuesTheNumbering()
    {
        var album = new Album();
        album.Restore(new[] { new PhotoEntry(4, PhotoScore.Empty(GameTime.At(0, 12), false)), new PhotoEntry(9, PhotoScore.Empty(GameTime.At(0, 13), false)) });
        Assert.Equal(10, album.Add(PhotoScore.Empty(GameTime.At(0, 14), false)).Id);
    }

    [Fact]
    public void KeepsTheCountySeedAndReadsOlderSaves()
    {
        var saved = new SaveState(SaveState.CurrentVersion, GameTime.At(2, 9), 50, "grandpa_compact", Array.Empty<PhotoEntry>(), 0xC0FFEE12345UL, 1);
        var loaded = SaveState.FromJson(saved.ToJson());
        Assert.Equal(0xC0FFEE12345UL, loaded!.CountySeed);
        Assert.Equal(1, loaded.CountyVersion);
        // a version-1 save (before the county) has no seed: it reads as 0, a new county is made for it
        var old = SaveState.FromJson("{\"version\":1,\"now\":{\"day\":0,\"secondsOfDay\":36000},\"money\":20,\"lensId\":\"grandpa_compact\",\"photos\":[]}");
        Assert.NotNull(old);
        Assert.Equal(0UL, old!.CountySeed);
    }

    [Fact]
    public void RejectsGarbageAndFutureVersions()
    {
        Assert.Null(SaveState.FromJson("not json"));
        var future = new SaveState(SaveState.CurrentVersion + 1, GameTime.At(0, 12), 0, "grandpa_compact", Array.Empty<PhotoEntry>());
        Assert.Null(SaveState.FromJson(future.ToJson()));
    }
}
