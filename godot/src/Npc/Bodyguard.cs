using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>Follows a celebrity; steps between them and a raised camera; joins their companion moments.</summary>
public partial class Bodyguard : CharacterBody3D
{
    [Export] public float Speed = 2.2f;
    public Celeb Principal { get; set; } = null!;
    public float Height { get; private set; } = 1.95f;
    public Vector3 Facing => -GlobalTransform.Basis.Z;

    private double _aimSeen;
    private double _blockUntil;
    private double _momentUntil;
    private Celeb? _momentWith;
    private AnimationPlayer? _anim;
    private string _playing = "";
    private Walker _walker = null!;
    private Face? _face;

    public override void _Ready()
    {
        Name = $"{Principal.Def.Id}_guard";
        CollisionLayer = 2; CollisionMask = 1 | 2;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.38f, Height = Height - 0.2f }, Position = new Vector3(0, (Height - 0.2f) / 2, 0) });
        var model = Kit.Exists("bodyguard") ? Kit.Instance("bodyguard", Vector3.One, character: true) : StandIn.Character(Height, "suit_black", "skin_tan");
        AddChild(model);
        _anim = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _face = Face.Find(model);
        Principal.Guard = this;
        _walker = new Walker(this, 0.38f, Speed * 1.8f, priority: 0.9f);
        AddToGroup(Traffic.WalkersGroup);
    }

    /// <summary>The guard rides along: out of the world with the principal, back beside them on arrival.</summary>
    public void SetInCar(bool inside, Vector3 at)
    {
        Visible = !inside;
        CollisionLayer = inside ? 0u : 2u;
        if (inside) return;
        GlobalPosition = at + new Vector3(1.0f, 0, at.Z < 0 ? -0.8f : 0.8f);
        ResetPhysicsInterpolation();
    }

    /// <summary>Beside the principal at once (a mission put them somewhere).</summary>
    public void Beside(Celeb principal)
    {
        GlobalPosition = principal.GlobalPosition - principal.Facing * 1.3f + principal.GlobalTransform.Basis.X * 0.6f;
        Velocity = Vector3.Zero;
        ResetPhysicsInterpolation();
    }

    public void JoinMoment(Celeb with, double seconds)
    {
        _momentWith = with;
        _momentUntil = Time.GetTicksMsec() / 1000.0 + seconds;
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Bodyguard.tick");
        var dt = (float)delta;
        if (!Visible) return;
        var now = Time.GetTicksMsec() / 1000.0;
        var player = Flash.Player.Player.Instance;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 9.8f * dt;
        if (Principal.Staged)
        {
            // out in the county with them: no falling where the ground has no collision yet, level with the principal
            velocity.Y = 0;
            GlobalPosition = GlobalPosition with { Y = Mathf.Lerp(GlobalPosition.Y, Principal.GlobalPosition.Y, 1 - Mathf.Exp(-10 * dt)) };
        }

        Vector3 goal; Vector3 face; float arrive = 0.5f;
        if (now < _momentUntil && _momentWith is not null)
        {
            goal = _momentWith.GlobalPosition + _momentWith.Facing * 0.7f;
            face = _momentWith.GlobalPosition; arrive = 0.2f;
        }
        else
        {
            var threat = player is { Aiming: true } && player.GlobalPosition.DistanceTo(Principal.GlobalPosition) < 12
                && Los.Clear(this, player.Head.GlobalPosition, Principal.EyePos, player, Principal);
            if (threat) { _aimSeen += delta; if (_aimSeen > 0.8) _blockUntil = now + 3; } else _aimSeen = 0;
            if (now < _blockUntil && player is not null)
            {
                var toPlayer = (player.GlobalPosition - Principal.GlobalPosition); toPlayer.Y = 0;
                goal = Principal.GlobalPosition + toPlayer.Normalized() * Mathf.Min(1.6f, toPlayer.Length() * 0.5f);
                face = player.GlobalPosition; arrive = 0.25f;
            }
            else
            {
                var right = Principal.GlobalTransform.Basis.X;
                goal = Principal.GlobalPosition - Principal.Facing * 1.3f + right * 0.6f;
                face = Principal.GlobalPosition + Principal.Facing * 3;
            }
        }
        if (_face is not null)
        {
            // a glare at Lou while blocking him
            var blocking = now < _blockUntil && player is not null;
            _face.Set(blocking ? "anger" : "neutral");
            _face.Target = blocking ? player!.Head.GlobalPosition : null;
            _face.Update(dt);
        }
        var to = goal - GlobalPosition; to.Y = 0;
        var moving = to.Length() > arrive;
        if (moving)
        {
            var speed = to.Length() > 3 ? Speed * 1.6f : Speed;
            var v = to.Length() < 1.5f ? to.Normalized() * speed : _walker.Step(goal, speed);
            velocity.X = v.X; velocity.Z = v.Z;
            if (v.LengthSquared() > 0.01f) FaceToward(GlobalPosition + v, dt, 10);
        }
        else { velocity.X = 0; velocity.Z = 0; _walker.Stop(); FaceToward(face, dt, 6); }
        Velocity = velocity;
        MoveAndSlide();
        if (moving) _playing = Anim.Move(_anim, new Vector2(velocity.X, velocity.Z).Length(), _playing);
        else Play("idle");
    }

    private void FaceToward(Vector3 target, float dt, float rate)
    {
        var d = target - GlobalPosition; d.Y = 0;
        if (d.LengthSquared() < 0.0001f) return;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, Mathf.Atan2(-d.X, -d.Z), 1 - Mathf.Exp(-rate * dt)), 0);
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing);
}
