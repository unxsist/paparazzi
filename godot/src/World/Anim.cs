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

    /// <summary>Clips that play once and hold their last pose; every other clip loops.</summary>
    private static readonly HashSet<string> OneShots = new() { "wave", "stumble", "aim_camera" };

    /// <summary>
    /// glTF carries no loop flag (Blender's cyclic actions import as play-once), so a character's
    /// clips get their loop mode here; without it walk and run froze on their last frame.
    /// </summary>
    public static void SetupLoops(Node model)
    {
        foreach (var player in model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>())
            foreach (var name in player.GetAnimationList())
            {
                var clip = player.GetAnimation(name);
                if (clip is null) continue;
                var bare = name.Contains('/') ? name[(name.LastIndexOf('/') + 1)..] : name;
                clip.LoopMode = OneShots.Contains(bare) ? Animation.LoopModeEnum.None : Animation.LoopModeEnum.Linear;
            }
    }

    public static string? Resolve(AnimationPlayer player, string name)
    {
        if (player.HasAnimation(global::Flash.App.Names.Of(name))) return name;
        if (Fallback.TryGetValue(name, out var alts))
            foreach (var a in alts) if (player.HasAnimation(global::Flash.App.Names.Of(a))) return a;
        return player.HasAnimation(global::Flash.App.Names.Of("idle")) ? "idle" : null;
    }

    /// <summary>Play with a blend at normal speed; returns the name actually playing.</summary>
    public static string Play(AnimationPlayer? player, string name, string current, double blend = 0.2)
    {
        if (player is null) return current;
        var resolved = Resolve(player, name);
        if (resolved is null) return current;
        player.SpeedScale = 1;
        if (resolved == current) return current;
        player.Play(global::Flash.App.Names.Of(resolved), blend);
        return resolved;
    }

    /// <summary>
    /// Locomotion matched to ground speed (the v2 clips: walk about 1.3 m/s, jog 2.9, run 4.9), so feet
    /// do not slide. Returns the clip playing.
    /// </summary>
    public static string Move(AnimationPlayer? player, float speed, string current, string walk = "walk")
    {
        if (player is null) return current;
        string clip; float natural;
        if (speed < 0.15f) { clip = "idle"; natural = 0; }
        else if (speed < 2.2f) { clip = walk; natural = 1.3f; }
        else if (speed < 3.9f) { clip = "jog"; natural = 2.9f; }
        else { clip = "run"; natural = 4.9f; }
        var resolved = Resolve(player, clip);
        if (resolved is null) return current;
        if (resolved != current) player.Play(resolved, 0.2);
        player.SpeedScale = natural > 0 ? Mathf.Clamp(speed / natural, 0.55f, 1.7f) : 1f;
        return resolved;
    }
}
