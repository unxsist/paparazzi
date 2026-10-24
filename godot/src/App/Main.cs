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
///   --lens mm         focal length for --aim;  --front m  Lou that far ahead of the --aim subject
///   --time HH:MM      start the clock there
///   --aimat x,y,z  raise the viewfinder at a point;  --yaw deg  roaming camera yaw;  --at x,z  Lou's start position
///   --flash           flash on for --snap;  --mount  Lou starts on the bike;  --zoom 0..1  roaming camera zoom;  --review  open the album before the capture
///   --walk x,y        hold the stick there (camera-relative; with --mount: steer, throttle);  --sprint  hold sprint
///   --trace           print Lou's position, speed and the camera yaw every 10 frames;  --quit  quit after --frames (no capture; works headless)
///   --faces a,b       the face studio (FaceStudio.cs): those characters' heads through the expressions;  --exprs e,f  --hold s  --sheet dir
///   --menu            show the title screen in a harness run (otherwise harness runs go straight into play);  --play  skip it in a normal run
///   --settings [tab]  open the settings (graphics, display, audio, game);  --pause  open the pause menu
///   --settings-selftest  step every setting through its values once (with --quit: a headless check)
///   --mission id[:step]  start the story at that mission (and step, from 1);  --atplace role  Lou in front of a place (stage:role: where a star is staged)
///   --interact N,M    press Space (talk, the next line, wait) at those frames;  --jobs  the day's job messages pop up (off in harness runs)
///   --cutscene id[:shot]  play that cutscene (from that shot, from 0);  --cutscenes  the story's cutscenes play (off in harness runs)
///   --perf            frame times and spikes a second;  --drawscan  draw calls by part;  --notraffic  no county cars
/// Harness runs (--shot, --quit, --faces, --fixedres) leave the player's settings file alone (src/App/Settings.cs).
/// </summary>
public partial class Main : Node3D
{
    private string? _shotPath;
    private int _shotFrames = 10;
    private string? _aim;
    private Vector3? _aimAt;
    private bool _snap;
    private bool _flash;
    private bool _mount;
    private bool _review;
    private float? _yaw;
    private Vector3? _at;
    private ReviewScreen _reviewScreen = null!;
    private float _zoom = -1;
    private float _lens = 0;
    private int _frame;
    private bool _done;
    private Vector2? _walk;
    private bool _sprint, _trace, _quit;
    private FaceStudio? _studio;
    private bool _studioBody;
    private string? _studioClip;
    private string[]? _studioExprs;
    private float _studioHold = 1.6f;
    private string? _studioSheet;

