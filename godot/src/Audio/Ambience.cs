using Flash.World;
using Godot;

namespace Flash.Audio;

/// <summary>
/// The sound of the city: wind past Lou's ears as he picks up speed and the freewheel ticking when
/// he coasts; the engines of the nearest cars (their pitch with their speed, placed where they are);
/// the hum of the traffic around; people talking when he is among them; birds by day, crickets at
/// night, the surf by the sea. The beds are recorded loops (ElevenLabs: amb_*.ogg);
/// the synthesised ones are only the fallback (their filtered noise read as hiss and crackle under
/// the music). Birds, gulls and the freewheel are short synthesised tones.
/// </summary>
public partial class Ambience : Node3D
{
    private const int Rate = 22050;
    private AudioStreamPlayer _wind = null!, _hum = null!, _murmur = null!, _crickets = null!, _birds = null!, _tick = null!, _waves = null!, _gull = null!;
    private float _sea;          // 0..1: how much of the water is near
    private double _seaIn, _gullIn = 4;
    private readonly AudioStreamPlayer3D[] _engines = new AudioStreamPlayer3D[4];
    private readonly RandomNumberGenerator _rng = new() { Seed = 99 };
    private double _birdIn = 2, _tickIn;
    private float _wheel;

    private static AudioStreamWav? _windWav, _humWav, _murmurWav, _cricketWav, _engineWav, _tickWav, _wavesWav;
    private static AudioStreamWav[]? _birdWavs, _gullWavs;

    /// <summary>A recorded bed (assets/sfx/amb_<name>.ogg), looping, or null.</summary>
    private static AudioStream? Recorded(string name)
    {
        var path = $"res://assets/sfx/amb_{name}.ogg";
        if (!ResourceLoader.Exists(path)) return null;
        var stream = GD.Load<AudioStreamOggVorbis>(path);
        stream.Loop = true;
        return stream;
    }

    public override void _Ready()
    {
        var wind = Recorded("wind"); var traffic = Recorded("traffic"); var crowd = Recorded("crowd");
        var crickets = Recorded("crickets"); var waves = Recorded("waves"); var engine = Recorded("engine");
        if (wind is null) _windWav ??= Loop(3.0, Wind);
        if (traffic is null) _humWav ??= Loop(4.0, Hum);
        if (crowd is null) _murmurWav ??= Loop(5.0, Murmur);
        if (crickets is null) _cricketWav ??= Loop(2.0, Crickets);
        if (engine is null) _engineWav ??= Loop(1.0, Engine);
        _tickWav ??= Shot(0.02, (t, r) => (r.NextDouble() * 2 - 1) * Math.Exp(-t * 900) * 0.7 + Math.Sin(t * 2 * Math.PI * 3200) * Math.Exp(-t * 600) * 0.4);
        _birdWavs ??= Enumerable.Range(0, 4).Select(Bird).ToArray();
        if (waves is null) _wavesWav ??= Loop(9.0, Waves);
        _gullWavs ??= Enumerable.Range(0, 3).Select(Gull).ToArray();
        AudioStreamPlayer Bed(string name, AudioStream stream) { var p = new AudioStreamPlayer { Name = name, Stream = stream, VolumeDb = -80, Bus = "Effects", Autoplay = true }; AddChild(p); return p; }
        _wind = Bed("Wind", wind ?? _windWav!);
        _hum = Bed("Hum", traffic ?? _humWav!);
        _murmur = Bed("Murmur", crowd ?? _murmurWav!);
        _crickets = Bed("Crickets", crickets ?? _cricketWav!);
        _waves = Bed("Waves", waves ?? _wavesWav!);
        _recorded = wind is not null;
        _gull = new AudioStreamPlayer { Name = "Gull", Bus = "Effects", VolumeDb = -18 };
        AddChild(_gull);
        _birds = new AudioStreamPlayer { Name = "Birds", Bus = "Effects", VolumeDb = -14 };
        AddChild(_birds);
        _tick = new AudioStreamPlayer { Name = "Freewheel", Stream = _tickWav, Bus = "Effects", VolumeDb = -20, MaxPolyphony = 3 };
        AddChild(_tick);
        for (var i = 0; i < _engines.Length; i++)
        {
            _engines[i] = new AudioStreamPlayer3D { Name = $"Engine{i}", Stream = engine ?? _engineWav, Bus = "Effects", UnitSize = 7, MaxDistance = 90, VolumeDb = -80, Autoplay = true, AttenuationFilterCutoffHz = 3500 };
            AddChild(_engines[i]);
        }
    }

