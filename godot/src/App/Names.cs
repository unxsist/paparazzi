using Godot;

namespace Flash.App;

/// <summary>
/// StringNames made once. A string passed where Godot wants a StringName (a shader parameter, an
/// animation, an input action) becomes a new StringName on every call; in the per-frame paths that
/// was a steady stream of garbage, and its collection stalled a frame every second or so.
/// </summary>
public static class Names
{
    private static readonly Dictionary<string, StringName> Cache = new();

    public static StringName Of(string name)
    {
        if (!Cache.TryGetValue(name, out var n)) Cache[name] = n = new StringName(name);
        return n;
    }
}
