using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>
/// A celebrity's own car. It comes down the outer lane, pulls into the kerb beside a pick-up or
/// drop-off point, waits, and leaves. Traffic brakes for it; it brakes for traffic.
/// </summary>
public partial class CelebCar : Node3D
{
    public enum State { Away, Approach, Stopped, Leave }

    public string Model { get; set; } = "car_sedan";
    public Traffic Traffic { get; set; } = null!;
    public State Current { get; private set; } = State.Away;
    public bool Stopped => Current == State.Stopped;
    /// <summary>Where a passenger gets in or out: the kerb beside the rear door.</summary>
    public Vector3 Door => new(_x - _dir * 0.6f, 0.15f, _side * (Boulevard.Kerb + 0.75f));

    private Node3D _model = null!;
    private AnimatableBody3D _body = null!;
    private readonly List<Node3D> _wheels = new();
    private float _x, _z, _speed, _targetX, _length = 4.8f;
    private int _side = -1, _dir = -1;

    public override void _Ready()
    {
        var size = Kit.Vehicles.GetValueOrDefault(Model, new Vector3(2, 1.5f, 4.8f));
        _model = Kit.Instance(Model, size, "suit_black");
        AddChild(_model);
        _length = size.Z;
        _body = new AnimatableBody3D { CollisionLayer = 1, CollisionMask = 0, SyncToPhysics = false };
        _body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(2, 1.5f, _length) }, Position = new Vector3(0, 0.75f, 0) });
        AddChild(_body);
        foreach (var w in new[] { "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr", "wheel_rl2", "wheel_rr2" })
            if (_model.FindChild(w, true, false) is Node3D wn) _wheels.Add(wn);
        Hide(true);
    }

    /// <summary>Drive in and stop at the kerb beside <paramref name="at"/>.</summary>
    public void Approach(Vector3 at)
    {
        _side = at.Z < 0 ? -1 : 1;
        _dir = _side < 0 ? -1 : 1; // the north half drives west, the south half east
        _targetX = Mathf.Clamp(at.X, Boulevard.MinX + 6, Boulevard.MaxX - 6);
        _x = _targetX - _dir * 55;
        _z = _side * Boulevard.LaneZ[^1];
        _speed = 9;
        Current = State.Approach;
        Hide(false);
        Place();
        ResetPhysicsInterpolation();   // it appears 55 m up the road, not streaking there from where it was hidden
    }

    public void Leave() { if (Current == State.Stopped) Current = State.Leave; }

    private void Hide(bool hidden)
    {
        Visible = !hidden;
        _body.CollisionLayer = hidden ? 0u : 1u;
        if (hidden) RemoveFromGroup(Traffic.WalkersGroup); else AddToGroup(Traffic.WalkersGroup);
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CelebCar.tick");
        if (Current == State.Away) return;
        var dt = (float)delta;
        var lane = _side * Boulevard.LaneZ[^1];
        var kerb = _side * Boulevard.ParkingZ;
        var target = 10f;
        if (Current == State.Approach)
        {
            var remaining = _dir * (_targetX - _x);
            target = Mathf.Clamp(remaining * 0.55f, 0, 10);
            _z = remaining < 16 ? Mathf.MoveToward(_z, kerb, 1.4f * dt) : lane;
            if (remaining < 0.4f && _speed < 0.4f) { Current = State.Stopped; _speed = 0; }
        }
        else if (Current == State.Leave)
        {
            _z = Mathf.MoveToward(_z, lane, 1.2f * dt);
            if (_dir * _x > Traffic.LeaveAt) { Current = State.Away; Hide(true); return; }
        }
        else target = 0;
        // Do not drive into the car ahead while in the lane.
        if (Mathf.Abs(_z - lane) < 1.2f)
        {
            var gap = Traffic.GapAhead(_dir, Boulevard.LaneZ.Length - 1, _dir * _x + _length / 2);
            target = Mathf.Min(target, Mathf.Max(0, (gap - 3) * 0.9f));
        }
        _speed = Mathf.MoveToward(_speed, target, (target > _speed ? 3f : 8f) * dt);
        _x += _dir * _speed * dt;
        foreach (var w in _wheels) w.RotateObjectLocal(Vector3.Right, -_speed * dt / 0.34f);
        Place();
    }

    private void Place() => GlobalTransform = new Transform3D(new Basis(Vector3.Up, _dir > 0 ? -Mathf.Pi / 2 : Mathf.Pi / 2), new Vector3(_x, 0, _z));
}
