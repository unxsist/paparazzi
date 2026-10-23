using Flash.App;
using Godot;

namespace Flash.Audio;

/// <summary>The spoken lines (godot/assets/voice/&lt;locale&gt;/&lt;string key&gt;.mp3), English when a language has none.</summary>
public static class Voice
{
    private static readonly Dictionary<string, AudioStream?> Cache = new();

    public static AudioStream? For(string key)
    {
        var locale = Game.Instance.Locale;
        var id = $"{locale}/{key}";
        if (Cache.TryGetValue(id, out var s)) return s;
        foreach (var l in new[] { locale, "en" })
        {
            var path = $"res://assets/voice/{l}/{key}.mp3";
            if (ResourceLoader.Exists(path)) return Cache[id] = GD.Load<AudioStream>(path);
        }
        return Cache[id] = null;
    }
}
