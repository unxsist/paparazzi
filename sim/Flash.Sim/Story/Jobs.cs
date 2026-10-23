using System.Text.Json;
using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;

namespace Flash.Sim.Story;

/// <summary>
/// The work between the story missions (docs/MISSIONS.md: timed jobs, surprises): every day the
/// outlets put out briefs (a kind of photo of a star, by a deadline, for a bonus on top of the
/// price) and stars turn up somewhere in the county for an hour or so (sightings: Benny hears of
/// them). Made from the playthrough's seed and the day, so a day offers the same jobs every time
/// you load it; content/jobs.jsonc says what kinds there are.
/// </summary>
public sealed class JobDefs
{
    public List<BriefDef> Briefs { get; init; } = new();
    public SightingDefs Sightings { get; init; } = new();
    /// <summary>Briefs a day.</summary>
    public int BriefsPerDay { get; init; } = 2;

    public static JobDefs Load(string contentDir)
    {
        var path = Path.Combine(contentDir, "jobs.jsonc");
        return File.Exists(path) ? JsonSerializer.Deserialize<JobDefs>(File.ReadAllText(path), ContentDb.JsonOptions) ?? new() : new();
    }

    public List<string> Validate(ContentDb db, IReadOnlyDictionary<string, World.Place>? places, ISet<string> strings)
    {
        var p = new List<string>();
        foreach (var b in Briefs)
        {
            if (!db.Outlets.ContainsKey(b.Outlet)) p.Add($"jobs: brief for unknown outlet '{b.Outlet}'");
            if (b.Category is not ("scandal" or "glamour" or "news" or "everyday")) p.Add($"jobs: brief {b.Outlet}: unknown category '{b.Category}'");
            if (!strings.Contains(b.Text)) p.Add($"jobs: no string '{b.Text}'");
            if (b.Bonus.Length != 2 || b.Hours.Length != 2) p.Add($"jobs: brief {b.Outlet}: bonus and hours are [min, max]");
        }
        foreach (var place in Sightings.Places)
            if (places is not null && !places.ContainsKey(place)) p.Add($"jobs: sighting at unknown place '{place}'");
        foreach (var (celeb, moments) in Sightings.Moments)
        {
            if (!db.Celebs.ContainsKey(celeb)) p.Add($"jobs: sightings: unknown celeb '{celeb}'");
            foreach (var m in moments)
                if (!db.Moments.TryGetValue(m, out var md)) p.Add($"jobs: sightings: unknown moment '{m}'");
                else if (md.NeedsCompanion) p.Add($"jobs: sightings: '{m}' needs a companion");
        }
        if (!strings.Contains(Sightings.Text)) p.Add($"jobs: no string '{Sightings.Text}'");
        return p;
    }
}

public sealed class BriefDef
{
    public string Outlet { get; init; } = "";
    /// <summary>The moment's category the outlet wants (scandal, glamour, news, everyday).</summary>
    public string Category { get; init; } = "glamour";
    public int[] Bonus { get; init; } = { 120, 260 };
    /// <summary>How long it stays open, [min, max] game hours.</summary>
    public int[] Hours { get; init; } = { 5, 9 };
    /// <summary>The message (a string key): {outlet} {celeb} {bonus} {until}.</summary>
    public string Text { get; init; } = "";
}

public sealed class SightingDefs
{
    public int PerDay { get; init; } = 3;
    /// <summary>Where stars turn up (place roles).</summary>
    public List<string> Places { get; init; } = new();
    /// <summary>How long they stay, [min, max] game minutes.</summary>
    public int[] Minutes { get; init; } = { 40, 90 };
    /// <summary>The hours they may turn up in, [from, until).</summary>
    public int[] Hours { get; init; } = { 8, 23 };
    /// <summary>Per star, what they may be doing when they are spotted.</summary>
    public Dictionary<string, List<string>> Moments { get; init; } = new();
    /// <summary>The message (a string key): {celeb} {place} {until}.</summary>
    public string Text { get; init; } = "";
}

