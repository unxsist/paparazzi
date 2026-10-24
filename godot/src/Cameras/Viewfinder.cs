using Flash.App;
using Flash.Npc;
using Flash.Photo;
using Flash.Sim.Photo;
using Flash.World;
using Godot;

namespace Flash.Cameras;

/// <summary>
/// The first-person viewfinder at Lou's eye. Hold aim to raise it: the view swoops from the street
/// camera down to his eye in a fifth of a second, turning him toward the nearest star in front of
/// him on the way, and swoops back out when you let go. The mouse or right stick looks (the stick
/// slows over a star), the wheel zooms the lens, Z/X nudge focus, C/V change shutter speed, F
/// toggles the flash, the shutter takes a photo: the frame is captured, measured and scored by the sim.
/// </summary>
public partial class Viewfinder : Node3D
{
    public static readonly double[] Shutters = { 1.0 / 30, 1.0 / 60, 1.0 / 125, 1.0 / 250, 1.0 / 500, 1.0 / 1000 };

    [Export] public float MouseSensitivity = 0.0022f;
    [Export] public float StickSensitivity = 2.2f;

    public Flash.Player.Player Player { get; set; } = null!;
    public TopDownRig Rig { get; set; } = null!;
    public Camera3D Camera { get; private set; } = null!;
    public bool Active { get; private set; }
    public float FocalMm { get; private set; } = 50;
    public float FocusDistance { get; private set; } = 8;
    public bool Autofocus { get; private set; } = true;
    public int ShutterIndex { get; private set; } = 3;
    public double ShutterSeconds => Shutters[ShutterIndex];
    public bool Flash { get; private set; }
    public double LastFlashAt { get; private set; } = -100;
    public float Pitch { get; private set; }
    /// <summary>Shake angular speed in degrees per second, for the motion blur estimate.</summary>
    public float ShakeDegPerSec { get; private set; }
    public float DepthOfFieldHalf => DofHalf(FocusDistance, FocalMm, (float)Game.Instance.Lens.Brightness);
    public bool FocusLocked => _afTarget > 0 && Mathf.Abs(_afTarget - FocusDistance) < DepthOfFieldHalf * 0.5f;
    public Celeb? SubjectUnderCrosshair { get; private set; }
    /// <summary>How far the camera is up at his eye: 0 the street view, 1 the viewfinder (the swoop between).</summary>
    public float Raised { get; private set; }
    /// <summary>Seconds the swoop between the street camera and his eye takes.</summary>
    [Export] public float SwoopSeconds = 0.22f;
    /// <summary>Raising the camera turns Lou toward a star this far off his heading (degrees) and nearer than this (metres).</summary>
    [Export] public float AssistAngle = 75f;
    [Export] public float AssistRange = 30f;

    [Signal] public delegate void PhotoTakenEventHandler(int photoId);
    public event Action? Capturing;
    public event Action? Captured;

    private readonly FastNoiseLite _noise = new() { NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth, Frequency = 1f };
    private CameraAttributesPractical _attrs = null!;
    /// <summary>Harness (--nofx dof): no depth of field.</summary>
    public bool NoDof { get; set; }
    private OmniLight3D _flashLight = null!;
    private float _afTarget;
    private double _manualUntil;
    private double _cooldownUntil;
    private Vector2 _lastShake;
    private bool _busy;
    private Transform3D _swoopFrom;
    private float _swoopFromFov;
    private float _yawFrom, _yawTo, _pitchFrom, _pitchTo;
    private bool _assisting;
    private AudioStreamPlayer _shutterSfx = null!, _flashSfx = null!;

