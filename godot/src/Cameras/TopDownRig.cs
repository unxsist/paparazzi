using Godot;

namespace Flash.Cameras;

/// <summary>
/// The roaming camera: a pivot that follows the player, a tilt of about 55 degrees, a camera on a
/// boom. Q/E and the right stick orbit, the wheel and the d-pad zoom. Built in code so the scene
/// file stays trivial.
/// </summary>
public partial class TopDownRig : Node3D
{
    [Export] public float Pitch = 65f;
    /// <summary>Boom length. Kept long enough that the camera stays above the 14 m rooflines; zoom is by field of view.</summary>
    [Export] public float Distance = 19f;
    [Export] public float MinFov = 22f;
    [Export] public float MaxFov = 46f;
    /// <summary>0 wide, 1 tight.</summary>
    [Export] public float Zoom = 0.35f;
    [Export] public float OrbitSpeed = 2.0f;
    [Export] public float Follow = 8f;

    public Node3D? Target { get; set; }
    public Camera3D Camera { get; private set; } = null!;
    public float Yaw { get; private set; }
    private Node3D _tilt = null!;

    public override void _Ready()
    {
        _tilt = new Node3D { Name = "Tilt" };
        AddChild(_tilt);
        // No spring arm: the boom keeps the camera above every roofline on purpose, so nothing is in the way.
        Camera = new Camera3D { Name = "RoamCamera", Fov = 38, Near = 0.3f, Far = 400 };
        _tilt.AddChild(Camera);
        Apply();
    }

    public override void _Process(double delta)
    {
        var dt = (float)delta;
        var orbit = Input.GetAxis("cam_rotate_left", "cam_rotate_right");
        if (Mathf.Abs(orbit) > 0.01f) Yaw -= orbit * OrbitSpeed * dt;
        if (!Input.IsActionPressed("aim"))
        {
            if (Input.IsActionJustPressed("cam_zoom_in")) Zoom = Mathf.Min(1, Zoom + 0.12f);
            if (Input.IsActionJustPressed("cam_zoom_out")) Zoom = Mathf.Max(0, Zoom - 0.12f);
        }
        if (Target is not null)
        {
            var goal = Target.GlobalPosition;
            GlobalPosition = GlobalPosition.Lerp(goal, 1 - Mathf.Exp(-Follow * dt));
        }
        Apply();
        FadeOccluders();
    }

    private readonly HashSet<Node3D> _faded = new();

    /// <summary>Anything with a "visual" meta (buildings) between the camera and Lou turns mostly transparent.</summary>
    private void FadeOccluders()
    {
        if (Target is null) return;
        var space = GetWorld3D().DirectSpaceState;
        var from = Camera.GlobalPosition;
        var head = Target.GlobalPosition + Vector3.Up * 1.2f;
        var now = new HashSet<Node3D>();
        foreach (var offset in new[] { Vector3.Zero, new Vector3(0.8f, 0, 0), new Vector3(-0.8f, 0, 0), new Vector3(0, 0, 0.8f), new Vector3(0, 0, -0.8f) })
        {
            var query = PhysicsRayQueryParameters3D.Create(from, head + offset, 1);
            if (Target is CollisionObject3D co) query.Exclude = new Godot.Collections.Array<Rid> { co.GetRid() };
            // Walk through every blocker along the ray.
            for (var step = 0; step < 4; step++)
            {
                var hit = space.IntersectRay(query);
                if (hit.Count == 0) break;
                var collider = hit["collider"].AsGodotObject() as Node;
                if (collider is not null && collider.HasMeta("visual") && collider.GetMeta("visual").AsGodotObject() is Node3D visual) now.Add(visual);
                var pos = hit["position"].AsVector3();
                query.From = pos + (head + offset - pos).Normalized() * 0.05f;
                if (collider is CollisionObject3D c) { var ex = query.Exclude; ex.Add(c.GetRid()); query.Exclude = ex; }
            }
        }
        foreach (var v in _faded.Where(v => !now.Contains(v)).ToList()) { SetFade(v, 0); _faded.Remove(v); }
        foreach (var v in now) { SetFade(v, 0.92f); _faded.Add(v); }
    }

    /// <summary>Cutaway: the blocker stops drawing but keeps casting its shadow, in every renderer.</summary>
    private static void SetFade(Node3D visual, float transparency)
    {
        var meshes = visual.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>().ToList();
        if (visual is GeometryInstance3D self) meshes.Add(self);
        foreach (var g in meshes)
            g.CastShadow = transparency > 0 ? GeometryInstance3D.ShadowCastingSetting.ShadowsOnly : GeometryInstance3D.ShadowCastingSetting.On;
    }

    private void Apply()
    {
        Rotation = new Vector3(0, Yaw, 0);
        _tilt.Rotation = new Vector3(-Mathf.DegToRad(Pitch), 0, 0);
        Camera.Position = new Vector3(0, 0, Distance);
        Camera.Fov = Mathf.Lerp(MaxFov, MinFov, Zoom);
    }

    /// <summary>The camera's forward on the ground plane: what "move_forward" means.</summary>
    public Vector3 GroundForward => new Vector3(-Mathf.Sin(Yaw), 0, -Mathf.Cos(Yaw)).Normalized();
    public Vector3 GroundRight => new Vector3(Mathf.Cos(Yaw), 0, -Mathf.Sin(Yaw)).Normalized();
}
