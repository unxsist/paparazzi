using Flash.App;
using Flash.Sim.Content;
using Flash.Sim.Routine;
using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>What a celebrity is doing right now, and how far along it is.</summary>
public sealed class MomentInstance
{
    private static int _serial;
    public string MomentId { get; }
    public int Serial { get; }
    public double Start { get; }
    public double Duration { get; }
    public string? CompanionId { get; }
    public double Value { get; }

    public MomentInstance(string momentId, double duration, string? companionId, double value)
    {
        MomentId = momentId; Serial = ++_serial; Start = Time.GetTicksMsec() / 1000.0; Duration = Math.Max(0.5, duration); CompanionId = companionId; Value = value;
    }

    /// <summary>1 at the middle of the moment, 0 at its edges.</summary>
    public double Phase
    {
        get
        {
            var t = (Time.GetTicksMsec() / 1000.0 - Start) / Duration;
            return Math.Clamp(1 - Math.Abs(t - 0.5) * 2, 0, 1);
        }
    }
}

/// <summary>A celebrity on the block: follows a routine from the sim, reacts to cameras by temperament.</summary>
public partial class Celeb : CharacterBody3D
{
    public static readonly List<Celeb> All = new();
    public static readonly Dictionary<string, (float Height, string Body, string Head, string? Hat)> Looks = new()
    {
        ["celeb_aria"] = (1.70f, "pink", "skin_tan", "mustard"),
        ["celeb_dirk"] = (1.86f, "leather", "skin_tan", "chrome"),
        ["celeb_kiki"] = (1.66f, "white", "skin_tan", "mustard"),
        ["bodyguard"] = (1.95f, "suit_black", "skin_tan", null),
        ["rival_pap"] = (1.75f, "khaki", "skin_tan", "dark_metal"),
        ["lou"] = (1.55f, "red", "skin_tan", "denim"),
    };

    /// <summary>The first cast's file names, used until the v2 models exist.</summary>
    public static readonly Dictionary<string, string> LegacyModel = new()
    {
        ["celeb_aria"] = "celeb_pop", ["celeb_dirk"] = "celeb_action", ["celeb_kiki"] = "celeb_influencer", ["rival_vic"] = "rival_pap",
    };

    [Export] public float WalkSpeed = 1.3f;

    public CelebDef Def { get; private set; } = null!;
    public Boulevard Street { get; set; } = null!;
    public MomentInstance? Current { get; private set; }
    public Bodyguard? Guard { get; set; }
    public float Height { get; private set; } = 1.7f;
    public bool FaceCovered { get; private set; }
    public Vector3 Facing => -GlobalTransform.Basis.Z;
    public Vector3 EyePos => GlobalPosition + Vector3.Up * Height * 0.9f;
    public bool Walking => _step?.Kind == StepKind.GoTo || _ride is RideState.ToCar;
    /// <summary>In their car: hidden, out of the world, unphotographable.</summary>
    public bool InCar => _ride == RideState.InCar;
    public Traffic Traffic { get; set; } = null!;

    private enum RideState { None, WaitCar, ToCar, InCar, Arriving }
    private RideState _ride = RideState.None;
    private CelebCar? _car;
    private double _away;

    /// <summary>Put somewhere by a mission (Story.MissionDirector): out of the routine, standing at a spot doing these moments in turn.</summary>
    public bool Staged => _stage is not null;
    private (Vector3 At, float Yaw, string[] Moments, string? Companion)? _stage;
    private int _stageIndex;
    private double _stageTimer, _groundIn;
    private bool _grounded;
    /// <summary>Unstaged, still standing there: back to the street once Lou is out of sight.</summary>
    private bool _leaving;

    private RoutinePlanner _planner = null!;
    private RoutineStep? _step;
    private double _stepTimer;
    private Vector3 _goal;
    private AnimationPlayer? _anim;
    private string _playing = "";
    private double _reactUntil;
    private Vector3? _faceTarget;
    private Node3D _model = null!;
    private Face? _face;
    private Walker _walker = null!;

    private static (string Expression, bool Talk) ExpressionFor(string? moment) => moment switch
    {
        "pose" or "selfie" => ("smile", false),
        "kiss" => ("kiss", false),
        "phone_argument" or "argument" or "fight" or "tantrum" => ("anger", true),
        "phone" => ("neutral", true),
        "stumble" => ("shock", false),
        "secret_meeting" => ("smug", true),
        "glance" => ("smile", false),
        _ => ("neutral", false),
    };

