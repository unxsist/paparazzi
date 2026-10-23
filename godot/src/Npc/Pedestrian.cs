using Flash.App;
using Flash.Sim.Content;
using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>
/// A passer-by. Wanders its sidewalk, sometimes crosses at the crosswalk on the walk signal,
/// jogs, walks a dog, works a cart, or flocks to a celebrity with a phone up. Bystanders are
/// cover from bodyguards and obstacles in a chase; their phone pictures cost a little exclusivity.
/// </summary>
public partial class Pedestrian : CharacterBody3D
{
    /// <summary>(celeb id, moment serial) -> how many phones shot it.</summary>
    public static readonly Dictionary<(string, int), int> PhoneShots = new();

    public CrowdDef Def { get; set; } = null!;
    public Boulevard Street { get; set; } = null!;
    public Signals Signals { get; set; } = null!;
    public int Side { get; set; } = -1;
    public float Height => (float)Def.Height;
    public RandomNumberGenerator Rng { get; set; } = new();

    private enum State { Walk, Pause, ToCrossing, WaitCrossing, Crossing, Flock, Work }
    private State _state = State.Walk;
    private Vector3 _goal;
    private double _timer;
    private double _scan;
    private double _stuck;
    private Celeb? _celeb;
    private (string, int)? _shotOf;
    private AnimationPlayer? _anim;
    private string _playing = "";
    private Dog? _dog;
    private Face? _face;
    private Walker _walker = null!;
    private SpotLight3D? _phoneFlash;
    private double _flashIn = 1;
    private List<GeometryInstance3D> _meshes = new();
    private double _shadowIn;
    private bool _shadows = true;

