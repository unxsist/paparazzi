using Godot;

namespace Flash.Cameras;

/// <summary>
/// The roaming camera: a pivot that follows the player, a tilt of about 60 degrees, a camera on a
/// boom. Alive like GTA 1/2's: it looks ahead of where Lou is going, pulls back as he speeds up,
/// swings round behind the bike as it turns (not on foot: with camera-relative walking that
/// would chase itself in circles; never while you orbit by hand) and banks a touch into fast turns. Q/E and the right stick orbit, the wheel and
/// the d-pad zoom. Built in code so the scene file stays trivial. No depth of field: the whole frame
/// stays sharp. The rig moves every rendered frame (not on the physics tick), so it follows Lou's
/// interpolated position and is not interpolated itself.
/// </summary>
public partial class TopDownRig : Node3D
{
    [Export] public float Pitch = 62f;
    /// <summary>Boom length. Kept long enough that the camera stays above the 14 m rooflines; zoom is by field of view.</summary>
    [Export] public float Distance = 34f;
    [Export] public float MinFov = 18f;
    [Export] public float MaxFov = 42f;
    /// <summary>0 wide, 1 tight.</summary>
    [Export] public float Zoom = 0.42f;
    [Export] public float OrbitSpeed = 2.2f;
    [Export] public float Follow = 9f;
    /// <summary>Seconds of travel the view leads by (on foot, on the bike).</summary>
    [Export] public float LeadFoot = 0.45f;
    [Export] public float LeadBike = 0.8f;
    /// <summary>Extra field of view at full bike speed: the GTA pull-back.</summary>
    [Export] public float SpeedFov = 10f;
    [Export] public bool AutoYaw = true;
    /// <summary>Harness (--closeup): how far above Lou's feet the view centres.</summary>
    public float LookHeight { get; set; }
    /// <summary>The see-through hole's radius at the default field of view, in screen heights.</summary>
    [Export] public float CutRadius = 0.21f;

    /// <summary>
    /// The title screen (docs/art/concept/10_title.png): a lower, closer view down the boulevard,
    /// swaying a little, Lou right of centre (the menu is on the left); no input.
    /// </summary>
    public bool Attract { get; set; }
    [Export] public float AttractPitch = 42f;
    [Export] public float AttractFov = 29f;
    /// <summary>Closer than play's boom, with a wider lens: the near shopfronts loom, the street runs far off.</summary>
    [Export] public float AttractDistance = 36f;
    /// <summary>From over the street, looking west-north-west down the boulevard: the sidewalk runs
    /// diagonally up the frame, the shopfronts on the right, the road on the left.</summary>
    [Export] public float AttractYawDeg = 64f;
    /// <summary>Where the view centres, from Lou, in metres along the screen's right and forward.</summary>
    [Export] public Vector2 AttractOffset = new(-5.4f, 3.2f);
    private float _attractT;

    public Node3D? Target { get; set; }
    public Camera3D Camera { get; private set; } = null!;
    public float Yaw { get; private set; }
    public void SetYaw(float yaw) { Yaw = yaw; _manualHold = 3f; }
    private Node3D _tilt = null!;
    private Vector3 _lead;
    private float _speed01;            // smoothed ground speed, 0..1 of the bike's top speed
    private float _manualHold;         // seconds left before the auto swing may take over again
    private float _roll;
    private float _lastTargetYaw;

    public override void _Ready()
    {
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        _tilt = new Node3D { Name = "Tilt" };
        AddChild(_tilt);
        // No spring arm: the boom keeps the camera above every roofline on purpose, so nothing is in the way.
        Camera = new Camera3D { Name = "RoamCamera", Fov = 38, Near = 1f, Far = 600 };
        _tilt.AddChild(Camera);
        if (Target is not null) _lastTargetYaw = Target.GlobalRotation.Y;
        Apply();
    }

