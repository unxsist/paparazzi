namespace Flash.Sim.World;

/// <summary>
/// The county's roads as a network: junctions where roads meet at the same height (a freeway deck
/// over a street is no junction), the pieces between them as edges with lanes, routes between any
/// two points. Traffic drives it, the GPS draws it, people walk beside it. Built from a layout (and
/// the hand-built street, passed in as an extra road), so the same county gives the same network.
/// </summary>
public sealed class RoadGraph
{
    public sealed class Node
    {
        public int Id { get; init; }
        public Vec2 At { get; init; }
        public double Height { get; init; }
        public List<int> Edges { get; } = new();
        /// <summary>Where a road leaves the county's network into the hand-built street (traffic hands over here).</summary>
        public bool Portal { get; set; }
    }

    /// <summary>A road between two nodes, as a polyline from A to B with its heights.</summary>
    public sealed class Edge
    {
        public int Id { get; init; }
        public int A { get; init; }
        public int B { get; init; }
        public Road Road { get; init; } = null!;
        public IReadOnlyList<Vec2> Points { get; init; } = Array.Empty<Vec2>();
        public IReadOnlyList<double> Heights { get; init; } = Array.Empty<double>();
        /// <summary>Arc length at each point.</summary>
        public IReadOnlyList<double> S { get; init; } = Array.Empty<double>();
        public double Length => S[^1];
        /// <summary>Lanes each way.</summary>
        public int Lanes { get; init; }
        /// <summary>Metres from the centreline to the middle of the inner lane (each further lane 3.5 m out).</summary>
        public double LaneInner { get; init; }
        /// <summary>Cruising speed, m/s.</summary>
        public double Speed { get; init; }

        public int Other(int node) => node == A ? B : A;

        /// <summary>Point, height and direction (A to B) at arc length s.</summary>
        public (Vec2 P, double H, Vec2 Dir) At(double s)
        {
            s = Math.Clamp(s, 0, Length);
            var i = Index(s);
            var seg = S[i + 1] - S[i];
            var t = seg > 1e-9 ? (s - S[i]) / seg : 0;
            var dir = (Points[i + 1] - Points[i]).Normalized();
            return (Vec2.Lerp(Points[i], Points[i + 1], t), Heights[i] + (Heights[i + 1] - Heights[i]) * t, dir);
        }

        /// <summary>The segment arc length s falls in.</summary>
        public int Index(double s)
        {
            int lo = 0, hi = S.Count - 2;
            while (lo < hi)
            {
                var mid = (lo + hi + 1) / 2;
                if (S[mid] <= s) lo = mid; else hi = mid - 1;
            }
            return lo;
        }

        /// <summary>The middle of lane <paramref name="lane"/> (0 inner), driving forward (A to B) or back, at arc length s along A to B.</summary>
        public (Vec2 P, double H, Vec2 Dir) Lane(double s, int lane, bool forward)
        {
            var (p, h, d) = At(s);
            var travel = forward ? d : d * -1;
            var right = new Vec2(-travel.Z, travel.X);   // right-hand traffic: X east, Z south, so right of north (0,-1) is east (1,0)
            return (p + right * (LaneInner + 3.5 * lane), h, travel);
        }
    }

    public IReadOnlyList<Node> Nodes => _nodes;
    public IReadOnlyList<Edge> Edges => _edges;

    private readonly List<Node> _nodes = new();
    private readonly List<Edge> _edges = new();
    private readonly Dictionary<(int, int), List<(int Edge, int Seg)>> _grid = new();
    private const double Cell = 64;
    /// <summary>Roads meeting within this height of each other join; further apart one passes over the other.</summary>
    public const double JoinHeight = 2.0;

    public static double SpeedOf(RoadKind kind) => kind switch
    {
        RoadKind.Freeway => 27, RoadKind.Boulevard => 15, RoadKind.Avenue => 13.5, RoadKind.Street => 11.5, _ => 8.5,
    };