    public override void _Ready()
    {
        // Lou moves on the physics tick and is drawn interpolated between ticks; the viewfinder is
        // placed every frame instead (FollowEye), so it is neither parented to his transform nor interpolated.
        TopLevel = true;
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;
        Camera = new Camera3D { Name = "ViewfinderCamera", Near = 0.15f, Far = 9000 };   // a long lens sees the hills and the mountains (the county's small things stop far nearer: their ranges)
        _attrs = new CameraAttributesPractical { DofBlurFarEnabled = true, DofBlurNearEnabled = true, DofBlurAmount = 0.07f };
        Camera.Attributes = _attrs;
        AddChild(Camera);
        _flashLight = new OmniLight3D { LightEnergy = 0, OmniRange = 14, LightColor = new Color(1, 0.97f, 0.9f), ShadowEnabled = false };
        AddChild(_flashLight);
        FocalMm = (float)Game.Instance.Lens.MinMm;
        _shutterSfx = new AudioStreamPlayer { Stream = global::Flash.Audio.Sfx.Shutter, VolumeDb = -6, Bus = "Effects" };
        _flashSfx = new AudioStreamPlayer { Stream = global::Flash.Audio.Sfx.Flash, VolumeDb = -10, Bus = "Effects" };
        AddChild(_shutterSfx); AddChild(_flashSfx);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Right, CtrlPressed: true } && Active) _ctrlClick = true;
        if (!Active || _assisting) return;
        if (e is InputEventMouseMotion m) Look(-m.Relative.X * MouseSensitivity * Sensitivity, -m.Relative.Y * MouseSensitivity * Sensitivity * Invert);
        // a trackpad: two fingers up and down or a pinch zoom the lens
        var lens = Game.Instance.Lens;
        if (e is InputEventPanGesture pan && Mathf.Abs(pan.Delta.Y) > Mathf.Abs(pan.Delta.X))
            FocalMm = Mathf.Clamp(FocalMm * Mathf.Pow(1.15f, -pan.Delta.Y * 0.25f), (float)lens.MinMm, (float)lens.MaxMm);
        if (e is InputEventMagnifyGesture mag)
            FocalMm = Mathf.Clamp(FocalMm * mag.Factor, (float)lens.MinMm, (float)lens.MaxMm);
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Viewfinder.frame");
        var dt = (float)delta;
        var now = Time.GetTicksMsec() / 1000.0;
        FollowEye();
        _flashLight.LightEnergy = Mathf.MoveToward((float)_flashLight.LightEnergy, 0, 80 * dt);

        // Hold to raise, or tap to keep it up (a trackpad cannot hold one click and make another):
        // a tap shorter than a quarter second latches it, the next tap lowers it.
        var aim = global::Flash.App.Names.Of("aim");
        var mayAim = !Player.Mounted && Game.Instance.HasControl;
        if (!mayAim) { _latched = false; _ignoreHeld = false; }
        else if (Input.IsActionJustPressed(aim))
        {
            if (_latched) { _latched = false; _ignoreHeld = true; }
            else _aimDownAt = now;
        }
        else if (Input.IsActionJustReleased(aim))
        {
            if (!_ignoreHeld && now - _aimDownAt < 0.25) _latched = true;
            _ignoreHeld = false;
        }
        var wantActive = mayAim && (Input.IsActionPressed(aim) && !_ignoreHeld || _latched) || _forced;
        if (wantActive != Active) SetActive(wantActive);
        Swoop(dt);
        if (!Active) return;

        var lens = Game.Instance.Lens;
        var stick = Input.GetVector(global::Flash.App.Names.Of("cam_rotate_left"), global::Flash.App.Names.Of("cam_rotate_right"), global::Flash.App.Names.Of("lens_in"), global::Flash.App.Names.Of("lens_out"));
        // the stick slows while a star is under the crosshair, so it is easy to stay on them
        var sticky = SubjectUnderCrosshair is not null ? 0.5f : 1f;
        if (stick.LengthSquared() > 0.02f && !_assisting) Look(-stick.X * StickSensitivity * Sensitivity * sticky * dt, -stick.Y * StickSensitivity * Sensitivity * sticky * Invert * dt);
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("cam_zoom_in"))) FocalMm = Mathf.Min((float)lens.MaxMm, FocalMm * 1.15f);
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("cam_zoom_out"))) FocalMm = Mathf.Max((float)lens.MinMm, FocalMm / 1.15f);
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("shutter_faster"))) ShutterIndex = Mathf.Min(Shutters.Length - 1, ShutterIndex + 1);
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("shutter_slower"))) ShutterIndex = Mathf.Max(0, ShutterIndex - 1);
        if (Input.IsActionJustPressed(global::Flash.App.Names.Of("flash_toggle"))) Flash = !Flash;
        if (Input.IsActionPressed(global::Flash.App.Names.Of("focus_near"))) { FocusDistance = Mathf.Max(0.5f, FocusDistance * (1 - 1.2f * dt)); _manualUntil = now + 1.5; }
        if (Input.IsActionPressed(global::Flash.App.Names.Of("focus_far"))) { FocusDistance = Mathf.Min(300, FocusDistance * (1 + 1.2f * dt)); _manualUntil = now + 1.5; }

        if (Raised >= 1) Camera.Fov = Mathf.RadToDeg(2 * Mathf.Atan(12f / FocalMm));

        // Autofocus: whatever is under the crosshair, approached at the lens's speed.
        var from = Camera.GlobalPosition;
        var to = from - Camera.GlobalTransform.Basis.Z * 300;
        var query = PhysicsRayQueryParameters3D.Create(from, to, 1 | 2 | global::Flash.Npc.Walker.Bystanders);
        query.Exclude = new Godot.Collections.Array<Rid> { Player.GetRid() };
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        SubjectUnderCrosshair = null;
        if (hit.Count > 0)
        {
            _afTarget = from.DistanceTo(hit["position"].AsVector3());
            if (hit["collider"].AsGodotObject() is Celeb c) SubjectUnderCrosshair = c;
        }
        else _afTarget = 120;
        Autofocus = now > _manualUntil;
        if (Autofocus) FocusDistance = Mathf.Lerp(FocusDistance, _afTarget, 1 - Mathf.Exp(-(1.5f + 9f * (float)lens.Autofocus) * dt));
        var dof = DepthOfFieldHalf;
        _attrs.DofBlurFarDistance = FocusDistance + dof; _attrs.DofBlurFarTransition = dof * 1.5f;
        // Past the hyperfocal distance everything to infinity is sharp: the hills too.
        _attrs.DofBlurFarEnabled = FocusDistance + dof < 150;
        _attrs.DofBlurNearDistance = Mathf.Max(0.2f, FocusDistance - dof); _attrs.DofBlurNearTransition = dof * 0.8f;
        if (NoDof) { _attrs.DofBlurFarEnabled = false; _attrs.DofBlurNearEnabled = false; }

        // Handheld shake grows with focal length, with moving, with cheap lenses.
        var moving = Player.Velocity.Length() > 0.2f;
        var amp = 0.12f * (FocalMm / 50f) * (float)lens.Shake * (moving ? 2.5f : 1f);
        var t = (float)now;
        var shake = new Vector2(_noise.GetNoise1D(t * 2.6f * 100) * amp, _noise.GetNoise1D(t * 2.3f * 100 + 500) * amp);
        ShakeDegPerSec = (shake - _lastShake).Length() / Mathf.Max(dt, 0.001f);
        _lastShake = shake;
        if (Raised >= 1) Camera.Transform = new Transform3D(Basis.FromEuler(new Vector3(Mathf.DegToRad(shake.Y), Mathf.DegToRad(shake.X), 0)), Vector3.Zero);

        // the shutter: the left button, Space, or (on a Mac, Ctrl held to raise the camera) a click, which macOS sends as the right button
        var shoot = Input.IsActionJustPressed(global::Flash.App.Names.Of("shoot")) || Input.IsActionJustPressed(global::Flash.App.Names.Of("interact")) || _ctrlClick;
        _ctrlClick = false;
        if (shoot && Raised >= 1 && now > _cooldownUntil && !_busy) _ = TakePhotoAsync();
    }

    /// <summary>At Lou's eye where he is drawn this frame, turned as he faces now (mouse look stays immediate).</summary>
    private void FollowEye() => GlobalTransform = new Transform3D(Player.Head.GlobalBasis, Player.Head.GetGlobalTransformInterpolated().Origin);

    /// <summary>The look sensitivity and invert settings.</summary>
    private static float Sensitivity => Settings.Current.LookSensitivity;
    private static float Invert => Settings.Current.InvertLook ? -1f : 1f;

    private bool _forced;
    private bool _latched, _ignoreHeld, _ctrlClick;
    private double _aimDownAt;
    public void SetFlash(bool on) => Flash = on;
    public void SetLens(float mm) => FocalMm = Mathf.Clamp(mm, (float)Game.Instance.Lens.MinMm, (float)Game.Instance.Lens.MaxMm);
    /// <summary>Harness: raise the camera without input, aimed at a point.</summary>
    public void ForceAim(Vector3? at)
    {
        _forced = at is not null;
        if (at is { } p) AimAt(p);
    }

    public void AimAt(Vector3 target)
    {
        var d = target - Player.Head.GlobalPosition;
        var yaw = Mathf.Atan2(-d.X, -d.Z);
        Player.Rotation = new Vector3(0, yaw, 0);
        Pitch = Mathf.Clamp(Mathf.Atan2(d.Y, new Vector2(d.X, d.Z).Length()), Mathf.DegToRad(-60), Mathf.DegToRad(60));
        Player.Head.Rotation = new Vector3(Pitch, 0, 0);
        FollowEye();
    }

    private void Look(float yaw, float pitch)
    {
        Player.RotateY(yaw);
        Pitch = Mathf.Clamp(Pitch + pitch, Mathf.DegToRad(-60), Mathf.DegToRad(60));
        Player.Head.Rotation = new Vector3(Pitch, 0, 0);
        FollowEye();
    }

    private void SetActive(bool active)
    {
        Active = active;
        Player.Aiming = active;
        // the swoop starts from wherever the view is now (the street camera, or part-way back)
        var current = Camera.Current ? Camera.GlobalTransform : Rig.Camera.GlobalTransform;
        _swoopFrom = current;
        _swoopFromFov = Camera.Current ? Camera.Fov : Rig.Camera.Fov;
        if (active)
        {
            Camera.Current = true;
            Input.MouseMode = Input.MouseModeEnum.Captured;
            Raised = 0;
            if (_forced)
            {
                // harness: straight to the eye, aimed where it was told
                Raised = 1;
                Camera.Transform = Transform3D.Identity;
                Player.Model.Visible = false;
            }
            else AssistOnRaise();
        }
        else
        {
            Input.MouseMode = Input.MouseModeEnum.Visible;
            _assisting = false;
            Raised = 1;
        }
    }

    /// <summary>
    /// Raising the camera turns Lou toward the star he is most likely after: the nearest one in front
    /// of him that no wall hides, aimed at their face; the turn rides along with the swoop.
    /// </summary>
    private void AssistOnRaise()
    {
        _yawFrom = _yawTo = Player.Rotation.Y;
        _pitchFrom = _pitchTo = Pitch;
        _assisting = false;
        var eye = Player.Head.GlobalPosition;
        Celeb? best = null;
        var bestScore = float.MaxValue;
        foreach (var c in Celeb.All)
        {
            if (c.InCar || !c.IsVisibleInTree()) continue;
            var to = c.EyePos - eye;
            var flat = to with { Y = 0 };
            if (to.Length() > AssistRange || flat.LengthSquared() < 0.01f) continue;
            var off = Mathf.RadToDeg(Player.Facing.AngleTo(flat));
            if (off > AssistAngle) continue;
            var ray = PhysicsRayQueryParameters3D.Create(eye, c.EyePos, 1);   // walls and cars; people do not stop the turn
            if (GetWorld3D().DirectSpaceState.IntersectRay(ray).Count > 0) continue;
            var score = off + to.Length() * 2f;
            if (score < bestScore) { bestScore = score; best = c; }
        }
        if (best is null) return;
        var d = best.GlobalPosition + Vector3.Up * best.Height * 0.84f - eye;
        _yawTo = Mathf.Atan2(-d.X, -d.Z);
        _pitchTo = Mathf.Clamp(Mathf.Atan2(d.Y, new Vector2(d.X, d.Z).Length()), Mathf.DegToRad(-60), Mathf.DegToRad(60));
        _assisting = true;
    }

    /// <summary>The view between the street camera and his eye, eased; Lou's model hides once the view is nearly at his eye.</summary>
    private void Swoop(float dt)
    {
        var goal = Active ? 1f : 0f;
        if (Raised == goal && (Active || !Camera.Current)) return;
        Raised = Mathf.MoveToward(Raised, goal, dt / Mathf.Max(SwoopSeconds, 0.01f));
        var e = Active ? 1 - Mathf.Pow(1 - Raised, 3) : Raised * Raised * Raised;   // out of the street fast, settle at the eye
        if (Active && _assisting)
        {
            var k = 1 - Mathf.Pow(1 - Raised, 2);
            Player.Rotation = new Vector3(0, Mathf.LerpAngle(_yawFrom, _yawTo, k), 0);
            Pitch = Mathf.Lerp(_pitchFrom, _pitchTo, k);
            Player.Head.Rotation = new Vector3(Pitch, 0, 0);
            FollowEye();
            if (Raised >= 1) _assisting = false;
        }
        var eye = GlobalTransform;
        var street = Active ? _swoopFrom : Rig.Camera.GlobalTransform;
        var lensFov = Mathf.RadToDeg(2 * Mathf.Atan(12f / FocalMm));
        var fromFov = Active ? _swoopFromFov : Rig.Camera.Fov;
        if (Active)
        {
            Camera.GlobalTransform = street.InterpolateWith(eye, e);
            Camera.Fov = Mathf.Lerp(fromFov, lensFov, e);
        }
        else
        {
            // back out from where the swoop in got to, toward the street camera as it is now
            Camera.GlobalTransform = street.InterpolateWith(_swoopFrom, e);
            Camera.Fov = Mathf.Lerp(fromFov, _swoopFromFov, e);
        }
        Player.Model.Visible = Raised < 0.75f;
        if (!Active && Raised <= 0)
        {
            Rig.Camera.Current = true;
            Camera.Transform = Transform3D.Identity;
            Pitch = 0; Player.Head.Rotation = Vector3.Zero;
        }
    }

    public static float DofHalf(float distance, float focalMm, float brightness) =>
        Mathf.Clamp(1.0f * Mathf.Pow(distance / 5f, 2) * Mathf.Pow(50f / focalMm, 2) * (1.6f - brightness), 0.1f, 60f);

    /// <summary>Scene light 0..1 at a point, before the flash.</summary>
    public float AmbientLight(Vector3 at) => 0.08f + 0.92f * (float)Game.Instance.Clock.Daylight;

    public float LightAt(Vector3 at)
    {
        var l = AmbientLight(at);
        if (Flash)
        {
            var dist = Camera.GlobalPosition.DistanceTo(at);
            l += 1.2f * Mathf.Clamp(1 - (dist - 3) / 9, 0, 1);
        }
        return l;
    }

    public async Task<int> TakePhotoAsync()
    {
        _busy = true;
        _cooldownUntil = Time.GetTicksMsec() / 1000.0 + 0.35;
        try
        {
            _shutterSfx.Play();
            if (Flash)
            {
                _flashSfx.Play();
                _flashLight.LightEnergy = 12;
                LastFlashAt = Time.GetTicksMsec() / 1000.0;
                foreach (var c in Celeb.All) c.OnFlash(Camera.GlobalPosition);
            }
            // Hide the overlay, let that frame render, then read the picture and measure the scene in the
            // same state: the physics step for the next frame has not run yet, so they always agree.
            Capturing?.Invoke();
            DevLabels.SetVisible(false);
            await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            var img = GetViewport().GetTexture().GetImage();
            var shot = ShotBuilder.Build(this, Celeb.All);
            Captured?.Invoke();
            DevLabels.SetVisible(!Active);
            img.Resize(960, 540, Image.Interpolation.Bilinear);
            var tex = ImageTexture.CreateFromImage(global::Flash.Photo.PhotoLook.Apply(img, Flash));
            var score = PhotoScorer.Score(shot, Game.Instance.Content);
            var entry = Game.Instance.AddPhoto(score, tex);
            GD.Print($"photo {entry.Id}: {Caption.For(score, Game.Instance.Content)} | moment {score.Moment:0.00} quality {score.Quality:0.00} exclusive {score.Exclusivity:0.00} story {score.Story:0.00} | {string.Join(" ", score.Detail.Select(kv => $"{kv.Key}={kv.Value:0.00}"))}");
            EmitSignal(SignalName.PhotoTaken, entry.Id);
            return entry.Id;
        }
        finally { _busy = false; }
    }
}
