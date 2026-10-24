using Godot;

namespace Flash.World;

/// <summary>
/// Moving traffic: three lanes each way (right-hand traffic: the south half drives east, +X; the
/// north half west). Cars keep their distance, stop at the crosswalk on red and for anyone in
/// their lane, and wrap around at the ends of the slice with a fresh model.
/// </summary>
public partial class Traffic : Node3D
{
    public Boulevard Street { get; set; } = null!;
    public Signals Signals { get; set; } = null!;
    public const float Wrap = 72f;
    /// <summary>False when the county's traffic drives the street (CountyTraffic): this one then has no cars of its own.</summary>
    public bool Cars { get; init; } = true;
    /// <summary>Where a celebrity's car leaving the street is out of sight: the slice's end, or with the county round it the street's far end.</summary>
    public float LeaveAt => Cars ? Wrap : 190f;
    public const string WalkersGroup = "walkers";

    private sealed class Car
    {
        public Node3D Node = null!;
        public AnimatableBody3D Body = null!;
        public int Dir, Lane;
        public float X, Speed, Cruise, Length;
        public readonly List<Node3D> Wheels = new();
        public float Progress => Dir * X;
        public float Front => Progress + Length / 2;
        public float Back => Progress - Length / 2;
    }

    private static readonly (string Model, Vector3 Size, string Colour, float Weight, bool Outer)[] Models =
    {
        ("car_taxi", Kit.Vehicles["car_taxi"], "mustard", 3, false), ("car_sedan", Kit.Vehicles["car_sedan"], "sky", 3, false),
        ("car_suv", Kit.Vehicles["car_suv"], "dark_metal", 2, false), ("car_convertible", Kit.Vehicles["car_convertible"], "mint", 1.5f, false),
        ("car_limo", Kit.Vehicles["car_limo"], "suit_black", 0.5f, false), ("van_delivery", Kit.Vehicles["van_delivery"], "white", 1, true),
        ("bus_tour", Kit.Vehicles["bus_tour"], "red", 0.6f, true),
    };

    private readonly List<Car> _cars = new();
    private readonly RandomNumberGenerator _rng = new() { Seed = 4242 };

    public override void _Ready()
    {
        if (!Cars) return;
        foreach (var dir in new[] { 1, -1 })
            for (var lane = 0; lane < Boulevard.LaneZ.Length; lane++)
            {
                var x = -Wrap + _rng.RandfRange(0, 20);
                var n = 2 + (int)(_rng.Randi() % 2);
                for (var i = 0; i < n; i++)
                {
                    var car = Spawn(dir, lane, dir * x);
                    x += car.Length + _rng.RandfRange(18, 40);
                }
            }
    }

