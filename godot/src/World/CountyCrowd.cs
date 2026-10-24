using Flash.App;
using Flash.Npc;
using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// People on the county's sidewalks, around Lou: busy in the detailed districts, fewer in the
/// other neighbourhoods, the odd jogger up the hills, nobody on the freeways. They walk the road
/// network's sidewalks (Sim.World.RoadGraph), cross at the corners, step round Lou, and come and go
/// out of sight. A fixed pool of characters is reused, so nothing is created while riding.
/// Cars stop for them (they are walkers); Lou bumps into them. The pool stays close to the view
/// (it is about 45 by 25 m): spread over a few hundred metres, thirty people left the screen
/// empty. Now and then a walker stops at a shop window for a few seconds.
/// </summary>
public partial class CountyCrowd : Node3D
{
    public County County { get; set; } = null!;

    /// <summary>How many people, by the crowd setting.</summary>
    private static int Pool => Settings.Current.CrowdLevel switch { 0 => 22, 1 => 40, _ => 64 };
    /// <summary>Where they appear (out of the view's sight) and where they go again, from Lou.</summary>
    private const float SpawnMin = 24, SpawnMax = 46, Gone = 56;

    private sealed class Person
    {
        public Node3D Node = null!;
        public AnimationPlayer? Anim;
        public string Playing = "";
        public Face? Face;
        public AnimatableBody3D Body = null!;
        public List<GeometryInstance3D> Meshes = new();
        public bool Active;
        public RoadGraph.Edge Edge = null!;
        public bool Forward;
        public int Side;
        public double S;
        public float Speed, Dodge;
        public bool Crossing;
        public Vector3 From, To;
        public float T, CrossLength;
        public Vector3 Pos, Dir = Vector3.Forward;
        public bool Shadows = true;
        /// <summary>Stopped at a shop window: seconds left; and seconds of walking until the next stop.</summary>
        public float Pause, WalkFor;
        /// <summary>Waiting at a bus stop or a cart (CountyDetail.Stands): its index, -1 none; the way they face there.</summary>
        public int Stand = -1;
        public float StandYaw;
    }

    private readonly List<Person> _people = new();
    private readonly RandomNumberGenerator _rng = new() { Seed = 5150 };
    private List<(RoadGraph.Edge Edge, double S, Vector2 At, float Weight)> _slots = new();
    private Dictionary<(int, int), List<int>> _slotGrid = new();
    private RoadGraph? _graph;
    private double _spawnIn;
    private bool _filled;
    private Vector3? _lastHere;

