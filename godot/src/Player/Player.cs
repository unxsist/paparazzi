using Flash.Cameras;
using Flash.World;
using Godot;

namespace Flash.Player;

/// <summary>
/// Lou: on foot or on the BMX. Moves relative to the roaming camera; faces where he goes. Quick to
/// start and stop, leans into his turns, hops up kerbs and low steps.
/// </summary>
public partial class Player : CharacterBody3D
{
    public static Player? Instance { get; private set; }

    /// <summary>On foot: a hustling jog by default, a walk with a light stick push or while aiming.</summary>
    [Export] public float JogSpeed = 3.6f;
    [Export] public float WalkSpeed = 1.6f;
    [Export] public float SprintSpeed = 6.0f;
    /// <summary>How fast the on-foot speed reaches what the stick asks for (m/s per second).</summary>
    [Export] public float Accel = 30f;
    [Export] public float Decel = 38f;
    [Export] public float BikeMaxSpeed = 12.5f;
    /// <summary>Sprint on the bike: standing on the pedals.</summary>
    [Export] public float BikeBoost = 1.25f;
    [Export] public float BikeAccel = 8f;
    [Export] public float BikeBrake = 18f;
    [Export] public float BikeTurn = 3.0f;
    [Export] public float EyeHeight = 1.42f;
    /// <summary>The highest kerb or step Lou walks (or rides) straight up.</summary>
    [Export] public float StepHeight = 0.35f;

    public bool Mounted { get; private set; }
    /// <summary>His line is being spoken (his mouth moves).</summary>
    public bool Speaking { get; set; }
    private double _speakUntil;
    /// <summary>Talking for a while (a bark).</summary>
    public void SpeakFor(double seconds) => _speakUntil = Time.GetTicksMsec() / 1000.0 + seconds;
    /// <summary>On the bike and not pedalling (the freewheel ticks).</summary>
    public bool Coasting { get; private set; }
    /// <summary>The blockout's turbo (T): the bike at a car's speed, to get round the county while it has no cars.</summary>
    public static bool Turbo { get; private set; }
    public static event Action<bool>? TurboChanged;
    public static void SetTurbo(bool on) { Turbo = on; TurboChanged?.Invoke(on); }
    /// <summary>True while the viewfinder is up; movement is slow and the body turns with the mouse.</summary>
    public bool Aiming { get; set; }
    public Node3D Head { get; private set; } = null!;
    public Node3D Model { get; private set; } = null!;
    private Flash.Npc.Face? _face;
    public TopDownRig? Rig { get; set; }
    public Vector3 Facing => -GlobalTransform.Basis.Z;
    /// <summary>Ground speed now (m/s), for the camera.</summary>
    public float GroundSpeed => new Vector2(Velocity.X, Velocity.Z).Length();
    /// <summary>Harness: drives the stick instead of the player (tests).</summary>
    public Vector2? ScriptedInput { get; set; }
    public bool ScriptedSprint { get; set; }
    /// <summary>Harness: the clip playing and where it is.</summary>
    public string AnimState => _anim is null ? "-" : $"{_anim.CurrentAnimation}@{_anim.CurrentAnimationPosition:0.00}x{_anim.SpeedScale:0.00}";

    private const float Radius = 0.3f;
    private AnimationPlayer? _anim;
    private Node3D? _bike;
    private Node3D _body = null!;      // what leans: Lou and his bike
    private float _bikeSpeed;
    private float _steer;              // smoothed bike steering, -1..1
    private string _playing = "";
    private Node3D? _crank;
    private float _wheelRadius = 0.25f;
    private Basis _crankRest = Basis.Identity;
    private float _stepOffset;         // eases the model up after a step instead of popping
    private Vector3 _lastHoriz;
    private float _lean, _pitch;
    private Node3D? _handCamera, _hipCamera;

