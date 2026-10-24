using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// Cars all over the county, around Lou: they drive the road network (Sim.World.RoadGraph) in
/// their lanes on the right, follow the car ahead, slow for bends, take turns through junctions one
/// at a time, stop for people in the road and for the street's red light, and pick a way at every
/// junction. They come and go out of sight (spawned beyond the view, gone past 115 m), so nothing
/// pops in front of you. Drawn as one MultiMesh per model (KitBatch): forty cars are a few dozen
/// draws. The ones near Lou are solid.
/// </summary>
public partial class CountyTraffic : Node3D
{
    public static CountyTraffic? Instance { get; private set; }
    public County County { get; set; } = null!;
    public Signals? Signals { get; set; }

    public const int MaxCars = 64;
    /// <summary>Where cars appear (out of sight) and go again, from Lou: close enough that a street in view has its traffic.</summary>
    private const float SpawnMin = 45, SpawnMax = 95, Gone = 115;
    private const int Bodies = 14;

    private static readonly (string Model, Vector3 Size, float Weight)[] Models =
    {
        ("car_sedan", Kit.Vehicles["car_sedan"], 4), ("car_taxi", Kit.Vehicles["car_taxi"], 2.2f), ("car_suv", Kit.Vehicles["car_suv"], 3),
        ("car_convertible", Kit.Vehicles["car_convertible"], 1.4f), ("van_delivery", Kit.Vehicles["van_delivery"], 1.2f), ("car_limo", Kit.Vehicles["car_limo"], 0.3f),
        ("bus_tour", Kit.Vehicles["bus_tour"], 0.25f),
        // the city's own: a route bus (the avenues and the boulevard) and a taco truck
        ("bus_city", Kit.Vehicles["bus_city"], 0.45f), ("truck_tacos", Kit.Vehicles["truck_tacos"], 0.35f),
    };

    private sealed class Car
    {
        public int Model;
        public RoadGraph.Edge Edge = null!;
        public bool Forward;
        public int Lane;
        public double S;
        public float Speed, Cruise, Length;
        public RoadGraph.Edge? Next;
        public bool NextForward;
        public int NextLane;
        // through a junction: a curve from the end of one lane to the start of the next
        public bool Turning;
        public Vector3 P0, P1, P2;
        public float T, TurnLength;
        public int Node = -1;
        public Transform3D Xf;
        /// <summary>Seconds waiting at a junction's entry, and stopped at all.</summary>
        public float Waited, Stuck;
        /// <summary>Metres travelled along the current lane (or, turning, past its end).</summary>
        public double Progress => Turning ? Edge.Length + T * TurnLength : Forward ? S : Edge.Length - S;
        public double Remaining => Forward ? Edge.Length - S : S;
    }

    private readonly List<Car> _cars = new();
    private readonly RandomNumberGenerator _rng = new() { Seed = 7311 };
    private readonly List<(MultiMeshInstance3D Inst, MultiMeshInstance3D? Shadow, int Model)> _draw = new();
    /// <summary>The models that exist (a missing one would drive about unseen).</summary>
    private readonly bool[] _available = new bool[Models.Length];
    private MultiMeshInstance3D _heads = null!, _tails = null!;
    private readonly AnimatableBody3D[] _bodies = new AnimatableBody3D[Bodies];
    private readonly int[] _bodyModel = Enumerable.Repeat(-1, Bodies).ToArray();
    private readonly Dictionary<int, Car> _junction = new();
    private List<(RoadGraph.Edge Edge, double S, Vector2 At, float Weight)> _slots = new();
    private Dictionary<(int, int), List<int>> _slotGrid = new();
    private RoadGraph? _graph;
    private double _spawnIn;
    private bool _filled;
    private Vector3? _lastHere;

