using System.Text.Json;
using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.World;

namespace Flash.Sim.Story;

/// <summary>
/// A story mission (content/missions/*.jsonc, docs/MISSIONS.md): a chain of steps, the next one is
/// the objective. Places are the county's place roles (Places), never coordinates. Its words are
/// string keys (content/strings/story.csv): the title is "story.&lt;id&gt;".
/// </summary>
public sealed class MissionDef
{
    public string Id { get; init; } = "";
    public int Act { get; init; } = 1;
    public List<StepDef> Steps { get; init; } = new();
    public RewardDef Reward { get; init; } = new();

    public string TitleKey => $"story.{Id}";
}

/// <summary>
/// One step. Kinds: talk (to a contact, where they are), message (a text on the phone), goto (be at a
/// place), photo (a star, which moments, how good), sell (to an outlet, for at least so much), money
/// (have so much), pay (hand it over at a place), wait (until a time), choose (one of the options).
/// From and Until are times of day ("18:45"): goto, pay, photo and wait count only inside that window.
/// </summary>
public sealed class StepDef
{
    public string Kind { get; init; } = "goto";
    /// <summary>The place role (goto, pay; for a photo, where to look).</summary>
    public string? At { get; init; }
    /// <summary>Metres from the place that count as there.</summary>
    public double Radius { get; init; } = 30;
    /// <summary>The contact a talk is with.</summary>
    public string? Who { get; init; }
    /// <summary>Talk, message and choose: [speaker, string key] pairs; the speaker is "lou" or a contact id.</summary>
    public List<string[]> Lines { get; init; } = new();
    public string? Celeb { get; init; }
    public List<string> Moments { get; init; } = new();
    public string? Companion { get; init; }
    public double MinQuality { get; init; }
    public double MinExclusive { get; init; }
    public string? Outlet { get; init; }
    public int Dollars { get; init; }
    /// <summary>Money handed over when the step is done (a fee).</summary>
    public int Pays { get; init; }
    public string? From { get; init; }
    public string? Until { get; init; }
    public List<ChoiceDef> Choices { get; init; } = new();
    /// <summary>A string key for the objective; empty: one is made from the kind ("story.obj.&lt;kind&gt;").</summary>
    public string? Objective { get; init; }
    /// <summary>A star made to be somewhere, doing something, while this step is on (and in its window).</summary>
    public SceneDef? Stage { get; init; }
    /// <summary>A hint under the objective (a string key): how to do what the step asks.</summary>
    public string? Tip { get; init; }

    public bool HasWindow => From is not null || Until is not null;

    /// <summary>Inside the step's window (always, without one). Windows may run past midnight.</summary>
    public bool InWindow(GameTime now)
    {
        if (!HasWindow) return true;
        var t = now.SecondsOfDay;
        var from = From is null ? 0 : Clock(From);
        var until = Until is null ? GameTime.DaySeconds : Clock(Until);
        return from <= until ? t >= from && t <= until : t >= from || t <= until;
    }

    /// <summary>The next time the window opens, from <paramref name="now"/> (now itself when it is open).</summary>
    public GameTime Opens(GameTime now)
    {
        if (InWindow(now) || From is null) return now;
        var from = Clock(From);
        return new GameTime(now.SecondsOfDay < from ? now.Day : now.Day + 1, from);
    }

    public static double Clock(string hhmm)
    {
        var parts = hhmm.Split(':');
        return int.Parse(parts[0]) * 3600 + (parts.Length > 1 ? int.Parse(parts[1]) * 60 : 0);
    }

    /// <summary>A photo that does: the star, the moment, the company, good and exclusive enough.</summary>
    public bool Matches(PhotoScore s) =>
        s.HasSubject
        && (Celeb is null or "any" || s.SubjectId == Celeb)
        && (Moments.Count == 0 || Moments.Contains(s.MomentId!))
        && (Companion is null || s.CompanionId == Companion)
        && s.Quality >= MinQuality && s.Exclusivity >= MinExclusive;

    /// <summary>The place this step happens at: its own, its contact's, or its staged star's.</summary>
    public string? Place(MissionLibrary lib) => At ?? (Who is not null && lib.Contacts.TryGetValue(Who, out var c) ? c.At : Stage?.At);
}

