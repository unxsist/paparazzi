using Godot;

namespace Flash.Audio;

/// <summary>
/// One-shot sounds by name (godot/assets/sfx/&lt;name&gt;.mp3, made with ElevenLabs):
/// the phone, the till, a click. A name without a file is silent.
/// </summary>
public static class Sounds
{
    private static readonly Dictionary<string, AudioStream?> Cache = new();
    private static readonly List<AudioStreamPlayer> Players = new();

    public static void Play(string name, float volumeDb = -4, float pitch = 1)
    {
        if (!Cache.TryGetValue(name, out var stream))
        {
            var path = $"res://assets/sfx/{name}.mp3";
            Cache[name] = stream = ResourceLoader.Exists(path) ? GD.Load<AudioStream>(path) : null;
        }
        if (stream is null || Engine.GetMainLoop() is not SceneTree tree) return;
        var player = Players.FirstOrDefault(p => GodotObject.IsInstanceValid(p) && !p.Playing);
        if (player is null)
        {
            Players.RemoveAll(p => !GodotObject.IsInstanceValid(p));
            player = new AudioStreamPlayer { Bus = "Effects", ProcessMode = Node.ProcessModeEnum.Always };
            tree.Root.CallDeferred(Node.MethodName.AddChild, player);
            Players.Add(player);
            Callable.From(() => { player.Stream = stream; player.VolumeDb = volumeDb; player.PitchScale = pitch; player.Play(); }).CallDeferred();
            return;
        }
        player.Stream = stream; player.VolumeDb = volumeDb; player.PitchScale = pitch;
        player.Play();
    }
}
