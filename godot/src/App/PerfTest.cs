using Flash.World;
using Godot;

namespace Flash.App;

/// <summary>
/// The performance test (F8): where Lou stands, a few seconds as you play, then the same view with
/// one thing at a time switched off (SSAO, screen-space reflections, the street mirror, glow,
/// shadows, MSAA, the traffic, the crowd, the trees and props, half the resolution) and with the
/// camera raised. Each step reports the frame time, the GPU's time, the renderer's CPU time, the
/// scripts and physics, and what was drawn, so a machine we cannot sit at tells us where its
/// frame goes. Vsync and the dynamic resolution hold still while it runs; everything is put back.
/// The report goes to the clipboard and to user://perf-test.txt.
/// </summary>
public partial class PerfTest : Node
{
    /// <summary>Running: the dynamic resolution keeps its scale (RenderScale).</summary>
    public static bool Running { get; private set; }

    private sealed record Step(string Name, Action? On, Action? Off);

    private readonly List<string> _rows = new();
    private List<Step> _steps = new();
    private int _step = -1;
    private double _t;
    private bool _measuring;
    private double _frameSum, _frameWorst, _gpuSum, _cpuSum, _scriptSum, _physicsSum;
    private long _draws, _objects, _primitives;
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
            return new Step(name, () => s.Set(key, value), () => s.Set(key, was));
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
            Setting("no shadows", "shadows", 0),
            Setting("no MSAA", "msaa", 0),
            Hide("no traffic", () => root.FindChildren("CountyTraffic", "", true, false).OfType<Node3D>()),
            Hide("no crowd", () => root.FindChildren("CountyCrowd", "", true, false).OfType<Node3D>()),
            Hide("no trees, props", () => County.Instance?.Dressing() ?? Enumerable.Empty<Node3D>()),
            new("half resolution", () => GetViewport().Scaling3DScale *= 0.5f, () => GetViewport().Scaling3DScale *= 2f),
            new("camera raised", () => Input.ActionPress(global::Flash.App.Names.Of("aim")), () => Input.ActionRelease(global::Flash.App.Names.Of("aim"))),
            new("as you play again", null, null),
        };
        _rows.Clear();
        _rows.Add(Header());
        _rows.Add($"{"step",-20} {"fps",5} {"frame",7} {"worst",7} {">16.7",6} {"GPU",7} {"render",7} {"script",7} {"physics",7} {"draws",6} {"objects",7} {"tris",9}");
        _vsync = DisplayServer.WindowGetVsyncMode();
        _maxFps = Engine.MaxFps;
        DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);   // the real frame time, not the screen's
        Engine.MaxFps = 0;
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        Running = true;
        _step = -1;
        Next();
    }

    private void Next()
    {
        if (_step >= 0) _steps[_step].Off?.Invoke();
        _step++;
        if (_step >= _steps.Count) { Finish(); return; }
        _steps[_step].On?.Invoke();
        _t = 0; _measuring = false;
        Show($"Perf test {_step + 1}/{_steps.Count}: {_steps[_step].Name}", 999);
    }

    public override void _Process(double scaled)
    {
        // the wall clock, not the game's (a raised camera or a pause would stretch it)
        var now = Time.GetTicksUsec();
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
            _draws = _objects = _primitives = 0; _frames = _slow = 0;
            return;
        }
        var vp = GetViewport().GetViewportRid();
        _frameSum += delta; _frameWorst = Math.Max(_frameWorst, delta); _frames++;
        if (delta > 1.0 / 60 + 0.0005) _slow++;
        _gpuSum += RenderingServer.ViewportGetMeasuredRenderTimeGpu(vp);
        _cpuSum += RenderingServer.ViewportGetMeasuredRenderTimeCpu(vp);
        _scriptSum += Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000;
        _physicsSum += Performance.GetMonitor(Performance.Monitor.TimePhysicsProcess) * 1000;
        _draws += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame);
        _objects += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalObjectsInFrame);
        _primitives += (long)Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame);
        if (_t < Measure) return;
        var n = Math.Max(1, _frames);
        _rows.Add($"{_steps[_step].Name,-20} {n / _frameSum,5:0} {1000 * _frameSum / n,7:0.0} {1000 * _frameWorst,7:0.0} {100.0 * _slow / n,5:0}% {_gpuSum / n,7:0.0} {_cpuSum / n,7:0.0} {_scriptSum / n,7:0.0} {_physicsSum / n,7:0.0} {_draws / n,6} {_objects / n,7} {_primitives / n,9}");
        Next();
    }

    private void Finish()
    {
        Running = false;
        DisplayServer.WindowSetVsyncMode(_vsync);
        Engine.MaxFps = _maxFps;
        _rows.Add("(ms per frame; GPU: the GPU's time for the frame; render: the renderer's CPU time; >16.7: the share of frames slower than 60 fps)");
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
