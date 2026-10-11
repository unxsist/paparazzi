using Godot;

namespace Flash.App;

/// <summary>
/// Entry point. Reads the command line after `--` for the capture harness used by `godot-shot`:
/// `--shot path.png` saves the main viewport after `--frames N` frames (default 10) and quits.
/// </summary>
public partial class Main : Node3D
{
    private string? _shotPath;
    private int _shotFrames = 10;
    private int _frame;

    public override void _Ready()
    {
        var args = OS.GetCmdlineUserArgs();
        for (var i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--shot" when i + 1 < args.Length: _shotPath = args[++i]; break;
                case "--frames" when i + 1 < args.Length: _shotFrames = int.Parse(args[++i]); break;
            }
        }
        GD.Print($"Flash! booted ({Sim.SimInfo.Name}); renderer={RenderingServer.GetCurrentRenderingMethod()} adapter={RenderingServer.GetVideoAdapterName()}");
    }

    public override void _Process(double delta)
    {
        _frame++;
        if (_shotPath is null || _frame < _shotFrames) return;
        var img = GetViewport().GetTexture().GetImage();
        var err = img.SavePng(_shotPath);
        GD.Print($"shot {(err == Error.Ok ? "saved" : err.ToString())}: {_shotPath} {img.GetWidth()}x{img.GetHeight()}");
        GetTree().Quit();
        _shotPath = null;
    }
}