    /// <summary>Lanes each way and the inner lane's offset for a road of this width.</summary>
    public static (int Lanes, double Inner) LanesOf(RoadKind kind, double width)
    {
        var median = width >= 24 ? 2.0 : 0;
        var lanes = Math.Clamp((int)Math.Floor((width / 2 - median - 1) / 3.5), 1, 3);
        if (kind == RoadKind.Lane) lanes = 1;
        return (lanes, median + 1.75);
    }

    public static RoadGraph Build(CountyLayout layout, IEnumerable<Road>? extra = null)
    {
        var g = new RoadGraph();
        var handBuilt = layout.Def.HandBuilt.Select(h => new Road(h.Id, h.Kind, h.Width, h.Points, false, h.Points.Select(_ => 0.0).ToList()));
        var roads = layout.Roads.Where(r => r.Kind != RoadKind.Channel && r.Points.Count >= 2).Concat(handBuilt).Concat(extra ?? Array.Empty<Road>()).ToList();
        // each road as an open polyline with heights and arc lengths (a loop repeats its first point)
        var lines = roads.Select(r =>
        {
            var pts = r.Points.ToList();
            var hs = Enumerable.Range(0, pts.Count).Select(r.HeightAt).ToList();
            if (r.Closed && Vec2.Distance(pts[0], pts[^1]) > 0.5) { pts.Add(pts[0]); hs.Add(hs[0]); }
            var s = new List<double> { 0 };
            for (var i = 1; i < pts.Count; i++) s.Add(s[^1] + Vec2.Distance(pts[i - 1], pts[i]));
            return (Road: r, P: pts, H: hs, S: s);
        }).ToList();
        // segments bucketed for the crossing tests
        var cells = new Dictionary<(int, int), List<(int R, int I)>>();
        for (var r = 0; r < lines.Count; r++)
            for (var i = 0; i < lines[r].P.Count - 1; i++)
                foreach (var c in CellsOf(lines[r].P[i], lines[r].P[i + 1], 0))
                {
                    if (!cells.TryGetValue(c, out var l)) cells[c] = l = new();
                    l.Add((r, i));
                }
        double HeightAt(int r, int i, double t) => lines[r].H[i] + (lines[r].H[i + 1] - lines[r].H[i]) * t;
        var cuts = lines.Select(l => new List<(double S, Vec2 P, double H)> { (0, l.P[0], l.H[0]), (l.S[^1], l.P[^1], l.H[^1]) }).ToList();
        // where two roads cross at the same height
        var seen = new HashSet<(int, int, int, int)>();
        foreach (var list in cells.Values)
            for (var a = 0; a < list.Count; a++)
                for (var b = a + 1; b < list.Count; b++)
                {
                    var (ra, ia) = list[a]; var (rb, ib) = list[b];
                    if (ra == rb && Math.Abs(ia - ib) <= 1) continue;
                    var key = ra < rb || (ra == rb && ia < ib) ? (ra, ia, rb, ib) : (rb, ib, ra, ia);
                    if (!seen.Add(key)) continue;
                    if (Intersect(lines[ra].P[ia], lines[ra].P[ia + 1], lines[rb].P[ib], lines[rb].P[ib + 1]) is not { } x) continue;
                    var ha = HeightAt(ra, ia, x.Ta); var hb = HeightAt(rb, ib, x.Tb);
                    if (Math.Abs(ha - hb) > JoinHeight) continue;
                    var p = Vec2.Lerp(lines[ra].P[ia], lines[ra].P[ia + 1], x.Ta);
                    cuts[ra].Add((lines[ra].S[ia] + (lines[ra].S[ia + 1] - lines[ra].S[ia]) * x.Ta, p, ha));
                    cuts[rb].Add((lines[rb].S[ib] + (lines[rb].S[ib + 1] - lines[rb].S[ib]) * x.Tb, p, ha));
                }
        // where a road ends on (or just short of) another: a T junction
        for (var r = 0; r < lines.Count; r++)
        {
            if (lines[r].Road.Closed) continue;
            foreach (var end in new[] { 0, lines[r].P.Count - 1 })
            {
                var p = lines[r].P[end]; var h = lines[r].H[end];
                var reach = lines[r].Road.Width / 2 + 6;
                (int R, int I, double T, double D)? best = null;
                foreach (var c in CellsOf(p, p, reach))
                    if (cells.TryGetValue(c, out var list))
                        foreach (var (q, i) in list)
                        {
                            if (q == r) continue;
                            var (d, t) = Geo.SegmentDistance(p, lines[q].P[i], lines[q].P[i + 1]);
                            if (d > lines[q].Road.Width / 2 + reach || (best is { } bb && d >= bb.D)) continue;
                            if (Math.Abs(HeightAt(q, i, t) - h) > JoinHeight) continue;
                            best = (q, i, t, d);
                        }
                if (best is not { } b) continue;
                var at = Vec2.Lerp(lines[b.R].P[b.I], lines[b.R].P[b.I + 1], b.T);
                cuts[b.R].Add((lines[b.R].S[b.I] + (lines[b.R].S[b.I + 1] - lines[b.R].S[b.I]) * b.T, at, HeightAt(b.R, b.I, b.T)));
                // the end joins there: its own cut moves onto the other road
                var own = cuts[r].FindIndex(c => Math.Abs(c.S - (end == 0 ? 0 : lines[r].S[^1])) < 1e-6);
                cuts[r][own] = (cuts[r][own].S, at, cuts[r][own].H);
            }
        }
        // nodes (cuts within 4 m and 2 m of height are one), then the edges between consecutive cuts
        var nodeGrid = new Dictionary<(int, int), List<int>>();
        int NodeAt(Vec2 p, double h)
        {
            var k = ((int)Math.Floor(p.X / 8), (int)Math.Floor(p.Z / 8));
            for (var dx = -1; dx <= 1; dx++)
                for (var dz = -1; dz <= 1; dz++)
                    if (nodeGrid.TryGetValue((k.Item1 + dx, k.Item2 + dz), out var ids))
                        foreach (var id in ids)
                            if (Vec2.Distance(g._nodes[id].At, p) < 4 && Math.Abs(g._nodes[id].Height - h) < JoinHeight) return id;
            var n = new Node { Id = g._nodes.Count, At = p, Height = h };
            g._nodes.Add(n);
            if (!nodeGrid.TryGetValue(k, out var here)) nodeGrid[k] = here = new();
            here.Add(n.Id);
            return n.Id;
        }
        for (var r = 0; r < lines.Count; r++)
        {
            var (road, pts, hs, s) = lines[r];
            var ordered = cuts[r].OrderBy(c => c.S).ToList();
            var (lanes, inner) = LanesOf(road.Kind, road.Width);
            var prev = ordered[0];
            var prevNode = NodeAt(prev.P, prev.H);
            for (var c = 1; c < ordered.Count; c++)
            {
                var cur = ordered[c];
                if (cur.S - prev.S < 0.5) continue;
                var node = NodeAt(cur.P, cur.H);
                if (node == prevNode && cur.S - prev.S < 10) { prev = cur; continue; }
                // the polyline from prev.S to cur.S, its ends where the cuts put them
                var ep = new List<Vec2> { g._nodes[prevNode].At };
                var eh = new List<double> { prev.H };
                for (var i = 0; i < pts.Count; i++)
                    if (s[i] > prev.S + 0.25 && s[i] < cur.S - 0.25) { ep.Add(pts[i]); eh.Add(hs[i]); }
                ep.Add(g._nodes[node].At); eh.Add(cur.H);
                var es = new List<double> { 0 };
                for (var i = 1; i < ep.Count; i++) es.Add(es[^1] + Vec2.Distance(ep[i - 1], ep[i]));
                if (es[^1] < 0.5) { prev = cur; continue; }
                var e = new Edge { Id = g._edges.Count, A = prevNode, B = node, Road = road, Points = ep, Heights = eh, S = es, Lanes = lanes, LaneInner = inner, Speed = SpeedOf(road.Kind) };
                g._edges.Add(e);
                g._nodes[prevNode].Edges.Add(e.Id);
                if (node != prevNode) g._nodes[node].Edges.Add(e.Id);
                prev = cur; prevNode = node;
            }
        }
        for (var e = 0; e < g._edges.Count; e++)
            for (var i = 0; i < g._edges[e].Points.Count - 1; i++)
                foreach (var c in CellsOf(g._edges[e].Points[i], g._edges[e].Points[i + 1], 0))
                {
                    if (!g._grid.TryGetValue(c, out var l)) g._grid[c] = l = new();
                    l.Add((e, i));
                }
        return g;
    }