public sealed class ChoiceDef
{
    /// <summary>The option's text (a string key).</summary>
    public string Key { get; init; } = "";
    public List<string> Flags { get; init; } = new();
    /// <summary>The two reputation bars (docs/DESIGN.md): what the city thinks of how you work.</summary>
    public int Sleaze { get; init; }
    public int Respected { get; init; }
    public int Money { get; init; }
}

/// <summary>A star put somewhere for a step: at a place, doing these moments in turn, perhaps with company.</summary>
public sealed class SceneDef
{
    public string Celeb { get; init; } = "";
    public string At { get; init; } = "";
    public List<string> Moments { get; init; } = new() { "pose" };
    public string? Companion { get; init; }
}

public sealed class RewardDef
{
    public int Money { get; init; }
    public int Sleaze { get; init; }
    public int Respected { get; init; }
    public List<string> Flags { get; init; } = new();
}

/// <summary>Someone missions send you to (content/contacts.jsonc): their model and the place role they are found at. Their name is "contact.&lt;id&gt;".</summary>
public sealed class ContactDef
{
    public string Id { get; init; } = "";
    public string Model { get; init; } = "";
    public string At { get; init; } = "";
    /// <summary>There only when a step needs them (Vic: the rest of the time he is out on the street, shooting).</summary>
    public bool OnCall { get; init; }

    public string NameKey => $"contact.{Id}";
}

/// <summary>The story's missions, in order, and the contacts.</summary>
public sealed class MissionLibrary
{
    public IReadOnlyList<MissionDef> Missions { get; }
    public IReadOnlyDictionary<string, ContactDef> Contacts { get; }

    public static readonly string[] Kinds = { "talk", "message", "goto", "photo", "sell", "money", "pay", "wait", "choose" };

    public MissionLibrary(IEnumerable<MissionDef> missions, IEnumerable<ContactDef> contacts)
    {
        Missions = missions.ToList();
        Contacts = contacts.ToDictionary(c => c.Id);
    }

    /// <summary>content/missions/*.jsonc (lists, the files in name order) and content/contacts.jsonc.</summary>
    public static MissionLibrary Load(string contentDir)
    {
        var missions = new List<MissionDef>();
        var dir = Path.Combine(contentDir, "missions");
        if (Directory.Exists(dir))
            foreach (var f in Directory.GetFiles(dir, "*.jsonc").OrderBy(f => f, StringComparer.Ordinal))
                missions.AddRange(JsonSerializer.Deserialize<List<MissionDef>>(File.ReadAllText(f), ContentDb.JsonOptions) ?? new());
        var contactsPath = Path.Combine(contentDir, "contacts.jsonc");
        var contacts = File.Exists(contactsPath) ? JsonSerializer.Deserialize<List<ContactDef>>(File.ReadAllText(contactsPath), ContentDb.JsonOptions) ?? new() : new();
        return new MissionLibrary(missions, contacts);
    }

    public MissionDef? Find(string id) => Missions.FirstOrDefault(m => m.Id == id);