    public override void _Ready()
    {
        AddToGroup(Traffic.WalkersGroup);
        // Bystanders block Lou and lines of sight, but not celebrities or each other (avoidance keeps them apart).
        CollisionLayer = Walker.Bystanders; CollisionMask = 1;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.3f, Height = Height - 0.2f }, Position = new Vector3(0, (Height - 0.2f) / 2, 0) });
        var model = Def.Models.Count > 0 ? Kit.First(Def.Models[(int)(Rng.Randi() % (uint)Def.Models.Count)], Def.Models[0]) : null;
        var node = model is not null ? Kit.Instance(model, Vector3.One, character: true) : StandIn.Character(Height, Def.Body, "skin_tan", Def.Hat);
        AddChild(node);
        _anim = node.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();

        _face = Face.Find(node);
        _meshes = node.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().ToList();
        _walker = new Walker(this, 0.3f, (float)Def.Speed * 1.5f, priority: 0.4f);
        if (Def.Behaviour == "dogwalk")
        {
            _dog = new Dog { Name = "Dog", Keeper = this, Rng = Rng };
            AddChild(_dog);
        }
        switch (Def.Behaviour)
        {
            case "vendor" or "hustler": _state = State.Work; break;
            case "jog": _goal = new Vector3(Rng.Randf() < 0.5f ? Boulevard.MinX + 2 : Boulevard.MaxX - 2, 0.15f, GlobalPosition.Z); break;
            default: PickGoal(); break;
        }
        _scan = Rng.RandfRange(0, 0.5f);
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Pedestrian.tick");
        // a shadow only near Lou: forty people in every shadow split are hundreds of draws
        _shadowIn -= delta;
        if (_shadowIn <= 0 && Flash.Player.Player.Instance is { } player)
        {
            _shadowIn = 0.5;
            var near = GlobalPosition.DistanceSquaredTo(player.GlobalPosition) < 32 * 32;
            if (near != _shadows)
            {
                _shadows = near;
                foreach (var g in _meshes) g.CastShadow = near ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
            }
        }
        var dt = (float)delta;
        var v = Velocity;
        v.Y = IsOnFloor() ? 0 : v.Y - 9.8f * dt;
        var speed = (float)Def.Speed;
        var moving = false;
        if (_face is not null)
        {
            // the celebrity they crowd, or Lou when he walks right past
            var lou = Flash.Player.Player.Instance;
            _face.Target = _celeb is not null && IsInstanceValid(_celeb) ? _celeb.EyePos
                : lou is not null && lou.GlobalPosition.DistanceTo(GlobalPosition) < 3 ? lou.Head.GlobalPosition : null;
            _face.Update(dt);
        }

        _scan -= delta;
        if (_scan <= 0) { _scan = 0.5; Scan(); }

        switch (_state)
        {
            case State.Work:
                v.X = 0; v.Z = 0;
                FaceToward(GlobalPosition + new Vector3(0, 0, -Side), dt, 4);
                Play(Def.Behaviour == "vendor" ? "vend" : (Time.GetTicksMsec() / 4000 % 3 == 0 ? "point" : "idle"));
                break;
            case State.Pause:
                v.X = 0; v.Z = 0;
                _walker.Stop();
                _timer -= delta;
                Play(Def.Behaviour is "cop" or "dogwalk" ? "idle" : _timer % 9 < 3 ? "phone" : "idle_bored");
                if (_timer <= 0) PickGoal();
                break;
            case State.WaitCrossing:
                v.X = 0; v.Z = 0;
                _walker.Stop();
                FaceToward(GlobalPosition + new Vector3(0, 0, -Side), dt, 6);
                Play("idle");
                if (Signals.PedestriansMayStart)
                {
                    _state = State.Crossing;
                    _goal = new Vector3(GlobalPosition.X + Rng.RandfRange(-0.6f, 0.6f), 0.15f, -Side * (Boulevard.Kerb + 0.8f));
                }
                break;
            case State.Flock when _celeb is not null:
                var c = _celeb;
                var away = GlobalPosition - c.GlobalPosition; away.Y = 0;
                if (away.Length() > 9 || !IsInstanceValid(c) || c.InCar) { _celeb = null; PickGoal(); break; }
                var want = c.GlobalPosition + (away.LengthSquared() < 0.01f ? Vector3.Back : away.Normalized()) * 2.8f;
                want.Z = Mathf.Clamp(want.Z, -(Boulevard.Frontage - 0.6f), Boulevard.Frontage - 0.6f);
                if (Mathf.Abs(want.Z) < Boulevard.Kerb + 0.5f) want.Z = Mathf.Sign(want.Z) * (Boulevard.Kerb + 0.5f);
                var to = want - GlobalPosition; to.Y = 0;
                if (to.Length() > 0.6f && !_walker.Finished) { var d = _walker.Step(want, speed * 1.3f); v.X = d.X; v.Z = d.Z; moving = true; }
                else { v.X = 0; v.Z = 0; _walker.Stop(); }
                FaceToward(c.GlobalPosition, dt, 8);
                if (!moving)
                {
                    Play(Def.Reaction == "cheer" ? "cheer" : "phone_photo");
                    _face?.Set(Def.Reaction == "cheer" ? "cheer" : "smile");
                    if (Def.Reaction == "flock") PhoneFlash(delta);
                    if (Def.Reaction == "flock" && c.Current is { } m && _shotOf != (c.Def.Id, m.Serial))
                    {
                        _shotOf = (c.Def.Id, m.Serial);
                        PhoneShots[(c.Def.Id, m.Serial)] = PhoneShots.GetValueOrDefault((c.Def.Id, m.Serial)) + 1;
                    }
                }
                _timer -= delta;
                if (_timer <= 0) { _celeb = null; _face?.Set("neutral"); PickGoal(); }
                break;
            default:
                var dir = _goal - GlobalPosition; dir.Y = 0;
                if (dir.Length() < 0.6f || _walker.Finished) { _walker.Stop(); Arrive(); break; }
                var s = Def.Behaviour == "jog" ? speed : speed * (_state == State.Crossing ? 1.25f : 1f);
                var n = _walker.Step(_goal, s);
                v.X = n.X; v.Z = n.Z; moving = true;
                if (n.LengthSquared() > 0.01f) FaceToward(GlobalPosition + n, dt, 9);
                break;
        }
        Velocity = v;
        MoveAndSlide();
        if (moving)
        {
            var real = new Vector2(GetRealVelocity().X, GetRealVelocity().Z).Length();
            _stuck = real < 0.25f ? _stuck + delta : 0;
            if (_stuck > 1.5 && _state is State.Walk or State.ToCrossing) { _stuck = 0; PickGoal(); }
            _playing = Anim.Move(_anim, new Vector2(Velocity.X, Velocity.Z).Length(), _playing, Def.Behaviour == "dogwalk" ? "walk_dog" : "walk");
        }
    }

    /// <summary>Tourists' phone flashes pop every few seconds while they shoot a celebrity.</summary>
    private void PhoneFlash(double delta)
    {
        _flashIn -= delta;
        if (_phoneFlash is not null) _phoneFlash.LightEnergy = Mathf.MoveToward(_phoneFlash.LightEnergy, 0, (float)delta * 90);
        if (_flashIn > 0) return;
        _flashIn = Rng.RandfRange(1.5f, 5f);
        if (_phoneFlash is null)
        {
            // A spot from the phone, pointing away from the photographer: an omni light here blew out
            // their own face and sunglasses into glowing white eyes.
            _phoneFlash = new SpotLight3D { Position = new Vector3(0.1f, Height * 0.82f, -0.55f), SpotRange = 6f, SpotAngle = 38f, SpotAttenuation = 1.2f, LightColor = new Color(0.95f, 0.97f, 1f), ShadowEnabled = false, LightVolumetricFogEnergy = 0 };
            AddChild(_phoneFlash);
        }
        _phoneFlash.LightEnergy = 6;
    }

    private void Arrive()
    {
        switch (_state)
        {
            case State.ToCrossing: _state = State.WaitCrossing; break;
            case State.Crossing: Side = -Side; PickGoal(); break;
            default:
                if (Def.Behaviour == "jog")
                {
                    _goal = new Vector3(_goal.X < 0 ? Boulevard.MaxX - 2 : Boulevard.MinX + 2, 0.15f, Side * Rng.RandfRange(Boulevard.Kerb + 1.2f, Boulevard.Frontage - 1));
                    break;
                }
                _state = State.Pause;
                _timer = Rng.RandfRange(2, 9);
                break;
        }
    }

    private void PickGoal()
    {
        if (Def.Behaviour is "vendor" or "hustler") { _state = State.Work; return; }
        // Mostly stay near Lou so the street around him is alive; now and then cross the road.
        if (Def.Behaviour != "jog" && Rng.Randf() < 0.18f)
        {
            _state = State.ToCrossing;
            _goal = new Vector3(Boulevard.CrosswalkX + Rng.RandfRange(-1.8f, 1.8f), 0.15f, Side * (Boulevard.Kerb + 0.7f));
            return;
        }
        _state = State.Walk;
        var lou = Flash.Player.Player.Instance?.GlobalPosition.X ?? 0;
        var x = Mathf.Clamp(lou + Rng.RandfRange(-34, 34), Boulevard.MinX + 3, Boulevard.MaxX - 3);
        _goal = new Vector3(x, 0.15f, Side * Rng.RandfRange(Boulevard.Kerb + 1.3f, Boulevard.Frontage - 0.8f));
    }

    private void Scan()
    {
        if (Def.Reaction == "ignore" || _state is State.Crossing or State.WaitCrossing or State.Work or State.Flock) return;
        foreach (var c in Celeb.All)
        {
            if (c.InCar || Mathf.Sign(c.GlobalPosition.Z) != Side) continue;
            if (GlobalPosition.DistanceTo(c.GlobalPosition) > 11) continue;
            if (!Los.Clear(this, GlobalPosition + Vector3.Up * 1.6f, c.EyePos, this, c)) continue;
            _celeb = c; _state = State.Flock; _timer = Rng.RandfRange(6, 15);
            return;
        }
    }

    private void FaceToward(Vector3 target, float dt, float rate)
    {
        var d = target - GlobalPosition; d.Y = 0;
        if (d.LengthSquared() < 0.0001f) return;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, Mathf.Atan2(-d.X, -d.Z), 1 - Mathf.Exp(-rate * dt)), 0);
    }

    private void Play(string name) => _playing = Anim.Play(_anim, name, _playing);
}
