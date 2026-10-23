using Flash.App;
using Flash.Audio;
using Flash.Sim.Story;
using Flash.Sim.World;
using Flash.Ui;
using Flash.World;
using Godot;

namespace Flash.Story;

/// <summary>
/// The camera for the story's films: cutscenes (content/cutscenes.jsonc: camera moves over the
/// county or round a place, spoken lines with subtitles, title cards, their music and their light)
/// and conversations, filmed over the shoulder of whoever listens, cutting to each speaker in turn.
/// While it rolls the street camera, the HUD and Lou's control rest; hold Space to skip.
/// </summary>
public partial class Cinema : Node3D
{
    public static Cinema? Instance { get; private set; }
    public MissionDirector Director { get; set; } = null!;
    public Camera3D Camera { get; private set; } = null!;
    public bool Rolling { get; private set; }
    public IReadOnlyList<CutsceneDef> Defs { get; private set; } = Array.Empty<CutsceneDef>();

    private Camera3D? _before;
    private Vector3 _from, _to, _lookFrom, _lookTo;
    private float _fovFrom, _fovTo, _shotTime, _shotLength;
    private CutsceneDef? _cut;
    private int _shot;
    private double _shotLeft;
    private AudioStreamPlayer _voice = null!;
    private Action? _done;
    private float _hold;

    public override void _Ready()
    {
        Instance = this;
        // the camera moves every frame: interpolated between physics ticks it judders on a 120 Hz screen
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        Camera = new Camera3D { Name = "CinemaCamera", Near = 0.1f, Far = 1600, Fov = 45 };
        AddChild(Camera);
        Settings.Bus("Voice");
        _voice = new AudioStreamPlayer { Name = "Voice", Bus = "Voice" };
        AddChild(_voice);
        Defs = Cutscenes.Load(Game.ContentDir());
        ProcessMode = ProcessModeEnum.Pausable;
    }

    public override void _ExitTree() { if (Instance == this) Instance = null; }

    // ---------------------------------------------------------------- rolling

    /// <summary>The camera takes over: the bars come in, the HUD rests. <paramref name="wide"/>: a cutscene's views over the county.</summary>
    public void Begin(bool wide = false)
    {
        if (Rolling) return;
        Rolling = true;
        // a conversation close up; a cutscene's wide shots see the whole county to the horizon (with
        // a near plane that keeps the ground's layers apart)
        if (wide) { Camera.Near = 0.6f; Camera.Far = 9000; }
        else { Camera.Near = 0.1f; Camera.Far = 1600; }
        _before = GetViewport().GetCamera3D();
        Camera.GlobalTransform = _before?.GlobalTransform ?? Camera.GlobalTransform;
        Camera.MakeCurrent();
        CutsceneUi.Instance?.Bars(true);
        Hud.Hidden = true;
        DevLabels.SetVisible(false);   // the floating names are a roaming aid, not part of a film
        County.Instance?.SetLabelsVisible(false);
    }

    /// <summary>Back to the street camera.</summary>
    public void End()
    {
        if (!Rolling) return;
        Rolling = false;
        if (_before is not null && IsInstanceValid(_before)) _before.MakeCurrent();
        CutsceneUi.Instance?.Bars(false);
        CutsceneUi.Instance?.Subtitle(null, null);
        Hud.Hidden = false;
        DevLabels.SetVisible(true);
        County.Instance?.SetLabelsVisible(true);
        Flash.Look.TimeOfDay.HazeScale = 1;
        Flash.Look.TimeOfDay.ExposureScale = 1;
        Flash.Look.TimeOfDay.WideLift = 1;
        County.Instance?.SetWide(false);
        County.FocusOverride = null;
        Flash.Look.TimeOfDay.HourOverride = null;
    }

    /// <summary>A cut to a framing (a conversation's next speaker).</summary>
    public void Frame(Vector3 eye, Vector3 look, float fov)
    {
        _from = _to = eye; _lookFrom = _lookTo = look; _fovFrom = _fovTo = fov;
        _shotTime = 0; _shotLength = 0.001f;
        Place(1);
    }

