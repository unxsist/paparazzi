using System.Text.Json;
using System.Text.Json.Serialization;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.Story;

namespace Flash.Sim.Save;

/// <summary>
/// A saved game: the clock, the money, the camera and the album (the pictures themselves are files
/// the view keeps next to it, by photo id). Versioned JSON, so later saves can migrate older ones.
/// </summary>
/// <param name="CountySeed">The playthrough's county (Sim.World.CountyGenerator); 0 in saves from before the county.</param>
/// <param name="CountyVersion">The generator version the county was made with.</param>
/// <param name="Story">The mission book (Sim.Story); null in saves from before the missions.</param>
/// <param name="Lou">Where Lou was, in the world's metres [x, y, z]; null: he starts at home.</param>
public sealed record SaveState(int Version, GameTime Now, int Money, string LensId, IReadOnlyList<PhotoEntry> Photos, ulong CountySeed = 0, int CountyVersion = 0,
    MissionBook? Story = null, double[]? Lou = null)
{
    public const int CurrentVersion = 3;

    private static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = true,
        IncludeFields = false,
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        DefaultIgnoreCondition = JsonIgnoreCondition.Never,
    };

    public string ToJson() => JsonSerializer.Serialize(this, Options);

    /// <summary>The save in <paramref name="json"/>, or null when it is not one this version can read.</summary>
    public static SaveState? FromJson(string json)
    {
        try
        {
            var s = JsonSerializer.Deserialize<SaveState>(json, Options);
            return s is not null && s.Version is > 0 and <= CurrentVersion ? s : null;
        }
        catch (JsonException)
        {
            return null;
        }
    }
}
