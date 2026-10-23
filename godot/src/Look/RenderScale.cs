using Flash.App;
using Godot;

namespace Flash.Look;

/// <summary>
/// The 3D render resolution, from the settings: a fixed fraction of the window (above 100% it
/// supersamples), or dynamic: a scale that drops when frames miss 60 Hz on the GPU and climbs back
/// when there is headroom (a Retina window has four times the pixels of its size, so HiDPI screens
/// start at 0.75). Without a GPU timer (Metal) headroom is a few seconds with no slow frame. Below full size the chosen upscaler (FSR 1, FSR 2, MetalFX) fills the window.
/// The FPS overlay (F3, or the setting) shows the numbers. Fixed at 100% in the Compatibility
/// renderer and for harness captures.
/// </summary>
public partial class RenderScale : Node
{
    [Export] public float MinScale = 0.5f;
    [Export] public float MaxScale = 1.0f;

    private bool _dynamic;
    private float _scale = 1f;
    private double _window, _gpuSum, _frameSum;
    private int _frames, _missed;
    private Label? _stats;
    private CanvasLayer? _layer;
    private double _fps, _frameMs, _gpuMs;

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always; // the overlay keeps counting in menus
        RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        Settings.Changed += OnSettings;
        Configure();
        GD.Print($"render scale: {(_dynamic ? $"dynamic, start {_scale:0.00}" : $"fixed {_scale:0.00}")} (screen scale {DisplayServer.ScreenGetScale():0.0})");
    }

    public override void _ExitTree() => Settings.Changed -= OnSettings;

    private void OnSettings(string key)
    {
        if (key is "render_scale" or "upscaler" or "sharpness" or "preset" or "*") Configure();
        if (key is "show_fps" or "*") SetStatsVisible(Settings.Current.ShowFps);
    }

    private void Configure()
    {
        var s = Settings.Current;
        var vp = GetViewport();
        SetStatsVisible(s.ShowFps);
        if (!Quality.ForwardPlus) { _dynamic = false; return; }
        _dynamic = s.RenderScale <= 0 && !Settings.Harness;
        _scale = _dynamic ? (DisplayServer.ScreenGetScale() > 1.5f ? 0.75f : 1f) : Settings.Harness ? 1f : s.RenderScale;
        // Supersampling downsamples (bilinear); otherwise the player's upscaler.
        vp.Scaling3DMode = _scale > 1.001f || Settings.Harness ? Viewport.Scaling3DModeEnum.Bilinear : s.Upscaler switch
        {
            1 => Viewport.Scaling3DModeEnum.Fsr, 2 => Viewport.Scaling3DModeEnum.Fsr2,
            3 when Quality.Metal => Viewport.Scaling3DModeEnum.MetalfxSpatial, 4 when Quality.Metal => Viewport.Scaling3DModeEnum.MetalfxTemporal,
            _ => Viewport.Scaling3DModeEnum.Bilinear,
        };
        vp.FsrSharpness = 2f * (1f - s.Sharpness);   // Godot: 0 is the sharpest, 2 the softest
        vp.Scaling3DScale = _scale;
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("RenderScale.frame");
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("debug_stats")))
        {
            Settings.Current.Set("show_fps", Settings.Current.ShowFps ? 0 : 1);
            Settings.Current.Save();
        }
        var gpu = RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid());
        _gpuSum += gpu; _frameSum += delta; _frames++; _window += delta;
        if (delta > 1.0 / 52) _missed++;
        if (_window < 0.5) return;
        _fps = _frames / _window; _frameMs = 1000 * _frameSum / _frames; _gpuMs = _gpuSum / _frames;
        if (_dynamic && !GetTree().Paused && !PerfTest.Running) Adjust(_missed / (double)_frames, _window);
        _window = 0; _gpuSum = 0; _frameSum = 0; _frames = 0; _missed = 0;
        if (_stats is not null && _layer!.Visible) _stats.Text = StatsText();
    }

    private double _cleanFor, _sinceDrop = 999, _upWait = 20;
    private bool _climbed;

    private void Adjust(double missedShare, double window)
    {
        // GPU-bound (or no GPU timer): render fewer pixels; lots of headroom: more again
        var gpuKnown = _gpuMs > 0.05;
        var old = _scale;
        _sinceDrop += window;
        if (missedShare > 0.2 && (!gpuKnown || _gpuMs > 12))
        {
            _scale -= missedShare > 0.6 ? 0.1f : 0.05f;
            // a drop right after a climb: wait twice as long before the next try (no see-saw)
            if (_climbed) _upWait = Math.Min(_upWait * 2, 320);
            _sinceDrop = 0; _cleanFor = 0; _climbed = false;
        }
        else if (gpuKnown)
        {
            if (missedShare < 0.02 && _gpuMs < 9 && _frameMs < 17.5) _scale += 0.03f;
        }
        // No GPU timer (Metal): climb back a step after a few seconds without a slow frame, and
        // not soon after a drop, or a scale lowered once (a heavy moment) would stay low for good.
        else if (missedShare < 0.01 && (_cleanFor += window) >= 4 && _sinceDrop > _upWait && _scale < MaxScale)
        {
            _scale += 0.05f;
            _cleanFor = 0; _climbed = true;
        }
        else if (missedShare >= 0.01) _cleanFor = 0;
        _scale = Mathf.Clamp(_scale, MinScale, MaxScale);
        if (!Mathf.IsEqualApprox(old, _scale)) GetViewport().Scaling3DScale = _scale;
    }

    private string StatsText()
    {
        var win = GetWindow().Size;
        var px = (Vector2)GetViewport().GetVisibleRect().Size;
        var s = Settings.Current;
        return $"{_fps:0} fps   frame {_frameMs:0.0} ms   GPU {(_gpuMs > 0.05 ? $"{_gpuMs:0.0} ms" : "n/a")}\n" +
               $"3D scale {GetViewport().Scaling3DScale:0.00} {(_dynamic ? "dynamic" : "fixed")} {GetViewport().Scaling3DMode}   preset {Quality.Name(s.PresetIndex)}\n" +
               $"window {win.X}x{win.Y}   view {px.X:0}x{px.Y:0}   {RenderingServer.GetVideoAdapterName()}";
    }

    private void SetStatsVisible(bool visible)
    {
        if (_layer is null)
        {
            if (!visible) return;
            _layer = new CanvasLayer { Layer = 100 };
            _stats = new Label { Position = new Vector2(16, 64), Text = "measuring..." };
            _stats.AddThemeFontSizeOverride("font_size", 15);
            _stats.AddThemeColorOverride("font_color", new Color(1, 1, 1));
            _stats.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0));
            _stats.AddThemeConstantOverride("outline_size", 5);
            _layer.AddChild(_stats);
            AddChild(_layer);
        }
        _layer.Visible = visible;
    }
}
