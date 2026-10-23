using Godot;

namespace Flash.Audio;

/// <summary>Synthesised sounds until real ones exist: a camera shutter (mirror up, mirror down) and a flash pop.</summary>
public static class Sfx
{
    private const int Rate = 44100;
    private static AudioStreamWav? _shutter, _flash;

    /// <summary>The camera's shutter: the recorded one (godot/assets/sfx/shutter.mp3) when there is one, else synthesised.</summary>
    public static AudioStream Shutter => ResourceLoader.Exists("res://assets/sfx/shutter.mp3") ? _recorded ??= GD.Load<AudioStream>("res://assets/sfx/shutter.mp3") : Synth;
    private static AudioStream? _recorded;

    private static AudioStreamWav Synth => _shutter ??= Build(0.22, (t, rng) =>
    {
        // Two clicks 70 ms apart: a noise burst with a fast decay plus a low thunk.
        double v = 0;
        foreach (var start in new[] { 0.0, 0.07 })
        {
            var dt = t - start;
            if (dt < 0) continue;
            v += (rng.NextDouble() * 2 - 1) * Math.Exp(-dt * 140) * 0.8;
            v += Math.Sin(2 * Math.PI * 180 * dt) * Math.Exp(-dt * 60) * 0.5;
        }
        return v;
    });

    public static AudioStreamWav Flash => _flash ??= Build(0.18, (t, rng) =>
        Math.Sin(2 * Math.PI * 2600 * t) * Math.Exp(-t * 70) * 0.5 + (rng.NextDouble() * 2 - 1) * Math.Exp(-t * 300) * 0.3);

    private static AudioStreamWav Build(double seconds, Func<double, Random, double> f)
    {
        var n = (int)(seconds * Rate);
        var data = new byte[n * 2];
        var rng = new Random(7);
        for (var i = 0; i < n; i++)
        {
            var v = Math.Clamp(f(i / (double)Rate, rng), -1, 1);
            var s = (short)(v * short.MaxValue * 0.9);
            data[i * 2] = (byte)(s & 0xff); data[i * 2 + 1] = (byte)((s >> 8) & 0xff);
        }
        return new AudioStreamWav { Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = Rate, Stereo = false, Data = data };
    }
}
