using Flash.World;
using Godot;

namespace Flash.App;

/// <summary>
/// The performance test (F8): where Lou stands, a few seconds as you play, then the same view with
/// one thing at a time switched off (SSAO, screen-space reflections, the street mirror, glow, GI,
/// shadows, MSAA, the traffic, the crowd, the detailed districts' buildings, the trees and props,
/// half the resolution) and through the viewfinder. Each step reports the frame time, the GPU's
/// time (where the driver has a timer: Metal has none), the renderer's CPU time, the scripts (from
/// the first node's _Process to the last's) and physics, what was drawn (and how much of it for the
/// shadows), and how far Lou moved (the numbers only compare when he stands still). A setting that
/// is already off is skipped. Vsync and the dynamic resolution hold still while it runs; everything
/// is put back. The report goes to the clipboard and to user://perf-test.txt.
/// </summary>
public partial class PerfTest : Node
{
    /// <summary>Running: the dynamic resolution keeps its scale (RenderScale).</summary>
    public static bool Running { get; private set; }

    private sealed record Step(string Name, Action? On, Action? Off, bool Skip = false);

    /// <summary>When the last node's _Process ended (PerfTestEnd): the scripts' time is from this node's start to there.</summary>
    internal static ulong ProcessEnd, PhysicsEnd;
    private ulong _processStart, _physicsStart;
    private double _physicsFrame;
    private Vector3 _startAt;

    private readonly List<string> _rows = new();
    private List<Step> _steps = new();
    private int _step = -1;
    private double _t;
    private bool _measuring;
    private double _frameSum, _frameWorst, _gpuSum, _cpuSum, _scriptSum, _physicsSum;
    private long _draws, _objects, _primitives, _shadowDraws, _shadowPrimitives;
    private int _frames, _slow;
    private DisplayServer.VSyncMode _vsync;
    private int _maxFps;
    private Label? _label;
    private CanvasLayer? _layer;
    private double _labelLeft;
    private ulong _last;

