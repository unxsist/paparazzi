using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>
/// A dog on a lead: trots ahead and to the right of its walker while they walk, noses about or
/// sits within the lead's reach when they stop, and is tied to their right fist by a sagging lead.
/// Its clips (blender/flashchars2/dog.py: idle, walk, run, sit, sniff) play at the speed it moves.
/// </summary>
public partial class Dog : Node3D
{
    /// <summary>The walker it belongs to.</summary>
    public CharacterBody3D Keeper { get; set; } = null!;
    public RandomNumberGenerator Rng { get; set; } = new();

    private const float Lead = 1.5f;                      // the lead's length, fist to collar
    private static readonly Vector3 Heel = new(0.55f, 0, -0.95f);   // ahead and to the right of the walker
    /// <summary>The trot covers about 0.38 m a cycle (0.6 s), the run 0.56 m (0.4 s): ground speeds the clips were made for.</summary>
    private const float TrotSpeed = 0.63f, RunSpeed = 1.4f;

    private Node3D _model = null!;
    private AnimationPlayer? _anim;
    private string _playing = "";
    private Skeleton3D? _ownerSkeleton, _skeleton;
    private int _hand = -1, _collar = -1;
    private Vector3 _velocity;
    private Vector3? _sniffAt;
    private double _idleFor, _sniffFor;
    private MeshInstance3D _lead = null!;
    private ImmediateMesh _leadMesh = null!;

    public override void _Ready()
    {
        TopLevel = true;
        _model = Kit.Exists("dog") ? Kit.Instance("dog", Vector3.One, character: true) : StandIn.Character(0.45f, "wood", "wood");
        AddChild(_model);
        _anim = _model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _skeleton = _model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        _collar = _skeleton?.FindBone("Neck") ?? -1;
        _ownerSkeleton = Keeper.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        _hand = _ownerSkeleton?.FindBone("camera_hold") ?? -1;   // the grip point in the right palm
        if (_hand < 0) _hand = _ownerSkeleton?.FindBone("RightHand") ?? -1;
        GlobalTransform = new Transform3D(Keeper.GlobalBasis, Keeper.GlobalTransform * Heel);
        ResetPhysicsInterpolation();

        // The lead is drawn every frame between where the fist and the collar are drawn, so it is not interpolated itself.
        _leadMesh = new ImmediateMesh();
        _lead = new MeshInstance3D
        {
            Name = "Lead", Mesh = _leadMesh, TopLevel = true, PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off,
            Layers = Decals.CharacterLayer, CastShadow = GeometryInstance3D.ShadowCastingSetting.On,
            MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("#c8302c"), Roughness = 0.55f, CullMode = BaseMaterial3D.CullModeEnum.Disabled },
        };
        AddChild(_lead);
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Dog.tick");
        var dt = (float)delta;
        var owner = Keeper.GlobalPosition;
        var ownerSpeed = new Vector2(Keeper.Velocity.X, Keeper.Velocity.Z).Length();
        Vector3 goal;
        if (ownerSpeed > 0.2f)
        {
            _sniffAt = null; _idleFor = 0;
            goal = Keeper.GlobalTransform * Heel;
        }
        else
        {
            // stopped: now and then off to a spot within reach of the lead, nose down
            _idleFor += delta;
            _sniffFor -= delta;
            if (_sniffAt is null && _idleFor > 1.2 && Rng.Randf() < dt * 0.4f)
            {
                var a = Rng.RandfRange(-0.5f, 2.0f);   // ahead round to behind, on the right where the lead hangs
                var r = Rng.RandfRange(0.7f, Lead - 0.3f);
                var local = new Vector3(Mathf.Sin(a) * r, 0, -Mathf.Cos(a) * r);
                _sniffAt = Keeper.GlobalTransform * local;
                _sniffFor = Rng.RandfRange(2.5f, 6f);
            }
            if (_sniffAt is not null && _sniffFor <= 0) _sniffAt = null;
            goal = _sniffAt ?? GlobalPosition;
        }
        goal.Y = owner.Y;

