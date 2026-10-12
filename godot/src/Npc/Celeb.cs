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
    public bool Walking => _step?.Kind == StepKind.GoTo;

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

    private static (string Expression, bool Talk) ExpressionFor(string? moment) => moment switch
    {
        "pose" or "selfie" => ("smile", false),
        "kiss" => ("kiss", false),
        "phone_argument" or "argument" or "fight" or "tantrum" => ("anger", true),
        "phone" => ("neutral", true),
        "stumble" => ("shock", false),
        "secret_meeting" => ("smug", true),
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
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.32f, Height = Height - 0.2f }, Position = new Vector3(0, Height / 2, 0) });
        var modelName = Kit.First(Def.Model, LegacyModel.GetValueOrDefault(Def.Model, Def.Model));
        _model = modelName is not null ? Kit.Instance(modelName, Vector3.One, character: true) : StandIn.Character(Height, look.Body, look.Head, look.Hat);
        _model.Name = "Model";
        AddChild(_model);
        _anim = _model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _face = Face.Find(_model);
        AddToGroup(Traffic.WalkersGroup);
        AddChild(DevLabels.Make(Def.Name.Get(Game.Instance.Locale), Height + 0.35f));
        _planner = new RoutinePlanner(Def, Game.Instance.Content, Game.Instance.Rng.Fork(Def.Id));
        NextStep();
    }

    public override void _ExitTree() => All.Remove(this);

    public override void _PhysicsProcess(double delta)
    {
        var dt = (float)delta;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 9.8f * dt;
        var moving = false;
        if (_step is { Kind: StepKind.GoTo })
        {
            var to = _goal - GlobalPosition; to.Y = 0;
            if (to.Length() < 0.5f) { NextStep(); }
            else
            {
                var dir = to.Normalized();
                velocity.X = dir.X * WalkSpeed; velocity.Z = dir.Z * WalkSpeed;
                FaceToward(GlobalPosition + dir, dt, 10);
                moving = true;
            }
        }
        else
        {
            velocity.X = 0; velocity.Z = 0;
            _stepTimer -= delta;
            if (_stepTimer <= 0) NextStep();
        }
        React(dt);
        if (_face is not null)
        {
            var now = Time.GetTicksMsec() / 1000.0;
            var (expr, talk) = now < _reactUntil ? (Def.Temperament == "hostile" ? "anger" : "shock", false) : ExpressionFor(Current?.MomentId);
            _face.Set(expr, talk);
            _face.Update(dt);
        }
        Velocity = velocity;
        MoveAndSlide();
        Play(moving ? Def.WalkAnimation : Current is not null ? Game.Instance.Content.Moments[Current.MomentId].Animation : "idle");
    }

    private void NextStep()
    {
        _step = _planner.Next();
        switch (_step.Kind)
        {
            case StepKind.GoTo:
                _goal = Street.Waypoint(_step.At ?? "boutique");
                Current = new MomentInstance("walking", 30, null, Game.Instance.Content.Moments["walking"].Value);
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
        if (Def.Temperament is not ("annoyed" or "hostile")) return;
        if (GlobalPosition.DistanceTo(at) > 14) return;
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