    /// <summary>A move over some seconds, eased at both ends.</summary>
    public void Move(Vector3 from, Vector3 to, Vector3 lookFrom, Vector3 lookTo, float fov, float seconds)
    {
        _from = from; _to = to; _lookFrom = lookFrom; _lookTo = lookTo; _fovFrom = _fovTo = fov;
        _shotTime = 0; _shotLength = Mathf.Max(0.1f, seconds);
        Place(0);
    }

    private void Place(float t)
    {
        var e = t * t * (3 - 2 * t);
        var eye = _from.Lerp(_to, e);
        var look = _lookFrom.Lerp(_lookTo, e);
        if ((look - eye).LengthSquared() < 1e-4f) return;
        Camera.GlobalTransform = new Transform3D(Basis.Identity, eye).LookingAt(look, Vector3.Up);
        Camera.Fov = Mathf.Lerp(_fovFrom, _fovTo, e);
        // the county's detail and traffic follow the camera, not Lou, while it is away from him
        County.FocusOverride = eye with { Y = 0 };
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Cinema.frame");
        if (!Rolling) return;
        _shotTime += (float)delta;
        Place(Mathf.Clamp(_shotTime / _shotLength, 0, 1));
        if (_cut is null) return;
        // hold Space to skip
        var ui = CutsceneUi.Instance;
        if (Input.IsActionPressed(global::Flash.App.Names.Of("interact"))) _hold += (float)delta; else _hold = 0;
        if (ui is not null) { ui.SkipShown = true; ui.SkipHeld = Mathf.Clamp(_hold / 0.8f, 0, 1); }
        if (_hold > 0.8f) { Finish(); return; }
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("interact")) && ui?.Typing == true) ui.Finish();
        _shotLeft -= delta;
        if (_shotLeft <= 0 && !_voice.Playing) Next();
    }

    // ---------------------------------------------------------------- cutscenes

    public CutsceneDef? Find(string id) => Defs.FirstOrDefault(d => d.Id == id);

    /// <summary>Plays a cutscene once a game (its flag in the story); <paramref name="done"/> after it, or straight away when it played already.</summary>
    public bool Play(CutsceneDef def, Action? done = null, int fromShot = 0)
    {
        var book = Game.Instance.Story;
        if (book.Flags.Contains(def.Flag) || Rolling) { done?.Invoke(); return false; }
        book.Flags.Add(def.Flag);
        _cut = def; _shot = fromShot - 1; _done = done; _hold = 0;
        Game.Instance.Talking = true;
        if (def.Music is not null && Music.Instance is { } m) m.Override = def.Music;
        if (def.Time is not null) Flash.Look.TimeOfDay.HourOverride = (float)(StepDef.Clock(def.Time) / 3600);
        Flash.Look.TimeOfDay.HazeScale = 0.4f;   // the view from up there: clear air near, the far hills soft (the haze starts far out from up high)
        Flash.Look.TimeOfDay.ExposureScale = 0.66f;   // and the pale ground and the pastel walls not burnt white
        Begin(wide: true);
        County.Instance?.SetWide(true);
        GD.Print($"cutscene: {def.Id}");
        Next();
        return true;
    }

    private void Next()
    {
        var def = _cut!;
        _shot++;
        var ui = CutsceneUi.Instance;
        if (_shot >= def.Shots.Count) { Finish(); return; }
        var s = def.Shots[_shot];
        ui?.Card(s.Card);
        if (s.Sound is not null) Sounds.Play(s.Sound, -6);
        if (s.Card is not null) Sounds.Play("whoosh", -6);
        _shotLeft = s.Seconds;
        if (s.Card is null && Resolve(s) is { } shot)
        {
            Move(shot.From, shot.To, shot.Look, shot.Look, (float)s.Fov, (float)s.Seconds + 0.6f);
            // the haze and the shadows for this shot's height, held while it lasts
            Flash.Look.TimeOfDay.WideLift = Mathf.Clamp(Mathf.Min(shot.From.Y, shot.To.Y) / 35f, 1f, 14f);
        }
        if (s.Line is [var speaker, var key])
        {
            var stream = Voice.For(key);
            var text = Tr(key);
            ui?.Subtitle(speaker == "narrator" ? null : Director.Who(speaker), text, stream is not null ? (float)stream.GetLength() * 0.85f : text.Length / 60f, HudKit.Of(speaker));
            if (stream is not null)
            {
                _voice.Stream = stream;
                _voice.Play();
                _shotLeft = Math.Max(_shotLeft, stream.GetLength() + 0.4);
                if (Music.Instance is { } m) m.Ducked = true;
            }
        }
        else ui?.Subtitle(null, null);
    }

    private void Finish()
    {
        _voice.Stop();
        if (Music.Instance is { } m) { m.Ducked = false; m.Override = null; }
        var ui = CutsceneUi.Instance;
        var relight = _cut?.Time is not null;
        _cut = null;
        if (ui is not null) ui.SkipShown = false;
        void Wrap()
        {
            ui?.Card(null);
            Game.Instance.Talking = false;
            End();
            var done = _done; _done = null;
            done?.Invoke();
        }
        // a cutscene in its own light ends through black, so the day's light does not snap back in view
        if (relight && ui is not null)
        {
            var tw = ui.Fade(1, 0.4f);
            tw.TweenCallback(Callable.From(() => { Wrap(); ui.Fade(0, 0.8f); }));
        }
        else Wrap();
    }

    /// <summary>A shot's camera in the world: county metres, or round a place's spot.</summary>
    private (Vector3 From, Vector3 To, Vector3 Look)? Resolve(ShotDef s)
    {
        var county = County.Instance;
        if (county?.Layout is null || s.From is null || s.To is null || s.Look is null) return null;
        Vector3 W(double[] v) => county.ToWorld(new Vec2(v[0], v[2]), (float)v[1]);
        if (s.At is null) return (W(s.From), W(s.To), W(s.Look));
        if (Director.Spot(s.At) is not { } spot) return null;
        // round the spot: right along its front, up, out toward the street
        var outward = new Vector3(-Mathf.Sin(spot.Yaw), 0, -Mathf.Cos(spot.Yaw));
        var right = new Vector3(Mathf.Cos(spot.Yaw), 0, -Mathf.Sin(spot.Yaw));
        Vector3 L(double[] v) => spot.At + right * (float)v[0] + Vector3.Up * (float)v[1] + outward * (float)v[2];
        return (L(s.From), L(s.To), L(s.Look));
    }

    // ---------------------------------------------------------------- conversations

    /// <summary>Over the shoulder of whoever listens, at whoever speaks.</summary>
    public void FrameTalk(Vector3 speakerHead, Vector3 listenerHead, bool left)
    {
        var d = (speakerHead - listenerHead) with { Y = 0 };
        if (d.LengthSquared() < 0.01f) d = Vector3.Forward;
        d = d.Normalized();
        var side = d.Cross(Vector3.Up) * (left ? -1 : 1);
        var eye = listenerHead - d * 1.05f + side * 0.55f + Vector3.Up * 0.12f;
        Frame(eye, speakerHead - Vector3.Up * 0.05f, 33);
    }

    /// <summary>Both of them from the side (a conversation's first moment).</summary>
    public void FrameTwoShot(Vector3 a, Vector3 b)
    {
        var mid = (a + b) / 2;
        var d = (b - a) with { Y = 0 };
        var side = d.Normalized().Cross(Vector3.Up);
        Move(mid + side * 4.2f + Vector3.Up * 0.5f + d * 0.1f, mid + side * 3.6f + Vector3.Up * 0.35f, mid - Vector3.Up * 0.15f, mid - Vector3.Up * 0.1f, 38, 2.5f);
    }
}