    public override void _Ready()
    {
        // the walkers move every frame and come back from the pool somewhere else: never
        // interpolated between physics ticks (they would stutter, and slide in from where they were)
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        var defs = Game.Instance.Content.Crowd.Values.Where(c => c.Behaviour is "wander" or "jog" && c.Weight > 0 && c.Models.Count > 0).ToList();
        var total = defs.Sum(d => d.Weight);
        var pool = Pool;
        for (var i = 0; i < pool; i++)
        {
            // the pool's mix follows the crowd's weights (tourists, locals, fans, joggers)
            var r = _rng.RandfRange(0, (float)total);
            var def = defs[^1];
            foreach (var d in defs) { r -= (float)d.Weight; if (r <= 0) { def = d; break; } }
            var model = Kit.First(def.Models[(int)(_rng.Randi() % (uint)def.Models.Count)], def.Models[0]);
            var node = model is not null ? Kit.Instance(model, Vector3.One, character: true) : StandIn.Character((float)def.Height, def.Body, "skin_tan", def.Hat);
            node.Visible = false;
            node.ProcessMode = ProcessModeEnum.Disabled;
            AddChild(node);
            var body = new AnimatableBody3D { CollisionLayer = 0, CollisionMask = 0, SyncToPhysics = false };
            body.AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.3f, Height = 1.5f }, Position = new Vector3(0, 0.75f, 0) });
            AddChild(body);
            var p = new Person
            {
                Node = node, Body = body, Face = Face.Find(node), Speed = (float)def.Speed * _rng.RandfRange(0.85f, 1.12f),
                Anim = node.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault(),
                Meshes = node.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().ToList(),
            };
            foreach (var g in p.Meshes) g.VisibilityRangeEnd = 150;
            _people.Add(p);
        }
        County.Rebuilt += Reset;
        Reset();
    }

    public override void _ExitTree() => County.Rebuilt -= Reset;

    /// <summary>Where people can appear, by how busy the sidewalk is: the detailed districts, the other neighbourhoods, out of town.</summary>
    private void Reset()
    {
        foreach (var p in _people) Deactivate(p);
        _standing.Clear();
        _filled = false;
        _graph = County.Graph;
        _insets.Clear();
        _slots = new(); _slotGrid = new();
        if (_graph is null || County.Layout is not { } layout) return;
        var hoods = layout.Hoods.Select(h => new Polygon(h.Polygon)).ToList();
        foreach (var e in _graph.Edges)
        {
            if (e.Road.Kind == RoadKind.Freeway || e.Road.Id == "sunset_street") continue;   // the street has its own crowd
            for (var s = 5.0; s < e.Length - 5; s += 10)
            {
                if (s < Inset(e, e.A) || s > e.Length - Inset(e, e.B)) continue;   // (not out in a junction)
                var p = e.At(s).P;
                // people per 10 m of street (both sidewalks): busy in the districts, fewer elsewhere
                // (the shopping avenues busiest; the house streets quiet: joggers, dog walkers, a neighbour)
                var weight = County.InDetail(p) ? (County.Residential(p) ? 1.3f : e.Road.Kind is RoadKind.Avenue or RoadKind.Boulevard ? 6f : 4.5f)
                    : hoods.Any(h => h.Contains(p)) ? 0.8f : 0.03f;
                var at = County.ToWorld(p);
                var id = _slots.Count;
                _slots.Add((e, s, new Vector2(at.X, at.Z), weight));
                var key = ((int)Mathf.Floor(at.X / 64), (int)Mathf.Floor(at.Z / 64));
                if (!_slotGrid.TryGetValue(key, out var list)) _slotGrid[key] = list = new();
                list.Add(id);
            }
        }
    }

    private static float SideOffset(RoadGraph.Edge e) => (float)e.Road.Width / 2 + e.Road.Kind switch
    {
        RoadKind.Boulevard => 3.7f, RoadKind.Avenue => 2.5f, RoadKind.Street => 1.9f, _ => 1.1f,
    };

    private Vector3 Walkway(RoadGraph.Edge e, double s, int side)
    {
        var (p, h, d) = e.At(s);
        var right = new Vec2(-d.Z, d.X);
        var at = p + right * (side * SideOffset(e));
        return County.ToWorld(at, (float)h + (County.InDetail(at) ? 0.15f : 0.03f));
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountyCrowd.frame");
        if (_graph is null || Flash.Player.Player.Instance is not { } lou) return;
        var dt = (float)Math.Min(delta, 0.1);
        var cam = GetViewport().GetCamera3D();
        var here = County.Focus ?? lou.GlobalPosition;
        _spawnIn -= delta;
        // a jump (the game starting at home, a save, a cutscene's end, the map): fill round the new place, in view too
        if (_lastHere is { } last && Flat(here - last) > 60) { _filled = false; _spawnIn = 0; }
        _lastHere = here;
        if (_spawnIn <= 0)
        {
            _spawnIn = 0.2;
            foreach (var p in _people.Where(p => p.Active))
            {
                var d = Flat(p.Pos - here);
                if (d > Gone && (cam is null || !cam.IsPositionInFrustum(p.Pos + Vector3.Up))) Deactivate(p);
                // shadows only near the camera's focus (the view is about 23 m to either side): sixty people
                // in every shadow split were the busiest street's biggest cost
                var shadows = d < 32;
                if (shadows != p.Shadows)
                {
                    p.Shadows = shadows;
                    foreach (var g in p.Meshes) g.CastShadow = shadows ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
                }
            }
            using (global::Flash.App.Perf.Time("crowd spawn")) Spawn(here, cam);
        }
        using var _ = global::Flash.App.Perf.Time("crowd walk");
        foreach (var p in _people)
            if (p.Active) Walk(p, dt, here);
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountyCrowd.tick");
        if (Flash.Player.Player.Instance is not { } lou) return;
        foreach (var p in _people)
        {
            var solid = p.Active && Flat(p.Pos - lou.GlobalPosition) < 40;
            p.Body.CollisionLayer = solid ? Walker.Bystanders : 0;
            if (solid) p.Body.GlobalTransform = new Transform3D(Basis.Identity, p.Pos);
        }
    }

    private static float Flat(Vector3 v) => new Vector2(v.X, v.Z).Length();

    private void Spawn(Vector3 here, Camera3D? cam)
    {
        var idle = _people.Where(p => !p.Active).ToList();
        if (idle.Count == 0) return;
        var min = _filled ? SpawnMin : 4;
        var candidates = new List<int>();
        for (var cx = (int)Mathf.Floor((here.X - SpawnMax) / 64); cx <= (int)Mathf.Floor((here.X + SpawnMax) / 64); cx++)
            for (var cz = (int)Mathf.Floor((here.Z - SpawnMax) / 64); cz <= (int)Mathf.Floor((here.Z + SpawnMax) / 64); cz++)
                if (_slotGrid.TryGetValue((cx, cz), out var list)) candidates.AddRange(list);
        var lou = new Vector2(here.X, here.Z);
        var inRing = candidates.Where(id => (_slots[id].At - lou).Length() < SpawnMax).ToList();
        var want = Math.Min(_people.Count, (int)Math.Round(inRing.Sum(id => _slots[id].Weight)));
        var active = _people.Count(p => p.Active);
        var ring = inRing.Where(id => (_slots[id].At - lou).Length() >= min).ToList();
        for (var k = 0; k < (_filled ? 2 : 120) && active < want && idle.Count > 0 && ring.Count > 0; k++)
        {
            var total = ring.Sum(id => _slots[id].Weight);
            var r = _rng.RandfRange(0, total);
            var pick = ring[^1];
            foreach (var id in ring) { r -= _slots[id].Weight; if (r <= 0) { pick = id; break; } }
            var (edge, s, _, _) = _slots[pick];
            var side = _rng.Randf() < 0.5f ? 1 : -1;
            var pos = Walkway(edge, s, side);
            // never in sight once playing; the first fill (behind the title's flash or a fade) may
            if (_filled && cam is not null && cam.IsPositionInFrustum(pos + Vector3.Up) && Flat(pos - here) < 90) continue;
            // now and then someone waiting at a bus stop or a cart near the sidewalk they would have walked
            var stand = -1;
            if (_rng.Randf() < 0.3f) stand = FreeStand(pos, cam);
            var p = idle[^1];
            idle.RemoveAt(idle.Count - 1);
            p.Edge = edge; p.S = s; p.Side = side; p.Forward = _rng.Randf() < 0.5f; p.Crossing = false; p.Dodge = 0;
            p.Pause = 0; p.WalkFor = _rng.RandfRange(4, 30);
            p.Stand = stand;
            if (stand >= 0)
            {
                var (at, yaw) = CountyDetail.Stands[stand];
                _standing.Add(stand);
                pos = at;
                p.StandYaw = yaw;
                p.Pause = _rng.RandfRange(25, 110);
                p.Node.Rotation = new Vector3(0, yaw, 0);
            }
            p.Pos = pos;
            p.Active = true;
            p.Node.Visible = true;
            p.Node.ProcessMode = ProcessModeEnum.Inherit;
            p.Node.GlobalPosition = pos;
            p.Node.ResetPhysicsInterpolation();
            p.Node.AddToGroup(Traffic.WalkersGroup);
            active++;
        }
        _filled = true;
    }

    /// <summary>Harness (--perf): how many walk the county, and how many of them the camera sees.</summary>
    public (int Active, int InView) Count()
    {
        var cam = GetViewport().GetCamera3D();
        int active = 0, seen = 0;
        foreach (var p in _people)
            if (p.Active) { active++; if (cam is not null && cam.IsPositionInFrustum(p.Pos + Vector3.Up) && cam.GlobalPosition.DistanceTo(p.Pos) < 120) seen++; }
        return (active, seen);
    }

    /// <summary>The stands taken now.</summary>
    private readonly HashSet<int> _standing = new();

    /// <summary>A free stand within 12 m of a sidewalk point (out of sight once the street is filled), or -1.</summary>
    private int FreeStand(Vector3 near, Camera3D? cam)
    {
        var stands = CountyDetail.Stands;
        for (var i = 0; i < stands.Count; i++)
        {
            if (_standing.Contains(i) || Flat(stands[i].At - near) > 12) continue;
            if (_filled && cam is not null && cam.IsPositionInFrustum(stands[i].At + Vector3.Up)) continue;
            return i;
        }
        return -1;
    }

    private void Deactivate(Person p)
    {
        if (p.Stand >= 0) { _standing.Remove(p.Stand); p.Stand = -1; }
        p.Active = false;
        p.Node.Visible = false;
        p.Node.ProcessMode = ProcessModeEnum.Disabled;
        p.Body.CollisionLayer = 0;
        if (p.Node.IsInGroup(Traffic.WalkersGroup)) p.Node.RemoveFromGroup(Traffic.WalkersGroup);
    }

    private void Walk(Person p, float dt, Vector3 lou)
    {
        var speed = p.Speed;
        // round Lou: slow down and step aside when he is in the way
        var toLou = lou - p.Pos; toLou.Y = 0;
        var ahead = toLou.Dot(p.Dir);
        var aside = toLou.Dot(p.Dir.Cross(Vector3.Up));
        if (ahead > -0.3f && ahead < 2.2f && Mathf.Abs(aside) < 1.1f) { p.Dodge = Mathf.MoveToward(p.Dodge, aside > 0 ? -1.2f : 1.2f, 2.5f * dt); speed *= 0.6f; }
        else if (!p.Crossing && SidestepFor(p) is { } around) p.Dodge = Mathf.MoveToward(p.Dodge, around, 2.2f * dt);
        else p.Dodge = Mathf.MoveToward(p.Dodge, 0, 0.8f * dt);
        // waiting at a stand: then on to the sidewalk, crossing over to it (no jump)
        if (p.Stand >= 0)
        {
            if (p.Pause > 0)
            {
                p.Pause -= dt;
                p.Node.Rotation = new Vector3(0, Mathf.LerpAngle(p.Node.Rotation.Y, p.StandYaw, 1 - Mathf.Exp(-4 * dt)), 0);
                if (Flat(p.Pos - lou) < 60) p.Playing = Anim.Move(p.Anim, 0, p.Playing);
                if (p.Face is not null && Flat(p.Pos - lou) < 22) p.Face.Update(dt);
                return;
            }
            _standing.Remove(p.Stand);
            p.Stand = -1;
            p.From = p.Pos;
            p.To = Walkway(p.Edge, Math.Clamp(p.S, 0, p.Edge.Length), p.Side);
            p.CrossLength = p.From.DistanceTo(p.To);
            p.T = 0;
            p.Crossing = p.CrossLength > 0.2f;
            p.WalkFor = _rng.RandfRange(15, 40);
        }
        // a stop at a shop window (not the joggers, not while crossing, not with Lou in the way)
        if (!p.Crossing && p.Speed < 2 && p.Dodge == 0)
        {
            if (p.Pause > 0)
            {
                p.Pause -= dt;
                var s = Math.Clamp(p.S, 0, p.Edge.Length);
                var shops = Walkway(p.Edge, s, p.Side) - Walkway(p.Edge, s, -p.Side);
                var look = Mathf.Atan2(-shops.X, -shops.Z);
                p.Node.Rotation = new Vector3(0, Mathf.LerpAngle(p.Node.Rotation.Y, look, 1 - Mathf.Exp(-4 * dt)), 0);
                if (Flat(p.Pos - lou) < 60) p.Playing = Anim.Move(p.Anim, 0, p.Playing);
                if (p.Face is not null && Flat(p.Pos - lou) < 22) p.Face.Update(dt);
                return;
            }
            if ((p.WalkFor -= dt) <= 0)
            {
                p.WalkFor = _rng.RandfRange(10, 35);
                if (_rng.Randf() < 0.45f) { p.Pause = _rng.RandfRange(3, 10); return; }
            }
        }
        Vector3 target;
        if (p.Crossing)
        {
            p.T += speed * dt / Math.Max(0.5f, p.CrossLength);
            target = p.From.Lerp(p.To, Mathf.Clamp(p.T, 0, 1));
            if (p.T >= 1) p.Crossing = false;
        }
        else
        {
            p.S += (p.Forward ? 1 : -1) * speed * dt;
            // round the corner where the sidewalk ends (clear of the crossing roads), not at the junction's middle
            if (p.S >= p.Edge.Length - Inset(p.Edge, p.Edge.B) || p.S <= Inset(p.Edge, p.Edge.A)) Corner(p);
            target = Walkway(p.Edge, Math.Clamp(p.S, 0, p.Edge.Length), p.Side);
        }
        var move = target - p.Pos;
        if (move.LengthSquared() > 1e-6f) p.Dir = new Vector3(move.X, 0, move.Z).Normalized();
        p.Pos = target;
        var right = p.Dir.Cross(Vector3.Up);
        var shown = p.Pos + right * p.Dodge;
        var yaw = Mathf.Atan2(-p.Dir.X, -p.Dir.Z);
        p.Node.GlobalTransform = new Transform3D(new Basis(Vector3.Up, Mathf.LerpAngle(p.Node.Rotation.Y, yaw, 1 - Mathf.Exp(-8 * dt))), shown);
        var near = Flat(p.Pos - lou) < 60;
        if (near) p.Playing = Anim.Move(p.Anim, speed, p.Playing);
        if (p.Face is not null && Flat(p.Pos - lou) < 22) p.Face.Update(dt);
    }

    private readonly Dictionary<(int Edge, int Node), float> _insets = new();

    /// <summary>
    /// How far from a junction an edge's sidewalk ends: past the widest other road there and its
    /// sidewalk, more for a road meeting at a slant (capped at a third of the edge).
    /// </summary>
    private float Inset(RoadGraph.Edge e, int node)
    {
        if (_insets.TryGetValue((e.Id, node), out var v)) return v;
        var n = _graph!.Nodes[node];
        var others = n.Edges.Where(id => id != e.Id).Select(id => _graph.Edges[id]).ToList();
        v = 1;
        if (others.Count > 0)
        {
            Vec2 Out(RoadGraph.Edge x) => x.A == node ? (x.Points[1] - x.Points[0]).Normalized() : (x.Points[^2] - x.Points[^1]).Normalized();
            var mine = Out(e);
            foreach (var o in others)
            {
                var sin = Math.Max(0.35, Math.Abs(mine.X * Out(o).Z - mine.Z * Out(o).X));
                v = Mathf.Max(v, (float)((o.Road.Width / 2 + CountyDetail.SidewalkWidth.GetValueOrDefault(o.Road.Kind, 2.5f) * 0.5) / sin));
            }
        }
        v = Mathf.Min(v, (float)e.Length / 3);
        return _insets[(e.Id, node)] = v;
    }

    /// <summary>
    /// Round a thing on the sidewalk in the next 2.5 m (a lamp, a tree, a cafe table, a bench): the
    /// sideways offset that passes it, the smaller way round, or null when the way is clear.
    /// </summary>
    private static float? SidestepFor(Person p)
    {
        var right = p.Dir.Cross(Vector3.Up);
        var at = new Vector2(p.Pos.X, p.Pos.Z);
        float? best = null;
        foreach (var (o, r) in CountyDetail.ObstaclesNear(at))
        {
            var to = new Vector3(o.X - p.Pos.X, 0, o.Y - p.Pos.Z);
            var ahead = to.Dot(p.Dir);
            if (ahead < -0.4f || ahead > 2.5f + r) continue;
            var lateral = to.Dot(right);
            var clear = r + 0.38f;
            if (Mathf.Abs(lateral - p.Dodge) >= clear) continue;
            // pass on the side that needs the smaller step, within the sidewalk's reach
            var left = lateral - clear; var rightWay = lateral + clear;
            var pick = Mathf.Abs(left) < Mathf.Abs(rightWay) ? left : rightWay;
            if (Mathf.Abs(pick) > 1.6f) pick = Mathf.Abs(left) < Mathf.Abs(rightWay) ? rightWay : left;
            if (best is null || Mathf.Abs(pick) > Mathf.Abs(best.Value)) best = Mathf.Clamp(pick, -1.6f, 1.6f);
        }
        return best;
    }

    /// <summary>At the end of a sidewalk: on round the corner, or across to the other side, or back.</summary>
    private void Corner(Person p)
    {
        var nodeId = p.Forward ? p.Edge.B : p.Edge.A;
        var node = _graph!.Nodes[nodeId];
        var options = node.Edges.Where(id => id != p.Edge.Id).Select(id => _graph.Edges[id]).Where(e => e.Road.Kind != RoadKind.Freeway && e.Road.Id != "sunset_street").ToList();
        var from = p.Pos;
        if (options.Count == 0)
        {
            // a dead end: back the way they came, on the other side
            p.Forward = !p.Forward;
            p.Side = -p.Side;
        }
        else
        {
            var next = options[(int)(_rng.Randi() % (uint)options.Count)];
            p.Forward = next.A == nodeId;
            p.Edge = next;
            // the nearer side of the next street, now and then the far one (they cross, the short way:
            // never diagonally through the middle of a big junction)
            var s0 = p.Forward ? Inset(next, next.A) + 0.2 : next.Length - Inset(next, next.B) - 0.2;
            var a = Walkway(next, s0, 1); var b = Walkway(next, s0, -1);
            var near = from.DistanceTo(a) < from.DistanceTo(b) ? 1 : -1;
            var far = near > 0 ? b : a;
            p.Side = _rng.Randf() < 0.25f && Flat(far - from) < 16 ? -near : near;
        }
        p.S = p.Forward ? Inset(p.Edge, p.Edge.A) + 0.2 : p.Edge.Length - Inset(p.Edge, p.Edge.B) - 0.2;
        p.From = from;
        p.To = Walkway(p.Edge, p.S, p.Side);
        p.CrossLength = from.DistanceTo(p.To);
        p.T = 0;
        p.Crossing = p.CrossLength > 0.5f;
    }
}