    private Car Spawn(int dir, int lane, float x)
    {
        var pick = PickModel(lane);
        var node = Kit.Instance(pick.Model, pick.Size, pick.Colour);
        AddChild(node);
        var body = new AnimatableBody3D { CollisionLayer = 1, CollisionMask = 0, SyncToPhysics = false };
        body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = pick.Size }, Position = new Vector3(0, pick.Size.Y / 2, 0) });
        AddChild(body);
        var car = new Car
        {
            Node = node, Body = body, Dir = dir, Lane = lane, X = x, Length = pick.Size.Z,
            Cruise = _rng.RandfRange(8.5f, 12f) - lane * 0.8f - (pick.Outer ? 2 : 0),
        };
        car.Speed = car.Cruise;
        foreach (var w in new[] { "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr", "wheel_rl2", "wheel_rr2" })
            if (node.FindChild(w, true, false) is Node3D wn) car.Wheels.Add(wn);
        _cars.Add(car);
        Place(car);
        return car;
    }

    private (string Model, Vector3 Size, string Colour, float Weight, bool Outer) PickModel(int lane)
    {
        var options = Models.Where(m => !m.Outer || lane == Boulevard.LaneZ.Length - 1).ToList();
        var total = options.Sum(m => m.Weight);
        var r = _rng.RandfRange(0, total);
        foreach (var m in options) { r -= m.Weight; if (r <= 0) return m; }
        return options[0];
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Traffic.tick");
        var dt = (float)delta;
        var walkers = GetTree().GetNodesInGroup(WalkersGroup).OfType<Node3D>().ToList();
        var respawn = new List<Car>();
        foreach (var lane in _cars.GroupBy(c => (c.Dir, c.Lane)).ToList())
        {
            var ordered = lane.OrderBy(c => c.Progress).ToList();
            for (var i = 0; i < ordered.Count; i++)
            {
                var car = ordered[i];
                var target = car.Cruise;
                // The car ahead (the first one in the lane follows the last one, across the wrap).
                var leader = i + 1 < ordered.Count ? ordered[i + 1] : null;
                if (leader is not null)
                {
                    var gap = leader.Back - car.Front;
                    target = Mathf.Min(target, Mathf.Max(0, (gap - 2.5f) * 0.9f));
                }
                // The crosswalk: the stop line sits 1.5 m before the zebra.
                var stopLine = -(Boulevard.CrosswalkHalf + 1.5f) + Boulevard.CrosswalkX * car.Dir;
                var toStop = stopLine - car.Front;
                var mustStop = !Signals.CarsGreen && !(Signals.CarsAmber && toStop < 6);
                if (mustStop && toStop > -0.5f && toStop < 45) target = Mathf.Min(target, Mathf.Max(0, toStop * 0.8f));
                // Anyone standing in the lane ahead.
                var laneZ = car.Dir * Boulevard.LaneZ[car.Lane];
                foreach (var w in walkers)
                {
                    var p = w.GlobalPosition;
                    if (Mathf.Abs(p.Z - laneZ) > 1.6f) continue;
                    var ahead = car.Dir * p.X - car.Front;
                    if (ahead > -0.5f && ahead < 14) target = Mathf.Min(target, Mathf.Max(0, (ahead - 2.0f) * 0.9f));
                }
                var accel = target > car.Speed ? 2.8f : 9f;
                car.Speed = Mathf.MoveToward(car.Speed, target, accel * dt);
                car.X += car.Dir * car.Speed * dt;
                if (car.Progress > Wrap)
                {
                    // Re-enter at the far end only when the lane is clear there.
                    var lastBack = ordered.Where(c => c != car).Select(c => c.Back).DefaultIfEmpty(float.MaxValue).Min();
                    if (lastBack > -Wrap + car.Length + 6) { respawn.Add(car); continue; }
                }
                foreach (var w in car.Wheels) w.RotateObjectLocal(Vector3.Right, -car.Speed * dt / 0.34f);
                Place(car);
            }
        }
        foreach (var car in respawn) Respawn(car);
    }

    /// <summary>Metres from <paramref name="frontProgress"/> to the back of the nearest traffic car ahead in a lane.</summary>
    public float GapAhead(int dir, int lane, float frontProgress)
    {
        if (!Cars) return CountyTraffic.Instance?.GapAheadOnStreet(dir, dir * frontProgress) ?? float.MaxValue;
        var gap = float.MaxValue;
        foreach (var c in _cars)
            if (c.Dir == dir && c.Lane == lane && c.Back > frontProgress) gap = Mathf.Min(gap, c.Back - frontProgress);
        return gap;
    }

    private void Respawn(Car car)
    {
        car.Node.QueueFree(); car.Body.QueueFree();
        _cars.Remove(car);
        Spawn(car.Dir, car.Lane, -car.Dir * Wrap);
    }

    private static void Place(Car car)
    {
        var yaw = car.Dir > 0 ? -Mathf.Pi / 2 : Mathf.Pi / 2;
        var t = new Transform3D(new Basis(Vector3.Up, yaw), new Vector3(car.X, 0, car.Dir * Boulevard.LaneZ[car.Lane]));
        car.Node.GlobalTransform = t;
        car.Body.GlobalTransform = t;
    }
}
