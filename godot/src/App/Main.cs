using Flash.Cameras;
using Flash.Npc;
using Flash.Photo;
using Flash.Ui;
using Flash.World;
using Godot;

namespace Flash.App;

/// <summary>
/// Assembles the milestone-1 scene: the test street, Lou, the cameras, the cast, the UI.
/// Harness flags after `--` (used by `godot-shot`):
///   --shot path.png   save the main viewport after --frames N (default 10) and quit
///   --aim celeb_id    raise the viewfinder at that celebrity before the capture
///   --snap            take a photo first (prints its score) and save the photo as path.photo.png
///   --lens mm         focal length for --aim
///   --time HH:MM      start the clock there
///   --flash           flash on for --snap;  --mount  Lou starts on the bike;  --zoom 0..1  roaming camera zoom;  --review  open the album before the capture
/// </summary>
public partial class Main : Node3D
{
    private string? _shotPath;
    private int _shotFrames = 10;
    private string? _aim;
    private bool _snap;
    private bool _flash;
    private bool _mount;
    private bool _review;
    private ReviewScreen _reviewScreen = null!;
    private float _zoom = -1;
    private float _lens = 0;
    private int _frame;
    private bool _done;

    private TestStreet _street = null!;
    private DirectionalLight3D? _sun;
    private Godot.Environment? _env;
    private Flash.Player.Player _player = null!;
    private TopDownRig _rig = null!;
    private Viewfinder _viewfinder = null!;

    public override void _Ready()
    {
        var args = OS.GetCmdlineUserArgs();
        for (var i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--shot" when i + 1 < args.Length: _shotPath = args[++i]; break;
                case "--frames" when i + 1 < args.Length: _shotFrames = int.Parse(args[++i]); break;
                case "--aim" when i + 1 < args.Length: _aim = args[++i]; break;
                case "--snap": _snap = true; break;
                case "--flash": _flash = true; break;
                case "--mount": _mount = true; break;
                case "--review": _review = true; break;
                case "--zoom" when i + 1 < args.Length: _zoom = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--lens" when i + 1 < args.Length: _lens = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--time" when i + 1 < args.Length:
                    var hm = args[++i].Split(':');
                    Game.Instance.Clock = new Sim.Core.Clock(Sim.Core.GameTime.At(0, int.Parse(hm[0]), hm.Length > 1 ? int.Parse(hm[1]) : 0));
                    break;
            }
        }
        GD.Print($"Flash! booted; renderer={RenderingServer.GetCurrentRenderingMethod()} adapter={RenderingServer.GetVideoAdapterName()}");

        _sun = GetNodeOrNull<DirectionalLight3D>("Sun");
        _env = GetNodeOrNull<WorldEnvironment>("WorldEnvironment")?.Environment;
        _street = new TestStreet { Name = "Street" };
        AddChild(_street);

        _player = new Flash.Player.Player { Name = "Lou", Position = _street.PlayerStart };
        AddChild(_player);
        _rig = new TopDownRig { Name = "Rig", Target = _player, Position = _street.PlayerStart };
        AddChild(_rig);
        _player.Rig = _rig;
        _rig.Camera.Current = true;
        _viewfinder = new Viewfinder { Name = "Viewfinder", Player = _player, Rig = _rig };
        _player.Head.AddChild(_viewfinder);

        var content = Game.Instance.Content;
        foreach (var def in content.Celebs.Values)
        {
            var first = def.Routine.FirstOrDefault(s => s.Kind == "goto")?.At ?? "boutique";
            var celeb = new Celeb();
            celeb.Setup(def, _street);
            celeb.Position = _street.Waypoint(first) + new Vector3(1.5f, 0, 0);
            AddChild(celeb);
            if (def.Security >= 1)
            {
                var guard = new Bodyguard { Principal = celeb, Position = celeb.Position + new Vector3(0, 0, 1.5f) };
                AddChild(guard);
            }
        }
        AddChild(new RivalPap { Street = _street, Position = _street.RivalStart });

        if (_mount) _player.SetMounted(true);
        if (_zoom >= 0) _rig.Zoom = _zoom;
        AddChild(new Hud { Name = "Hud", Viewfinder = _viewfinder });
        _reviewScreen = new ReviewScreen { Name = "Review" };
        AddChild(_reviewScreen);
    }

    /// <summary>Sun, sky and lamps follow the clock: 6:00 sunrise in the east, noon high, 20:00 sunset, lamps at dusk.</summary>
    private void UpdateDaylight()
    {
        var clock = Game.Instance.Clock;
        var h = clock.Now.SecondsOfDay / 3600.0;
        var t = Mathf.Clamp((float)((h - 6) / 14.0), 0, 1);
        var day = (float)clock.Daylight;
        if (_sun is not null)
        {
            var elevation = -6f + 68f * Mathf.Pow(day, 0.7f);
            var yaw = 38f + Mathf.Lerp(-55f, 55f, t);
            _sun.RotationDegrees = new Vector3(-elevation, yaw, 0);
            _sun.LightEnergy = Mathf.Lerp(0.03f, 1.5f, Mathf.Clamp(day * 1.4f, 0, 1));
            _sun.LightColor = new Color(1f, 0.95f, 0.85f).Lerp(new Color(1f, 0.62f, 0.35f), Mathf.Clamp(1 - day * 2.2f, 0, 1));
        }
        if (_env is not null)
        {
            _env.AmbientLightEnergy = Mathf.Lerp(0.12f, 0.9f, day);
            _env.AmbientLightColor = new Color(0.82f, 0.85f, 0.92f).Lerp(new Color(0.35f, 0.4f, 0.6f), 1 - day);
        }
        var lamp = Mathf.Clamp(1 - day * 2.5f, 0, 1);
        foreach (var l in _street.Lamps) l.LightEnergy = 4f * lamp;
    }

    public override void _Process(double delta)
    {
        UpdateDaylight();
        if (_viewfinder.Active) ShotBuilder.Track(_viewfinder.Camera, Celeb.All);
        if (_shotPath is null || _done) return;
        _frame++;
        if (_aim is not null && _frame == Math.Max(2, _shotFrames / 2))
        {
            var target = Celeb.All.FirstOrDefault(c => c.Def.Id == _aim);
            if (target is not null)
            {
                if (_lens > 0) _viewfinder.SetLens(_lens);
                if (_flash) _viewfinder.SetFlash(true);
                _viewfinder.ForceAim(target.GlobalPosition + Vector3.Up * target.Height * 0.55f);
            }
            else GD.PushWarning($"--aim: no celeb '{_aim}'");
        }
        if (_frame >= _shotFrames) { _done = true; _ = FinishAsync(); }
    }

    private async Task FinishAsync()
    {
        if (_snap && _viewfinder.Active)
        {
            var id = await _viewfinder.TakePhotoAsync();
            var pic = Game.Instance.Pictures[id];
            pic.GetImage().SavePng(_shotPath!.Replace(".png", ".photo.png"));
            for (var i = 0; i < 4; i++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw); // let the shutter blink pass
        }
        if (_review)
        {
            _reviewScreen.Toggle(true);
            for (var i = 0; i < 3; i++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        }
        await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
        var img = GetViewport().GetTexture().GetImage();
        var err = img.SavePng(_shotPath!);
        GD.Print($"shot {(err == Error.Ok ? "saved" : err.ToString())}: {_shotPath} {img.GetWidth()}x{img.GetHeight()}");
        GetTree().Quit();
    }
}