/// <summary>One job of a day. Kind "brief" (Outlet, Category, Bonus) or "sighting" (Place, Moments).</summary>
public sealed record Job(string Id, string Kind, string Celeb, GameTime Start, GameTime End, string TextKey,
    string? Outlet = null, string? Category = null, int Bonus = 0, string? Place = null, IReadOnlyList<string>? Moments = null)
{
    public bool Open(GameTime now) => now >= Start && now < End;

    /// <summary>A sale that answers the brief: its outlet, its star, its kind of moment, while it is open.</summary>
    public bool Answers(string outlet, PhotoScore s, GameTime now) =>
        Kind == "brief" && Open(now) && outlet == Outlet && s.HasSubject && s.SubjectId == Celeb && s.Category == Category;
}

public static class JobBoard
{
    /// <summary>The day's jobs, the same for the same seed and day.</summary>
    public static List<Job> ForDay(JobDefs defs, ContentDb db, ulong seed, int day)
    {
        var jobs = new List<Job>();
        var rng = new Rng(seed ^ ((ulong)(day + 1) * 0x9E3779B97F4A7C15UL)).Fork("jobs");
        var celebs = db.Celebs.Keys.OrderBy(k => k, StringComparer.Ordinal).ToList();
        if (celebs.Count == 0) return jobs;
        for (var i = 0; i < defs.BriefsPerDay && defs.Briefs.Count > 0; i++)
        {
            var b = rng.Pick(defs.Briefs);
            var celeb = rng.Pick(celebs);
            var start = GameTime.At(day, 7 + rng.Next(6), rng.Next(4) * 15);
            var end = start.AddSeconds(3600 * (b.Hours[0] + rng.Next(b.Hours[1] - b.Hours[0] + 1)));
            var bonus = (int)Math.Round((b.Bonus[0] + rng.NextDouble() * (b.Bonus[1] - b.Bonus[0])) / 10) * 10;
            jobs.Add(new Job($"d{day}.brief{i}", "brief", celeb, start, end, b.Text, b.Outlet, b.Category, bonus));
        }
        var s = defs.Sightings;
        var who = s.Moments.Keys.Where(db.Celebs.ContainsKey).OrderBy(k => k, StringComparer.Ordinal).ToList();
        var usedPlaces = new HashSet<string>();
        for (var i = 0; i < s.PerDay && who.Count > 0 && s.Places.Count > 0; i++)
        {
            var celeb = rng.Pick(who);
            var place = rng.Pick(s.Places);
            for (var k = 0; k < 4 && usedPlaces.Contains(place); k++) place = rng.Pick(s.Places);
            usedPlaces.Add(place);
            var hourSpan = Math.Max(1, s.Hours[1] - s.Hours[0]);
            // spread over the day: each sighting in its own part of it
            var slot = hourSpan / (double)s.PerDay;
            var startHours = s.Hours[0] + slot * i + rng.NextDouble() * Math.Max(0, slot - 1);
            var start = new GameTime(day, Math.Round(startHours * 4) * 900);
            var end = start.AddSeconds(60 * (s.Minutes[0] + rng.Next(s.Minutes[1] - s.Minutes[0] + 1)));
            var pool = s.Moments[celeb];
            var moments = pool.OrderBy(_ => rng.NextU64()).Take(Math.Min(3, pool.Count)).ToList();
            jobs.Add(new Job($"d{day}.seen{i}", "sighting", celeb, start, end, s.Text, Place: place, Moments: moments));
        }
        return jobs;
    }

    /// <summary>The jobs open now (today's and any of yesterday's running past midnight) that are not done.</summary>
    public static List<Job> Open(JobDefs defs, ContentDb db, ulong seed, GameTime now, ISet<string> done)
    {
        var jobs = ForDay(defs, db, seed, now.Day);
        if (now.Day > 0) jobs.InsertRange(0, ForDay(defs, db, seed, now.Day - 1));
        return jobs.Where(j => j.Open(now) && !done.Contains(j.Id)).ToList();
    }
}