    /// <summary>
    /// A trackpad: two fingers sideways turn the view, up and down zoom, a pinch zooms (macOS sends
    /// these as gestures, not wheel clicks, so the wheel's zoom never fired there).
    /// </summary>
    public override void _UnhandledInput(InputEvent e)
    {
        if (Attract || Input.IsActionPressed(global::Flash.App.Names.Of("aim"))) return;
        switch (e)
        {
            case InputEventPanGesture pan:
                if (Mathf.Abs(pan.Delta.X) > Mathf.Abs(pan.Delta.Y) * 0.6f) { Yaw -= pan.Delta.X * 0.045f; _manualHold = 2.5f; }
                else Zoom = Mathf.Clamp(Zoom - pan.Delta.Y * 0.03f, 0, 1);
                GetViewport().SetInputAsHandled();
                break;
            case InputEventMagnifyGesture mag:
                Zoom = Mathf.Clamp(Zoom + (mag.Factor - 1f) * 1.5f, 0, 1);
                GetViewport().SetInputAsHandled();
                break;
        }
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("TopDownRig.frame");
        var dt = (float)delta;
        if (Attract)
        {
            _attractT += dt;
            Yaw = Mathf.DegToRad(AttractYawDeg) + 0.06f * Mathf.Sin(_attractT * 0.11f);
            _speed01 = 0; _roll = 0; _lead = Vector3.Zero;
            if (Target is not null) GlobalPosition = Target.GetGlobalTransformInterpolated().Origin + GroundRight * AttractOffset.X + GroundForward * AttractOffset.Y;
            Apply();
            UpdateCutaway();
            return;
        }
        var orbit = Input.GetAxis(global::Flash.App.Names.Of("cam_rotate_left"), global::Flash.App.Names.Of("cam_rotate_right"));
        if (Mathf.Abs(orbit) > 0.01f) { Yaw -= orbit * OrbitSpeed * dt; _manualHold = 2.5f; }
        _manualHold = Mathf.Max(0, _manualHold - dt);
        if (!Input.IsActionPressed(global::Flash.App.Names.Of("aim")))
        {
            if (Input.IsActionJustPressed(global::Flash.App.Names.Of("cam_zoom_in"))) Zoom = Mathf.Min(1, Zoom + 0.12f);
            if (Input.IsActionJustPressed(global::Flash.App.Names.Of("cam_zoom_out"))) Zoom = Mathf.Max(0, Zoom - 0.12f);
        }
        if (Target is not null)
        {
            var player = Target as Flash.Player.Player;
            var vel = (Target as CharacterBody3D)?.Velocity ?? Vector3.Zero;
            vel.Y = 0;
            var speed = vel.Length();
            var bike = player?.Mounted ?? false;
            _speed01 = Mathf.Lerp(_speed01, Mathf.Clamp(speed / 12.5f, 0, 1), 1 - Mathf.Exp(-2.5f * dt));
            // look ahead: the pivot leads Lou along his velocity, settling back when he stops
            var leadGoal = vel * (bike ? LeadBike : LeadFoot);
            if (leadGoal.Length() > 9f) leadGoal = leadGoal.Normalized() * 9f;
            _lead = _lead.Lerp(leadGoal, 1 - Mathf.Exp(-(leadGoal.Length() > _lead.Length() ? 2.2f : 1.4f) * dt));
            var goal = Target.GetGlobalTransformInterpolated().Origin + _lead + Vector3.Up * LookHeight;
            GlobalPosition = GlobalPosition.Lerp(goal, 1 - Mathf.Exp(-Follow * dt));

            if (AutoYaw && bike && player is not null && _manualHold <= 0 && speed > 1.2f)
            {
                // bring the bike's nose up the screen, faster the faster he rides (riding back
                // toward the camera turns it round only slowly, so a quick U-turn does not whip it)
                var heading = player.Facing with { Y = 0 };
                var wanted = Mathf.Atan2(-heading.X, -heading.Z);
                var off = Mathf.Abs(Mathf.AngleDifference(Yaw, wanted));
                var rate = 1.5f * Mathf.Clamp(speed / 5f, 0.3f, 1f) * (off > 2.4f ? 0.35f : 1f);
                Yaw = Mathf.LerpAngle(Yaw, wanted, 1 - Mathf.Exp(-rate * dt));
            }
            // bank a little into fast turns
            var ty = Target.GlobalRotation.Y;
            var yawRate = Mathf.AngleDifference(_lastTargetYaw, ty) / Mathf.Max(dt, 1e-4f);
            _lastTargetYaw = ty;
            var rollGoal = Mathf.Clamp(yawRate * 0.012f * _speed01 * 2f, -0.05f, 0.05f);
            _roll = Mathf.Lerp(_roll, rollGoal, 1 - Mathf.Exp(-3f * dt));
        }
        Apply();
        UpdateCutaway();
    }

