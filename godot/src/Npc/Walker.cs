using Godot;

namespace Flash.Npc;

/// <summary>
/// Path following on the Boulevard's navigation mesh with local avoidance, for anyone who walks
/// on their own. Returns the horizontal velocity to use this frame. Before the map is ready it
/// walks straight.
/// </summary>
public sealed class Walker
{
    private readonly CharacterBody3D _body;
    private readonly NavigationAgent3D _agent;
    private Vector3 _safe;
    private bool _hasSafe;
    private Vector3 _target = new(float.NaN, 0, 0);
    private int _stepsSinceTarget;

    /// <summary>Collision layers: 1 world, 2 characters that matter (Lou, celebrities, guards, rivals), 4 bystanders.</summary>
    public const uint Bystanders = 4;

    public Walker(CharacterBody3D body, float radius = 0.32f, float maxSpeed = 4f, bool avoid = true, float priority = 0.5f)
    {
        _body = body;
        _agent = new NavigationAgent3D
        {
            Radius = radius, Height = 1.8f, MaxSpeed = maxSpeed, PathDesiredDistance = 0.6f, TargetDesiredDistance = 0.45f,
            AvoidanceEnabled = avoid, NeighborDistance = 5, MaxNeighbors = 10, TimeHorizonAgents = 1.0f, TimeHorizonObstacles = 0.5f,
            PathMaxDistance = 3, AvoidancePriority = priority,
        };
        body.AddChild(_agent);
        _agent.VelocityComputed += v => { _safe = new Vector3(v.X, 0, v.Z); _hasSafe = true; };
    }

    private static bool MapReady => Flash.World.Boulevard.NavReady;

    /// <summary>True once the path to the current target is done (reached, or as close as the mesh allows).
    /// Only after the target has been planned for a few frames, so a new goal never reads as reached.</summary>
    public bool Finished => MapReady && !float.IsNaN(_target.X) && _stepsSinceTarget > 3 && _agent.IsNavigationFinished();

    public Vector3 Step(Vector3 target, float speed)
    {
        target.Y = _body.GlobalPosition.Y;
        if (float.IsNaN(_target.X) || _target.DistanceTo(target) > 0.3f) { _target = target; _agent.TargetPosition = target; _stepsSinceTarget = 0; }
        else _stepsSinceTarget++;
        Vector3 desired;
        if (!MapReady)
        {
            var d = target - _body.GlobalPosition; d.Y = 0;
            desired = d.LengthSquared() > 0.04f ? d.Normalized() * speed : Vector3.Zero;
        }
        else if (OffMesh(out var back))
        {
            // Pushed off the walkable area (a crowd, a car door): walk straight back onto it.
            desired = back * speed;
            _agent.Velocity = Vector3.Zero;
            return desired;
        }
        else if (_agent.IsNavigationFinished()) desired = Vector3.Zero;
        else
        {
            var next = _agent.GetNextPathPosition() - _body.GlobalPosition; next.Y = 0;
            desired = next.LengthSquared() > 0.0001f ? next.Normalized() * speed : Vector3.Zero;
        }
        if (!_agent.AvoidanceEnabled) return desired;
        _agent.Velocity = desired;
        return _hasSafe && desired != Vector3.Zero ? _safe : desired;
    }

    private bool OffMesh(out Vector3 back)
    {
        var map = _agent.GetNavigationMap();
        var p = _body.GlobalPosition;
        var closest = NavigationServer3D.MapGetClosestPoint(map, p);
        var d = closest - p; d.Y = 0;
        back = d.LengthSquared() > 0.0001f ? d.Normalized() : Vector3.Zero;
        return d.Length() > 0.45f && d.Length() < 4f; // further than that is a bad query, not a stray walker
    }

    public void Stop()
    {
        if (_agent.AvoidanceEnabled) _agent.Velocity = Vector3.Zero;
        _hasSafe = false;
    }
}
