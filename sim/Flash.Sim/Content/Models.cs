using System.Text.Json.Serialization;

namespace Flash.Sim.Content;

/// <summary>A piece of player-facing text in every supported language. English is required.</summary>
public sealed class LocText
{
    [JsonPropertyName("en")] public string En { get; set; } = "";
    [JsonPropertyName("nl")] public string? Nl { get; set; }

    public string Get(string locale) => locale == "nl" && !string.IsNullOrEmpty(Nl) ? Nl : En;
    public override string ToString() => En;
}

/// <summary>What a celebrity can be caught doing, and what that is worth.</summary>
public sealed class MomentDef
{
    public string Id { get; set; } = "";
    /// <summary>scandal, glamour, news, everyday</summary>
    public string Category { get; set; } = "everyday";
    /// <summary>Scandal value 0..1 at the peak of the moment.</summary>
    public double Value { get; set; }
    /// <summary>Story weight 0..1: how much this moment proves or advances a storyline by default.</summary>
    public double Story { get; set; }
    /// <summary>Typical duration in game seconds.</summary>
    public double Duration { get; set; } = 10;
    /// <summary>Hours until the photo's freshness halves.</summary>
    public double DecayHalfLifeHours { get; set; } = 24;
    /// <summary>Needs a companion celeb or NPC (kiss, argument, secret meeting).</summary>
    public bool NeedsCompanion { get; set; }
    /// <summary>Caption template; {celeb} and {companion} are replaced.</summary>
    public LocText Caption { get; set; } = new();
    /// <summary>Animation the view plays for this moment.</summary>
    public string Animation { get; set; } = "idle";
}

public sealed class RoutineStepDef
{
    /// <summary>goto, pause, moment, ride (a car collects them where they stand and drops them at "at" after "seconds")</summary>
    public string Kind { get; set; } = "pause";
    /// <summary>Waypoint id for goto (the view resolves it in the level).</summary>
    public string? At { get; set; }
    /// <summary>Duration; a moment without one uses the moment's default duration, a pause 5 s.</summary>
    public double? Seconds { get; set; }
    /// <summary>Random extra seconds added to Seconds (0..Jitter).</summary>
    public double Jitter { get; set; }
    public string? Moment { get; set; }
    /// <summary>Probability 0..1 that this step happens on a given loop (1 = always).</summary>
    public double Chance { get; set; } = 1;
    public string? Companion { get; set; }
}

public sealed class CelebDef
{
    public string Id { get; set; } = "";
    public LocText Name { get; set; } = new();
    public LocText Tagline { get; set; } = new();
    /// <summary>0..1, how much any photo of them is worth.</summary>
    public double Fame { get; set; } = 0.5;
    /// <summary>0 none, 1 one bodyguard, 2 a detail, 3 a convoy.</summary>
    public int Security { get; set; }
    /// <summary>Which .glb the view loads.</summary>
    public string Model { get; set; } = "celeb_pop";
    /// <summary>The car that collects and drops this celebrity on "ride" steps.</summary>
    public string Car { get; set; } = "car_sedan";
    /// <summary>The walk cycle this celebrity uses (Aria struts).</summary>
    public string WalkAnimation { get; set; } = "walk";
    /// <summary>How they react to cameras: oblivious, poser, annoyed, hostile.</summary>
    public string Temperament { get; set; } = "annoyed";
    public List<RoutineStepDef> Routine { get; set; } = new();
}

public sealed class OutletDef
{
    public string Id { get; set; } = "";
    public LocText Name { get; set; } = new();
    public LocText Blurb { get; set; } = new();
    /// <summary>Multiplier per moment category: scandal, glamour, news, everyday.</summary>
    public Dictionary<string, double> Taste { get; set; } = new();
    /// <summary>Multiplier when the flash was used (Glimmer hates it).</summary>
    public double FlashFactor { get; set; } = 1;
    /// <summary>How much freshness matters: 1 normal, 2 twice as steep, 0.5 forgiving.</summary>
    public double FreshnessWeight { get; set; } = 1;
    /// <summary>Overall price level.</summary>
    public double PriceLevel { get; set; } = 1;
    /// <summary>A place role when it buys only there, over the counter (Benny's); null: from anywhere, by phone.</summary>
    public string? At { get; set; }
}

public sealed class LensDef
{
    public string Id { get; set; } = "";
    public LocText Name { get; set; } = new();
    public double MinMm { get; set; } = 28;
    public double MaxMm { get; set; } = 80;
    /// <summary>0..1 light gathering; 1 is a bright professional lens.</summary>
    public double Brightness { get; set; } = 0.4;
    /// <summary>Handheld shake multiplier; 1 is bare hands with a cheap lens.</summary>
    public double Shake { get; set; } = 1;
    /// <summary>Autofocus speed 0..1.</summary>
    public double Autofocus { get; set; } = 0.3;
    public int Price { get; set; }
}

/// <summary>A kind of passer-by. The game spawns a moderate crowd from these.</summary>
public sealed class CrowdDef
{
    public string Id { get; set; } = "";
    /// <summary>Model files; one is picked per person (variants a, b, c).</summary>
    public List<string> Models { get; set; } = new();
    /// <summary>wander, vendor, hustler, jog, dogwalk, cop</summary>
    public string Behaviour { get; set; } = "wander";
    /// <summary>How they react to a celebrity nearby: flock (phone photos), cheer, ignore.</summary>
    public string Reaction { get; set; } = "ignore";
    /// <summary>Relative share of the wandering crowd (vendors and hustlers are placed, not drawn).</summary>
    public double Weight { get; set; } = 1;
    public double Speed { get; set; } = 1.2;
    public double Height { get; set; } = 1.75;
    /// <summary>Stand-in colours until the model exists: body, hat (optional).</summary>
    public string Body { get; set; } = "white";
    public string? Hat { get; set; }
    /// <summary>For placed people: the waypoint they work at.</summary>
    public string? Post { get; set; }
}