    private Boulevard _street = null!;
    private DirectionalLight3D? _sun;
    private Godot.Environment? _env;
    private Flash.Player.Player _player = null!;
    private TopDownRig _rig = null!;
    private Viewfinder _viewfinder = null!;
    private RivalPap? _rival;
    private bool _head; // harness: --aim frames the face, not the body
    private float _front; // harness: --front m keeps Lou that far ahead of the --aim subject (portraits from the front)
    private Vector3 _frontDir;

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
                case "--aimat" when i + 1 < args.Length:
                    var p3 = args[++i].Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                    _aimAt = new Vector3(p3[0], p3.Length > 2 ? p3[1] : 1.2f, p3[^1]);
                    break;
                case "--snap": _snap = true; break;
                case "--head": _head = true; break;
                case "--front" when i + 1 < args.Length: _front = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--flash": _flash = true; break;
                case "--mount": _mount = true; break;
                case "--review": _review = true; break;
                case "--walk" when i + 1 < args.Length:
                    var w = args[++i].Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                    _walk = new Vector2(w[0], w[1]);
                    break;
                case "--sprint": _sprint = true; break;
                case "--trace": _trace = true; break;
                case "--quit": _quit = true; break;
                case "--faces" when i + 1 < args.Length: _studio = new FaceStudio { Name = "FaceStudio", Models = args[++i].Split(',') }; break;
                case "--exprs" when i + 1 < args.Length: _studioExprs = args[++i].Split(','); break;
                case "--body": _studioBody = true; break;
                case "--clip" when i + 1 < args.Length: _studioClip = args[++i]; break;
                case "--hold" when i + 1 < args.Length: _studioHold = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--sheet" when i + 1 < args.Length: _studioSheet = args[++i]; break;
                case "--yaw" when i + 1 < args.Length: _yaw = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--at" when i + 1 < args.Length:
                    var xz = args[++i].Split(',');
                    _at = new Vector3(float.Parse(xz[0], System.Globalization.CultureInfo.InvariantCulture), 0.15f, float.Parse(xz[1], System.Globalization.CultureInfo.InvariantCulture));
                    break;
                case "--zoom" when i + 1 < args.Length: _zoom = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--lens" when i + 1 < args.Length: _lens = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;
                case "--nohud": Flash.Ui.Hud.Hidden = true; break;   // harness: the world alone (look captures)
                case "--lowcam": Settings.Current.Set("camera_view", 1); break;   // harness: the low street camera
                case "--nolods": KitBatch.Plain = true; break;   // harness: the kit's merged meshes without LODs or shadow meshes (A/B)
                case "--farfrom" when i + 1 < args.Length: CountyDetail.FarFrom = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;   // harness: where the detail's far versions take over (0: never)
                case "--batch" when i + 1 < args.Length: CountyDetail.Batch = float.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture); break;   // harness: the detail's batch size (m)
                case "--time" when i + 1 < args.Length:
                    var hm = args[++i].Split(':');
                    Game.Instance.Clock = new Sim.Core.Clock(Sim.Core.GameTime.At(0, int.Parse(hm[0]), hm.Length > 1 ? int.Parse(hm[1]) : 0));
                    break;
            }
        }
        if (Array.IndexOf(OS.GetCmdlineUserArgs(), "--kitdump") is var kd && kd >= 0 && kd + 1 < OS.GetCmdlineUserArgs().Length && (KitBatch.Dump = true))
            foreach (var name in OS.GetCmdlineUserArgs()[kd + 1].Split(','))
            {
                // harness: a kit model's parts (what the county's batched detail copies)
                var n = Kit.Instance(name, Vector3.One);
                foreach (var node in n.FindChildren("*", "", true, false))
                    GD.Print($"kit {name}: {node.GetType().Name} {n.GetPathTo(node)}" + (node is MeshInstance3D mi && mi.Mesh is { } m ? $" surfaces={m.GetSurfaceCount()} aabb={m.GetAabb().Size}" : ""));
                n.Free();
                var parts = Flash.World.KitBatch.Parts(name);
                GD.Print($"kit {name}: merged into {parts?.Sum(p => p.Mesh.GetSurfaceCount())} surfaces");
            }
        GD.Print($"Flash! booted; renderer={RenderingServer.GetCurrentRenderingMethod()} adapter={RenderingServer.GetVideoAdapterName()} preset={Flash.Look.Quality.Name(Settings.Current.PresetIndex)} settings={(Settings.Harness ? "harness defaults" : "user")}");
        AddChild(new Flash.Look.RenderScale { Name = "RenderScale" });
        AddChild(new PerfTest { Name = "PerfTest" });   // F8
        if (args.Contains("--perf") || args.Contains("--drawscan")) AddChild(new Perf { Name = "Perf" });   // harness: frame times, spikes, draws by part

        _sun = GetNodeOrNull<DirectionalLight3D>("Sun");
        _env = GetNodeOrNull<WorldEnvironment>("WorldEnvironment")?.Environment;
        var county = !OS.GetCmdlineUserArgs().Contains("--nocounty");
        _street = new Boulevard { Name = "Street", InCounty = county };
        AddChild(_street);
        // the county round the street (World.County): the playthrough's seed; --nocounty for the old single street
        if (county) AddChild(new County { Name = "County" });
        Flash.Ui.CountyMap.EnsureActions();
        if (_sun is not null && _env is not null)
            AddChild(new Flash.Look.TimeOfDay { Name = "TimeOfDay", Sun = _sun, Env = _env, Lamps = _street.Lamps, ShopLights = _street.ShopLights, Probes = _street.Probes });
        // The street mirror (High and Ultra). Harness: --noplanar to compare, --planar <strength>.
        if (_env is not null && Flash.Look.Quality.ForwardPlus && !OS.GetCmdlineUserArgs().Contains("--noplanar"))
            AddChild(new Flash.Look.PlanarReflection { Name = "StreetMirror", Source = _env });
        var planarArg = Array.IndexOf(OS.GetCmdlineUserArgs(), "--planar");
        if (planarArg >= 0 && planarArg + 1 < OS.GetCmdlineUserArgs().Length && float.TryParse(OS.GetCmdlineUserArgs()[planarArg + 1], System.Globalization.CultureInfo.InvariantCulture, out var planarStrength))
            RenderingServer.GlobalShaderParameterSet("planar_strength", planarStrength);
        var signals = new Signals { Name = "Signals", Heads = _street.TrafficLights };
        AddChild(signals);
        // the street's own traffic, or (with the county round it) the county's cars driving through it
        var traffic = new Traffic { Name = "Traffic", Street = _street, Signals = signals, Cars = !county };
        AddChild(traffic);
        if (county && GetNodeOrNull<County>("County") is { } signalCounty) AddChild(new CountySignals { Name = "CountySignals", County = signalCounty });
        if (county && GetNodeOrNull<County>("County") is { } countyNode && !OS.GetCmdlineUserArgs().Contains("--notraffic"))
            AddChild(new CountyTraffic { Name = "CountyTraffic", County = countyNode, Signals = signals });
        if (!OS.GetCmdlineUserArgs().Contains("--nocrowd"))
        {
            AddChild(new Crowd { Name = "Crowd", Street = _street, Signals = signals });
            // the people on the county's sidewalks
            if (county && GetNodeOrNull<County>("County") is { } c) AddChild(new CountyCrowd { Name = "CountyCrowd", County = c });
        }

        _player = new Flash.Player.Player { Name = "Lou", Position = _street.PlayerStart };
        AddChild(_player);
        _rig = new TopDownRig { Name = "Rig", Target = _player, Position = _street.PlayerStart };
        AddChild(_rig);
        _player.Rig = _rig;
        _rig.Camera.Current = true;
        _viewfinder = new Viewfinder { Name = "Viewfinder", Player = _player, Rig = _rig };
        _player.Head.AddChild(_viewfinder);

        if (_studio is not null)
        {
            // the face studio: nobody else on this stretch of sidewalk
            if (_studioExprs is not null) _studio.Expressions = _studioExprs;
            _studio.Hold = _studioHold;
            _studio.Body = _studioBody;
            if (_studioClip is not null) _studio.Clip = _studioClip;
            _studio.SheetDir = _studioSheet;
            _studio.Position = _street.PlayerStart + new Vector3(4, 0, _studioBody ? 6.5f : 0);   // (full bodies out on the road, clear of the kerb's furniture)
            _player.Visible = false;
            AddChild(_studio);
            return;
        }
        var content = Game.Instance.Content;
        foreach (var def in content.Celebs.Values)
        {
            var first = def.Routine.FirstOrDefault(s => s.Kind == "goto")?.At ?? "boutique";
            var celeb = new Celeb { Traffic = traffic };
            celeb.Setup(def, _street);
            celeb.Position = _street.Waypoint(first) + new Vector3(1.5f, 0, 0);
            AddChild(celeb);
            if (def.Security >= 1)
            {
                var guard = new Bodyguard { Principal = celeb, Position = celeb.Position + new Vector3(0, 0, 1.5f) };
                AddChild(guard);
            }
        }
        _rival = new RivalPap { Street = _street, Position = _street.RivalStart };
        AddChild(_rival);

        if (_mount) _player.SetMounted(true);
        if (args.Contains("--turbo")) Flash.Player.Player.SetTurbo(true);   // harness: the blockout's turbo bike
        if (Array.IndexOf(args, "--face") is var fa && fa >= 0 && fa + 1 < args.Length)   // harness: Lou's heading in degrees (90 west, 0 north)
            _player.Rotation = new Vector3(0, Mathf.DegToRad(float.Parse(args[fa + 1], System.Globalization.CultureInfo.InvariantCulture)), 0);
        if (_zoom >= 0) _rig.Zoom = _zoom;
        if (Array.IndexOf(args, "--rig") is var rigArg && rigArg >= 0 && rigArg + 1 < args.Length)
        {
            // harness: the street camera's boom length and pitch (--rig 400,70 for a look over the county)
            var rv = args[rigArg + 1].Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            _rig.Distance = rv[0];
            if (rv.Length > 1) _rig.Pitch = rv[1];
            _rig.Camera.Far = Mathf.Max(_rig.Camera.Far, rv[0] * 8);
        }
        if (args.Contains("--closeup"))
        {
            // a portrait of Lou from a few metres: how he moves and holds things (--yaw 180 for his front)
            _rig.Distance = 4.2f; _rig.Pitch = 8; _rig.MinFov = _rig.MaxFov = 34; _rig.SpeedFov = 0; _rig.CutRadius = 0; _rig.LookHeight = 0.85f;
            _rig.LeadFoot = _rig.LeadBike = 0;
        }
        if (_yaw is { } yaw) _rig.SetYaw(Mathf.DegToRad(yaw));
        if (_at is { } at)
        {
            // --onroad: onto the nearest county road (an --at point may be inside a building)
            // (--onstreet: the nearest street or avenue, never a freeway or a deck)
            if ((args.Contains("--onroad") || args.Contains("--onstreet")) && GetNodeOrNull<County>("County") is { Layout: not null } c)
            {
                var (road, h) = c.NearestRoad(c.ToCounty(at), args.Contains("--onstreet"));
                at = c.ToWorld(road, (float)h + 0.4f);
                c.RefreshCollision(at);
            }
            _player.Position = at; _rig.Position = at; _player.ResetPhysicsInterpolation();
        }
        if (_walk is { } stick) { _player.ScriptedInput = stick; _player.ScriptedSprint = _sprint; }
        AddChild(new Flash.Audio.Ambience { Name = "Ambience" });   // the sound of the city
        AddChild(new Flash.Audio.Music { Name = "Music" });          // the soundtrack
        AddChild(new CutsceneUi { Name = "CutsceneUi" });
        var hud = new Hud { Name = "Hud", Viewfinder = _viewfinder };
        AddChild(hud);
        var storyUi = new StoryUi { Name = "StoryUi", Viewfinder = _viewfinder };
        AddChild(storyUi);
        // the story (Story.MissionDirector): on the county's places, so not on the old single street
        if (county)
        {
            var director = new Flash.Story.MissionDirector { Name = "Story", Street = _street, Ui = storyUi, Viewfinder = _viewfinder };
            AddChild(director);
            AddChild(new Flash.Story.Cinema { Name = "Cinema", Director = director });
            // harness: --cutscene id plays one (from frame 3)
            if (Array.IndexOf(args, "--cutscene") is var ci && ci >= 0 && ci + 1 < args.Length)
            {
                var parts = args[ci + 1].Split(':');
                var from = parts.Length > 1 ? int.Parse(parts[1]) : 0;
                GetTree().CreateTimer(0.2).Timeout += () => { if (Flash.Story.Cinema.Instance?.Find(parts[0]) is { } def) Flash.Story.Cinema.Instance.Play(def, fromShot: from); else GD.PushWarning($"--cutscene: no '{parts[0]}'"); };
            }
        }
        var map = county ? new CountyMap { Name = "Map" } : null;
        if (map is not null) AddChild(map);
        _reviewScreen = new ReviewScreen { Name = "Review" };
        AddChild(_reviewScreen);
        // the mission screen (M): the missions and jobs, the map, the photos, the collectibles
        AddChild(new GameMenu { Name = "GameMenu", Hud = hud, Story = storyUi, Map = map, Review = _reviewScreen });
        // The title screen over the live street (not in harness runs unless --menu), and the pause menu.
        var title = (!Settings.Harness || args.Contains("--menu")) && !args.Contains("--play");
        AddChild(new MainMenu { Name = "Menu", Rig = _rig, Hud = hud, Review = _reviewScreen, StartOnTitle = title });
        if (args.Contains("--settings-selftest")) Callable.From(Settings.SelfTest).CallDeferred();
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Main.frame");
        if (_viewfinder.Active) ShotBuilder.Track(_viewfinder.Camera, Celeb.All);
        if (_quit && !_done)
        {
            _frame++;
            if (_trace && _frame % 10 == 0)
                GD.Print($"trace f={_frame} pos=({_player.GlobalPosition.X:0.00},{_player.GlobalPosition.Y:0.000},{_player.GlobalPosition.Z:0.00}) speed={_player.GroundSpeed:0.00} yaw={Mathf.RadToDeg(_rig.Yaw):0.0} anim={_player.AnimState}");
            if (_frame >= _shotFrames) { _done = true; GetTree().Quit(); }
            return;
        }
        if (_shotPath is null || _done) return;
        _frame++;
        if (_frame == 2) NoFx();
        if (_frame == 5 && Array.IndexOf(OS.GetCmdlineUserArgs(), "--probe") is var pi && pi >= 0 && pi + 1 < OS.GetCmdlineUserArgs().Length)
        {
            // harness: what is drawn around a world point (--probe x,z,radius)
            var pv = OS.GetCmdlineUserArgs()[pi + 1].Split(',').Select(v => float.Parse(v, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            var aabb = new Aabb(new Vector3(pv[0] - pv[2], -5, pv[1] - pv[2]), new Vector3(pv[2] * 2, 200, pv[2] * 2));
            GD.Print($"probe: lou {_player.GlobalPosition} camera {GetViewport().GetCamera3D()?.GlobalPosition} rig {_rig.GlobalPosition}");
            foreach (var id in RenderingServer.InstancesCullAabb(aabb, GetWorld3D().Scenario))
                if (GodotObject.InstanceFromId((ulong)id) is Node3D n) GD.Print($"probe: {n.GetType().Name} {n.GetPath()} at {n.GlobalPosition}");
        }
        if (_frame == Math.Max(3, _shotFrames - 6) && OS.GetCmdlineUserArgs().Contains("--map")) GameMenu.Instance?.Open("map", pause: false);   // harness: the county map
        // harness: --menu-tab <tab> opens the mission screen on a tab (missions, map, photos, collectibles)
        if (_frame == Math.Max(3, _shotFrames - 8) && Array.IndexOf(OS.GetCmdlineUserArgs(), "--menu-tab") is var mt && mt >= 0 && mt + 1 < OS.GetCmdlineUserArgs().Length)
            GameMenu.Instance?.Open(OS.GetCmdlineUserArgs()[mt + 1], pause: false);
        // harness: --raise N presses aim at frame N (with Godot's --fixed-fps, to catch the swoop part-way)
        if (Array.IndexOf(OS.GetCmdlineUserArgs(), "--raise") is var ri && ri >= 0 && ri + 1 < OS.GetCmdlineUserArgs().Length
            && _frame == int.Parse(OS.GetCmdlineUserArgs()[ri + 1])) Input.ActionPress(global::Flash.App.Names.Of("aim"));
        // harness: --interact N[,M...] presses Space (talk, next line, wait) at those frames
        if (Array.IndexOf(OS.GetCmdlineUserArgs(), "--interact") is var ii && ii >= 0 && ii + 1 < OS.GetCmdlineUserArgs().Length)
        {
            var frames = OS.GetCmdlineUserArgs()[ii + 1].Split(',').Select(int.Parse).ToList();
            if (frames.Contains(_frame)) Input.ActionPress(global::Flash.App.Names.Of("interact"));
            else if (frames.Contains(_frame - 1)) Input.ActionRelease(global::Flash.App.Names.Of("interact"));
        }
        if (_frame == 2 && Array.IndexOf(OS.GetCmdlineUserArgs(), "--follow") is var fi && fi >= 0 && fi + 1 < OS.GetCmdlineUserArgs().Length)
        {
            // harness: the street camera follows a passer-by of this crowd id instead of Lou (with --closeup: a portrait of them)
            var id = OS.GetCmdlineUserArgs()[fi + 1];
            var who = GetTree().Root.FindChildren("*", "CharacterBody3D", true, false).OfType<Pedestrian>().FirstOrDefault(p => p.Def.Id == id);
            if (who is not null) { _rig.Target = who; _rig.GlobalPosition = who.GlobalPosition; }
            else GD.PushWarning($"--follow: no '{id}' in the crowd");
        }
        if (_aimAt is { } point && _frame == Math.Max(2, _shotFrames / 2))
        {
            if (_lens > 0) _viewfinder.SetLens(_lens);
            _viewfinder.ForceAim(point);
        }
        // From the middle of the run the viewfinder is up and keeps tracking the subject, who may walk.
        if (_aim is not null && _frame >= Math.Max(2, _shotFrames / 2))
        {
            var first = _frame == Math.Max(2, _shotFrames / 2);
            var target = Celeb.All.FirstOrDefault(c => c.Def.Id == _aim);
            Vector3? at = target is not null ? target.GlobalPosition + Vector3.Up * target.Height * (_head ? 0.84f : 0.55f)
                : _aim == "vic" && _rival is not null ? _rival.GlobalPosition + Vector3.Up * (_head ? 1.5f : 1.0f) : null;
            if (at is { } p)
            {
                CharacterBody3D? body = target is not null ? target : _aim == "vic" ? _rival : null;
                if (_front > 0 && body is not null)
                {
                    // Ahead of the subject along its walk (or toward Lou when it stands still), every
                    // frame: walking backwards in front of it, so it never walks past the camera.
                    if (first)
                    {
                        var v = body.Velocity with { Y = 0 };
                        _frontDir = (v.Length() > 0.2f ? v : (_player.GlobalPosition - body.GlobalPosition) with { Y = 0 }).Normalized();
                    }
                    var to = body.GlobalPosition + _frontDir * _front;
                    _player.GlobalPosition = to with { Y = _player.GlobalPosition.Y };
                    _player.ResetPhysicsInterpolation();
                    _rig.GlobalPosition = _player.GlobalPosition;
                }
                if (first && _lens > 0) _viewfinder.SetLens(_lens);
                if (first && _flash) _viewfinder.SetFlash(true);
                _viewfinder.ForceAim(p);
            }
            else if (first) GD.PushWarning($"--aim: no celeb '{_aim}'");
        }
        if (_frame >= _shotFrames) { _done = true; _ = FinishAsync(); }
    }

    /// <summary>Harness: --nofx pshadow,msaa,dof switches light shadows, MSAA or the viewfinder's depth of field off (A/B captures; TimeOfDay handles the rest).</summary>
    private void NoFx()
    {
        var args = OS.GetCmdlineUserArgs();
        var i = Array.IndexOf(args, "--nofx");
        if (i < 0 || i + 1 >= args.Length) return;
        var fx = args[i + 1].Split(',');
        if (fx.Contains("pshadow"))
            foreach (var l in GetTree().Root.FindChildren("*", "Light3D", true, false).OfType<Light3D>())
                if (l is not DirectionalLight3D) l.ShadowEnabled = false;
        if (fx.Contains("msaa")) GetViewport().Msaa3D = Viewport.Msaa.Disabled;
        if (fx.Contains("dof")) _viewfinder.NoDof = true;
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
        GD.Print($"shot {(err == Error.Ok ? "saved" : err.ToString())}: {_shotPath} {img.GetWidth()}x{img.GetHeight()} draws={RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)} objects={RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalObjectsInFrame)} frame={Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:0.0}ms");
        GetTree().Quit();
    }
}