    private const double Settle = 0.8, Measure = 2.5;

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;
        // first of every node each frame and tick; the end marker is last
        ProcessPriority = int.MinValue;
        ProcessPhysicsPriority = int.MinValue;
        AddChild(new PerfTestEnd { Name = "End" });
        if (OS.GetCmdlineUserArgs().Contains("--perftest")) GetTree().CreateTimer(1.0).Timeout += Start;   // harness
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e is InputEventKey { Pressed: true, Echo: false, Keycode: Key.F8 } && !Running) Start();
    }

    private void Start()
    {
        var s = Settings.Current;
        // a setting off for one step, then back (through Settings, so everything that listens follows)
        Step Setting(string name, string key, float value)
        {
            var was = s[key];
            return new Step(name, () => s.Set(key, value), () => s.Set(key, was), Skip: Mathf.IsEqualApprox(was, value));
        }
        Step Hide(string name, Func<IEnumerable<Node3D>> nodes)
        {
            var hidden = new List<Node3D>();
            return new Step(name, () => { foreach (var n in nodes()) if (n.Visible) { n.Visible = false; hidden.Add(n); } },
                () => { foreach (var n in hidden) if (IsInstanceValid(n)) n.Visible = true; hidden.Clear(); });
        }
        var root = GetTree().Root;
        _steps = new List<Step>
        {
            new("as you play", null, null),
            Setting("no SSAO", "ssao", 0),
            Setting("no SSR", "ssr", 0),
            Setting("no street mirror", "street_reflections", 0),
            Setting("no glow", "glow", 0),
            Setting("no GI", "gi", 0),
            Setting("no shadows", "shadows", 0),
            Setting("no MSAA", "msaa", 0),
            Hide("no traffic", () => root.FindChildren("CountyTraffic", "", true, false).OfType<Node3D>()),
            Hide("no crowd", () => root.FindChildren("CountyCrowd", "", true, false).OfType<Node3D>()),
            Hide("no district detail", () => root.FindChildren("Detail", "", true, false).OfType<CountyDetail>()),
            Hide("no trees, props", () => County.Instance?.Dressing() ?? Enumerable.Empty<Node3D>()),
            new("half resolution", () => GetViewport().Scaling3DScale *= 0.5f, () => GetViewport().Scaling3DScale *= 2f),
            new("viewfinder", () => Input.ActionPress(global::Flash.App.Names.Of("aim")), () => Input.ActionRelease(global::Flash.App.Names.Of("aim"))),
            new("as you play again", null, null),
        };
        _rows.Clear();
        _rows.Add(Header());
        _rows.Add($"{"step",-20} {"fps",5} {"frame",7} {"worst",7} {">16.7",6} {"GPU",7} {"render",7} {"script",7} {"physics",7} {"draws",6} {"shadow",6} {"objects",7} {"tris k",8} {"shadow",7} {"moved",6}");
        _vsync = DisplayServer.WindowGetVsyncMode();
        _maxFps = Engine.MaxFps;
        DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);   // the real frame time, not the screen's
        Engine.MaxFps = 0;
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        _startAt = Flash.Player.Player.Instance?.GlobalPosition ?? Vector3.Zero;
        Running = true;
        _step = -1;
        Next();
    }

    private void Next()
    {
        if (_step >= 0) _steps[_step].Off?.Invoke();
        _step++;
        while (_step < _steps.Count && _steps[_step].Skip)
        {
            _rows.Add($"{_steps[_step].Name,-20} (already off)");
            _step++;
        }
        if (_step >= _steps.Count) { Finish(); return; }
        _steps[_step].On?.Invoke();
        _t = 0; _measuring = false;
        Show($"Perf test {_step + 1}/{_steps.Count}: {_steps[_step].Name}  (stand still)", 999);
    }

    public override void _PhysicsProcess(double delta)
    {
        // the last tick's scripts (this node runs first, PerfTestEnd last)
        if (_physicsStart != 0 && PhysicsEnd > _physicsStart) _physicsFrame += (PhysicsEnd - _physicsStart) / 1000.0;
        _physicsStart = Time.GetTicksUsec();
    }

    public override void _Process(double scaled)
    {
        // the wall clock, not the game's (a raised camera or a pause would stretch it)
        var now = Time.GetTicksUsec();
        var script = _processStart != 0 && ProcessEnd > _processStart ? (ProcessEnd - _processStart) / 1000.0 : 0;
        var physics = _physicsFrame;
        _processStart = now;
        _physicsFrame = 0;
        var delta = _last == 0 ? scaled : Math.Min(1.0, (now - _last) / 1e6);
        _last = now;
        if (_label is not null && _labelLeft > 0 && (_labelLeft -= delta) <= 0) _layer!.Visible = false;
        if (!Running) return;
        _t += delta;
        if (!_measuring)
        {
            if (_t < Settle) return;
            _measuring = true; _t = 0;
            _frameSum = _frameWorst = _gpuSum = _cpuSum = _scriptSum = _physicsSum = 0;
            _draws = _objects = _primitives = _shadowDraws = _shadowPrimitives = 0; _frames = _slow = 0;
            return;
        }
        var vp = GetViewport().GetViewportRid();
        _frameSum += delta; _frameWorst = Math.Max(_frameWorst, delta); _frames++;
        if (delta > 1.0 / 60 + 0.0005) _slow++;
        _gpuSum += RenderingServer.ViewportGetMeasuredRenderTimeGpu(vp);
        _cpuSum += RenderingServer.ViewportGetMeasuredRenderTimeCpu(vp);
        _scriptSum += script;
        _physicsSum += physics;
        _draws += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame);
        _objects += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame);
        _primitives += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame);
        var counts = Perf.Counts(vp);
        _shadowDraws += counts.ShadowDraws;
        _shadowPrimitives += counts.ShadowTris;
        if (_t < Measure) return;
        var n = Math.Max(1, _frames);
        var gpu = _gpuSum / n > 0.005 ? $"{_gpuSum / n,7:0.0}" : $"{"n/a",7}";
        var moved = ((Flash.Player.Player.Instance?.GlobalPosition ?? _startAt) - _startAt).Length();
        _rows.Add($"{_steps[_step].Name,-20} {n / _frameSum,5:0} {1000 * _frameSum / n,7:0.0} {1000 * _frameWorst,7:0.0} {100.0 * _slow / n,5:0}% {gpu} {_cpuSum / n,7:0.0} {_scriptSum / n,7:0.0} {_physicsSum / n,7:0.0} {_draws / n,6} {_shadowDraws / n,6} {_objects / n,7} {_primitives / n / 1000,8} {_shadowPrimitives / n / 1000,7} {moved,5:0}m");
        Next();
    }

    private void Finish()
    {
        Running = false;
        DisplayServer.WindowSetVsyncMode(_vsync);
        Engine.MaxFps = _maxFps;
        _rows.Add("(ms per frame; GPU: the GPU's time for the frame, n/a where the driver has no timer (Metal): the frame less render, script and physics is then mostly the GPU;");
        _rows.Add(" render: the renderer's CPU time; script: every node's _Process; physics: the scripts' ticks in the frame; >16.7: the share of frames slower than 60 fps;");
        _rows.Add(" shadow: the draws and triangles of the shadow maps, part of the totals; moved: how far Lou is from where the test started)");
        var report = string.Join("\n", _rows);
        DisplayServer.ClipboardSet(report);
        using (var f = Godot.FileAccess.Open("user://perf-test.txt", Godot.FileAccess.ModeFlags.Write)) f?.StoreString(report + "\n");
        GD.Print(report);
        Show($"Perf test done: the report is on the clipboard\n(and in {ProjectSettings.GlobalizePath("user://perf-test.txt")})", 12);
    }

    private string Header()
    {
        var s = Settings.Current;
        var vp = GetViewport();
        var lou = Flash.Player.Player.Instance?.GlobalPosition ?? Vector3.Zero;
        var keys = new[] { "preset", "render_scale", "upscaler", "msaa", "taa", "debanding", "lod", "shadows", "ssao", "ssr", "street_reflections", "probes", "gi", "sss", "glow", "crowd", "vsync", "max_fps" };
        return $"Flash! perf test {DateTime.Now:yyyy-MM-dd HH:mm}\n" +
               $"{OS.GetName()} {OS.GetVersion()}, {OS.GetProcessorName()} ({OS.GetProcessorCount()} threads)\n" +
               $"GPU {RenderingServer.GetVideoAdapterVendor()} {RenderingServer.GetVideoAdapterName()}, {RenderingServer.GetCurrentRenderingDriverName()} {RenderingServer.GetCurrentRenderingMethod()}\n" +
               $"window {GetWindow().Size.X}x{GetWindow().Size.Y}, screen scale {DisplayServer.ScreenGetScale():0.0}, refresh {DisplayServer.ScreenGetRefreshRate():0} Hz, 3D scale {vp.Scaling3DScale:0.00} {vp.Scaling3DMode}, MSAA {vp.Msaa3D}\n" +
               $"settings: {string.Join(", ", keys.Select(k => $"{k} {s[k]:0.##}"))}\n" +
               $"at {lou.X:0},{lou.Z:0} (height {lou.Y:0}), {Game.Instance.Clock.Now.Hour:00}:{Game.Instance.Clock.Now.Minute:00}\n";
    }

    private void Show(string text, double seconds)
    {
        if (_layer is null)
        {
            _layer = new CanvasLayer { Layer = 101 };
            _label = new Label { Position = new Vector2(16, 120) };
            _label.AddThemeFontSizeOverride("font_size", 18);
            _label.AddThemeColorOverride("font_color", Colors.White);
            _label.AddThemeColorOverride("font_outline_color", Colors.Black);
            _label.AddThemeConstantOverride("outline_size", 6);
            _layer.AddChild(_label);
            AddChild(_layer);
        }
        _layer.Visible = true;
        _label!.Text = text;
        _labelLeft = seconds;
    }
}

/// <summary>The last node to run each frame and tick (PerfTest times the scripts up to here).</summary>
public partial class PerfTestEnd : Node
{
    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;
        ProcessPriority = int.MaxValue;
        ProcessPhysicsPriority = int.MaxValue;
    }

    public override void _Process(double delta) => PerfTest.ProcessEnd = Time.GetTicksUsec();
    public override void _PhysicsProcess(double delta) => PerfTest.PhysicsEnd = Time.GetTicksUsec();
}
