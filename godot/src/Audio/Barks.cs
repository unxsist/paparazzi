using System.Text.Json;
using Flash.App;
using Godot;

namespace Flash.Audio;

/// <summary>
/// The short things people say as it happens (content/barks.jsonc): Lou when he gets the shot or
/// sells it, a star when the flash goes off in their face, Mum and Benny when he comes up the
/// street. One of the set, voiced where the speaker stands, its words floating over them a moment.
/// </summary>
public static class Barks
{
    private static Dictionary<string, List<string>>? _sets;
    private static readonly Dictionary<string, double> NextAt = new();
    private static readonly RandomNumberGenerator Rng = new() { Seed = 77 };

    private static Dictionary<string, List<string>> Sets
    {
        get
        {
            if (_sets is not null) return _sets;
            var path = Path.Combine(Game.ContentDir(), "barks.jsonc");
            _sets = File.Exists(path) ? JsonSerializer.Deserialize<Dictionary<string, List<string>>>(File.ReadAllText(path), Flash.Sim.Content.ContentDb.JsonOptions) ?? new() : new();
            return _sets;
        }
    }

    /// <summary>One of a set's lines from <paramref name="speaker"/> (at their head), unless they spoke less than <paramref name="cooldown"/> seconds ago.</summary>
    public static bool Say(string set, Node3D speaker, float height = 1.9f, double cooldown = 12)
    {
        if (!Sets.TryGetValue(set, out var keys) || keys.Count == 0 || !GodotObject.IsInstanceValid(speaker) || !speaker.IsInsideTree()) return false;
        var who = set.Split('.')[0];
        var now = Time.GetTicksMsec() / 1000.0;
        if (NextAt.TryGetValue(who, out var next) && now < next) return false;
        var key = keys[(int)(Rng.Randi() % (uint)keys.Count)];
        var stream = Voice.For(key);
        NextAt[who] = now + cooldown + (stream?.GetLength() ?? 2);
        if (stream is not null)
        {
            var player = new AudioStreamPlayer3D { Stream = stream, Bus = "Voice", UnitSize = 9, MaxDistance = 60, Position = Vector3.Up * (height - 0.2f), VolumeDb = 2 };
            speaker.AddChild(player);
            player.Finished += player.QueueFree;
            player.Play();
        }
        // the words, over their head for a moment
        var caption = new Label3D
        {
            Text = TranslationServer.Translate(key), FontSize = 44, PixelSize = 0.0042f, OutlineSize = 12, Billboard = BaseMaterial3D.BillboardModeEnum.Enabled,
            NoDepthTest = true, Position = Vector3.Up * (height + 0.45f), Modulate = new Color("#fff7e8"), OutlineModulate = new Color(0.11f, 0.1f, 0.09f, 0.9f),
            Font = Flash.Ui.UiStyle.Nunito(900), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, RenderPriority = 12, Width = 520, AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        speaker.AddChild(caption);
        var tw = caption.CreateTween();
        tw.TweenProperty(caption, "position:y", height + 0.75f, 0.35f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        tw.TweenInterval(Math.Max(1.4, (stream?.GetLength() ?? 2) - 0.2));
        tw.TweenProperty(caption, "modulate:a", 0f, 0.4f);
        tw.TweenCallback(Callable.From(caption.QueueFree));
        if (speaker is Flash.Player.Player lou) lou.SpeakFor(stream?.GetLength() ?? 1.2);
        return true;
    }
}