    public override void _Ready()
    {
        Instance = this;
        // moved every frame, not on the physics tick: interpolating it would make it stutter on a fast screen
        // (and a car slot reused far off would streak across the street for a tick)
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        for (var m = 0; m < Models.Length; m++)
        {
            if (KitBatch.Parts(Models[m].Model) is not { } parts) continue;
            _available[m] = true;
            foreach (var part in parts)
            {
                // the bounds fit the cars drawn, every frame (Draw); the shadows come from the one-surface shadow mesh
                MultiMeshInstance3D Batch(string name, Mesh mesh, GeometryInstance3D.ShadowCastingSetting shadow) => new()
                {
                    Name = name, CastShadow = shadow, Visible = false,
                    Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = MaxCars, VisibleInstanceCount = 0 },
                };
                var inst = Batch($"Cars_{Models[m].Model}", part.Mesh, part.Shadow is null ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off);
                AddChild(inst);   // no cutaway: its rim copy would be a snapshot of moving cars
                MultiMeshInstance3D? shadow = null;
                if (part.Shadow is not null) AddChild(shadow = Batch($"Cars_{Models[m].Model}_shadow", part.Shadow, GeometryInstance3D.ShadowCastingSetting.ShadowsOnly));
                _draw.Add((inst, shadow, m));
            }
        }
        // the lights after dark: two glowing quads at each end of every car (the glow does the rest)
        MultiMeshInstance3D Lights(string name, Color colour)
        {
            var mat = new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = colour, CullMode = BaseMaterial3D.CullModeEnum.Disabled };
            var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = new QuadMesh { Size = new Vector2(0.34f, 0.16f), Material = mat }, InstanceCount = MaxCars * 2, VisibleInstanceCount = 0 };
            var inst = new MultiMeshInstance3D { Name = name, Multimesh = mm, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, CustomAabb = new Aabb(new Vector3(-6000, -50, -6000), new Vector3(12000, 700, 12000)) };
            AddChild(inst);
            return inst;
        }
        _heads = Lights("Headlights", new Color(5f, 4.6f, 3.6f));
        _tails = Lights("Taillights", new Color(4f, 0.25f, 0.2f));
        for (var i = 0; i < Bodies; i++)
        {
            var body = new AnimatableBody3D { Name = $"CarBody{i}", CollisionLayer = 0, CollisionMask = 0, SyncToPhysics = false };
            body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = Vector3.One } });
            AddChild(body);
            _bodies[i] = body;
        }
        County.Rebuilt += Reset;
        Reset();
    }

    public override void _ExitTree()
    {
        County.Rebuilt -= Reset;
        if (Instance == this) Instance = null;
    }

    /// <summary>A new county: no cars, and the places they can appear on its roads.</summary>
    private void Reset()
    {
        _cars.Clear();
        _junction.Clear();
        _filled = false;
        _graph = County.Graph;
        _slots = new();
        _slotGrid = new();
        if (_graph is null) return;
        foreach (var e in _graph.Edges)
        {
            // cars per metre of lane, by kind
            // (the avenues and the boulevard busy: they are the city's arteries)
            var weight = e.Road.Kind switch { RoadKind.Freeway => 1f / 38, RoadKind.Boulevard => 1f / 30, RoadKind.Avenue => 1f / 38, RoadKind.Street => 1f / 95, _ => 1f / 260 };
            for (var s = 12.0; s < e.Length - 12; s += 40)
            {
                var p = e.At(s).P;
                var at = County.ToWorld(p);
                var id = _slots.Count;
                _slots.Add((e, s, new Vector2(at.X, at.Z), weight * 40 * e.Lanes * 2));
                var key = ((int)Mathf.Floor(at.X / 128), (int)Mathf.Floor(at.Z / 128));
                if (!_slotGrid.TryGetValue(key, out var list)) _slotGrid[key] = list = new();
                list.Add(id);
            }
        }
    }

    // ---------------------------------------------------------------- the loop

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountyTraffic.frame");
        if (_graph is null || Flash.Player.Player.Instance is not { } lou) return;
        var dt = (float)Math.Min(delta, 0.1);
        var cam = GetViewport().GetCamera3D();
        var here = County.Focus ?? lou.GlobalPosition;
        _spawnIn -= delta;
        // a jump (the game starting at home, a save, a cutscene's end, the map): fill round the new place
        if (_lastHere is { } last && Flat(here - last) > 60) { _filled = false; _spawnIn = 0; }
        _lastHere = here;
        if (_spawnIn <= 0)
        {
            _spawnIn = 0.15;
            using var _ = global::Flash.App.Perf.Time("traffic spawn");
            for (var i = _cars.Count - 1; i >= 0; i--)
            {
                var c = _cars[i];
                var d = Flat(c.Xf.Origin - here);
                // gone when far, or stuck for long somewhere nobody is looking (out of sight by a margin:
                // a car whose middle had just left the view still showed its nose, and vanished)
                var unseen = cam is null || _frustum.Count == 0 || !InView(c.Xf.Origin);
                if (unseen && (d > Gone || c.Stuck > 20 && d > 60)) Remove(c);
            }
            Spawn(here, cam);
        }
        using (global::Flash.App.Perf.Time("traffic drive")) Drive(dt, here);
        using (global::Flash.App.Perf.Time("traffic draw")) Draw();
    }

    private readonly List<Car> _near = new();

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountyTraffic.tick");
        // the cars near Lou are solid (he bumps into them, they do not drive through his bike)
        if (Flash.Player.Player.Instance is not { } lou) return;
        using var _ = global::Flash.App.Perf.Time("traffic bodies");
        _near.Clear();
        _near.AddRange(_cars);
        var at = lou.GlobalPosition;
        _near.Sort((a, b) => Flat(a.Xf.Origin - at).CompareTo(Flat(b.Xf.Origin - at)));
        var near = _near;
        for (var i = 0; i < Bodies; i++)
        {
            var body = _bodies[i];
            if (i < near.Count && Flat(near[i].Xf.Origin - lou.GlobalPosition) < 70)
            {
                if (_bodyModel[i] != near[i].Model)
                {
                    // a new shape only when the body changes to a car of another size
                    _bodyModel[i] = near[i].Model;
                    var size = Models[near[i].Model].Size;
                    var shape = (CollisionShape3D)body.GetChild(0);
                    ((BoxShape3D)shape.Shape).Size = size;
                    shape.Position = new Vector3(0, size.Y / 2, 0);
                }
                body.GlobalTransform = near[i].Xf;
                body.CollisionLayer = 1;
            }
            else body.CollisionLayer = 0;
        }
    }

    private static float Flat(Vector3 v) => new Vector2(v.X, v.Z).Length();

    private void Spawn(Vector3 here, Camera3D? cam)
    {
        if (_cars.Count >= MaxCars) return;
        // the first fill may use the near ring too, out of view; after that only beyond it
        var min = _filled ? SpawnMin : 12;
        var candidates = new List<int>();
        var c0 = ((int)Mathf.Floor((here.X - SpawnMax) / 128), (int)Mathf.Floor((here.Z - SpawnMax) / 128));
        var c1 = ((int)Mathf.Floor((here.X + SpawnMax) / 128), (int)Mathf.Floor((here.Z + SpawnMax) / 128));
        for (var cx = c0.Item1; cx <= c1.Item1; cx++)
            for (var cz = c0.Item2; cz <= c1.Item2; cz++)
                if (_slotGrid.TryGetValue((cx, cz), out var list)) candidates.AddRange(list);
        // how many this stretch of county carries: its lanes' share, capped
        var inRing = candidates.Where(id => { var d = (_slots[id].At - new Vector2(here.X, here.Z)).Length(); return d < SpawnMax; }).ToList();
        var want = Math.Min(MaxCars, (int)Math.Round(inRing.Sum(id => _slots[id].Weight) * 1.6));
        var tries = _filled ? 3 : 40;
        for (var k = 0; k < tries && _cars.Count < want; k++)
        {
            var ring = inRing.Where(id => (_slots[id].At - new Vector2(here.X, here.Z)).Length() >= min).ToList();
            if (ring.Count == 0) break;
            var total = ring.Sum(id => _slots[id].Weight);
            var r = _rng.RandfRange(0, total);
            var pick = ring[^1];
            foreach (var id in ring) { r -= _slots[id].Weight; if (r <= 0) { pick = id; break; } }
            var (edge, s, at, _) = _slots[pick];
            var forward = _rng.Randf() < 0.5f;
            var lane = (int)(_rng.Randi() % (uint)edge.Lanes);
            var pos = County.ToWorld(edge.Lane(s, lane, forward).P, (float)edge.At(s).H);
            // never in sight once driving; the first fill (behind the title's flash or a fade) may
            if (_filled && cam is not null && cam.IsPositionInFrustum(pos + Vector3.Up)) continue;
            if (_cars.Any(c => c.Edge == edge && c.Forward == forward && c.Lane == lane && Math.Abs((c.Forward ? c.S : edge.Length - c.S) - (forward ? s : edge.Length - s)) < 14)) continue;
            var model = PickModel(edge.Road.Kind);
            var car = new Car
            {
                Model = model, Edge = edge, Forward = forward, Lane = lane, S = s, Length = Models[model].Size.Z,
                Cruise = (float)edge.Speed * _rng.RandfRange(0.82f, 1.08f) - lane * 0.6f,
            };
            car.Speed = car.Cruise * 0.8f;
            Place(car);
            _cars.Add(car);
        }
        _filled = true;
    }

    private int PickModel(RoadKind kind)
    {
        var total = Models.Sum(m => m.Weight);
        var r = _rng.RandfRange(0, total);
        for (var i = 0; i < Models.Length; i++)
        {
            r -= Models[i].Weight;
            if (r > 0) continue;
            // no tour buses up the hill lanes; the route bus keeps to the avenues and the boulevard
            if (!_available[i] || kind == RoadKind.Lane && Models[i].Size.Z > 6) return 0;
            if (Models[i].Model == "bus_city" && kind is not (RoadKind.Avenue or RoadKind.Boulevard)) return 0;
            return i;
        }
        return 0;
    }

    private void Remove(Car c)
    {
        if (c.Node >= 0 && _junction.TryGetValue(c.Node, out var holder) && holder == c) _junction.Remove(c.Node);
        _cars.Remove(c);
    }

    // ---------------------------------------------------------------- driving

    // Drive's buffers, kept from frame to frame (a frame's worth of new lists and dictionaries, sixty
    // times a second, was most of the garbage whose collection stalled a frame every second)
    private readonly Dictionary<(int, bool, int), List<Car>> _lanes = new();
    private readonly Stack<List<Car>> _spareLanes = new();
    private readonly List<Car> _driving = new();
    private readonly List<Vector3> _walkers = new();
    private readonly List<Node3D> _walkerNodes = new();
    private double _walkersIn;

    private void Enter(Car c, RoadGraph.Edge e, bool fwd, int lane)
    {
        if (!_lanes.TryGetValue((e.Id, fwd, lane), out var l)) _lanes[(e.Id, fwd, lane)] = l = _spareLanes.Count > 0 ? _spareLanes.Pop() : new();
        l.Add(c);
    }

    private void Drive(float dt, Vector3 lou)
    {
        // each lane's cars in order, for following
        foreach (var l in _lanes.Values) { l.Clear(); _spareLanes.Push(l); }
        _lanes.Clear();
        var lanes = _lanes;
        foreach (var c in _cars)
        {
            Enter(c, c.Edge, c.Forward, c.Lane);
            if (c.Turning && c.Next is not null) Enter(c, c.Next, c.NextForward, c.NextLane);
        }
        // who is on foot (asked of the scene a few times a second, not every frame)
        if ((_walkersIn -= dt) <= 0)
        {
            _walkersIn = 0.25;
            _walkerNodes.Clear();
            foreach (var n in GetTree().GetNodesInGroup(Traffic.WalkersGroup)) if (n is Node3D w) _walkerNodes.Add(w);
        }
        _walkers.Clear();
        foreach (var w in _walkerNodes) if (IsInstanceValid(w)) _walkers.Add(w.GlobalPosition);
        _walkers.Add(lou);
        var walkers = _walkers;
        _driving.Clear();
        _driving.AddRange(_cars);
        foreach (var c in _driving)
        {
            var target = c.Cruise;
            if (!c.Turning)
            {
                // the bend ahead
                var bend = Bend(c);
                target = Mathf.Min(target, Mathf.Lerp(c.Cruise, 6.5f, Mathf.Clamp(bend / 0.9f, 0, 1)));
                c.Next ??= Choose(c);
                // the junction: slow into it, and wait while another car is crossing it
                var node = c.Forward ? c.Edge.B : c.Edge.A;
                var junction = _graph!.Nodes[node].Edges.Count >= 3;
                var stopAt = (float)c.Remaining - Radius(c.Edge) - 1.5f;
                if (junction)
                {
                    target = Mathf.Min(target, Mathf.Max(7f, stopAt * 0.5f + 7f));
                    // wait while another car is crossing (a signalled junction lets the green way go together), or
                    // while the way out is full (never block the box); after a long wait, go
                    var sig = CountySignals.Instance;
                    var blocked = _junction.TryGetValue(node, out var holder) && holder != c && !Together(sig, node, holder, c) || !ExitClear(c, lanes);
                    if (blocked && c.Waited < 7 && stopAt < 25)
                        target = Mathf.Min(target, Mathf.Max(0, stopAt * 0.7f));
                    // the junction's lights: wait at the line on red, and on amber unless too close to stop
                    if (sig is not null && sig.Controls(node, out var back))
                    {
                        var toLine = (float)c.Remaining - back - c.Length / 2;
                        if (!sig.MayGo(node, c.Edge.Id, toLine) && toLine > -1.5f && toLine < 70) target = Mathf.Min(target, Mathf.Max(0, toLine * 0.8f));
                    }
                }
                if (c.Next == c.Edge && c.NextForward != c.Forward) target = Mathf.Min(target, Mathf.Max(3, stopAt * 0.5f));   // a dead end: turn round
                // the street's red light (the hand-built Sunset's crosswalk at x = 0)
                if (Signals is not null && c.Edge.Road.Id == "sunset_street" && !Signals.CarsGreen)
                {
                    var dir = c.Xf.Basis.Z * -1;
                    var line = -(Boulevard.CrosswalkHalf + 1.5f) * Mathf.Sign(dir.X);
                    var toLine = (line - c.Xf.Origin.X) * Mathf.Sign(dir.X) - c.Length / 2;
                    if (!(Signals.CarsAmber && toLine < 6) && toLine > -0.5f && toLine < 45) target = Mathf.Min(target, Mathf.Max(0, toLine * 0.8f));
                }
            }
            // the car ahead in this lane (and, through a junction, in the lane it is turning into)
            target = Mathf.Min(target, Follow(c, lanes));
            // anyone standing in its way
            var fwd = -c.Xf.Basis.Z;
            foreach (var w in walkers)
            {
                var to = w - c.Xf.Origin;
                if (to.LengthSquared() > 400) continue;
                var ahead = to.Dot(fwd) - c.Length / 2;
                var side = Mathf.Abs(to.Dot(c.Xf.Basis.X));
                if (ahead > -0.5f && ahead < 14 && side < 1.7f) target = Mathf.Min(target, Mathf.Max(0, (ahead - 2) * 0.9f));
            }
            var accel = target > c.Speed ? 2.6f : 8.5f;
            c.Speed = Mathf.MoveToward(c.Speed, target, accel * dt);
            c.Stuck = c.Speed < 0.3f ? c.Stuck + dt : 0;
            c.Waited = c.Speed < 0.3f && !c.Turning && c.Remaining < Radius(c.Edge) + 8 ? c.Waited + dt : 0;
            Advance(c, c.Speed * dt);
        }
    }

    /// <summary>
    /// Two cars may cross a signalled junction at once: both straight on along the green (turning
    /// cars take turns, or two turning left from either side would drive through each other).
    /// </summary>
    private static bool Together(CountySignals? sig, int node, Car a, Car b)
    {
        if (sig is null) return false;
        bool Straight(Car c) => c.Next is { } n && n != c.Edge && sig.SameWay(node, c.Edge.Id, n.Id);
        return sig.SameWay(node, a.Edge.Id, b.Edge.Id) && Straight(a) && Straight(b);
    }

    /// <summary>The start of the lane a car turns into has room for it (so it does not stop in the junction).</summary>
    private bool ExitClear(Car c, Dictionary<(int, bool, int), List<Car>> lanes)
    {
        if (c.Next is null || !lanes.TryGetValue((c.Next.Id, c.NextForward, c.NextLane), out var list)) return true;
        var room = c.Length + 4 + Radius(c.Next);
        foreach (var o in list)
            if (o != c && (o.Edge == c.Next && o.Forward == c.NextForward ? o.Progress : 0) - o.Length / 2 < room && o.Speed < 2) return false;
        return true;
    }

    /// <summary>Metres from the node a lane ends at to where cars start turning (the crossing road's half width).</summary>
    private float Radius(RoadGraph.Edge e) => (float)Math.Max(5, e.Road.Width / 2 + 1.5);

    /// <summary>How sharply the road turns in the next 25 m (radians).</summary>
    private static float Bend(Car c)
    {
        var e = c.Edge;
        var a = e.At(c.S).Dir;
        var b = e.At(c.Forward ? c.S + 25 : c.S - 25).Dir;
        return (float)Math.Acos(Math.Clamp(a.Dot(b), -1, 1));
    }

    private float Follow(Car c, Dictionary<(int, bool, int), List<Car>> lanes)
    {
        var limit = float.MaxValue;
        if (!c.Turning)
        {
            Check(lanes, c, c.Edge, c.Forward, c.Lane, c.Progress, ref limit);
            // the next lane's last car, when this one is near the end
            if (c.Next is not null && c.Remaining < 30) Check(lanes, c, c.Next, c.NextForward, c.NextLane, -(c.Remaining + Radius(c.Edge) * 2), ref limit);
        }
        else if (c.Next is not null) Check(lanes, c, c.Next, c.NextForward, c.NextLane, -(1 - c.T) * c.TurnLength, ref limit);
        return limit;
    }

    /// <summary>The nearest car ahead of <paramref name="c"/> in a lane lowers its speed limit (a static helper: no closure per car per frame).</summary>
    private static void Check(Dictionary<(int, bool, int), List<Car>> lanes, Car c, RoadGraph.Edge e, bool fwd, int lane, double myProgress, ref float limit)
    {
        if (!lanes.TryGetValue((e.Id, fwd, lane), out var list)) return;
        foreach (var o in list)
        {
            if (o == c) continue;
            var p = o.Edge == e && o.Forward == fwd ? o.Progress : -(1 - o.T) * o.TurnLength;   // turning into this lane: just short of its start
            var gap = p - myProgress - (o.Length + c.Length) / 2;
            if (p > myProgress) limit = Mathf.Min(limit, Mathf.Max(0, ((float)gap - 2.5f) * 0.95f));
        }
    }

    /// <summary>At the node ahead: which road next (straight on likelier, the busier roads likelier, never a freeway from a street).</summary>
    private RoadGraph.Edge Choose(Car c)
    {
        var node = _graph!.Nodes[c.Forward ? c.Edge.B : c.Edge.A];
        var options = node.Edges.Where(id => id != c.Edge.Id).Select(id => _graph.Edges[id]).ToList();
        if (options.Count == 0) { c.NextForward = !c.Forward; c.NextLane = Math.Min(c.Lane, c.Edge.Lanes - 1); return c.Edge; }
        var inDir = c.Edge.Lane(c.Forward ? c.Edge.Length : 0, 0, c.Forward).Dir;
        float Weight(RoadGraph.Edge e)
        {
            var outFwd = e.A == node.Id;
            var outDir = e.Lane(outFwd ? 0 : e.Length, 0, outFwd).Dir;
            var straight = (float)inDir.Dot(outDir);
            var kind = e.Road.Kind switch { RoadKind.Boulevard => 2.2f, RoadKind.Avenue => 1.7f, RoadKind.Freeway => 2.5f, RoadKind.Street => 1f, _ => 0.35f };
            return kind * (1.2f + straight);
        }
        var total = options.Sum(Weight);
        var r = _rng.RandfRange(0, total);
        var pick = options[^1];
        foreach (var o in options) { r -= Weight(o); if (r <= 0) { pick = o; break; } }
        c.NextForward = pick.A == node.Id;
        c.NextLane = Math.Min(c.Lane, pick.Lanes - 1);
        return pick;
    }

    private void Advance(Car c, float metres)
    {
        if (c.Turning)
        {
            c.T += metres / Math.Max(1, c.TurnLength);
            if (c.T >= 1)
            {
                if (_junction.TryGetValue(c.Node, out var holder) && holder == c) _junction.Remove(c.Node);
                var next = c.Next!;
                var start = Radius(next) + (1 - c.T) * c.TurnLength;
                c.Edge = next; c.Forward = c.NextForward; c.Lane = c.NextLane;
                c.S = c.Forward ? Math.Min(start, next.Length) : Math.Max(0, next.Length - start);
                c.Turning = false; c.Next = null; c.Node = -1;
                c.Cruise = (float)next.Speed * _rng.RandfRange(0.82f, 1.08f) - c.Lane * 0.6f;
            }
            Place(c);
            return;
        }
        c.S += c.Forward ? metres : -metres;
        var node = c.Forward ? c.Edge.B : c.Edge.A;
        var turnAt = Radius(c.Edge);
        if (c.Remaining <= turnAt && c.Next is { } nxt)
        {
            if (_graph!.Nodes[node].Edges.Count >= 3)
            {
                var sig = CountySignals.Instance;
                if (_junction.TryGetValue(node, out var holder) && holder != c && c.Waited < 7 && !Together(sig, node, holder, c))
                { c.S = c.Forward ? c.Edge.Length - turnAt : turnAt; c.Speed = 0; Place(c); return; }
                _junction[node] = c;
                c.Node = node;
            }
            // the curve: from here to the next lane's start, bent through where the two lanes' lines meet
            var p0 = Lane(c.Edge, c.S, c.Lane, c.Forward);
            var startS = nxt == c.Edge ? c.S : c.NextForward ? Radius(nxt) : nxt.Length - Radius(nxt);
            var p2 = Lane(nxt, Math.Clamp(startS, 0, nxt.Length), c.NextLane, c.NextForward);
            var d0 = -c.Xf.Basis.Z;
            var d2 = Dir(nxt, startS, c.NextForward);
            var p1 = Meet(p0, d0, p2, d2) ?? (p0 + p2) / 2;
            if (nxt == c.Edge) p1 = p0 + d0 * 6 + (p2 - p0) / 2;   // round at a dead end
            c.P0 = p0; c.P1 = p1; c.P2 = p2;
            c.TurnLength = Math.Max(1, p0.DistanceTo(p1) + p1.DistanceTo(p2));
            c.T = 0; c.Turning = true;
        }
        else if (c.Remaining <= 0.01)
        {
            c.S = c.Forward ? c.Edge.Length : 0;   // no way on yet
            c.Speed = 0;
        }
        Place(c);
    }

    private Vector3 Lane(RoadGraph.Edge e, double s, int lane, bool forward)
    {
        var (p, h, _) = e.Lane(s, lane, forward);
        return County.ToWorld(p, (float)h);
    }

    private static Vector3 Dir(RoadGraph.Edge e, double s, bool forward)
    {
        var d = e.Lane(s, 0, forward).Dir;
        return new Vector3((float)d.X, 0, (float)d.Z);
    }

    /// <summary>Where the line through a along da meets the line through b against db (on the ground), if they are not parallel.</summary>
    private static Vector3? Meet(Vector3 a, Vector3 da, Vector3 b, Vector3 db)
    {
        var den = da.X * db.Z - da.Z * db.X;
        if (Mathf.Abs(den) < 0.15f) return null;
        var t = ((b.X - a.X) * db.Z - (b.Z - a.Z) * db.X) / den;
        if (t < 0 || t > 40) return null;
        var p = a + da * t;
        return p with { Y = (a.Y + b.Y) / 2 };
    }

    private void Place(Car c)
    {
        Vector3 pos, dir;
        if (c.Turning)
        {
            var t = Mathf.Clamp(c.T, 0, 1);
            var u = 1 - t;
            pos = c.P0 * u * u + c.P1 * 2 * u * t + c.P2 * t * t;
            dir = (c.P1 - c.P0) * 2 * u + (c.P2 - c.P1) * 2 * t;
        }
        else
        {
            pos = Lane(c.Edge, c.S, c.Lane, c.Forward);
            var ahead = Lane(c.Edge, c.Forward ? c.S + 2 : c.S - 2, c.Lane, c.Forward);
            dir = ahead - pos;
            if (dir.LengthSquared() < 0.01f) dir = Dir(c.Edge, c.S, c.Forward);
        }
        if (dir.LengthSquared() < 1e-6f) dir = -c.Xf.Basis.Z;
        var f = dir.Normalized();
        var right = f.Cross(Vector3.Up).Normalized();
        var up = right.Cross(f).Normalized();
        c.Xf = new Transform3D(new Basis(right, up, -f), pos);
    }

    /// <summary>Harness (--perf): the cars round Lou, and how many of them the camera sees.</summary>
    public int Seen => _shown.Count;
    /// <summary>Harness (--perf): the cars' mean speed and how many stand still (a jam shows here).</summary>
    public (float Mean, int Stopped) Flow() => (_cars.Count == 0 ? 0 : _cars.Average(c => c.Speed), _cars.Count(c => c.Speed < 0.3f));

    private List<Car>[] _byModel = Array.Empty<List<Car>>();
    private readonly List<Plane> _frustum = new();

    /// <summary>Inside the camera's view, or within a car's shadow (12 m) of it.</summary>
    private bool InView(Vector3 at)
    {
        foreach (var plane in _frustum)
            if (plane.DistanceTo(at) > 12) return false;
        return true;
    }
    private readonly List<Car> _shown = new();

    private void Draw()
    {
        if (_byModel.Length != Models.Length) _byModel = Enumerable.Range(0, Models.Length).Select(_ => new List<Car>()).ToArray();
        var byModel = _byModel;
        foreach (var l in byModel) l.Clear();
        // a car on a deck over Lou, inside the see-through hole, goes with the deck (it would float there);
        // only inside the hole's clear middle, and only a car well above him (on the deck, not beside it)
        var (holeCam, holeAt, holeR) = Flash.Look.Cutaway.Hole;
        var feet = Flash.Player.Player.Instance?.GlobalPosition.Y ?? 0;
        bool InHole(Vector3 at) => holeCam is not null && GodotObject.IsInstanceValid(holeCam) && at.Y > feet + 3.5f
            && !holeCam.IsPositionBehind(at) && holeCam.UnprojectPosition(at + Vector3.Up).DistanceTo(holeAt) < holeR * 0.8f;
        var shown = _shown;
        shown.Clear();
        // Only the cars in view (or near enough its edge to throw a shadow into it): a MultiMesh is
        // drawn whole, so a car out of sight would cost as much as one in the middle of the screen.
        var cam = GetViewport().GetCamera3D();
        if (cam is not null)
        {
            _frustum.Clear();
            foreach (var plane in cam.GetFrustum()) _frustum.Add(plane);
        }
        foreach (var c in _cars)
            if ((cam is null || InView(c.Xf.Origin)) && !InHole(c.Xf.Origin)) { byModel[c.Model].Add(c); shown.Add(c); }
        foreach (var (inst, shadow, m) in _draw)
        {
            var mm = inst.Multimesh;
            var list = byModel[m];
            var count = Math.Min(list.Count, MaxCars);
            // a model with no car in view is not drawn at all; the others' bounds fit their cars (so a
            // shadow split that misses them all skips them)
            inst.Visible = count > 0;
            if (shadow is not null) shadow.Visible = count > 0;
            if (count == 0) { mm.VisibleInstanceCount = 0; if (shadow is not null) shadow.Multimesh.VisibleInstanceCount = 0; continue; }
            var box = new Aabb(list[0].Xf.Origin, Vector3.Zero);
            for (var i = 0; i < count; i++)
            {
                mm.SetInstanceTransform(i, list[i].Xf);
                shadow?.Multimesh.SetInstanceTransform(i, list[i].Xf);
                box = box.Expand(list[i].Xf.Origin);
            }
            inst.CustomAabb = box.Grow(6);
            mm.VisibleInstanceCount = count;
            if (shadow is not null) { shadow.CustomAabb = inst.CustomAabb; shadow.Multimesh.VisibleInstanceCount = count; }
        }
        var night = Flash.Look.TimeOfDay.LampsOn > 0.25f;
        _heads.Visible = _tails.Visible = night;
        if (!night) return;
        var n = 0;
        foreach (var c in shown)
        {
            if (n + 2 > MaxCars * 2) break;
            var size = Models[c.Model].Size;
            var y = Mathf.Min(0.75f, size.Y * 0.45f);
            var front = c.Xf * new Transform3D(new Basis(Vector3.Up, Mathf.Pi), Vector3.Zero);
            for (var side = -1; side <= 1; side += 2)
            {
                var x = side * (size.X / 2 - 0.32f);
                _heads.Multimesh.SetInstanceTransform(n, front with { Origin = c.Xf * new Vector3(x, y, -size.Z / 2 - 0.03f) });
                _tails.Multimesh.SetInstanceTransform(n, c.Xf with { Origin = c.Xf * new Vector3(x, y + 0.05f, size.Z / 2 + 0.03f) });
                n++;
            }
        }
        _heads.Multimesh.VisibleInstanceCount = n;
        _tails.Multimesh.VisibleInstanceCount = n;
    }

    /// <summary>Metres from <paramref name="frontX"/> to the back of the nearest car ahead on the hand-built Sunset, in its outer lane driving <paramref name="dir"/> (+1 east).</summary>
    public float GapAheadOnStreet(int dir, float frontX)
    {
        var gap = float.MaxValue;
        foreach (var c in _cars)
        {
            if (c.Edge.Road.Id != "sunset_street" || c.Lane != c.Edge.Lanes - 1) continue;
            var heading = -c.Xf.Basis.Z;
            if (Mathf.Sign(heading.X) != dir) continue;
            var back = dir * c.Xf.Origin.X - c.Length / 2;
            if (back > dir * frontX) gap = Mathf.Min(gap, back - dir * frontX);
        }
        return gap;
    }

    public int Count => _cars.Count;

    /// <summary>The nearest cars to a point: where they are and how fast they go (the ambience gives them engines).</summary>
    public List<(Vector3 At, float Speed)> Nearest(Vector3 at, int n) =>
        _cars.OrderBy(c => c.Xf.Origin.DistanceSquaredTo(at)).Take(n).Select(c => (c.Xf.Origin, c.Speed)).ToList();
}
