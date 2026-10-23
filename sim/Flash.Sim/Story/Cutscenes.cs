using System.Text.Json;
using Flash.Sim.Content;

namespace Flash.Sim.Story;

/// <summary>
/// A cutscene (content/cutscenes.jsonc): camera shots one after another, some with a spoken line,
/// some a title card; when it plays (a new game, a mission's step near a place, a mission done),
/// the music under it and the hour the light shows. The game plays it (godot/src/Story/Cinema.cs).
/// </summary>
public sealed class CutsceneDef
{
    public string Id { get; init; } = "";
    /// <summary>new_game, mission:&lt;id&gt;:&lt;step from 1&gt;, done:&lt;mission id&gt;.</summary>
    public string Trigger { get; init; } = "";
    /// <summary>With a mission trigger: the place Lou must be near.</summary>
    public string? Near { get; init; }
    public string? Music { get; init; }
    /// <summary>The hour the light shows while it plays ("18:35"), or the game's own.</summary>
    public string? Time { get; init; }
    public List<ShotDef> Shots { get; init; } = new();

    public string Flag => $"cut:{Id}";
}

public sealed class ShotDef
{
    /// <summary>A place role: from, to and look are then metres round its spot (right, up, out toward the street).</summary>
    public string? At { get; init; }
    public double[]? From { get; init; }
    public double[]? To { get; init; }
    public double[]? Look { get; init; }
    public double Fov { get; init; } = 45;
    public double Seconds { get; init; } = 4;
    /// <summary>[speaker, string key]: a subtitle and its voice.</summary>
    public string[]? Line { get; init; }
    /// <summary>A title card instead of a camera move: logo, act_end.</summary>
    public string? Card { get; init; }
    /// <summary>A sound as the shot begins.</summary>
    public string? Sound { get; init; }
}

public static class Cutscenes
{
    public static List<CutsceneDef> Load(string contentDir)
    {
        var path = Path.Combine(contentDir, "cutscenes.jsonc");
        return File.Exists(path) ? JsonSerializer.Deserialize<List<CutsceneDef>>(File.ReadAllText(path), ContentDb.JsonOptions) ?? new() : new();
    }

    public static List<string> Validate(IReadOnlyList<CutsceneDef> cuts, MissionLibrary lib, IReadOnlyDictionary<string, World.Place>? places, ISet<string> strings, ISet<string>? tracks)
    {
        var p = new List<string>();
        foreach (var c in cuts)
        {
            var at = $"cutscene {c.Id}";
            var t = c.Trigger.Split(':');
            switch (t[0])
            {
                case "new_game": break;
                case "mission" when t.Length == 3 && lib.Find(t[1]) is { } m && int.TryParse(t[2], out var s) && s >= 1 && s <= m.Steps.Count: break;
                case "done" when t.Length == 2 && lib.Find(t[1]) is not null: break;
                default: p.Add($"{at}: bad trigger '{c.Trigger}'"); break;
            }
            if (c.Near is not null && places is not null && !places.ContainsKey(c.Near)) p.Add($"{at}: unknown place '{c.Near}'");
            if (c.Music is not null && tracks is not null && !tracks.Contains(c.Music)) p.Add($"{at}: unknown music '{c.Music}'");
            if (c.Shots.Count == 0) p.Add($"{at}: no shots");
            foreach (var (s, i) in c.Shots.Select((s, i) => (s, i)))
            {
                var sat = $"{at} shot {i + 1}";
                if (s.Card is null && (s.From?.Length != 3 || s.To?.Length != 3 || s.Look?.Length != 3)) p.Add($"{sat}: from, to and look are [x, height, z]");
                if (s.Card is not null and not ("logo" or "act_end")) p.Add($"{sat}: unknown card '{s.Card}'");
                if (s.At is not null && places is not null && !places.ContainsKey(s.At)) p.Add($"{sat}: unknown place '{s.At}'");
                if (s.Line is { } l && (l.Length != 2 || !strings.Contains(l[1]))) p.Add($"{sat}: a line is [speaker, string key] ('{string.Join(",", l)}')");
            }
        }
        return p;
    }
}
