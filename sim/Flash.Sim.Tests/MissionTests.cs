using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Economy;
using Flash.Sim.Photo;
using Flash.Sim.Save;
using Flash.Sim.Story;
using Flash.Sim.World;
using Xunit;

namespace Flash.Tests;

/// <summary>The story's missions: the content holds together, and act 1 plays through from the first talk to Nonno's bag.</summary>
public class MissionTests
{
    private static readonly Lazy<MissionLibrary> Lib = new(() => MissionLibrary.Load(TestContent.Dir));

    private static PhotoScore Photo(string celeb, string moment, string? companion = null, double quality = 0.8, double exclusive = 1, GameTime at = default) =>
        new(celeb, moment, companion, "scandal", 0.7, quality, exclusive, 0.5, false, at, new Dictionary<string, double>());

    [Fact]
    public void TheMissionsHoldTogether()
    {
        var places = CountyGenerator.Generate(CountyDef.Load(Path.Combine(TestContent.Dir, "world", "county.jsonc")), 1).Places;
        var strings = StringTable.Load(Path.Combine(TestContent.Dir, "strings"));
        Assert.Empty(StringTable.Validate(strings));
        Assert.Empty(Lib.Value.Validate(TestContent.Db, places, strings.Keys.ToHashSet()));
        Assert.Equal(10, Lib.Value.Missions.Count(m => m.Act == 1));
    }

    [Fact]
    public void WindowsRunPastMidnight()
    {
        var s = new StepDef { From = "23:00", Until = "01:30" };
        Assert.True(s.InWindow(GameTime.At(0, 23, 30)));
        Assert.True(s.InWindow(GameTime.At(1, 0, 45)));
        Assert.False(s.InWindow(GameTime.At(1, 2, 0)));
        Assert.False(s.InWindow(GameTime.At(1, 12, 0)));
        Assert.Equal(GameTime.At(1, 23, 0), s.Opens(GameTime.At(1, 12, 0)));
        Assert.Equal(GameTime.At(1, 0, 45), s.Opens(GameTime.At(1, 0, 45)));
        var morning = new StepDef { From = "07:00", Until = "10:00" };
        Assert.Equal(GameTime.At(2, 7, 0), morning.Opens(GameTime.At(1, 11, 0)));
    }

    [Fact]
    public void ActOnePlaysThrough()
    {
        var lib = Lib.Value;
        var book = new MissionBook();
        var now = GameTime.At(0, 11, 30);
        var money = 20;
        var finished = new List<string>();
        void Do(MissionEvent e, bool advances = true)
        {
            var o = book.Handle(e, lib, now, money);
            Assert.True(o.Advanced == advances, $"{e} at {book.Active} step {book.Step + 1}: expected {(advances ? "" : "no ")}advance");
            money += o.MoneyDelta;
            if (o.Completed is { } c) finished.Add(c);
        }

        Assert.Equal("rent_day", book.StartNext(lib));
        Do(new Arrived("the_grand"), advances: false);   // not before Mum's talk
        Do(new Talked("rosa"));
        Do(new Arrived("the_grand"));
        Do(new Shot(Photo("kiki_belmont", "selfie", quality: 0.05)), advances: false);   // too blurry to count
        Do(new Shot(Photo("kiki_belmont", "selfie")));
        Do(new Read());
        Assert.Equal("benny_buys", book.Active);

        Do(new Talked("benny"));
        Do(new Sold("spill", 30, Photo("kiki_belmont", "selfie")), advances: false);   // Benny wants it, not Spill
        Do(new Sold("bennys", 12, Photo("kiki_belmont", "selfie")));
        money += 12;
        Do(new Talked("benny"));

        Do(new Read());   // spotted
        Do(new Shot(Photo("aria_vale", "coffee")), advances: false);
        Do(new Shot(Photo("dirk_steelman", "stumble")));
        Do(new Read());

        Do(new Read());   // premiere
        Do(new Arrived("the_grand"), advances: false);   // 11:30: the carpet is hours away
        now = GameTime.At(0, 18, 45);
        Do(new Arrived("the_grand"));
        Do(new Shot(Photo("aria_vale", "pose", exclusive: 0.4)), advances: false);   // Vic got it too
        Do(new Shot(Photo("aria_vale", "arrival")));
        Do(new Read());

        Do(new Talked("vic"), advances: false);   // Benny first
        Do(new Talked("benny"));
        Do(new Talked("vic"));
        Do(new Chose(1));
        Assert.Contains("stolen_swapped", book.Flags);
        Assert.Equal(2, book.Sleaze);

        Do(new Read());   // downtown
        Do(new Talked("dolores"));

        now = GameTime.At(1, 8, 0);   // habit
        Do(new Shot(Photo("aria_vale", "phone")));
        Do(new Shot(Photo("aria_vale", "glance", "bodyguard")), advances: false);   // 08:00: she shops in the afternoon
        now = GameTime.At(1, 14, 0);
        Do(new Shot(Photo("aria_vale", "glance")), advances: false);   // no bodyguard in it
        Do(new Shot(Photo("aria_vale", "glance", "bodyguard")));
        Do(new Read());

        now = GameTime.At(1, 23, 40);   // starview
        Do(new Arrived("starview"));
        now = GameTime.At(2, 0, 10);
        var kiss = Photo("aria_vale", "kiss", "bodyguard");
        Do(new Shot(kiss));
        Do(new Read());

        Do(new Sold("daily_exposure", 300, Photo("aria_vale", "glance", "bodyguard")), advances: false);   // the kiss, not the look
        Do(new Sold("daily_exposure", 420, kiss));
        money += 420;
        Do(new Talked("dolores"));
        Assert.Equal(20 + 12 + 420 + 2500, money);   // the fee came with the talk
        Do(new Tick(), advances: false);   // short of the rent
        money += 150;   // another photo sold
        Do(new Tick());
        var before = money;
        Do(new Arrived("home"));
        Assert.Equal(before - 3000, money);
        Do(new Talked("rosa"));
        Do(new Chose(0));

        Do(new Read());   // nonnos_bag
        Do(new Talked("benny"));

        Assert.Equal(lib.Missions.Select(m => m.Id), finished);
        Assert.Null(book.Active);
        Assert.Contains("roll_pl_9_86", book.Flags);
        Assert.Contains("rent_paid", book.Flags);
    }