    private static IEnumerable<(int, int)> CellsOf(Vec2 a, Vec2 b, double grow)
    {
        for (var cx = (int)Math.Floor((Math.Min(a.X, b.X) - grow) / Cell); cx <= (int)Math.Floor((Math.Max(a.X, b.X) + grow) / Cell); cx++)
            for (var cz = (int)Math.Floor((Math.Min(a.Z, b.Z) - grow) / Cell); cz <= (int)Math.Floor((Math.Max(a.Z, b.Z) + grow) / Cell); cz++)
                yield return (cx, cz);
    }

    /// <summary>Where segments ab and cd cross: the parameter along each (ends included).</summary>
    private static (double Ta, double Tb)? Intersect(Vec2 a, Vec2 b, Vec2 c, Vec2 d)
    {
        var r = b - a; var s = d - c;
        var den = r.X * s.Z - r.Z * s.X;
        if (Math.Abs(den) < 1e-9) return null;
        var q = c - a;
        var t = (q.X * s.Z - q.Z * s.X) / den;
        var u = (q.X * r.Z - q.Z * r.X) / den;
        return t is >= 0 and <= 1 && u is >= 0 and <= 1 ? (t, u) : null;
    }

    /// <summary>The nearest point on any edge to p: the edge, the arc length there, the distance (null when nothing is within <paramref name="reach"/> m).</summary>
    public (Edge Edge, double S, double D)? Nearest(Vec2 p, double reach = 400, Func<Edge, bool>? accept = null)
    {
        (Edge, double, double)? best = null;
        for (var r = Cell; ; r += Cell)
        {
            foreach (var c in CellsOf(p, p, r))
                if (_grid.TryGetValue(c, out var list))
                    foreach (var (e, i) in list)
                    {
                        var edge = _edges[e];
                        if (accept is not null && !accept(edge)) continue;
                        var (d, t) = Geo.SegmentDistance(p, edge.Points[i], edge.Points[i + 1]);
                        if (best is { } b && d >= b.Item3) continue;
                        best = (edge, edge.S[i] + (edge.S[i + 1] - edge.S[i]) * t, d);
                    }
            if (best is { } found && found.Item3 <= r - Cell) return found;
            if (r >= reach) return best is { } last && last.Item3 <= reach ? last : null;
        }
    }

