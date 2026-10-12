using Godot;

namespace Flash.World;

/// <summary>Plays an animation by name, falling back to the nearest one a model has (the v2 set is larger than v1).</summary>
public static class Anim
{
    private static readonly Dictionary<string, string[]> Fallback = new()
    {
        ["walk_strut"] = new[] { "walk" }, ["phone_argue"] = new[] { "phone" }, ["sip_coffee"] = new[] { "idle" },
        ["carry_bags"] = new[] { "idle" }, ["selfie"] = new[] { "phone" }, ["pose"] = new[] { "wave" }, ["kiss"] = new[] { "idle" },
        ["argue"] = new[] { "phone_argue", "phone" }, ["cry"] = new[] { "idle" }, ["cheer"] = new[] { "wave" },
        ["phone_photo"] = new[] { "phone" }, ["vend"] = new[] { "idle" }, ["jog"] = new[] { "run" }, ["walk_dog"] = new[] { "walk" },
        ["idle_bored"] = new[] { "idle" }, ["point"] = new[] { "wave" }, ["sit"] = new[] { "idle" },
    };

    public static string? Resolve(AnimationPlayer player, string name)
    {
        if (player.HasAnimation(name)) return name;
        if (Fallback.TryGetValue(name, out var alts))
            foreach (var a in alts) if (player.HasAnimation(a)) return a;
        return player.HasAnimation("idle") ? "idle" : null;
    }

    /// <summary>Play with a blend; returns the name actually playing.</summary>
    public static string Play(AnimationPlayer? player, string name, string current, double blend = 0.2)
    {
        if (player is null) return current;
        var resolved = Resolve(player, name);
        if (resolved is null || resolved == current) return current;
        player.Play(resolved, blend);
        return resolved;
    }
}