    /// <summary>
    /// The see-through hole: tells the surface shader where Lou is on screen and how far away, so
    /// what stands in front of him dissolves in a circle with a soft rim (Look/Cutaway.cs). Off
    /// while the viewfinder is up and on the title.
    /// </summary>
    private void UpdateCutaway()
    {
        // the title's hero shot keeps everything whole, and so does a view from high over the county
        var on = Target is not null && Camera.Current && !Attract && Distance < 120;
        if (!on)
        {
            RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("cut_params"), Vector4.Zero);
            Flash.Look.Cutaway.Update(Camera, Vector2.Zero, 0, 0);
            return;
        }
        var feet = Target!.GetGlobalTransformInterpolated().Origin;
        var head = feet + Vector3.Up * 1.0f;
        var size = GetViewport().GetVisibleRect().Size;
        var px = Camera.UnprojectPosition(head);
        var depth = -(Camera.GlobalTransform.AffineInverse() * head).Z;
        // in screen heights: about 5 m across at Lou, whatever the zoom; clear in the middle, soft to the rim
        var radius = CutRadius * (38f / Camera.Fov);
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("cut_params"), new Vector4(px.X / size.X, px.Y / size.Y, radius, depth));
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("cut_floor"), feet.Y + 0.35f);
        Flash.Look.Cutaway.Update(Camera, px, radius * size.Y, depth);
    }

    /// <summary>The low view (the camera setting): pitch, boom and widest lens, nearer the title's framing.</summary>
    [Export] public float LowPitch = 47f;
    [Export] public float LowDistance = 31f;
    [Export] public float LowMaxFov = 36f;

    private void Apply()
    {
        Rotation = new Vector3(0, Yaw, 0);
        var low = !Attract && Flash.App.Settings.Current.CameraView == 1 && Pitch == 62f && Distance == 34f;   // (not under a harness --rig)
        // tighter zoom tilts down a little (more faces, less roof); speed tilts up (more street ahead)
        var pitch = Attract ? AttractPitch : (low ? LowPitch : Pitch) + Mathf.Lerp(2f, -6f, Zoom) + 6f * _speed01;
        _tilt.Rotation = new Vector3(-Mathf.DegToRad(pitch), 0, 0);
        Camera.Position = new Vector3(0, 0, Attract ? AttractDistance : low ? LowDistance : Distance);
        Camera.Rotation = new Vector3(0, 0, _roll);
        Camera.Fov = Attract ? AttractFov : Mathf.Lerp(low ? LowMaxFov : MaxFov, MinFov, Zoom) + SpeedFov * _speed01 * _speed01;
    }

    /// <summary>The camera's forward on the ground plane: what "move_forward" means.</summary>
    public Vector3 GroundForward => new Vector3(-Mathf.Sin(Yaw), 0, -Mathf.Cos(Yaw)).Normalized();
    public Vector3 GroundRight => new Vector3(Mathf.Cos(Yaw), 0, -Mathf.Sin(Yaw)).Normalized();
}
