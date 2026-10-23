using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>A competing paparazzo: wanders the block and shoots any moment worth shooting, which costs the player exclusivity.</summary>
public partial class RivalPap : CharacterBody3D
{
    /// <summary>(celeb id, moment serial) pairs a rival has photographed.</summary>
    public static readonly HashSet<(string, int)> ShotMoments = new();

    [Export] public float Speed = 1.6f;
    [Export] public float SightRange = 16f;
    [Export] public float ShootRange = 9f;
    public Boulevard Street { get; set; } = null!;
    public float Height { get; } = 1.75f;

    private Vector3 _goal;
    private Celeb? _target;
    private double _aimTimer;
    private double _cooldownUntil;
    private double _scanTimer;
    private OmniLight3D _flash = null!;
    private Label3D _say = null!;
    private double _sayUntil;
    private AnimationPlayer? _anim;
    private string _playing = "";
    private Walker _walker = null!;
    private AudioStreamPlayer3D _click = null!;
    private Face? _face;

    public override void _Ready()
    {
        Name = "rival_vic";
        CollisionLayer = 2; CollisionMask = 1 | 2;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.32f, Height = Height - 0.2f }, Position = new Vector3(0, (Height - 0.2f) / 2, 0) });
        var name = Kit.First("rival_vic", "rival_pap");
        var model = name is not null ? Kit.Instance(name, Vector3.One, character: true) : StandIn.Character(Height, "khaki", "skin_tan", "dark_metal");
        AddChild(model);
        _anim = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        Kit.AttachToBone(model, "camera_hold", Kit.Exists("camera_telephoto") ? "camera_telephoto" : "camera_dslr");
        _face = Face.Find(model);
        _flash = new OmniLight3D { LightEnergy = 0, OmniRange = 8, Position = new Vector3(0, Height * 0.9f, -0.4f), LightColor = new Color(1, 0.97f, 0.9f) };
        AddChild(_flash);
        _say = DevLabels.Make("", Height + 0.45f, new Color("#ffd166"), 48);
        AddChild(_say);
        AddChild(DevLabels.Make("Vic", Height + 0.1f, new Color("#cccccc"), 40));
        _click = new AudioStreamPlayer3D { Stream = Flash.Audio.Sfx.Shutter, UnitSize = 6, MaxDistance = 40, Position = new Vector3(0, 1.5f, 0), Bus = "Effects" };
        AddChild(_click);
        _walker = new Walker(this, 0.32f, Speed * 1.6f, priority: 0.8f);
        PickGoal();
        AddToGroup(Traffic.WalkersGroup);
    }

    private void PickGoal()
    {
        var ids = Street.Waypoints.Keys.ToList();
        _goal = Street.Waypoints[ids[(int)(GD.Randi() % (uint)ids.Count)]];
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("RivalPap.tick");
        var dt = (float)delta;
        var now = Time.GetTicksMsec() / 1000.0;
        var velocity = Velocity;
        velocity.Y = IsOnFloor() ? 0 : velocity.Y - 9.8f * dt;
        _flash.LightEnergy = Mathf.MoveToward((float)_flash.LightEnergy, 0, 60 * dt);
        if (now > _sayUntil) _say.Text = "";

        _scanTimer -= delta;
        if (_target is null && now > _cooldownUntil && _scanTimer <= 0)
        {
            _scanTimer = 0.4;
            foreach (var c in Celeb.All)
            {
                if (c.InCar || c.Current is null || c.Current.Value < 0.4 || ShotMoments.Contains((c.Def.Id, c.Current.Serial))) continue;
                if (GlobalPosition.DistanceTo(c.GlobalPosition) > SightRange) continue;
                if (!Los.Clear(this, GlobalPosition + Vector3.Up * 1.6f, c.EyePos, this, c)) continue;
                _target = c; _aimTimer = 0; break;
            }
        }

        var moving = false;
        if (_target is not null)
        {
            var t = _target;
            var dist = GlobalPosition.DistanceTo(t.GlobalPosition);
            if (t.Current is null || ShotMoments.Contains((t.Def.Id, t.Current.Serial))) _target = null;
            else if (dist > ShootRange)
            {
                var v = _walker.Step(t.GlobalPosition, Speed * 1.5f);
                velocity.X = v.X; velocity.Z = v.Z; moving = true;
                FaceToward(t.GlobalPosition, dt, 10);
            }
            else
            {
                velocity.X = 0; velocity.Z = 0;
                _walker.Stop();
                FaceToward(t.GlobalPosition, dt, 8);
                _aimTimer += delta;
                if (_aimTimer > 0.8)
                {
                    ShotMoments.Add((t.Def.Id, t.Current.Serial));
                    _flash.LightEnergy = 10;
                    _click.Play();
                    _say.Text = "click!"; _sayUntil = now + 1.5;
                    _cooldownUntil = now + 6;
                    _target = null;
                    PickGoal();
                }
            }
        }
        else
        {
            var to = _goal - GlobalPosition; to.Y = 0;
            if (to.Length() < 0.6f || _walker.Finished) { _walker.Stop(); PickGoal(); }
            else
            {
                var v = _walker.Step(_goal, Speed);
                velocity.X = v.X; velocity.Z = v.Z; moving = true;
                if (v.LengthSquared() > 0.01f) FaceToward(GlobalPosition + v, dt, 10);
            }
        }
        if (_face is not null)
        {
            // a smug grin after a shot he got first
            _face.Set(now < _sayUntil ? "smug" : "neutral");
            _face.Target = _target?.EyePos;
            _face.Update(dt);
        }
        Velocity = velocity;
        MoveAndSlide();
        if (moving) _playing = Anim.Move(_anim, new Vector2(velocity.X, velocity.Z).Length(), _playing);
        else Play(_target is not null ? "aim_camera" : "idle");
    }

    private void FaceToward(Vector3 target, float dt, float rate)
    {
        var d = target - GlobalPosition; d.Y = 0;
        if (d.LengthSquared() < 0.0001f) return;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, Mathf.Atan2(-d.X, -d.Z), 1 - Mathf.Exp(-rate * dt)), 0);
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing);
}
