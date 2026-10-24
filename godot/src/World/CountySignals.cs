using Flash.App;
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
    private readonly MultiMeshInstance3D?[] _lamps = new MultiMeshInstance3D?[3];   // red, amber, green: lit
    private readonly MultiMeshInstance3D?[] _dark = new MultiMeshInstance3D?[3];    // and dark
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
        _stopLines.Clear();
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
            // the stop line: behind the crosswalk, which lies beyond the widest crossing road's sidewalk (CountyDetail.Crosswalks)
            j.StopBack = (float)edges.Max(e => e.Road.Width / 2 + CountyDetail.SidewalkWidth.GetValueOrDefault(e.Road.Kind, 2.5f)) + 4.6f;
            _junctions[node.Id] = j;
            // a light on the near right of each approach, facing the cars that come; a stop line across its lanes
            foreach (var e in edges)
            {
                {
                    var o0 = Out(e);
                    var tw = new Vector3((float)-o0.X, 0, (float)-o0.Z);
                    var rt = new Vector3(-tw.Z, 0, tw.X);
                    var mid = j.At - tw * j.StopBack;
                    var (lanes, inner) = RoadGraph.LanesOf(e.Road.Kind, e.Road.Width);
                    float a = (float)(inner - 1.7), b = (float)(inner + 3.5 * (lanes - 1) + 1.7);
                    _stopLines.Add((mid + rt * a, mid + rt * b, tw));
                }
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
        BuildStopLines();
        // the poles' collision (Lou rides into them, not through)
        _poles?.QueueFree();
        _poles = new StaticBody3D { Name = "Poles", CollisionLayer = 1, CollisionMask = 0 };
        var pole = new CylinderShape3D { Radius = 0.2f, Height = 4f };
        foreach (var (_, _, xf) in _heads) _poles.AddChild(new CollisionShape3D { Shape = pole, Position = xf.Origin + Vector3.Up * 2f });
        AddChild(_poles);
        GD.Print($"county signals: {_junctions.Count} junctions, {_heads.Count} lights ({Model})");
    }

    private StaticBody3D? _poles;

    /// <summary>The mast-arm signal over the lanes when the kit has it (it reads from the high camera), else the pole light.</summary>
    private static string Model => Kit.Exists("signal_mast") ? "signal_mast" : "traffic_light";

    private readonly List<(Vector3 A, Vector3 B, Vector3 Along)> _stopLines = new();
    private MeshInstance3D? _lines;

    /// <summary>The painted stop lines (0.4 m bars across each approach's lanes), one mesh.</summary>
    private void BuildStopLines()
    {
        _lines?.QueueFree();
        _lines = null;
        if (_stopLines.Count == 0) return;
        var v = new List<Vector3>();
        foreach (var (a, b, along) in _stopLines)
        {
            var h = along * 0.2f; var up = Vector3.Up * 0.04f;
            Vector3 A0 = a - h + up, A1 = a + h + up, B0 = b - h + up, B1 = b + h + up;
            // (whichever way the bar runs, a face toward the sky)
            if ((B0 - A0).Cross(B1 - A0).Y < 0) v.AddRange(new[] { A0, B0, B1, A0, B1, A1 });
            else v.AddRange(new[] { A0, B1, B0, A0, A1, B1 });
        }
        var arr = new Godot.Collections.Array();
        arr.Resize((int)Mesh.ArrayType.Max);
        arr[(int)Mesh.ArrayType.Vertex] = v.ToArray();
        arr[(int)Mesh.ArrayType.Normal] = v.Select(_ => Vector3.Up).ToArray();
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arr);
        _lines = new MeshInstance3D
        {
            Name = "StopLines", Mesh = mesh, Layers = County.Layer, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = Surfaces.Plain("paint", new Color("#f2efe6")), VisibilityRangeEnd = 600,
        };
        _stopLines.Clear();
        AddChild(_lines);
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
            if (Settings.Harness) GD.Print($"county signals: {_near.Count} lights near {here}");
            _phaseKey = -1;
        }
        var key = (int)(_clock / 0.5);
        if (key == _phaseKey) return;
        _phaseKey = key;
        for (var lamp = 0; lamp < 3; lamp++)
        {
            if (_lamps[lamp] is not { } lit || _dark[lamp] is not { } dark) continue;
            var want = lamp;   // 0 red, 1 amber, 2 green: the State values
            Fill(lit, _near.Where(h => State(h.J, h.Axis).State == want).Select(h => h.Xf * _lampLocal[lamp]));
            Fill(dark, _near.Where(h => State(h.J, h.Axis).State != want).Select(h => h.Xf * _lampLocal[lamp]));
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
    /// The light's merged body without its lamps, and each lamp's own mesh twice, lit and dark,
    /// where it sits in the model: a head's lamp is drawn once, from the lit or the dark set (the
    /// lit one laid over a dark one in the body flickered).
    /// </summary>
    private void BuildMeshes()
    {
        string[] names = { "red", "amber", "green" };
        if (KitBatch.Parts(Model, names) is not { Length: > 0 } parts) return;
        MultiMeshInstance3D Batch(string name, Mesh mesh, bool shadow) => new()
        {
            Name = name, Layers = County.Layer, Visible = false,
            CastShadow = shadow ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
            Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = 64, VisibleInstanceCount = 0 },
        };
        _bodies = Batch("Lights", parts[0].Mesh, true);
        AddChild(_bodies);
        var model = Kit.Instance(Model, Vector3.One);
        for (var lamp = 0; lamp < 3; lamp++)
        {
            if (model.FindChild(names[lamp], true, false) is not MeshInstance3D mi || mi.Mesh is null) continue;
            var local = Transform3D.Identity;
            for (Node? n = mi; n is not null && n != model; n = n.GetParent()) if (n is Node3D n3) local = n3.Transform * local;
            _lampLocal[lamp] = local;
            Mesh Copy(float lit)
            {
                var mesh = (Mesh)mi.Mesh.Duplicate();
                for (var i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    if ((mi.GetSurfaceOverrideMaterial(i) ?? mesh.SurfaceGetMaterial(i)) is not ShaderMaterial sm) continue;
                    var m = (ShaderMaterial)sm.Duplicate();
                    m.SetShaderParameter("lit", lit);
                    m.SetShaderParameter("cutaway", false);
                    mesh.SurfaceSetMaterial(i, m);
                }
                return mesh;
            }
            _lamps[lamp] = Batch($"Lamps_{names[lamp]}", Copy(1f), false);
            _dark[lamp] = Batch($"Dark_{names[lamp]}", Copy(0.06f), false);
            AddChild(_lamps[lamp]);
            AddChild(_dark[lamp]);
        }
        model.Free();
    }
}