    /// <summary>
    /// Every problem with the missions, as lines. <paramref name="places"/>: a generated county's
    /// places (the roles must exist; a place that is not a landmark needs a "place.&lt;role&gt;" name);
    /// <paramref name="strings"/>: the string tables' keys.
    /// </summary>
    public List<string> Validate(ContentDb db, IReadOnlyDictionary<string, Place>? places, ISet<string> strings)
    {
        var p = new List<string>();
        void Key(string at, string key) { if (!strings.Contains(key)) p.Add($"{at}: no string '{key}'"); }
        void PlaceOk(string at, string? role)
        {
            if (role is null || places is null) return;
            if (!places.TryGetValue(role, out var place)) p.Add($"{at}: unknown place '{role}'");
            else if (place.Landmark is null) Key(at, $"place.{role}");
        }
        if (Missions.Select(m => m.Id).Distinct().Count() != Missions.Count) p.Add("missions: duplicate ids");
        foreach (var c in Contacts.Values)
        {
            Key($"contact {c.Id}", c.NameKey);
            PlaceOk($"contact {c.Id}", c.At);
        }
        Key("contacts", "contact.lou");
        foreach (var m in Missions)
        {
            Key($"mission {m.Id}", m.TitleKey);
            if (m.Steps.Count == 0) p.Add($"mission {m.Id}: no steps");
            foreach (var (s, i) in m.Steps.Select((s, i) => (s, i)))
            {
                var at = $"mission {m.Id} step {i + 1} ({s.Kind})";
                if (!Kinds.Contains(s.Kind)) { p.Add($"{at}: unknown kind"); continue; }
                if (s.Kind == "talk" && (s.Who is null || !Contacts.ContainsKey(s.Who))) p.Add($"{at}: unknown contact '{s.Who}'");
                if (s.Kind is "goto" or "pay" && s.At is null) p.Add($"{at}: needs a place ('at')");
                if (s.Kind is "money" or "pay" && s.Dollars <= 0) p.Add($"{at}: needs dollars");
                if (s.Kind == "wait" && s.From is null) p.Add($"{at}: needs 'from'");
                if (s.Kind == "choose" && s.Choices.Count < 2) p.Add($"{at}: a choice needs two options");
                if (s.Kind is "talk" or "message" && s.Lines.Count == 0) p.Add($"{at}: nothing said");
                PlaceOk(at, s.At);
                if (s.Celeb is not null and not "any" && !db.Celebs.ContainsKey(s.Celeb)) p.Add($"{at}: unknown celeb '{s.Celeb}'");
                foreach (var mo in s.Moments) if (!db.Moments.ContainsKey(mo)) p.Add($"{at}: unknown moment '{mo}'");
                if (s.Outlet is not null && !db.Outlets.ContainsKey(s.Outlet)) p.Add($"{at}: unknown outlet '{s.Outlet}'");
                foreach (var line in s.Lines)
                {
                    if (line.Length != 2) { p.Add($"{at}: a line is [speaker, key]"); continue; }
                    if (line[0] != "lou" && !Contacts.ContainsKey(line[0])) p.Add($"{at}: unknown speaker '{line[0]}'");
                    Key(at, line[1]);
                }
                foreach (var ch in s.Choices) Key(at, ch.Key);
                Key(at, s.Objective ?? $"story.obj.{s.Kind}");
                if (s.Tip is not null) Key(at, s.Tip);
                if (s.Stage is { } st)
                {
                    if (!db.Celebs.ContainsKey(st.Celeb)) p.Add($"{at}: stage: unknown celeb '{st.Celeb}'");
                    foreach (var mo in st.Moments)
                        if (!db.Moments.TryGetValue(mo, out var md)) p.Add($"{at}: stage: unknown moment '{mo}'");
                        else if (md.NeedsCompanion && st.Companion is null) p.Add($"{at}: stage: '{mo}' needs a companion");
                    PlaceOk($"{at} stage", st.At);
                }
                foreach (var t in new[] { s.From, s.Until })
                    if (t is not null && (t.Split(':') is not [var hh, var mm] || !int.TryParse(hh, out var h) || !int.TryParse(mm, out var mi) || h > 23 || mi > 59))
                        p.Add($"{at}: bad time '{t}' (hh:mm)");
            }
        }
        return p;
    }
}

/// <summary>Something that happened in the game, for the mission book to hold against the current step.</summary>
public abstract record MissionEvent;
/// <summary>Lou is at a place role.</summary>
public sealed record Arrived(string Place) : MissionEvent;
/// <summary>A conversation with a contact played to its end.</summary>
public sealed record Talked(string Who) : MissionEvent;
/// <summary>A phone message read.</summary>
public sealed record Read : MissionEvent;
public sealed record Shot(PhotoScore Score) : MissionEvent;
public sealed record Sold(string Outlet, int Dollars, PhotoScore Score) : MissionEvent;
public sealed record Chose(int Option) : MissionEvent;
/// <summary>Time passes: money and wait steps look at the clock and the cash.</summary>
public sealed record Tick : MissionEvent;

