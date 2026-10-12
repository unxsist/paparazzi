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
    [Export] public float Distance = 34f;
    [Export] public float MinFov = 18f;
    [Export] public float MaxFov = 42f;
    /// <summary>0 wide, 1 tight.</summary>
    [Export] public float Zoom = 0.3f;
    [Export] public float OrbitSpeed = 2.0f;
    [Export] public float Follow = 8f;

    public Node3D? Target { get; set; }
    public Camera3D Camera { get; private set; } = null!;
    public float Yaw { get; private set; }
    public void SetYaw(float yaw) => Yaw = yaw;
    private Node3D _tilt = null!;

    public override void _Ready()
    {
        _tilt = new Node3D { Name = "Tilt" };
        AddChild(_tilt);
        // No spring arm: the boom keeps the camera above every roofline on purpose, so nothing is in the way.
        Camera = new Camera3D { Name = "RoamCamera", Fov = 38, Near = 1f, Far = 600 };
        _tilt_shift = new CameraAttributesPractical { DofBlurFarEnabled = true, DofBlurNearEnabled = true, DofBlurAmount = 0.045f };
        Camera.Attributes = _tilt_shift;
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
        UpdateCutaway();
    }

    private CameraAttributesPractical _tilt_shift = null!;

    /// <summary>
    /// The see-through hole: tells the surface shader where Lou is on screen and how far away, so
    /// geometry in front of him dissolves in a soft circle. Off while the viewfinder is up.
    /// </summary>
    private void UpdateCutaway()
    {
        var on = Target is not null && Camera.Current;
        if (!on) { RenderingServer.GlobalShaderParameterSet("cut_params", new Vector4(0, 0, 0, 0)); return; }
        var head = Target!.GlobalPosition + Vector3.Up * 1.0f;
        var size = GetViewport().GetVisibleRect().Size;
        var screen = Camera.UnprojectPosition(head) / size;
        var depth = -(Camera.GlobalTransform.AffineInverse() * head).Z;
        var radius = 0.13f * (38f / Camera.Fov);
        RenderingServer.GlobalShaderParameterSet("cut_params", new Vector4(screen.X, screen.Y, radius, depth));
        // Subtle tilt-shift: sharp around Lou, softening toward the top and bottom of the frame.
        var dist = Camera.GlobalPosition.DistanceTo(Target.GlobalPosition);
        _tilt_shift.DofBlurFarDistance = dist + 9; _tilt_shift.DofBlurFarTransition = 22;
        _tilt_shift.DofBlurNearDistance = Mathf.Max(1, dist - 9); _tilt_shift.DofBlurNearTransition = 8;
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
