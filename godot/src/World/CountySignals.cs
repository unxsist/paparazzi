using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// Traffic lights at the detailed districts' big junctions: wherever an avenue or the boulevard
/// meets two or more other roads at grade. Each junction's roads split into two crossing
/// directions that take turns (green 14 s, amber 3 s, all red 1 s), each junction at its own point
/// in the cycle. A light on the near right of every approach, facing the traffic it governs; the
/// cars stop at the line on red (CountyTraffic asks <see cref="MayGo"/>). The lights near Lou are
/// drawn as MultiMeshes: their bodies with every lamp dark, and the lit red, amber and green lamps
/// over them, redrawn when a phase changes. Real seconds, as the hand-built street's Signals.
/// </summary>
public partial class CountySignals : Node3D
{
    public static CountySignals? Instance { get; private set; }
    public County County { get; set; } = null!;

    private const double Green = 14, Amber = 3, AllRed = 1, Cycle = 2 * (Green + Amber + AllRed);
    private const float DrawWithin = 220;

    private sealed class Junction
    {
        public int Node;
        public Vector3 At;
        public double Offset;
        /// <summary>The direction (0 or 1) each of its edges belongs to.</summary>
        public readonly Dictionary<int, int> Axis = new();
        /// <summary>From the junction's middle to where its approaches stop (the crossing road, its sidewalk, a crosswalk).</summary>
        public float StopBack;
    }

    private readonly Dictionary<int, Junction> _junctions = new();
    private readonly List<(Junction J, int Axis, Transform3D Xf)> _heads = new();
    private double _clock;
    private double _redrawIn;
    private Vector3 _drawnAround = new(float.MaxValue, 0, 0);

    private MultiMeshInstance3D? _bodies;
    private readonly MultiMeshInstance3D?[] _lamps = new MultiMeshInstance3D?[3];   // red, amber, green
    private readonly Transform3D[] _lampLocal = new Transform3D[3];
    private readonly List<(Junction J, int Axis, Transform3D Xf)> _near = new();
    private int _phaseKey = -1;

    public override void _Ready()
    {
        Instance = this;
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        County.Rebuilt += Build;
        BuildMeshes();
        Build();
    }

    public override void _ExitTree()
    {
        County.Rebuilt -= Build;
        if (Instance == this) Instance = null;
    }

    /// <summary>The junctions and their lights, from the road network.</summary>
    private void Build()
    {
        _junctions.Clear();
        _heads.Clear();
        _drawnAround = new Vector3(float.MaxValue, 0, 0);
        if (County.Graph is not { } graph) return;
        foreach (var node in graph.Nodes)
        {
            if (node.Edges.Count < 3 || node.Portal || !County.InDetail(node.At)) continue;
            var edges = node.Edges.Select(id => graph.Edges[id]).ToList();
            if (!edges.Any(e => e.Road.Kind is RoadKind.Avenue or RoadKind.Boulevard)) continue;
            if (edges.Any(e => e.Road.Kind is RoadKind.Freeway or RoadKind.Lane)) continue;
            var j = new Junction { Node = node.Id, At = County.ToWorld(node.At, (float)node.Height), Offset = (node.Id * 7.31) % Cycle };
            // each edge's way out of the junction; the widest road's line is direction 0
            Vec2 Out(RoadGraph.Edge e) => e.A == node.Id ? (e.Points[1] - e.Points[0]).Normalized() : (e.Points[^2] - e.Points[^1]).Normalized();
            var main = edges.OrderByDescending(e => e.Road.Width).First();
            var reference = Out(main);
            foreach (var e in edges) j.Axis[e.Id] = Math.Abs(Out(e).Dot(reference)) > 0.7 ? 0 : 1;
            j.StopBack = (float)edges.Max(e => e.Road.Width / 2) + 4.5f;
            _junctions[node.Id] = j;
            // a light on the near right of each approach, facing the cars that come
            foreach (var e in edges)
            {
                var o = Out(e);
                var toward = new Vector3((float)-o.X, 0, (float)-o.Z);   // travel toward the junction
                var right = new Vector3(-toward.Z, 0, toward.X);
                var at = j.At - toward * (j.StopBack - 1f) + right * ((float)e.Road.Width / 2 + 0.9f);
                at.Y = j.At.Y + 0.15f;
                if (CountyDetail.Instance?.OnAsphalt(at, 0.4f) == true) continue;   // (an odd junction: no sidewalk there)
                var face = -toward;
                var basis = new Basis(Vector3.Up, Mathf.Atan2(-face.X, -face.Z));
                _heads.Add((j, j.Axis[e.Id], new Transform3D(basis, at)));
            }
        }
        GD.Print($"county signals: {_junctions.Count} junctions, {_heads.Count} lights");
    }

    /// <summary>A car on <paramref name="edge"/> may enter junction <paramref name="node"/>: no light there, or green (amber when too close to stop).</summary>
    public bool MayGo(int node, int edge, float toLine)
    {
        if (!_junctions.TryGetValue(node, out var j) || !j.Axis.TryGetValue(edge, out var axis)) return true;
        var (state, _) = State(j, axis);
        return state == 2 || state == 1 && toLine < 7;
    }

