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
    public static void Mark(string what, double ms) { if (_on && ms > 0.3) Jobs.Add((what, ms)); }

    /// <summary>Times a job for <see cref="Mark"/>: <c>using (Perf.Time("collision")) { ... }</c>.</summary>
    public static Timer Time(string what) => new(what);

    public readonly struct Timer : IDisposable
    {
        private readonly string _what;
        private readonly long _start, _bytes;
        public Timer(string what) { _what = what; _start = System.Diagnostics.Stopwatch.GetTimestamp(); _bytes = _on ? GC.GetAllocatedBytesForCurrentThread() : 0; }
        public void Dispose()
        {
            Mark(_what, System.Diagnostics.Stopwatch.GetElapsedTime(_start).TotalMilliseconds);
            if (_on) Allocated[_what] = Allocated.GetValueOrDefault(_what) + GC.GetAllocatedBytesForCurrentThread() - _bytes;
        }
    }

    /// <summary>Bytes each timed job allocated this second (the garbage collector's pauses come from these).</summary>
    private static readonly Dictionary<string, long> Allocated = new();

    private double _second, _worstProcess, _worstPhysics, _worstFrame;
    private readonly Dictionary<string, double> _worstJob = new();
    private (int, int, int) _gcWas;
    private double _pauseWas;
    private long _allocWas;
    private int _frames;
    private bool _scan;
    private int _scanFrame = -1;
    private int _scanFrom = 30;
    private readonly List<(string Name, Func<IEnumerable<Node3D>> Nodes)> _parts = new();
    private (long Draws, long ShadowDraws, long Tris, long ShadowTris, long Objects) _baseline;
    private ulong _last;

    public override void _Ready()
    {
        var args = OS.GetCmdlineUserArgs();
        _on = args.Contains("--perf");
        _scan = args.Contains("--drawscan");
        if (Array.IndexOf(args, "--scanfrom") is var sf && sf >= 0 && sf + 1 < args.Length) _scanFrom = int.Parse(args[sf + 1]);   // harness: start later (a raised viewfinder)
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
        _parts.Add(("county vegetation", () => Children(Built(), c => c.Name.ToString().StartsWith("Pines") || c.Name.ToString().StartsWith("Bushes") || c.Name.ToString().StartsWith("Oaks"))));
        string[] dressing = { "tree_", "palm_", "pine_", "shrub_", "post_", "bulb_", "pool_", "contact_", "aircon_", "tower_", "umbrella", "hut_" };
        _parts.Add(("county dressing", () => Children(Built(), c => dressing.Any(d => c.Name.ToString().StartsWith(d)))));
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
        foreach (var (what, ms) in Jobs) _worstJob[what] = Math.Max(_worstJob.GetValueOrDefault(what), ms);
        Jobs.Clear();
        _second += delta;
        if (_second < 1) return;
        var lou = Flash.Player.Player.Instance;
        GD.Print($"perf: {_frames / _second:0} fps, worst frame {_worstFrame:0} ms (script {_worstProcess:0.0}, physics {_worstPhysics:0.0}), draws {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)}, objects {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalObjectsInFrame)}, nodes {Performance.GetMonitor(Performance.Monitor.ObjectNodeCount)}, lou {(lou is null ? "-" : $"{lou.GlobalPosition.X:0},{lou.GlobalPosition.Z:0} {lou.GroundSpeed:0} m/s")}");
        var crowd = GetTree().Root.FindChild("CountyCrowd", true, false) as Flash.World.CountyCrowd;
        var cars = Flash.World.CountyTraffic.Instance;
        if (crowd is not null || cars is not null)
            GD.Print($"perf life: people {crowd?.Count().Active ?? 0} ({crowd?.Count().InView ?? 0} in view), cars {cars?.Count ?? 0} ({cars?.Seen ?? 0} in view, mean {cars?.Flow().Mean ?? 0:0.0} m/s, {cars?.Flow().Stopped ?? 0} stopped)");
        var gcs = (GC.CollectionCount(0), GC.CollectionCount(1), GC.CollectionCount(2));
        var pause = GC.GetTotalPauseDuration().TotalMilliseconds;
        GD.Print($"perf gc: gen0 {gcs.Item1 - _gcWas.Item1}, gen1 {gcs.Item2 - _gcWas.Item2}, gen2 {gcs.Item3 - _gcWas.Item3}, paused {pause - _pauseWas:0.0} ms, allocated {(GC.GetTotalAllocatedBytes() - _allocWas) / 1048576.0:0.0} MB, heap {GC.GetTotalMemory(false) / 1048576:0} MB");
        _gcWas = gcs; _pauseWas = pause; _allocWas = GC.GetTotalAllocatedBytes();
        if (Allocated.Count > 0) GD.Print($"perf alloc: {string.Join(", ", Allocated.OrderByDescending(a => a.Value).Take(10).Select(a => $"{a.Key} {a.Value / 1024} KB"))}");
        Allocated.Clear();
        if (_worstJob.Count > 0) GD.Print($"perf jobs (slowest this second): {string.Join(", ", _worstJob.OrderByDescending(j => j.Value).Take(8).Select(j => $"{j.Key} {j.Value:0.0}"))} ms");
        _worstJob.Clear();
        _second = 0; _frames = 0; _worstProcess = _worstPhysics = _worstFrame = 0;
    }

    /// <summary>
    /// From frame 30 (--scanfrom N): the whole frame's draws and triangles (the camera's passes and the shadows'
    /// apart), then each part hidden in turn (three frames each: the count is the last frame's).
    /// </summary>
    private void Scan()
    {
        var f = (int)Engine.GetProcessFrames() - _scanFrom;
        if (f < 0) return;
        var step = f / 3;
        var phase = f % 3;
        if (phase != 0) return;
        var now = Counts(GetViewport().GetViewportRid());
        if (step == 0)
        {
            _baseline = now;
            GD.Print($"drawscan: everything {now.Draws} draws ({now.ShadowDraws} in shadows), {now.Tris / 1000} k triangles ({now.ShadowTris / 1000} k in shadows), {now.Objects} objects; all viewports {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)} draws, {RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalPrimitivesInFrame) / 1000} k triangles");
        }
        else if (step - 1 < _parts.Count)
        {
            var (name, nodes) = _parts[step - 1];
            GD.Print($"drawscan: {name,-22} {_baseline.Draws - now.Draws,6} draws ({_baseline.ShadowDraws - now.ShadowDraws,5} shadows) {(_baseline.Tris - now.Tris) / 1000,7} k tris ({(_baseline.ShadowTris - now.ShadowTris) / 1000,6} k shadows)");
            foreach (var n in nodes()) n.Visible = true;
        }
        if (step < _parts.Count) foreach (var n in _parts[step].Nodes()) n.Visible = false;
        else if (step == _parts.Count + 1) GD.Print("drawscan: done");
    }

    /// <summary>A viewport's last frame: draws and triangles, all passes and the shadow passes alone.</summary>
    public static (long Draws, long ShadowDraws, long Tris, long ShadowTris, long Objects) Counts(Rid vp)
    {
        long Get(RenderingServer.ViewportRenderInfoType t, RenderingServer.ViewportRenderInfo i) => RenderingServer.ViewportGetRenderInfo(vp, t, i);
        var shadowDraws = Get(RenderingServer.ViewportRenderInfoType.Shadow, RenderingServer.ViewportRenderInfo.DrawCallsInFrame);
        var shadowTris = Get(RenderingServer.ViewportRenderInfoType.Shadow, RenderingServer.ViewportRenderInfo.PrimitivesInFrame);
        return (Get(RenderingServer.ViewportRenderInfoType.Visible, RenderingServer.ViewportRenderInfo.DrawCallsInFrame) + shadowDraws, shadowDraws,
                Get(RenderingServer.ViewportRenderInfoType.Visible, RenderingServer.ViewportRenderInfo.PrimitivesInFrame) + shadowTris, shadowTris,
                Get(RenderingServer.ViewportRenderInfoType.Visible, RenderingServer.ViewportRenderInfo.ObjectsInFrame));
    }
}