    public void Setup(CelebDef def, Boulevard street)
    {
        Def = def; Street = street;
    }

    public override void _Ready()
    {
        All.Add(this);
        Name = Def.Id;
        CollisionLayer = 2; CollisionMask = 1 | 2;
        var look = Looks.GetValueOrDefault(Def.Model, (1.7f, "white", "skin_tan", null));
        Height = look.Height;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.32f, Height = Height - 0.2f }, Position = new Vector3(0, (Height - 0.2f) / 2, 0) });
        var modelName = Kit.First(Def.Model, LegacyModel.GetValueOrDefault(Def.Model, Def.Model));
        _model = modelName is not null ? Kit.Instance(modelName, Vector3.One, character: true) : StandIn.Character(Height, look.Body, look.Head, look.Hat);
        _model.Name = "Model";
        AddChild(_model);
        _anim = _model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _face = Face.Find(_model);
        _walker = new Walker(this, 0.34f, priority: 1f);
        AddToGroup(Traffic.WalkersGroup);
        AddChild(DevLabels.Make(Def.Name.Get(Game.Instance.Locale), Height + 0.35f));
        _planner = new RoutinePlanner(Def, Game.Instance.Content, Game.Instance.Rng.Fork(Def.Id));
        NextStep();
    }

    public override void _ExitTree() => All.Remove(this);

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Celeb.tick");
        var dt = (float)delta;
        if (_stage is not null || _leaving) { StageProcess(dt, delta); return; }
        if (_ride != RideState.None && Ride(dt, delta)) return;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 9.8f * dt;
        var moving = false;
        if (_step is { Kind: StepKind.GoTo })
        {
            var to = _goal - GlobalPosition; to.Y = 0;
            if (to.Length() < 0.5f || _walker.Finished) { _walker.Stop(); NextStep(); }
            else
            {
                var v = _walker.Step(_goal, WalkSpeed);
                velocity.X = v.X; velocity.Z = v.Z;
                if (v.LengthSquared() > 0.01f) FaceToward(GlobalPosition + v, dt, 10);
                moving = true;
            }
        }
        else
        {
            velocity.X = 0; velocity.Z = 0;
            _walker.Stop();
            if (_ride == RideState.None)
            {
                _stepTimer -= delta;
                if (_stepTimer <= 0) NextStep();
            }
        }
        React(dt);
        if (Tracing && Engine.GetPhysicsFrames() % 300 == 0)
            GD.Print($"pos: {Def.Id} x={GlobalPosition.X:0.0} y={GlobalPosition.Y:0.00} z={GlobalPosition.Z:0.0} v={GetRealVelocity().Length():0.0} step={_step?.Kind} {_step?.At}");
        UpdateFace(dt);
        Velocity = velocity;
        MoveAndSlide();
        if (moving) _playing = Anim.Move(_anim, new Vector2(Velocity.X, Velocity.Z).Length(), _playing, Def.WalkAnimation);
        else Play(Current is not null ? Game.Instance.Content.Moments[Current.MomentId].Animation : "idle");
    }

    /// <summary>
    /// Out of the routine for a mission: at a spot (often out in the county, where the ground has no
    /// collision until Lou comes near, so no gravity: the floor is found by a ray once it is there).
    /// </summary>
    public void Stage(Vector3 at, float yaw, IReadOnlyList<string> moments, string? companion)
    {
        if (_stage is { } s && s.At.DistanceTo(at) < 0.5f && !_leaving) return;
        if (_ride != RideState.None) { SetInCar(false); if (_car is not null && _car.Current != CelebCar.State.Away) _car.Leave(); _ride = RideState.None; }
        _walker.Stop();
        _stage = (at, yaw, moments.ToArray(), companion);
        _leaving = false; _grounded = false; _groundIn = 0;
        _stageIndex = -1; _stageTimer = 0.5;
        Current = null;
        Place(at, yaw);
        Trace($"stage: {Def.Id} at x={at.X:0} z={at.Z:0} doing {string.Join(",", moments)}");
    }

    /// <summary>Back to the routine: they stay put until Lou is out of sight, then return to the street.</summary>
    public void Unstage()
    {
        if (_stage is null) return;
        _stage = null;
        _leaving = true;
        Current = null;
    }

    private void Place(Vector3 at, float yaw)
    {
        GlobalPosition = at;
        Rotation = new Vector3(0, yaw, 0);
        Velocity = Vector3.Zero;
        ResetPhysicsInterpolation();
        Guard?.Beside(this);
    }

    private void StageProcess(float dt, double delta)
    {
        var lou = Flash.Player.Player.Instance;
        if (_leaving)
        {
            if (lou is null || lou.GlobalPosition.DistanceTo(GlobalPosition) > 70)
            {
                _leaving = false;
                var first = Def.Routine.FirstOrDefault(s => s.Kind == "goto")?.At ?? "boutique";
                Place(Street.Waypoint(first) + new Vector3(1.5f, 0, 0), Rotation.Y);
                Trace($"stage: {Def.Id} back on the street");
                NextStep();
                return;
            }
        }
        else
        {
            var (at, _, moments, companion) = _stage!.Value;
            // the floor, once there is collision under them
            _groundIn -= delta;
            if (!_grounded && _groundIn <= 0)
            {
                _groundIn = 0.3;
                var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(at + Vector3.Up * 2.5f, at + Vector3.Down * 6, 1));
                if (hit.Count > 0)
                {
                    _grounded = true;
                    _stage = _stage.Value with { At = new Vector3(at.X, hit["position"].AsVector3().Y, at.Z) };
                    Place(_stage.Value.At, Rotation.Y);
                }
            }
            _stageTimer -= delta;
            if (_stageTimer <= 0)
            {
                if (Current is not null) { Current = null; _stageTimer = 2.5; }   // a breather between moments
                else
                {
                    _stageIndex = (_stageIndex + 1) % moments.Length;
                    var def = Game.Instance.Content.Moments[moments[_stageIndex]];
                    var with = def.NeedsCompanion ? companion : null;
                    Current = new MomentInstance(def.Id, def.Duration, with, def.Value);
                    _stageTimer = def.Duration;
                    if (with == "bodyguard") Guard?.JoinMoment(this, def.Duration);
                }
            }
        }
        Velocity = Vector3.Zero;
        React(dt);
        UpdateFace(dt);
        Play(Current is not null ? Game.Instance.Content.Moments[Current.MomentId].Animation : "idle");
    }

    private void UpdateFace(float dt)
    {
        if (_face is not null)
        {
            var now = Time.GetTicksMsec() / 1000.0;
            var (expr, talk) = now < _reactUntil ? (Def.Temperament == "hostile" ? "anger" : "shock", false) : ExpressionFor(Current?.MomentId);
            _face.Set(expr, talk);
            // they notice the kid with the camera: they look at Lou when he is close or just flashed them
            var lou = Flash.Player.Player.Instance;
            _face.Target = lou is not null && (now < _reactUntil || lou.GlobalPosition.DistanceTo(GlobalPosition) < (lou.Aiming ? 14 : 6))
                ? lou.Head.GlobalPosition : null;
            _face.Update(dt);
        }
    }

    private void NextStep()
    {
        _step = _planner.Next();
        Trace($"step: {Def.Id} {_step.Kind} {_step.At ?? _step.MomentId} {_step.Seconds:0} at x={GlobalPosition.X:0} z={GlobalPosition.Z:0.0}");
        switch (_step.Kind)
        {
            case StepKind.GoTo:
                _goal = Street.Waypoint(_step.At ?? "boutique");
                Current = new MomentInstance("walking", 30, null, Game.Instance.Content.Moments["walking"].Value);
                break;
            case StepKind.Ride:
                _car ??= CreateCar();
                _car.Approach(GlobalPosition);
                Trace($"ride: {Def.Id} calls the car at x={GlobalPosition.X:0}");
                _ride = RideState.WaitCar;
                Current = null;
                break;
            case StepKind.Moment:
                var def = Game.Instance.Content.Moments[_step.MomentId!];
                Current = new MomentInstance(def.Id, _step.Seconds, _step.CompanionId, def.Value);
                _stepTimer = _step.Seconds;
                if (_step.CompanionId == "bodyguard") Guard?.JoinMoment(this, _step.Seconds);
                break;
            default:
                Current = null;
                _stepTimer = _step.Seconds;
                break;
        }
    }

    private static readonly bool Tracing = OS.GetCmdlineUserArgs().Contains("--trace");
    private static void Trace(string line) { if (Tracing) GD.Print(line); }

    private CelebCar CreateCar()
    {
        var car = new CelebCar { Name = $"{Def.Id}_car", Model = Def.Car, Traffic = Traffic };
        GetParent().AddChild(car);
        return car;
    }

    /// <summary>The ride: wait at the kerb, walk to the door, vanish inside, reappear at the destination. True while it owns the frame.</summary>
    private bool Ride(float dt, double delta)
    {
        var car = _car!;
        switch (_ride)
        {
            case RideState.WaitCar:
                Play("idle_bored");
                if (car.Stopped) { _ride = RideState.ToCar; Trace($"ride: {Def.Id} car at the kerb"); }
                return false;
            case RideState.ToCar:
                var to = car.Door - GlobalPosition; to.Y = 0;
                if (to.Length() > 0.6f && !(_walker.Finished && to.Length() < 2.5f))
                {
                    var d = _walker.Step(car.Door, WalkSpeed);
                    Velocity = new Vector3(d.X, IsOnFloor() ? 0 : Velocity.Y - 9.8f * dt, d.Z);
                    if (d.LengthSquared() > 0.01f) FaceToward(GlobalPosition + d, dt, 10);
                    MoveAndSlide();
                    _playing = Anim.Move(_anim, WalkSpeed, _playing, Def.WalkAnimation);
                    return true;
                }
                SetInCar(true);
                Trace($"ride: {Def.Id} boards at x={GlobalPosition.X:0}");
                car.Leave();
                _ride = RideState.InCar;
                _away = _step!.Seconds;
                return true;
            case RideState.InCar:
                if (car.Current == CelebCar.State.Away)
                {
                    _away -= delta;
                    if (_away <= 0) car.Approach(Street.Waypoint(_step!.At ?? "car_aria"));
                }
                else if (car.Stopped && _away <= 0)
                {
                    GlobalPosition = car.Door;
                    Rotation = new Vector3(0, car.Rotation.Y + (car.Door.Z < 0 ? 0 : Mathf.Pi), 0);
                    ResetPhysicsInterpolation();   // out of the car, not sliding over from where it was hidden
                    SetInCar(false);
                    var arrival = Game.Instance.Content.Moments["arrival"];
                    Current = new MomentInstance("arrival", arrival.Duration, null, arrival.Value);
                    _stepTimer = arrival.Duration;
                    _ride = RideState.Arriving;
                    Trace($"ride: {Def.Id} arrives at {_step!.At} x={GlobalPosition.X:0}");
                }
                return true;
            case RideState.Arriving:
                _stepTimer -= delta;
                Play(Game.Instance.Content.Moments["arrival"].Animation);
                if (_stepTimer < 3) car.Leave();
                if (_stepTimer <= 0) { _ride = RideState.None; NextStep(); }
                return false;
        }
        return false;
    }

    private void SetInCar(bool inside)
    {
        Visible = !inside;
        CollisionLayer = inside ? 0u : 2u;
        if (Guard is not null) Guard.SetInCar(inside, GlobalPosition);
    }

    /// <summary>Posers turn toward a raised camera; the annoyed turn away and cover their face after a flash.</summary>
    private void React(float dt)
    {
        var player = Flash.Player.Player.Instance;
        var now = Time.GetTicksMsec() / 1000.0;
        FaceCovered = false;
        if (player is null) return;
        var dist = GlobalPosition.DistanceTo(player.GlobalPosition);
        if (now < _reactUntil && _faceTarget is { } ft)
        {
            FaceCovered = Def.Temperament is "annoyed" or "hostile";
            FaceToward(ft, dt, 6);
            return;
        }
        if (player.Aiming && dist < 15 && !Walking && Def.Temperament == "poser" && Los.Clear(this, EyePos, player.Head.GlobalPosition, this, player))
            FaceToward(player.GlobalPosition, dt, 4);
    }

    /// <summary>A flash went off at <paramref name="at"/>.</summary>
    public void OnFlash(Vector3 at)
    {
        if (GlobalPosition.DistanceTo(at) > 14) return;
        // what they say about it: the annoyed snap, the posers play up
        Flash.Audio.Barks.Say($"{Def.Id}.flashed", this, Height + 0.15f, Def.Temperament is "annoyed" or "hostile" ? 8 : 20);
        if (Def.Temperament is not ("annoyed" or "hostile")) return;
        _reactUntil = Time.GetTicksMsec() / 1000.0 + 2.5;
        _faceTarget = GlobalPosition + (GlobalPosition - at); // away from the camera
    }

    private void FaceToward(Vector3 target, float dt, float rate)
    {
        var d = target - GlobalPosition; d.Y = 0;
        if (d.LengthSquared() < 0.0001f) return;
        var wanted = Mathf.Atan2(-d.X, -d.Z);
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, wanted, 1 - Mathf.Exp(-rate * dt)), 0);
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing);
}