    public override void _Ready()
    {
        Instance = this;
        CollisionLayer = 2; CollisionMask = 1 | 2 | Flash.Npc.Walker.Bystanders;
        FloorSnapLength = 0.2f;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = Radius, Height = 1.45f }, Position = new Vector3(0, 0.725f, 0) });
        _body = new Node3D { Name = "Body" };
        AddChild(_body);
        Model = Kit.Exists("lou") ? Kit.Instance("lou", Vector3.One, character: true) : StandIn.Character(1.62f, "red", "skin_tan", "denim");
        Model.Name = "Model";
        _body.AddChild(Model);
        _anim = Model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _face = Flash.Npc.Face.Find(Model);
        HangCamera();
        Head = new Node3D { Name = "Head", Position = new Vector3(0, EyeHeight, 0) };
        AddChild(Head);
        _bike = Kit.Exists("bmx_bike") ? Kit.Instance("bmx_bike", Vector3.One, character: true) : BikeStandIn();
        _bike.Name = "Bike"; _bike.Visible = false;
        _body.AddChild(_bike);
        AddToGroup(Traffic.WalkersGroup);
        _crank = _bike.FindChild("crank", true, false) as Node3D;
        // the wheels turn by their own size (the Meshy BMX's are a little bigger than the old one's)
        if (_bike.FindChild("wheel_front", true, false) is MeshInstance3D wf && wf.Mesh is not null) _wheelRadius = Mathf.Max(0.1f, wf.Mesh.GetAabb().Size.Y / 2);
        if (_crank is not null) _crankRest = _crank.Basis;
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Player.tick");
        var dt = (float)delta;
        var playing = Flash.App.Game.Instance.HasControl;   // not on the title screen, not while someone talks
        if (playing && Input.IsActionJustPressed(global::Flash.App.Names.Of("mount")) && !Aiming) SetMounted(!Mounted);
        if (playing && InputMap.HasAction("turbo") && Input.IsActionJustPressed(global::Flash.App.Names.Of("turbo"))) SetTurbo(!Turbo);

        var input = ScriptedInput ?? (playing ? Input.GetVector(global::Flash.App.Names.Of("move_left"), global::Flash.App.Names.Of("move_right"), global::Flash.App.Names.Of("move_forward"), global::Flash.App.Names.Of("move_back")) : Vector2.Zero);
        var sprint = ScriptedInput is not null ? ScriptedSprint : playing && Input.IsActionPressed(global::Flash.App.Names.Of("sprint"));
        // relative to the street camera; with the viewfinder up, to where he looks (forward walks toward the subject)
        var fwd = Aiming ? (Facing with { Y = 0 }).Normalized() : Rig?.GroundForward ?? Vector3.Forward;
        var right = Aiming ? fwd.Cross(Vector3.Up) : Rig?.GroundRight ?? Vector3.Right;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 20f * dt;   // a snappy fall off kerbs, not a float
        float leanTarget = 0, pitchTarget = 0;

        if (Mounted)
        {
            var throttle = -input.Y;
            Coasting = throttle <= 0.05f;
            // control taken (someone talks to him, a cutscene): he brakes and stops, no rolling on unsteered
            if (!playing && ScriptedInput is null) _bikeSpeed = Mathf.MoveToward(_bikeSpeed, 0, BikeBrake * dt);
            var top = BikeMaxSpeed * (sprint ? BikeBoost : 1f) * (Turbo ? 3f : 1f);
            // strong off the line, easing toward the top speed
            var pull = BikeAccel * (Turbo ? 2.5f : 1f) * (1.4f - 0.8f * Mathf.Clamp(_bikeSpeed / top, 0, 1));
            if (throttle > 0) _bikeSpeed = Mathf.MoveToward(_bikeSpeed, top * throttle, pull * dt);
            else if (throttle < 0) _bikeSpeed = Mathf.MoveToward(_bikeSpeed, _bikeSpeed > 0.5f ? 0 : -2.5f, BikeBrake * dt);
            else _bikeSpeed = Mathf.MoveToward(_bikeSpeed, 0, 3f * dt);
            _steer = Mathf.Lerp(_steer, input.X, 1 - Mathf.Exp(-10 * dt));
            // tight at low speed, steadier when fast
            var grip = Mathf.Clamp(Mathf.Abs(_bikeSpeed) / 2.5f, 0.25f, 1f) * Mathf.Lerp(1f, 0.7f, Mathf.Clamp(Mathf.Abs(_bikeSpeed) / top, 0, 1));
            var turn = _steer * BikeTurn * grip * Mathf.Sign(_bikeSpeed == 0 ? 1 : _bikeSpeed);
            RotateY(-turn * dt);
            var dir = Facing;
            velocity.X = dir.X * _bikeSpeed; velocity.Z = dir.Z * _bikeSpeed;
            leanTarget = -_steer * Mathf.Clamp(Mathf.Abs(_bikeSpeed) / 6f, 0, 1) * 0.32f;     // bank into the turn
            Play("ride");
            // The ride loop is one crank revolution per second at full pace; pedal in step with the speed.
            if (_anim is not null && _anim.CurrentAnimation == "ride") _anim.SpeedScale = Mathf.Clamp(Mathf.Abs(_bikeSpeed) / 4f, 0f, 2.6f);
            SpinWheels(_bikeSpeed * dt);
            if (_crank is not null && _anim is not null && _anim.CurrentAnimation == "ride")
            {
                var angle = (float)(_anim.CurrentAnimationPosition * Mathf.Tau); // forward pedalling is negative about local X
                _crank.Basis = _crankRest * new Basis(Vector3.Right, -angle);
            }
        }
        else
        {
            var wish = fwd * -input.Y + right * input.X;
            var push = Mathf.Min(1, wish.Length());
            if (wish.LengthSquared() > 1) wish = wish.Normalized();
            // A light push walks, a full push jogs, sprint runs; aiming creeps.
            var speed = Aiming ? WalkSpeed * 0.6f : sprint ? SprintSpeed : push < 0.55f ? WalkSpeed : JogSpeed;
            var want = push > 0.05f ? wish.Normalized() * speed : Vector3.Zero;
            var horiz = new Vector3(velocity.X, 0, velocity.Z);
            var rate = want.LengthSquared() > horiz.LengthSquared() ? Accel : Decel;
            // turning is quick even at speed: the velocity swings toward the stick, it does not drift
            horiz = horiz.MoveToward(want, rate * dt);
            velocity.X = horiz.X; velocity.Z = horiz.Z;
            if (!Aiming && push > 0.05f)
            {
                var wanted = Mathf.Atan2(-wish.X, -wish.Z);
                var turnBy = Mathf.AngleDifference(Rotation.Y, wanted);
                Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, wanted, 1 - Mathf.Exp(-18 * dt)), 0);
                leanTarget = Mathf.Clamp(turnBy * 0.35f, -0.22f, 0.22f) * Mathf.Clamp(horiz.Length() / SprintSpeed, 0, 1);
            }
            // lean forward into a start, back into a stop
            var accelAlong = (horiz - _lastHoriz).Dot(Facing) / Mathf.Max(dt, 1e-4f);
            pitchTarget = Mathf.Clamp(-accelAlong * 0.006f, -0.12f, 0.12f) - 0.05f * Mathf.Clamp(horiz.Length() / SprintSpeed, 0, 1);
            _lastHoriz = horiz;
            if (horiz.Length() > 0.15f) _playing = Anim.Move(_anim, horiz.Length(), _playing);
            else Play(Aiming ? "aim_camera" : "idle");
        }
        if (_handCamera is not null) _handCamera.Visible = Aiming;
        if (_hipCamera is not null) _hipCamera.Visible = !Aiming;
        Velocity = velocity;
        var start = GlobalPosition;
        MoveAndSlide();
        StepUp(start, velocity with { Y = 0 }, dt);

        _lean = Mathf.Lerp(_lean, leanTarget, 1 - Mathf.Exp(-8 * dt));
        _pitch = Mathf.Lerp(_pitch, pitchTarget, 1 - Mathf.Exp(-8 * dt));
        _stepOffset = Mathf.MoveToward(_stepOffset, 0, 2.2f * dt);
        _body.Rotation = new Vector3(_pitch, 0, _lean);
        _body.Position = new Vector3(0, _stepOffset, 0);
        if (_face is not null)
        {
            // a grin flying along on the bike; his eyes on the nearest star
            _face.Set(Mounted && Mathf.Abs(_bikeSpeed) > 7 ? "smile" : "neutral", Speaking || Time.GetTicksMsec() / 1000.0 < _speakUntil);
            Flash.Npc.Celeb? star = null;
            foreach (var c in Flash.Npc.Celeb.All)
                if (!c.InCar && c.GlobalPosition.DistanceTo(GlobalPosition) < 8 && (star is null || c.GlobalPosition.DistanceTo(GlobalPosition) < star.GlobalPosition.DistanceTo(GlobalPosition)))
                    star = c;
            _face.Target = star?.EyePos;
            _face.Update(dt);
        }
    }

    /// <summary>
    /// Kerbs: the capsule meets a kerb's edge as a wall (it is lower than the capsule's round
    /// bottom), so when a move was blocked, try it again lifted by a step: up, across, back down
    /// onto the top. The body lands on the step at once and the model eases up after it.
    /// </summary>
    private void StepUp(Vector3 start, Vector3 velocity, float dt)
    {
        var motion = velocity * dt;
        if (motion.LengthSquared() < 1e-6f || !(IsOnWall() && (IsOnFloor() || start.Y - GlobalPosition.Y < 0.02f))) return;
        if (-motion.Dot(GetWallNormal() with { Y = 0 }) < 0.2f * motion.Length()) return;   // gliding along it, not into it
        var dir = motion.Normalized();
        // across far enough that the capsule's bottom is over the step, not on its edge
        var across = dir * Mathf.Max(motion.Length(), Radius * 0.7f);
        var col = new KinematicCollision3D();
        var t = GlobalTransform;
        var up = Vector3.Up * StepHeight;
        if (TestMove(t, up, col)) up = col.GetTravel();
        if (up.Y < 0.05f) return;
        var raised = t.Translated(up);
        if (TestMove(raised, across, col)) return;                          // still blocked up there: a real wall
        var moved = raised.Translated(across);
        if (!TestMove(moved, Vector3.Down * (up.Y + 0.05f), col)) return;   // nothing to stand on
        var landing = moved.Translated(col.GetTravel());
        if (col.GetNormal().AngleTo(Vector3.Up) > FloorMaxAngle) return;
        var rise = landing.Origin.Y - t.Origin.Y;
        if (rise < 0.02f || rise > StepHeight + 0.01f) return;
        GlobalTransform = landing;
        Velocity = velocity;               // the kerb was a wall for one move: keep the speed
        _stepOffset -= rise;
        ApplyFloorSnap();
    }

    /// <summary>
    /// His camera: in his hands (camera_hold, the right palm) only with the viewfinder up; the rest
    /// of the time it hangs at the end of its strap (right shoulder to left hip), lens down, riding with his hips, so it is
    /// not glued to a swinging fist or the handlebars.
    /// </summary>
    private void HangCamera()
    {
        var skeleton = Model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        if (skeleton is null || !Kit.Exists("camera_dslr")) return;
        var hold = skeleton.FindBone("camera_hold");
        var hips = skeleton.FindBone("Hips");
        if (hold < 0 || hips < 0) return;
        var hand = new BoneAttachment3D { Name = "CameraInHand", BoneName = "camera_hold" };
        skeleton.AddChild(hand);
        _handCamera = Kit.Instance("camera_dslr", Vector3.One, character: true);
        hand.AddChild(_handCamera);

        // The lens's axis is camera_hold's orientation in the aim pose (the clip's held end), where it points ahead.
        var aimBasis = Basis.Identity;
        if (_anim is not null && _anim.HasAnimation("aim_camera"))
        {
            _anim.Play("aim_camera");
            _anim.Seek(_anim.GetAnimation("aim_camera").Length, true);
            aimBasis = skeleton.GetBoneGlobalPose(hold).Basis;
            _anim.Play("idle");
            _anim.Seek(0, true);
        }
        var skelToModel = Model.GlobalTransform.AffineInverse() * skeleton.GlobalTransform;
        // in the model's space: forward is -Z, his right +X; at his left hip, a little in front of it
        // (clear of the swinging arm), the lens tipped down to the pavement
        var lens = new Basis(Vector3.Right, Mathf.DegToRad(-72)) * (skelToModel.Basis * aimBasis).Orthonormalized();
        var want = new Transform3D(lens, new Vector3(-0.07f, 0.74f, -0.14f));
        // (a Meshy model has its camera on its strap already, part of the mesh: no second one at the hip)
        if (Baked(Model)) { _handCamera.Visible = false; return; }
        var hip = new BoneAttachment3D { Name = "CameraAtHip", BoneName = "Hips" };
        skeleton.AddChild(hip);
        _hipCamera = Kit.Instance("camera_dslr", Vector3.One, character: true);
        hip.AddChild(_hipCamera);
        _hipCamera.Transform = skeleton.GetBoneGlobalRest(hips).AffineInverse() * skelToModel.AffineInverse() * want;
        _handCamera.Visible = false;
    }

    /// <summary>A Meshy model (blender/meshy_import.py): its props are part of its one baked mesh.</summary>
    private static bool Baked(Node model) => model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>()
        .Any(mi => mi.Mesh is { } m && m.GetSurfaceCount() > 0 && m.SurfaceGetMaterial(0)?.ResourceName.StartsWith("meshy_") == true);

    public void SetMounted(bool mounted)
    {
        Mounted = mounted;
        _bikeSpeed = 0;
        _steer = 0;
        if (_bike is not null) _bike.Visible = mounted;
        if (_anim is not null) _anim.SpeedScale = 1;
        if (!mounted) Play("idle");
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing, 0.15);

    private void SpinWheels(float metres)
    {
        if (_bike is null) return;
        var radians = metres / _wheelRadius;
        foreach (var n in new[] { "wheel_front", "wheel_rear" })
            if (_bike.FindChild(n, true, false) is Node3D w) w.RotateObjectLocal(Vector3.Right, -radians);
    }

    private static Node3D BikeStandIn()
    {
        var root = new Node3D();
        var frame = new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(0.12f, 0.08f, 1.0f) }, Position = new Vector3(0, 0.6f, 0), MaterialOverride = Kit.Material("chrome") };
        root.AddChild(frame);
        foreach (var (name, z) in new[] { ("wheel_front", -0.6f), ("wheel_rear", 0.55f) })
        {
            var w = new MeshInstance3D { Name = name, Mesh = new CylinderMesh { TopRadius = 0.25f, BottomRadius = 0.25f, Height = 0.05f }, Position = new Vector3(0, 0.25f, z), RotationDegrees = new Vector3(0, 0, 90), MaterialOverride = Kit.Material("dark_metal") };
            root.AddChild(w);
        }
        return root;
    }
}
