using Flash.App;
using Godot;

namespace Flash.Audio;

/// <summary>
/// The soundtrack (godot/assets/music): the theme on the title screen;
/// in play the day grooves taking turns, the night track after dark, the stakeout when a star the
/// story wants is near; a cutscene's own track while it plays; short stings when a mission starts
/// and ends. Tracks crossfade; the music ducks under voices and the raised camera.
/// </summary>
public partial class Music : Node
{
    public static Music? Instance { get; private set; }

    /// <summary>A track that plays instead of the automatic choice (a cutscene's), or null.</summary>
    public string? Override { get; set; }
    /// <summary>The story wants tension now (a staged star near, the step's window open).</summary>
    public bool Tense { get; set; }
    /// <summary>A voice is speaking: the music steps back.</summary>
    public bool Ducked { get; set; }

    private AudioStreamPlayer _a = null!, _b = null!, _sting = null!;
    private AudioStreamPlayer _on = null!;
    private string? _playing;
    private readonly Dictionary<string, AudioStream?> _streams = new();
    private int _dayTurn;
    private double _stingLeft;
    private float _duck;

    private const float Level = -9f;   // the tracks are mastered loud; the bed sits under the street

    public override void _Ready()
    {
        Instance = this;
        ProcessMode = ProcessModeEnum.Always;   // the pause menu keeps its music
        Settings.Bus("Music");
        Settings.Bus("MusicBed", "Music");   // the tracks: ducked under stings, voices and the camera; the stings are not
        _a = new AudioStreamPlayer { Name = "A", Bus = "MusicBed", VolumeDb = -80 };
        _b = new AudioStreamPlayer { Name = "B", Bus = "MusicBed", VolumeDb = -80 };
        _sting = new AudioStreamPlayer { Name = "Sting", Bus = "Music", VolumeDb = -80 };
        AddChild(_a); AddChild(_b); AddChild(_sting);
        _on = _a;
        _a.Finished += () => Again(_a);
        _b.Finished += () => Again(_b);
    }

    public override void _ExitTree() { if (Instance == this) Instance = null; }

    private AudioStream? Stream(string id)
    {
        if (_streams.TryGetValue(id, out var s)) return s;
        var path = $"res://assets/music/{id}.mp3";
        return _streams[id] = ResourceLoader.Exists(path) ? GD.Load<AudioStream>(path) : null;
    }

    /// <summary>A track ended: the same again, or (the day's grooves) the other one.</summary>
    private void Again(AudioStreamPlayer p)
    {
        if (p != _on || _playing is null) return;
        if (_playing.StartsWith("day_")) { _dayTurn++; Switch(Want(), 1.5f); return; }
        p.Play();
    }

    private string? Want()
    {
        if (Override is not null) return Override;
        var g = Game.Instance;
        if (!g.InPlay) return "theme";
        if (Tense) return "stakeout";
        if (Flash.Look.TimeOfDay.LampsOn > 0.55f) return "night";
        return _dayTurn % 2 == 0 ? "day_a" : "day_b";
    }

    private void Switch(string? id, float fade)
    {
        if (id == _playing && _on.Playing) return;
        var stream = id is null ? null : Stream(id);
        var from = _on;
        var to = from == _a ? _b : _a;
        _playing = id;
        if (stream is not null)
        {
            to.Stream = stream;
            to.VolumeDb = -40;
            to.Play();
            CreateTween().TweenProperty(to, "volume_db", Level, fade).SetTrans(Tween.TransitionType.Sine);
            _on = to;
        }
        if (from.Playing)
        {
            var tw = CreateTween();
            tw.TweenProperty(from, "volume_db", -60f, fade).SetTrans(Tween.TransitionType.Sine);
            tw.TweenCallback(Callable.From(from.Stop));
        }
    }

    /// <summary>A short sting over the bed (a mission starts: "mission", done: "success"), the bed ducked under it.</summary>
    public void Sting(string id, double seconds = 4.5)
    {
        if (Stream(id) is not { } s) return;
        _sting.Stream = s;
        _sting.VolumeDb = Level + 2;
        _sting.Play();
        _stingLeft = seconds;
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Music.frame");
        var want = Want();
        if (want != _playing) Switch(want, _playing is null ? 1.2f : 2.5f);
        // the sting fades out after its moment; the bed steps back under it, under a voice, behind the camera
        if (_sting.Playing)
        {
            _stingLeft -= delta;
            if (_stingLeft < 1) _sting.VolumeDb = Mathf.MoveToward(_sting.VolumeDb, -60, 60 * (float)delta);
            if (_stingLeft <= 0) _sting.Stop();
        }
        var aiming = Flash.Player.Player.Instance?.Aiming == true;
        var duck = (_sting.Playing && _stingLeft > 1 ? 10f : 0) + (Ducked ? 6f : 0) + (aiming ? 5f : 0);
        _duck = Mathf.MoveToward(_duck, duck, 30 * (float)delta);
        AudioServer.SetBusVolumeDb(Settings.Bus("MusicBed", "Music"), -_duck);
    }
}
