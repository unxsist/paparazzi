using Godot;

namespace Flash.App;

/// <summary>
/// Measuring, not guessing (harness). --perf prints a line a second: frames, the slowest frame's
/// script and physics time, what the renderer drew; and every spike over 25 ms with the heavy jobs
/// that ran in it (streaming, collision: <see cref="Mark"/>). --drawscan prints the draw calls of
/// each part of the world in turn (each hidden for a frame and the difference counted).
/// </summary>
public partial class Perf : Node
{
    private static readonly List<(string What, double Ms)> Jobs = new();
    private static bool _on;

    /// <summary>A heavy job took this long (logged with the frame it ran in when that frame spikes).</summary>
    public static void Mark(string what, double ms) { if (_on && ms > 1) Jobs.Add((what, ms)); }

    /// <summary>Times a job for <see cref="Mark"/>: <c>using (Perf.Time("collision")) { ... }</c>.</summary>
    public static Timer Time(string what) => new(what);

    public readonly struct Timer : IDisposable
    {
        private readonly string _what;
        private readonly long _start;
        public Timer(string what) { _what = what; _start = System.Diagnostics.Stopwatch.GetTimestamp(); }
        public void Dispose() => Mark(_what, System.Diagnostics.Stopwatch.GetElapsedTime(_start).TotalMilliseconds);
    }

    private double _second, _worstProcess, _worstPhysics, _worstFrame;
    private int _frames;
    private bool _scan;
    private int _scanFrame = -1;
    private readonly List<(string Name, Func<IEnumerable<Node3D>> Nodes)> _parts = new();
    private int _baseline;
    private ulong _last;

    public override void _Ready()
    {
        var args = OS.GetCmdlineUserArgs();
        _on = args.Contains("--perf");
        _scan = args.Contains("--drawscan");
        ProcessPriority = -1000;
        if (!_scan) return;
        var root = GetParent();
        Node3D? Find(string path) => root.GetNodeOrNull<Node3D>(path);
        IEnumerable<Node3D> Children(Node? n, Func<Node, bool> pick) => n is null ? Array.Empty<Node3D>() : n.GetChildren().Where(pick).OfType<Node3D>();
        Node? Built() => root.GetNodeOrNull("County")?.GetChildren().FirstOrDefault(c => c.Name.ToString().StartsWith("Seed"));
        _parts.Add(("street", () => new[] { Find("Street") }.OfType<Node3D>()));
        _parts.Add(("crowd", () => new[] { Find("Crowd") }.OfType<Node3D>()));
        _parts.Add(("traffic", () => new[] { Find("Traffic"), Find("CountyTraffic") }.OfType<Node3D>()));
        _parts.Add(("county crowd", () => new[] { Find("CountyCrowd") }.OfType<Node3D>()));
        _parts.Add(("celebs", () => root.GetChildren().OfType<Flash.Npc.Celeb>()));
        _parts.Add(("county terrain", () => Children(Built(), c => c.Name.ToString().StartsWith("Terrain"))));
        _parts.Add(("county blocks", () => Children(Built(), c => c.Name.ToString().StartsWith("Blocks") || c.Name.ToString().StartsWith("DetailBlocks"))));
        _parts.Add(("county vegetation", () => Children(Built(), c => c.Name.ToString().StartsWith("Pines") || c.Name.ToString().StartsWith("Bushes"))));
        _parts.Add(("county roads, decks", () => Children(Built(), c => c.Name.ToString() is "Roads" or "Decks" || c.Name.ToString().StartsWith("Road"))));
        _parts.Add(("county ground, sea", () => Children(Built(), c => c.Name.ToString() is "Ground" or "Sea" || c.Name.ToString().StartsWith("Ground"))));
        _parts.Add(("county labels", () => Children(Built(), c => c is Label3D)));
        _parts.Add(("county detail", () => new[] { Built()?.GetNodeOrNull<Node3D>("Detail") }.OfType<Node3D>()));
        _parts.Add(("story", () => new[] { Find("Story") }.OfType<Node3D>()));
    }

    public override void _Process(double delta)
    {
        if (_scan) Scan();
        if (!_on) return;
        var process = Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000;
        var physics = Performance.GetMonitor(Performance.Monitor.TimePhysicsProcess) * 1000;
        var now = System.Diagnostics.Stopwatch.GetTimestamp();
        var frame = _last == 0 ? 0 : (now - (long)_last) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        _last = (ulong)now;
        _worstProcess = Math.Max(_worstProcess, process);
        _worstPhysics = Math.Max(_worstPhysics, physics);
        _worstFrame = Math.Max(_worstFrame, frame);
        _frames++;
        if (process + physics > 25 && Jobs.Count > 0)
            GD.Print($"perf spike: script {process:0.0} ms physics {physics:0.0} ms: {string.Join(", ", Jobs.GroupBy(j => j.What).Select(g => $"{g.Key} {g.Sum(j => j.Ms):0.0} ms x{g.Count()}"))}");
        Jobs.Clear();
        _second += delta;
        if (_second < 1) return;
        var lou = Flash.Player.Player.Instance;
        GD.Print($"perf: {_frames / _second:0} fps, worst frame {_worstFrame:0} ms (script {_worstProcess:0.0}, physics {_worstPhysics:0.0}), draws {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)}, objects {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalObjectsInFrame)}, nodes {Performance.GetMonitor(Performance.Monitor.ObjectNodeCount)}, lou {(lou is null ? "-" : $"{lou.GlobalPosition.X:0},{lou.GlobalPosition.Z:0} {lou.GroundSpeed:0} m/s")}");
        _second = 0; _frames = 0; _worstProcess = _worstPhysics = _worstFrame = 0;
    }

    /// <summary>From frame 30: the whole frame's draws, then each part hidden in turn (two frames each: the count is the last frame's).</summary>
    private void Scan()
    {
        var f = (int)Engine.GetProcessFrames();
        if (f < 30) return;
        var draws = (int)RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame);
        var step = (f - 30) / 3;
        var phase = (f - 30) % 3;
        if (phase != 0) return;
        if (step == 0) { _baseline = draws; GD.Print($"drawscan: everything {draws} draws, {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalObjectsInFrame)} objects"); }
        else if (step - 1 < _parts.Count)
        {
            var (name, nodes) = _parts[step - 1];
            GD.Print($"drawscan: {name,-22} {_baseline - draws,6} draws");
            foreach (var n in nodes()) n.Visible = true;
        }
        if (step < _parts.Count) foreach (var n in _parts[step].Nodes()) n.Visible = false;
        else if (step == _parts.Count + 1) GD.Print("drawscan: done");
    }
}
