using Godot;

namespace Flash.Look;

/// <summary>
/// Dynamic resolution: the 3D view renders at a scale of the window (FSR upscales it) that drops
/// when frames miss 60 Hz on the GPU and climbs back when there is headroom. A Retina window has
/// four times the pixels of its size, so HiDPI screens start at 0.75. F3 shows the numbers.
/// Off in the Compatibility renderer and for harness captures (`--shot`, `--fixedres`).
/// </summary>
public partial class RenderScale : Node
{
    [Export] public float MinScale = 0.5f;
    [Export] public float MaxScale = 1.0f;

    private bool _enabled;
    private float _scale = 1f;
    private double _window, _gpuSum, _frameSum;
    private int _frames, _missed;
    private Label? _stats;
    private CanvasLayer? _layer;
    private double _fps, _frameMs, _gpuMs;

    public override void _Ready()
    {
        var vp = GetViewport();
        RenderingServer.ViewportSetMeasureRenderTime(vp.GetViewportRid(), true);
        var args = OS.GetCmdlineUserArgs();
        _enabled = RenderingServer.GetCurrentRenderingMethod() != "gl_compatibility" && !args.Contains("--shot") && !args.Contains("--fixedres");
        if (!_enabled) return;
        vp.Scaling3DMode = Viewport.Scaling3DModeEnum.Fsr;
        _scale = DisplayServer.ScreenGetScale() > 1.5f ? 0.75f : 1f;
        vp.Scaling3DScale = _scale;
        GD.Print($"render scale: dynamic, start {_scale:0.00} (screen scale {DisplayServer.ScreenGetScale():0.0})");
    }

    public override void _Process(double delta)
    {
        if (Input.IsActionJustPressed("debug_stats")) ToggleStats();
        var gpu = RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid());
        _gpuSum += gpu; _frameSum += delta; _frames++; _window += delta;
        if (delta > 1.0 / 52) _missed++;
        if (_window < 0.5) return;
        _fps = _frames / _window; _frameMs = 1000 * _frameSum / _frames; _gpuMs = _gpuSum / _frames;
        if (_enabled) Adjust(_missed / (double)_frames);
        _window = 0; _gpuSum = 0; _frameSum = 0; _frames = 0; _missed = 0;
        if (_stats is not null) _stats.Text = StatsText();
    }

    private void Adjust(double missedShare)
    {
        // GPU-bound (or no GPU timer): render fewer pixels; lots of headroom: more again
        var gpuKnown = _gpuMs > 0.05;
        var old = _scale;
        if (missedShare > 0.2 && (!gpuKnown || _gpuMs > 12)) _scale -= missedShare > 0.6 ? 0.1f : 0.05f;
        else if (missedShare < 0.02 && gpuKnown && _gpuMs < 9 && _frameMs < 17.5) _scale += 0.03f;
        _scale = Mathf.Clamp(_scale, MinScale, MaxScale);
        if (!Mathf.IsEqualApprox(old, _scale)) GetViewport().Scaling3DScale = _scale;
    }

    private string StatsText()
    {
        var win = GetWindow().Size;
        var px = (Vector2)GetViewport().GetVisibleRect().Size;
        return $"{_fps:0} fps   frame {_frameMs:0.0} ms   GPU {(_gpuMs > 0.05 ? $"{_gpuMs:0.0} ms" : "n/a")}\n" +
               $"3D scale {GetViewport().Scaling3DScale:0.00} {(_enabled ? "(dynamic, FSR)" : "(fixed)")}   quality {Quality.Current}\n" +
               $"window {win.X}x{win.Y}   view {px.X:0}x{px.Y:0}   {RenderingServer.GetVideoAdapterName()}";
    }

    private void ToggleStats()
    {
        if (_layer is null)
        {
            _layer = new CanvasLayer { Layer = 100 };
            _stats = new Label { Position = new Vector2(16, 64), Text = "measuring..." };
            _stats.AddThemeFontSizeOverride("font_size", 15);
            _stats.AddThemeColorOverride("font_color", new Color(1, 1, 1));
            _stats.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0));
            _stats.AddThemeConstantOverride("outline_size", 5);
            _layer.AddChild(_stats);
            AddChild(_layer);
            return;
        }
        _layer.Visible = !_layer.Visible;
    }
}