    /// <summary>
    /// The quickest way by road from one point to another (A* over the nodes, each edge's length over
    /// its speed), as a polyline from the road nearest the start to the road nearest the end; null when
    /// they are not connected.
    /// </summary>
    public List<Vec2>? Route(Vec2 from, Vec2 to)
    {
        // from and to the nearest street (a freeway overhead is no way in)
        static bool Street(Edge e) => e.Road.Kind != RoadKind.Freeway;
        if (Nearest(from, accept: Street) is not { } start || Nearest(to, accept: Street) is not { } goal) return null;
        if (start.Edge == goal.Edge)
            return Slice(start.Edge, start.S, goal.S);
        // the start's two ends are where the search begins, at the cost of getting there
        var dist = new Dictionary<int, double>();
        var came = new Dictionary<int, (int From, int Edge)>();
        var open = new PriorityQueue<int, double>();
        double H(int n) => Vec2.Distance(_nodes[n].At, goal.Edge.At(goal.S).P) / SpeedOf(RoadKind.Freeway);
        void Seed(int node, double cost)
        {
            if (dist.TryGetValue(node, out var d) && d <= cost) return;
            dist[node] = cost; came[node] = (-1, start.Edge.Id);
            open.Enqueue(node, cost + H(node));
        }
        Seed(start.Edge.A, start.S / start.Edge.Speed);
        Seed(start.Edge.B, (start.Edge.Length - start.S) / start.Edge.Speed);
        var goalCost = new Dictionary<int, double> { [goal.Edge.A] = goal.S / goal.Edge.Speed, [goal.Edge.B] = (goal.Edge.Length - goal.S) / goal.Edge.Speed };
        var best = double.MaxValue; var bestEnd = -1;
        var closed = new HashSet<int>();
        while (open.TryDequeue(out var n, out var f))
        {
            if (f >= best) break;
            if (!closed.Add(n)) continue;
            if (goalCost.TryGetValue(n, out var tail) && dist[n] + tail < best) { best = dist[n] + tail; bestEnd = n; }
            foreach (var eid in _nodes[n].Edges)
            {
                var e = _edges[eid];
                var m = e.Other(n);
                var cost = dist[n] + e.Length / e.Speed;
                if (dist.TryGetValue(m, out var old) && old <= cost) continue;
                dist[m] = cost; came[m] = (n, eid);
                open.Enqueue(m, cost + H(m));
            }
        }
        if (bestEnd < 0) return null;
        // back from the end node to the start edge
        var path = new List<(int Node, int Edge)>();
        for (var n = bestEnd; came[n].From >= 0; n = came[n].From) path.Add((n, came[n].Edge));
        path.Reverse();
        var first = path.Count > 0 ? path[0].Edge : -1;
        var firstNode = path.Count > 0 ? _edges[first].Other(path[0].Node) : bestEnd;
        var line = Slice(start.Edge, start.S, firstNode == start.Edge.A ? 0 : start.Edge.Length);
        foreach (var (node, eid) in path)
        {
            var e = _edges[eid];
            var forward = e.B == node;
            line.AddRange(Slice(e, forward ? 0 : e.Length, forward ? e.Length : 0).Skip(1));
        }
        line.AddRange(Slice(goal.Edge, bestEnd == goal.Edge.A ? 0 : goal.Edge.Length, goal.S).Skip(1));
        return line;
    }

    /// <summary>An edge's polyline from arc length s0 to s1 (either way round).</summary>
    public static List<Vec2> Slice(Edge e, double s0, double s1)
    {
        var line = new List<Vec2> { e.At(s0).P };
        if (s0 <= s1) { for (var i = 0; i < e.Points.Count; i++) if (e.S[i] > s0 && e.S[i] < s1) line.Add(e.Points[i]); }
        else for (var i = e.Points.Count - 1; i >= 0; i--) if (e.S[i] < s0 && e.S[i] > s1) line.Add(e.Points[i]);
        line.Add(e.At(s1).P);
        return line;
    }

    /// <summary>The nodes reachable from a node (for tests: how connected the network is).</summary>
    public HashSet<int> Reachable(int from)
    {
        var seen = new HashSet<int> { from };
        var stack = new Stack<int>();
        stack.Push(from);
        while (stack.Count > 0)
            foreach (var e in _nodes[stack.Pop()].Edges)
                foreach (var k in new[] { _edges[e].A, _edges[e].B }) if (seen.Add(k)) stack.Push(k);
        return seen;
    }
}