    private bool _recorded;
    private double _askIn;
    private List<(Vector3 At, float Speed)> _cars = new();
    private int _people;

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("ambience");
        var dt = (float)delta;
        var lou = Flash.Player.Player.Instance;
        var playing = Flash.App.Game.Instance.InPlay && !GetTree().Paused;
        if (lou is null || !playing)
        {
            foreach (var p in new[] { _wind, _hum, _murmur, _crickets }) p.VolumeDb = Mathf.MoveToward(p.VolumeDb, -80, 60 * dt);
            foreach (var e in _engines) e.VolumeDb = -80;
            return;
        }
        var speed = lou.GroundSpeed;
        var night = Flash.Look.TimeOfDay.LampsOn;
        // the wind rises with the speed, and so does its pitch
        Fade(_wind, speed < 2 ? -60 : Mathf.Lerp(-32, _recorded ? -12 : -9, Mathf.Clamp((speed - 2) / 30, 0, 1)), dt);
        _wind.PitchScale = _recorded ? Mathf.Lerp(0.9f, 1.2f, Mathf.Clamp(speed / 35, 0, 1)) : Mathf.Lerp(0.8f, 1.5f, Mathf.Clamp(speed / 35, 0, 1));
        // the freewheel, ticking with the wheel when he coasts on the bike
        if (lou.Mounted && speed > 1.5f && lou.Coasting)
        {
            _wheel += speed * dt / 0.34f;   // radians... a tick every fifth of a turn
            _tickIn -= delta;
            if (_wheel > 1.25f && _tickIn <= 0) { _wheel = 0; _tickIn = 0.02; _tick.PitchScale = _rng.RandfRange(0.9f, 1.1f); _tick.Play(); }
        }
        // the cars: the nearest four have engines, the rest are the hum
        // (asked a few times a second: sorting every car and counting the walkers each frame was garbage)
        _askIn -= delta;
        if (_askIn <= 0)
        {
            _askIn = 0.2;
            _cars = CountyTraffic.Instance?.Nearest(lou.GlobalPosition, 4) ?? _cars;
            _people = 0;
            foreach (var n in GetTree().GetNodesInGroup(Traffic.WalkersGroup))
                if (n is Node3D w && w.GlobalPosition.DistanceSquaredTo(lou.GlobalPosition) < 22 * 22) _people++;
        }
        var cars = _cars;
        for (var i = 0; i < _engines.Length; i++)
        {
            var e = _engines[i];
            if (i < cars.Count)
            {
                e.GlobalPosition = cars[i].Item1 + Vector3.Up * 0.6f;
                e.PitchScale = Mathf.Lerp(0.7f, 1.5f, Mathf.Clamp(cars[i].Item2 / 26, 0, 1));
                e.VolumeDb = Mathf.MoveToward(e.VolumeDb, Mathf.Lerp(-20, -10, Mathf.Clamp(cars[i].Item2 / 20, 0, 1)), 40 * dt);
            }
            else e.VolumeDb = Mathf.MoveToward(e.VolumeDb, -80, 60 * dt);
        }
        var busy = CountyTraffic.Instance?.Count ?? 0;
        Fade(_hum, Mathf.Lerp(-34, _recorded ? -18 : -16, Mathf.Clamp(busy / 40f, 0, 1)), dt);
        // people talking near him
        var people = _people;
        Fade(_murmur, people == 0 ? -60 : Mathf.Lerp(-32, _recorded ? -17 : -13, Mathf.Clamp(people / 14f, 0, 1)), dt);
        // the sea: waves on the shore when the water is near, gulls over it by day
        _seaIn -= delta;
        if (_seaIn <= 0 && County.Instance?.Layout is { } layout)
        {
            _seaIn = 1;
            var here = County.Instance.ToCounty(lou.GlobalPosition);
            var wet = 0;
            for (var i = 0; i < 12; i++)
            {
                var a = i * Mathf.Tau / 12;
                foreach (var r in new[] { 45.0, 110.0 })
                    if (!layout.IsLand(new Flash.Sim.World.Vec2(here.X + Math.Cos(a) * r, here.Z + Math.Sin(a) * r))) wet += r < 60 ? 2 : 1;
            }
            _sea = Mathf.Clamp(wet / 14f, 0, 1);
        }
        Fade(_waves, _sea < 0.05f ? -60 : Mathf.Lerp(-30, -9, _sea), dt);
        _gullIn -= delta;
        if (_gullIn <= 0 && _sea > 0.2f && night < 0.4f)
        {
            _gullIn = _rng.RandfRange(3, 9);
            _gull.Stream = _gullWavs![_rng.Randi() % (uint)_gullWavs.Length];
            _gull.PitchScale = _rng.RandfRange(0.9f, 1.15f);
            _gull.VolumeDb = _rng.RandfRange(-24, -15);
            _gull.Play();
        }
        // crickets after dark, birds by day (fewer in the busy city)
        Fade(_crickets, night < 0.3f ? -60 : Mathf.Lerp(-34, -18, night), dt);
        _birdIn -= delta;
        if (_birdIn <= 0 && night < 0.5f)
        {
            _birdIn = _rng.RandfRange(1.5f, 6f) * (1 + busy / 25f);
            _birds.Stream = _birdWavs![_rng.Randi() % (uint)_birdWavs.Length];
            _birds.PitchScale = _rng.RandfRange(0.85f, 1.2f);
            _birds.VolumeDb = _rng.RandfRange(-22, -13);
            _birds.Play();
        }
    }

    private static void Fade(AudioStreamPlayer p, float db, float dt) => p.VolumeDb = Mathf.MoveToward(p.VolumeDb, db, 30 * dt);

    // ---------------------------------------------------------------- synthesis

    private static double _b0, _b1, _b2, _lp, _lp2, _brown;

    private static double Pink(Random r)
    {
        var w = r.NextDouble() * 2 - 1;
        _b0 = 0.99765 * _b0 + w * 0.0990460; _b1 = 0.96300 * _b1 + w * 0.2965164; _b2 = 0.57000 * _b2 + w * 1.0526913;
        return (_b0 + _b1 + _b2 + w * 0.1848) * 0.18;
    }

    private static double Wind(double t, Random r)
    {
        var n = Pink(r);
        _lp += (n - _lp) * (0.08 + 0.04 * Math.Sin(t * 2.1));   // a gusting low-pass
        return _lp * (0.8 + 0.25 * Math.Sin(t * 1.3 + Math.Sin(t * 0.7)));
    }

    private static double Hum(double t, Random r)
    {
        _brown = (_brown + (r.NextDouble() * 2 - 1) * 0.02) * 0.995;
        _lp2 += (Pink(r) - _lp2) * 0.03;
        return _brown * 2.5 + _lp2 * 1.2 + Math.Sin(t * 2 * Math.PI * 55) * 0.03 * (0.6 + 0.4 * Math.Sin(t * 0.5));
    }

    private static double Murmur(double t, Random r)
    {
        // band-passed noise, its loudness in syllables of several voices
        var n = Pink(r);
        _lp += (n - _lp) * 0.25;
        var band = n - _lp;
        var voices = 0.0;
        for (var v = 0; v < 5; v++) voices += Math.Max(0, Math.Sin(t * (5.3 + v * 1.7) + v * 2.1) * Math.Sin(t * (0.8 + v * 0.31) + v));
        return band * 0.9 * (0.3 + voices * 0.35);
    }

    private static double Crickets(double t, Random r)
    {
        var chirp = 0.0;
        foreach (var (rate, phase, f) in new[] { (3.1, 0.0, 4300.0), (2.6, 0.4, 4700.0), (3.7, 0.8, 4050.0) })
        {
            var cycle = (t * rate + phase) % 1.0;
            var on = cycle < 0.22 ? Math.Sin(cycle / 0.22 * Math.PI) * (Math.Sin(t * 2 * Math.PI * 30) > 0 ? 1 : 0) : 0;
            chirp += Math.Sin(t * 2 * Math.PI * f) * on * 0.12;
        }
        return chirp + (r.NextDouble() * 2 - 1) * 0.003;
    }

    private static double Waves(double t, Random r)
    {
        // surf: low noise that swells and breaks every few seconds, a hiss on the break
        var n = Pink(r);
        _lp += (n - _lp) * 0.06;
        var swell = Math.Pow(0.5 + 0.5 * Math.Sin(t * 2 * Math.PI / 4.5 - Math.PI / 2), 2.2);
        var hiss = (n - _lp) * Math.Max(0, Math.Sin(t * 2 * Math.PI / 4.5 + 0.6)) * 0.5;
        return _lp * (0.35 + 0.9 * swell) + hiss;
    }

    private static AudioStreamWav Gull(int kind) => Shot(0.9 + kind * 0.15, (t, r) =>
    {
        // a gull's cry: a falling, wavering tone, twice
        var call = t % 0.42;
        if (call > 0.34 || t > 0.42 * (2 + kind % 2)) return 0;
        var f = 1900 - call * 2600 + Math.Sin(call * 90) * 120 + kind * 150;
        var env = Math.Sin(call / 0.34 * Math.PI);
        return (Math.Sin(2 * Math.PI * f * t) * 0.6 + Math.Sin(4 * Math.PI * f * t) * 0.2) * env * 0.6;
    });

    private static double Engine(double t, Random r)
    {
        // a low, soft engine: a few harmonics of 70 Hz, a little rough
        var f = 70.0;
        var v = 0.0;
        for (var h = 1; h <= 6; h++) v += Math.Sin(t * 2 * Math.PI * f * h + h) / (h * 1.3);
        _lp += ((r.NextDouble() * 2 - 1) - _lp) * 0.05;
        return v * 0.22 * (0.85 + 0.15 * Math.Sin(t * 2 * Math.PI * 9)) + _lp * 0.15;
    }

    private static AudioStreamWav Bird(int kind)
    {
        var rng = new Random(kind * 31 + 5);
        var notes = 2 + kind % 3;
        var length = 0.12 * notes + 0.1;
        return Shot(length, (t, r) =>
        {
            var i = (int)(t / 0.12);
            if (i >= notes) return 0;
            var u = (t - i * 0.12) / 0.09;
            if (u > 1) return 0;
            var f0 = 2600 + kind * 380 + (i % 2) * 500;
            var f = f0 + Math.Sin(u * Math.PI) * (900 - kind * 120);
            return Math.Sin(2 * Math.PI * f * t) * Math.Sin(u * Math.PI) * 0.5;
        });
    }

    private static AudioStreamWav Shot(double seconds, Func<double, Random, double> f)
    {
        var n = (int)(seconds * Rate);
        var rng = new Random(3);
        var data = new byte[n * 2];
        for (var i = 0; i < n; i++) Put(data, i, f(i / (double)Rate, rng));
        return new AudioStreamWav { Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = Rate, Data = data };
    }

    /// <summary>A seamless loop: the last tenth crossfaded into the start.</summary>
    private static AudioStreamWav Loop(double seconds, Func<double, Random, double> f)
    {
        var n = (int)(seconds * Rate);
        var fade = n / 10;
        var rng = new Random(11);
        var s = new double[n + fade];
        for (var i = 0; i < s.Length; i++) s[i] = f(i / (double)Rate, rng);
        var peak = s.Max(Math.Abs);
        var data = new byte[n * 2];
        for (var i = 0; i < n; i++)
        {
            var v = s[i];
            if (i < fade) { var k = i / (double)fade; v = s[i] * k + s[n + i] * (1 - k); }
            Put(data, i, v / Math.Max(peak, 1e-6) * 0.8);
        }
        return new AudioStreamWav { Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = Rate, Data = data, LoopMode = AudioStreamWav.LoopModeEnum.Forward, LoopBegin = 0, LoopEnd = n };
    }

    private static void Put(byte[] data, int i, double v)
    {
        var s = (short)(Math.Clamp(v, -1, 1) * short.MaxValue * 0.9);
        data[i * 2] = (byte)(s & 0xff); data[i * 2 + 1] = (byte)((s >> 8) & 0xff);
    }
}