    [Fact]
    public void PayingWaitsForTheMoney()
    {
        var lib = Lib.Value;
        var book = new MissionBook();
        book.JumpTo(lib, "front_page", 3);
        Assert.Equal("pay", book.CurrentStep(lib)!.Kind);
        Assert.False(book.Handle(new Arrived("home"), lib, GameTime.At(3, 9), 2999).Advanced);
        var paid = book.Handle(new Arrived("home"), lib, GameTime.At(3, 9), 3000);
        Assert.True(paid.Advanced);
        Assert.Equal(-3000, paid.MoneyDelta);
        Assert.Equal(Lib.Value.Missions.TakeWhile(m => m.Id != "front_page").Select(m => m.Id), book.Done.OrderBy(d => lib.Missions.ToList().FindIndex(m => m.Id == d)));
    }

    [Fact]
    public void BennyBuysOnlyOverHisCounter()
    {
        var db = TestContent.Db;
        var photo = Photo("dirk_steelman", "stumble", at: GameTime.At(0, 12));
        var away = PriceModel.EstimateAll(photo, db, GameTime.At(0, 12));
        Assert.DoesNotContain(away, o => o.Outlet.Id == "bennys");
        var there = PriceModel.EstimateAll(photo, db, GameTime.At(0, 12), role => role == "benny");
        Assert.Contains(there, o => o.Outlet.Id == "bennys" && o.Dollars > 0);
    }

    [Fact]
    public void TheStoryIsSavedWithTheGame()
    {
        var book = new MissionBook();
        book.JumpTo(Lib.Value, "habit", 1);
        book.Flags.Add("stolen_swapped");
        book.Sleaze = 2;
        var saved = new SaveState(SaveState.CurrentVersion, GameTime.At(1, 9), 400, "grandpa_compact", Array.Empty<PhotoEntry>(), 7, CountyGenerator.Version,
            book, new[] { 2300.5, 1.2, 400.25 });
        var loaded = SaveState.FromJson(saved.ToJson())!;
        Assert.Equal("habit", loaded.Story!.Active);
        Assert.Equal(1, loaded.Story.Step);
        Assert.Contains("stolen_swapped", loaded.Story.Flags);
        Assert.Contains("downtown", loaded.Story.Done);
        Assert.Equal(2, loaded.Story.Sleaze);
        Assert.Equal(new[] { 2300.5, 1.2, 400.25 }, loaded.Lou);
        // a save from before the missions: no story (a new one starts) and Lou at home
        var old = SaveState.FromJson("{\"version\":2,\"now\":{\"day\":0,\"secondsOfDay\":36000},\"money\":20,\"lensId\":\"grandpa_compact\",\"photos\":[],\"countySeed\":5,\"countyVersion\":3}");
        Assert.Null(old!.Story);
        Assert.Null(old.Lou);
    }
}