    /// <summary>Whether a junction has lights, and the distance from its middle to its stop line.</summary>
    public bool Controls(int node, out float stopBack)
    {
        stopBack = _junctions.TryGetValue(node, out var j) ? j.StopBack : 0;
        return j is not null;
    }

    /// <summary>Two edges of a signalled junction cross on the same green (they may be in it together).</summary>
    public bool SameWay(int node, int a, int b) =>
        _junctions.TryGetValue(node, out var j) && j.Axis.TryGetValue(a, out var x) && j.Axis.TryGetValue(b, out var y) && x == y;

    /// <summary>0 red, 1 amber, 2 green for a direction, and which phase of the cycle (a key that changes when any lamp does).</summary>
    private (int State, int Phase) State(Junction j, int axis)
    {
        var t = (_clock + j.Offset) % Cycle;
        var half = Green + Amber + AllRed;
        var mine = axis == 0 ? t : (t + half) % Cycle;   // direction 1 is half a cycle behind
        var phase = (int)(t / 1.0);
        if (mine < Green) return (2, phase);
        if (mine < Green + Amber) return (1, phase);
        return (0, phase);
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("CountySignals.frame");
        _clock += delta;
        _redrawIn -= delta;
        if (_redrawIn > 0 || _bodies is null) return;
        _redrawIn = 0.2;
        var here = County.Focus ?? Vector3.Zero;
        // the lights near Lou: the bodies when he has moved on, the lamps when a phase changes
        if (here.DistanceTo(_drawnAround) > 30)
        {
            _drawnAround = here;
            _near.Clear();
            foreach (var h in _heads) if (h.Xf.Origin.DistanceTo(here) < DrawWithin) _near.Add(h);
            Fill(_bodies, _near.Select(h => h.Xf));
            _phaseKey = -1;
        }
        var key = (int)(_clock / 0.5);
        if (key == _phaseKey) return;
        _phaseKey = key;
        for (var lamp = 0; lamp < 3; lamp++)
        {
            if (_lamps[lamp] is not { } mm) continue;
            var want = lamp switch { 0 => 0, 1 => 1, _ => 2 };
            Fill(mm, _near.Where(h => State(h.J, h.Axis).State == want).Select(h => h.Xf * _lampLocal[lamp]));
        }
    }

    private static void Fill(MultiMeshInstance3D inst, IEnumerable<Transform3D> xfs)
    {
        var list = xfs.ToList();
        var mm = inst.Multimesh;
        if (mm.InstanceCount < list.Count) mm.InstanceCount = Math.Max(list.Count, mm.InstanceCount * 2);
        for (var i = 0; i < list.Count; i++) mm.SetInstanceTransform(i, list[i]);
        mm.VisibleInstanceCount = list.Count;
        inst.Visible = list.Count > 0;
        if (list.Count == 0) return;
        var box = new Aabb(list[0].Origin, Vector3.Zero);
        foreach (var x in list) box = box.Expand(x.Origin);
        inst.CustomAabb = box.Grow(6);
    }

    /// <summary>
    /// The light's merged body with every lamp dark (a copy of its mesh, the emissive surfaces on
    /// unlit copies of their materials), and each lamp's own mesh, lit, where it sits in the model.
    /// </summary>
    private void BuildMeshes()
    {
        if (KitBatch.Parts("traffic_light") is not { Length: > 0 } parts) return;
        var body = (ArrayMesh)parts[0].Mesh.Duplicate();
        for (var i = 0; i < body.GetSurfaceCount(); i++)
            if (body.SurfaceGetMaterial(i) is ShaderMaterial m && m.GetShaderParameter("emission_mode").AsInt32() != 0)
            {
                var dark = (ShaderMaterial)m.Duplicate();
                dark.SetShaderParameter("lit", 0.06f);
                body.SurfaceSetMaterial(i, dark);
            }
        MultiMeshInstance3D Batch(string name, Mesh mesh, bool shadow) => new()
        {
            Name = name, Layers = County.Layer, Visible = false,
            CastShadow = shadow ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
            Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = 64, VisibleInstanceCount = 0 },
        };
        _bodies = Batch("Lights", body, true);
        AddChild(_bodies);
        var model = Kit.Instance("traffic_light", Vector3.One);
        string[] names = { "red", "amber", "green" };
        for (var lamp = 0; lamp < 3; lamp++)
        {
            if (model.FindChild(names[lamp], true, false) is not MeshInstance3D mi || mi.Mesh is null) continue;
            var local = Transform3D.Identity;
            for (Node? n = mi; n is not null && n != model; n = n.GetParent()) if (n is Node3D n3) local = n3.Transform * local;
            _lampLocal[lamp] = local;
            var mesh = (Mesh)mi.Mesh.Duplicate();
            for (var i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                var src = mi.GetSurfaceOverrideMaterial(i) ?? mesh.SurfaceGetMaterial(i);
                if (src is not ShaderMaterial sm) continue;
                var lit = (ShaderMaterial)sm.Duplicate();
                lit.SetShaderParameter("lit", 1f);
                lit.SetShaderParameter("cutaway", false);
                mesh.SurfaceSetMaterial(i, lit);
            }
            _lamps[lamp] = Batch($"Lamps_{names[lamp]}", mesh, false);
            AddChild(_lamps[lamp]);
        }
        model.Free();
    }
}