/// <summary>What handling an event did: the step moved on, a mission was finished (its id), money to give or take, a mission started.</summary>
public sealed record MissionOutcome(bool Advanced, string? Completed = null, int MoneyDelta = 0, string? Started = null)
{
    public static readonly MissionOutcome Nothing = new(false);
}

/// <summary>
/// The story so far: the missions done, the one on and its step, the flags the choices set, and
/// Lou's two reputation bars. The story runs in order: when a mission is done the next one in the
/// library starts. Story missions wait for you (docs/STORY.md, decided 2026-10-22). Saved with the game.
/// </summary>
public sealed class MissionBook
{
    public HashSet<string> Done { get; init; } = new();
    public string? Active { get; set; }
    public int Step { get; set; }
    public HashSet<string> Flags { get; init; } = new();
    public int Sleaze { get; set; }
    public int Respected { get; set; }
    /// <summary>The jobs (Story.JobBoard) done: briefs answered, sightings caught.</summary>
    public HashSet<string> JobsDone { get; init; } = new();

    public MissionDef? Current(MissionLibrary lib) => Active is null ? null : lib.Find(Active);
    public StepDef? CurrentStep(MissionLibrary lib) => Current(lib) is { } m && Step >= 0 && Step < m.Steps.Count ? m.Steps[Step] : null;

    /// <summary>Starts the next mission of the story when none is on. Its id, or null.</summary>
    public string? StartNext(MissionLibrary lib)
    {
        if (Active is not null && lib.Find(Active) is not null) return null;
        var next = lib.Missions.FirstOrDefault(m => !Done.Contains(m.Id));
        Active = next?.Id;
        Step = 0;
        return next?.Id;
    }

    /// <summary>Jumps to a mission (harness and debugging): everything before it done, at the given step.</summary>
    public void JumpTo(MissionLibrary lib, string id, int step = 0)
    {
        Done.Clear();
        foreach (var m in lib.Missions) { if (m.Id == id) break; Done.Add(m.Id); }
        Active = id;
        Step = step;
    }

    /// <summary>Holds an event against the current step; moves on when it meets it (finishing the mission and starting the next at its end).</summary>
    public MissionOutcome Handle(MissionEvent e, MissionLibrary lib, GameTime now, int money)
    {
        var step = CurrentStep(lib);
        if (step is null) return StartNext(lib) is { } started ? new MissionOutcome(false, Started: started) : MissionOutcome.Nothing;
        var met = e switch
        {
            Talked t => step.Kind == "talk" && t.Who == step.Who,
            Read => step.Kind == "message",
            Arrived a => a.Place == step.At && step.InWindow(now) && step.Kind switch
            {
                "goto" => true,
                "pay" => money >= step.Dollars,
                _ => false,
            },
            Shot s => step.Kind == "photo" && step.InWindow(now) && step.Matches(s.Score),
            Sold s => step.Kind == "sell" && (step.Outlet is null || s.Outlet == step.Outlet) && s.Dollars >= step.Dollars
                      && (step.Celeb is null && step.Moments.Count == 0 && step.Companion is null || step.Matches(s.Score)),
            Chose c => step.Kind == "choose" && c.Option >= 0 && c.Option < step.Choices.Count,
            Tick => step.Kind switch
            {
                "money" => money >= step.Dollars,
                "wait" => step.InWindow(now),
                _ => false,
            },
            _ => false,
        };
        if (!met) return MissionOutcome.Nothing;
        var delta = (step.Kind == "pay" ? -step.Dollars : 0) + step.Pays;
        if (e is Chose chose)
        {
            var c = step.Choices[chose.Option];
            foreach (var f in c.Flags) Flags.Add(f);
            Sleaze += c.Sleaze; Respected += c.Respected; delta += c.Money;
        }
        Step++;
        var mission = Current(lib)!;
        if (Step < mission.Steps.Count) return new MissionOutcome(true, MoneyDelta: delta);
        Done.Add(mission.Id);
        foreach (var f in mission.Reward.Flags) Flags.Add(f);
        Sleaze += mission.Reward.Sleaze; Respected += mission.Reward.Respected;
        delta += mission.Reward.Money;
        Active = null; Step = 0;
        return new MissionOutcome(true, mission.Id, delta, StartNext(lib));
    }
}
