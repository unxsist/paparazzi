using Flash.Cameras;
using Flash.World;
using Godot;

namespace Flash.Player;

/// <summary>Lou: on foot or on the BMX. Moves relative to the roaming camera; faces where he goes.</summary>
public partial class Player : CharacterBody3D
{
    public static Player? Instance { get; private set; }

    [Export] public float WalkSpeed = 1.9f;
    [Export] public float SprintSpeed = 4.7f;
    [Export] public float BikeMaxSpeed = 9.5f;
    [Export] public float BikeAccel = 4.5f;
    [Export] public float BikeBrake = 9f;
    [Export] public float BikeTurn = 2.4f;
    [Export] public float EyeHeight = 1.42f;

    public bool Mounted { get; private set; }
    /// <summary>True while the viewfinder is up; movement is slow and the body turns with the mouse.</summary>
    public bool Aiming { get; set; }
    public Node3D Head { get; private set; } = null!;
    public Node3D Model { get; private set; } = null!;
    public TopDownRig? Rig { get; set; }
    public Vector3 Facing => -GlobalTransform.Basis.Z;

    private AnimationPlayer? _anim;
    private Node3D? _bike;
    private float _bikeSpeed;
    private string _playing = "";
    private Node3D? _crank;
    private Basis _crankRest = Basis.Identity;

    public override void _Ready()
    {
        Instance = this;
        CollisionLayer = 2; CollisionMask = 1 | 2 | Flash.Npc.Walker.Bystanders;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.3f, Height = 1.45f }, Position = new Vector3(0, 0.725f, 0) });
        Model = Kit.Exists("lou") ? Kit.Instance("lou", Vector3.One, character: true) : StandIn.Character(1.62f, "red", "skin_tan", "denim");
        Model.Name = "Model";
        AddChild(Model);
        _anim = Model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        Kit.AttachToBone(Model, "camera_hold", "camera_dslr");
        Head = new Node3D { Name = "Head", Position = new Vector3(0, EyeHeight, 0) };
        AddChild(Head);
        _bike = Kit.Exists("bmx_bike") ? Kit.Instance("bmx_bike", Vector3.One, character: true) : BikeStandIn();
        _bike.Name = "Bike"; _bike.Visible = false;
        AddChild(_bike);
        AddToGroup(Traffic.WalkersGroup);
        _crank = _bike.FindChild("crank", true, false) as Node3D;
        if (_crank is not null) _crankRest = _crank.Basis;
    }

    public override void _PhysicsProcess(double delta)
    {
        var dt = (float)delta;
        if (Input.IsActionJustPressed("mount") && !Aiming) SetMounted(!Mounted);

        var input = Input.GetVector("move_left", "move_right", "move_forward", "move_back");
        var fwd = Rig?.GroundForward ?? Vector3.Forward;
        var right = Rig?.GroundRight ?? Vector3.Right;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 9.8f * dt;

        if (Mounted)
        {
            var throttle = -input.Y;
            if (throttle > 0) _bikeSpeed = Mathf.MoveToward(_bikeSpeed, BikeMaxSpeed * throttle, BikeAccel * dt);
            else if (throttle < 0) _bikeSpeed = Mathf.MoveToward(_bikeSpeed, -2.5f, BikeBrake * dt);
            else _bikeSpeed = Mathf.MoveToward(_bikeSpeed, 0, 2.5f * dt);
            var steer = input.X * BikeTurn * Mathf.Clamp(Mathf.Abs(_bikeSpeed) / 3f, 0.2f, 1f) * Mathf.Sign(_bikeSpeed == 0 ? 1 : _bikeSpeed);
            RotateY(-steer * dt);
            var dir = Facing;
            velocity.X = dir.X * _bikeSpeed; velocity.Z = dir.Z * _bikeSpeed;
            Play("ride");
            // The ride loop is one crank revolution per second at full pace; pedal in step with the speed.
            if (_anim is not null && _anim.CurrentAnimation == "ride") _anim.SpeedScale = Mathf.Clamp(Mathf.Abs(_bikeSpeed) / 4f, 0f, 2.2f);
            SpinWheels(_bikeSpeed * dt);
            if (_crank is not null && _anim is not null && _anim.CurrentAnimation == "ride")
            {
                var angle = (float)(_anim.CurrentAnimationPosition * Mathf.Tau); // forward pedalling is negative about local X
                _crank.Basis = _crankRest * new Basis(Vector3.Right, -angle);
            }
        }
        else
        {
            var wish = (fwd * -input.Y + right * input.X);
            if (wish.LengthSquared() > 1) wish = wish.Normalized();
            var speed = Aiming ? WalkSpeed * 0.5f : Input.IsActionPressed("sprint") ? SprintSpeed : WalkSpeed;
            velocity.X = wish.X * speed; velocity.Z = wish.Z * speed;
            if (!Aiming && wish.LengthSquared() > 0.001f)
            {
                var target = GlobalPosition + wish;
                var current = Rotation.Y;
                var wanted = Mathf.Atan2(-wish.X, -wish.Z);
                Rotation = new Vector3(0, Mathf.LerpAngle(current, wanted, 1 - Mathf.Exp(-14 * dt)), 0);
            }
            if (wish.LengthSquared() > 0.001f) _playing = Anim.Move(_anim, speed * Mathf.Min(1, wish.Length()), _playing);
            else Play(Aiming ? "aim_camera" : "idle");
        }
        Velocity = velocity;
        MoveAndSlide();
    }

    public void SetMounted(bool mounted)
    {
        Mounted = mounted;
        _bikeSpeed = 0;
        if (_bike is not null) _bike.Visible = mounted;
        if (_anim is not null) _anim.SpeedScale = 1;
        if (!mounted) Play("idle");
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing, 0.15);

    private void SpinWheels(float metres)
    {
        if (_bike is null) return;
        var radians = metres / 0.25f;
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