        // Toward the goal: quick to catch up, easing in; never past the lead's reach.
        var to = goal - GlobalPosition; to.Y = 0;
        var want = to.Length() > 0.08f ? to.Normalized() * Mathf.Min(to.Length() * 3.2f, ownerSpeed + 2.2f) : Vector3.Zero;
        _velocity = _velocity.MoveToward(want, 9f * dt);
        var pos = GlobalPosition + _velocity * dt;
        var fromKeeper = pos - owner; fromKeeper.Y = 0;
        if (fromKeeper.Length() > Lead) pos = owner + fromKeeper.Normalized() * Lead;
        pos.Y = owner.Y;
        var speed = new Vector2(_velocity.X, _velocity.Z).Length();
        // face where it trots; standing, toward its sniff spot or the way its walker faces
        var facing = speed > 0.15f ? _velocity : _sniffAt is { } s ? s - pos : -Keeper.GlobalBasis.Z;
        facing.Y = 0;
        var yaw = Rotation.Y;
        if (facing.LengthSquared() > 1e-4f) yaw = Mathf.LerpAngle(yaw, Mathf.Atan2(-facing.X, -facing.Z), 1 - Mathf.Exp(-(speed > 0.15f ? 12f : 4f) * dt));
        GlobalTransform = new Transform3D(new Basis(Vector3.Up, yaw), pos);
        Animate(speed);
    }

    private void Animate(float speed)
    {
        if (_anim is null) return;
        string clip; float scale = 1;
        if (speed > 1.9f) { clip = "run"; scale = Mathf.Clamp(speed / RunSpeed, 0.7f, 1.8f); }
        else if (speed > 0.12f) { clip = "walk"; scale = Mathf.Clamp(speed / TrotSpeed, 0.6f, 2.6f); }
        else if (_sniffAt is not null) clip = "sniff";
        else clip = _idleFor > 4 ? "sit" : "idle";
        if (!_anim.HasAnimation(clip)) clip = _anim.HasAnimation("idle") ? "idle" : _playing;
        if (clip != _playing && clip.Length > 0) { _anim.Play(clip, 0.2); _playing = clip; }
        _anim.SpeedScale = scale;
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Dog.frame");
        // The lead, from the fist to the collar as drawn this frame: a thin tube sagging by its slack.
        _leadMesh.ClearSurfaces();
        if (_ownerSkeleton is null || _hand < 0) return;
        var a = _ownerSkeleton.GetGlobalTransformInterpolated() * _ownerSkeleton.GetBoneGlobalPose(_hand).Origin;
        var b = _skeleton is not null && _collar >= 0
            ? _skeleton.GetGlobalTransformInterpolated() * (_skeleton.GetBoneGlobalPose(_collar).Origin + new Vector3(0, 0.02f, 0))
            : GetGlobalTransformInterpolated().Origin + Vector3.Up * 0.33f;
        var sag = Mathf.Max(0.04f, (Lead - a.DistanceTo(b)) * 0.55f);
        const int segs = 12, sides = 5;
        const float radius = 0.011f;
        var pts = new Vector3[segs + 1];
        for (var i = 0; i <= segs; i++)
        {
            var t = i / (float)segs;
            pts[i] = a.Lerp(b, t) + Vector3.Down * sag * 4 * t * (1 - t);
        }
        _leadMesh.SurfaceBegin(Mesh.PrimitiveType.Triangles);
        for (var i = 0; i < segs; i++)
        {
            var axis = (pts[i + 1] - pts[i]).Normalized();
            var side = axis.Cross(Vector3.Up);
            if (side.LengthSquared() < 1e-4f) side = Vector3.Right;
            side = side.Normalized();
            var up = side.Cross(axis);
            for (var k = 0; k < sides; k++)
            {
                var a0 = k * Mathf.Tau / sides; var a1 = (k + 1) * Mathf.Tau / sides;
                var n0 = side * Mathf.Cos(a0) + up * Mathf.Sin(a0);
                var n1 = side * Mathf.Cos(a1) + up * Mathf.Sin(a1);
                Quad(pts[i] + n0 * radius, pts[i] + n1 * radius, pts[i + 1] + n1 * radius, pts[i + 1] + n0 * radius, n0, n1);
            }
        }
        _leadMesh.SurfaceEnd();
    }

    private void Quad(Vector3 p0, Vector3 p1, Vector3 p2, Vector3 p3, Vector3 n0, Vector3 n1)
    {
        _leadMesh.SurfaceSetNormal(n0); _leadMesh.SurfaceAddVertex(p0);
        _leadMesh.SurfaceSetNormal(n1); _leadMesh.SurfaceAddVertex(p1);
        _leadMesh.SurfaceSetNormal(n1); _leadMesh.SurfaceAddVertex(p2);
        _leadMesh.SurfaceSetNormal(n0); _leadMesh.SurfaceAddVertex(p0);
        _leadMesh.SurfaceSetNormal(n1); _leadMesh.SurfaceAddVertex(p2);
        _leadMesh.SurfaceSetNormal(n0); _leadMesh.SurfaceAddVertex(p3);
    }
}
