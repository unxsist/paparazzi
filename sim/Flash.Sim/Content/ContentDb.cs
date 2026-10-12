using System.Text.Json;

namespace Flash.Sim.Content;

/// <summary>
/// Everything the game knows about the world's cast and economy, read from JSONC files in a
/// content directory: moments.jsonc, outlets.jsonc, lenses.jsonc and celebs/*.jsonc.
/// </summary>
public sealed class ContentDb
{
    public static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
    };

    public IReadOnlyDictionary<string, MomentDef> Moments { get; }
    public IReadOnlyDictionary<string, CelebDef> Celebs { get; }
    public IReadOnlyDictionary<string, OutletDef> Outlets { get; }
    public IReadOnlyDictionary<string, LensDef> Lenses { get; }
    public IReadOnlyDictionary<string, CrowdDef> Crowd { get; }

    public ContentDb(IEnumerable<MomentDef> moments, IEnumerable<CelebDef> celebs, IEnumerable<OutletDef> outlets, IEnumerable<LensDef> lenses, IEnumerable<CrowdDef>? crowd = null)
    {
        Crowd = (crowd ?? Enumerable.Empty<CrowdDef>()).ToDictionary(c => c.Id);
        Moments = moments.ToDictionary(m => m.Id);
        Celebs = celebs.ToDictionary(c => c.Id);
        Outlets = outlets.ToDictionary(o => o.Id);
        Lenses = lenses.ToDictionary(l => l.Id);
    }

    public static ContentDb Load(string dir)
    {
        var moments = ReadList<MomentDef>(Path.Combine(dir, "moments.jsonc"));
        var outlets = ReadList<OutletDef>(Path.Combine(dir, "outlets.jsonc"));
        var lenses = ReadList<LensDef>(Path.Combine(dir, "lenses.jsonc"));
        var crowd = ReadList<CrowdDef>(Path.Combine(dir, "crowd.jsonc"));
        var celebs = new List<CelebDef>();
        var celebDir = Path.Combine(dir, "celebs");
        if (Directory.Exists(celebDir))
            foreach (var f in Directory.GetFiles(celebDir, "*.jsonc").OrderBy(f => f, StringComparer.Ordinal))
                celebs.Add(Read<CelebDef>(f));
        return new ContentDb(moments, celebs, outlets, lenses, crowd);
    }

    private static List<T> ReadList<T>(string path) =>
        File.Exists(path) ? JsonSerializer.Deserialize<List<T>>(File.ReadAllText(path), JsonOptions) ?? new() : new();

    private static T Read<T>(string path) =>
        JsonSerializer.Deserialize<T>(File.ReadAllText(path), JsonOptions) ?? throw new InvalidDataException($"empty: {path}");

    /// <summary>Every problem with the content, as human-readable lines. Empty means valid.</summary>
    public List<string> Validate()
    {
        var problems = new List<string>();
        var categories = new HashSet<string> { "scandal", "glamour", "news", "everyday" };
        foreach (var m in Moments.Values)
        {
            if (!categories.Contains(m.Category)) problems.Add($"moment {m.Id}: unknown category '{m.Category}'");
            if (m.Value is < 0 or > 1) problems.Add($"moment {m.Id}: value {m.Value} outside 0..1");
            if (m.Story is < 0 or > 1) problems.Add($"moment {m.Id}: story {m.Story} outside 0..1");
            if (m.Duration <= 0) problems.Add($"moment {m.Id}: duration must be positive");
            if (string.IsNullOrWhiteSpace(m.Caption.En)) problems.Add($"moment {m.Id}: missing English caption");
        }
        foreach (var c in Celebs.Values)
        {
            if (string.IsNullOrWhiteSpace(c.Name.En)) problems.Add($"celeb {c.Id}: missing English name");
            if (c.Fame is < 0 or > 1) problems.Add($"celeb {c.Id}: fame {c.Fame} outside 0..1");
            if (c.Routine.Count == 0) problems.Add($"celeb {c.Id}: empty routine");
            if (c.Routine.Any(r => r.Kind == "ride") && !Moments.ContainsKey("arrival")) problems.Add($"celeb {c.Id}: rides need the 'arrival' moment");
            foreach (var (s, i) in c.Routine.Select((s, i) => (s, i)))
            {
                switch (s.Kind)
                {
                    case "goto" when string.IsNullOrEmpty(s.At): problems.Add($"celeb {c.Id} step {i}: goto without 'at'"); break;
                    case "ride" when string.IsNullOrEmpty(s.At): problems.Add($"celeb {c.Id} step {i}: ride without 'at'"); break;
                    case "moment" when s.Moment is null || !Moments.ContainsKey(s.Moment): problems.Add($"celeb {c.Id} step {i}: unknown moment '{s.Moment}'"); break;
                    case "moment" when Moments[s.Moment!].NeedsCompanion && string.IsNullOrEmpty(s.Companion): problems.Add($"celeb {c.Id} step {i}: moment '{s.Moment}' needs a companion"); break;
                    case "goto" or "pause" or "moment" or "ride": break;
                    default: problems.Add($"celeb {c.Id} step {i}: unknown kind '{s.Kind}'"); break;
                }
                if (s.Chance is < 0 or > 1) problems.Add($"celeb {c.Id} step {i}: chance outside 0..1");
            }
        }
        foreach (var o in Outlets.Values)
        {
            if (string.IsNullOrWhiteSpace(o.Name.En)) problems.Add($"outlet {o.Id}: missing English name");
            foreach (var cat in categories)
                if (!o.Taste.ContainsKey(cat)) problems.Add($"outlet {o.Id}: no taste for '{cat}'");
        }
        foreach (var l in Lenses.Values)
            if (l.MinMm <= 0 || l.MaxMm < l.MinMm) problems.Add($"lens {l.Id}: bad focal range {l.MinMm}..{l.MaxMm}");
        if (Lenses.Count == 0) problems.Add("no lenses");
        var behaviours = new HashSet<string> { "wander", "vendor", "hustler", "jog", "dogwalk", "cop" };
        var reactions = new HashSet<string> { "flock", "cheer", "ignore" };
        foreach (var c in Crowd.Values)
        {
            if (c.Models.Count == 0) problems.Add($"crowd {c.Id}: no models");
            if (!behaviours.Contains(c.Behaviour)) problems.Add($"crowd {c.Id}: unknown behaviour '{c.Behaviour}'");
            if (!reactions.Contains(c.Reaction)) problems.Add($"crowd {c.Id}: unknown reaction '{c.Reaction}'");
            if (c.Speed <= 0 || c.Height <= 0) problems.Add($"crowd {c.Id}: speed and height must be positive");
            if (c.Behaviour is "vendor" or "hustler" && string.IsNullOrEmpty(c.Post)) problems.Add($"crowd {c.Id}: a {c.Behaviour} needs a post");
        }
        if (Outlets.Count == 0) problems.Add("no outlets");
        return problems;
    }
}
