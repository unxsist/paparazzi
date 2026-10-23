using Godot;

namespace Flash.Look;

/// <summary>
/// Mirror reflections on the wet street that read from the high game camera. Screen-space
/// reflections only see what is on screen, and from 65 degrees up the street mirrors the facades
/// and sky above the top of the frame. So a second camera, mirrored in the road plane, renders the
/// scene from below into a smaller HDR target every frame, and the surface shader projects each
/// street point with it to find the reflection (surface.gdshaderinc). Forward+ only; it renders
/// only while the street is wet (TimeOfDay.Wetness: after dark) and the street reflections
/// setting is on, at the resolution that setting picks.
/// </summary>
public partial class PlanarReflection : Node
{
    /// <summary>The road surface. Sidewalks sit 0.15 m higher; at that offset the error does not show.</summary>
    public const float PlaneY = 0f;
    /// <summary>The mirror image is stored darker and the shader scales it back, so neon and lamps keep their HDR headroom.</summary>
    private const float Exposure = 0.25f;

    /// <summary>The world's environment: sky, ambient light and fog are copied from it every frame.</summary>
    public Godot.Environment Source { get; set; } = null!;

    private SubViewport _view = null!;
    private Camera3D _camera = null!;
    private readonly Godot.Environment _env = new()
    {
        TonemapMode = Godot.Environment.ToneMapper.Linear, TonemapExposure = Exposure,
        GlowEnabled = false, SsrEnabled = false, SsaoEnabled = false, SsilEnabled = false, SdfgiEnabled = false,
        VolumetricFogEnabled = false, AdjustmentEnabled = false,
    };

    public override void _Ready()
    {
        ProcessPriority = 1000; // after the camera rigs have moved this frame
        ProcessMode = ProcessModeEnum.Always;   // and in the pause menu, where the settings can turn it off
        _view = new SubViewport
        {
            // Transparent: the sky stays out of the mirror image (alpha 0) and the shader adds it per surface.
            Name = "MirrorView", RenderTargetUpdateMode = SubViewport.UpdateMode.Always, UseHdr2D = true, TransparentBg = true,
            Msaa3D = Viewport.Msaa.Disabled, ScreenSpaceAA = Viewport.ScreenSpaceAAEnum.Disabled,
            PositionalShadowAtlasSize = 1024, Size = new Vector2I(8, 8),
        };
        AddChild(_view);
        // placed every frame from the game camera, so not interpolated between physics ticks
        _camera = new Camera3D { Name = "MirrorCamera", Environment = _env, PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off,
            CullMask = 0xFFFFF & ~Flash.World.County.Layer };   // the street, its people and cars; not the county round it
        _view.AddChild(_camera);
        _camera.MakeCurrent();
        RenderingServer.GlobalShaderParameterSet("planar_tex", _view.GetTexture());
        RenderingServer.GlobalShaderParameterSet("planar_gain", 1f / Exposure);
        RenderingServer.GlobalShaderParameterSet("planar_on", 1f);
    }

    public override void _ExitTree()
    {
        RenderingServer.GlobalShaderParameterSet("planar_on", 0f);
        RenderingServer.GlobalShaderParameterSet("main_camera", Vector4.Zero);
    }

    /// <summary>
    /// The street mirrors the scene as a viewer this many degrees above the road would see it. From
    /// the roaming camera (65 degrees) a true mirror shows mostly sky; from about 38 degrees the road
    /// mirrors the shopfronts and signs across it, as in the concept. Reflections stay attached to
    /// what stands on the road (points on the plane mirror onto themselves); they are only longer.
    /// </summary>
    public float ViewerElevation { get; set; } = 38f;

    private bool _on = true;

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("PlanarReflection.frame");
        var main = GetViewport();
        var source = main.GetCamera3D();
        if (source is null) return;
        var t = source.GlobalTransform;
        // Tells the shaders which camera is the game's, so probes and the mirror itself skip the mirror.
        RenderingServer.GlobalShaderParameterSet("main_camera", new Vector4(t.Origin.X, t.Origin.Y, t.Origin.Z, 1));
        var scale = Flash.App.Settings.Current.StreetMirrorScale;
        // only over the hand-built street, the one that has the mirror in its asphalt (out in the county it would draw everything twice)
        var atStreet = Mathf.Abs(t.Origin.X) < 240 && Mathf.Abs(t.Origin.Z) < 90;
        var on = TimeOfDay.Wetness > 0.01f && scale > 0 && atStreet;
        if (on != _on)
        {
            _on = on;
            _view.RenderTargetUpdateMode = on ? SubViewport.UpdateMode.Always : SubViewport.UpdateMode.Disabled;
            RenderingServer.GlobalShaderParameterSet("planar_on", on ? 1f : 0f);
        }
        if (!on) return;
        var screen = main.GetVisibleRect().Size;
        var size = (Vector2I)(screen * scale);
        if (_view.Size != size) _view.Size = size;
        _camera.Near = source.Near; _camera.Far = Mathf.Min(source.Far, 260); _camera.KeepAspect = Camera3D.KeepAspectEnum.Height;
        var forward = -t.Basis.Z;
        var height = t.Origin.Y - PlaneY;
        if (height > 4 && forward.Y < -0.5f) PlaceStylised(source, t, forward, height, screen);
        else
        {
            // Eye level (the viewfinder): the exact mirror, x flipped to keep the basis right-handed.
            static Vector3 M(Vector3 v) => new(v.X, -v.Y, v.Z);
            _camera.Fov = source.Fov;
            _camera.GlobalTransform = new Transform3D(new Basis(-M(t.Basis.X), M(t.Basis.Y), M(t.Basis.Z)), t.Origin with { Y = 2 * PlaneY - t.Origin.Y });
        }
        // The shader projects each street point with this camera to find its reflection.
        var vp = _camera.GetCameraProjection() * new Projection(_camera.GlobalTransform.AffineInverse());
        RenderingServer.GlobalShaderParameterSet("planar_vp", vp);
        CopyEnvironment();
    }

    /// <summary>
    /// The high camera: a virtual viewer further back along the view, at <see cref="ViewerElevation"/>
    /// over the point the camera looks at; the mirror camera is that viewer mirrored under the road,
    /// aimed at the same point, with a field of view that covers the ground the screen shows.
    /// </summary>
    private void PlaceStylised(Camera3D source, Transform3D t, Vector3 forward, float height, Vector2 screen)
    {
        var focus = t.Origin + forward * (height / -forward.Y);
        var back = new Vector3(forward.X, 0, forward.Z).Normalized();
        var reach = new Vector2(t.Origin.X - focus.X, t.Origin.Z - focus.Z).Length();
        var want = height / Mathf.Tan(Mathf.DegToRad(ViewerElevation));
        var viewer = t.Origin - back * Mathf.Max(0, want - reach);
        var below = viewer with { Y = 2 * PlaneY - viewer.Y };
        _camera.GlobalTransform = new Transform3D(Basis.Identity, below).LookingAt(focus, Vector3.Up);
        var inv = _camera.GlobalTransform.AffineInverse();
        float tanV = 0.1f, tanH = 0.1f;
        foreach (var corner in new[] { Vector2.Zero, new Vector2(screen.X, 0), new Vector2(0, screen.Y), screen })
        {
            var dir = source.ProjectRayNormal(corner);
            var dist = dir.Y < -0.02f ? (t.Origin.Y - PlaneY) / -dir.Y : source.Far;
            var local = inv * (t.Origin + dir * Mathf.Min(dist, 400));
            if (local.Z > -0.1f) continue;
            tanV = Mathf.Max(tanV, Mathf.Abs(local.Y / local.Z));
            tanH = Mathf.Max(tanH, Mathf.Abs(local.X / local.Z));
        }
        var aspect = screen.X / Mathf.Max(1, screen.Y);
        var need = Mathf.Max(tanV, tanH / aspect) * 1.08f;
        _camera.Fov = Mathf.Clamp(Mathf.RadToDeg(2 * Mathf.Atan(need)), 10, 150);
    }

    /// <summary>Sky, ambient and depth fog follow the time of day; the expensive screen effects stay off.</summary>
    private void CopyEnvironment()
    {
        var s = Source;
        _env.BackgroundMode = s.BackgroundMode; _env.Sky = s.Sky; _env.BackgroundColor = s.BackgroundColor;
        _env.BackgroundEnergyMultiplier = s.BackgroundEnergyMultiplier;
        _env.AmbientLightSource = s.AmbientLightSource; _env.AmbientLightColor = s.AmbientLightColor;
        _env.AmbientLightEnergy = s.AmbientLightEnergy; _env.AmbientLightSkyContribution = s.AmbientLightSkyContribution;
        _env.ReflectedLightSource = s.ReflectedLightSource;
        _env.FogEnabled = s.FogEnabled; _env.FogMode = s.FogMode; _env.FogLightColor = s.FogLightColor;
        _env.FogLightEnergy = s.FogLightEnergy; _env.FogSunScatter = s.FogSunScatter; _env.FogDensity = s.FogDensity;
        _env.FogAerialPerspective = s.FogAerialPerspective; _env.FogSkyAffect = s.FogSkyAffect;
        _env.FogDepthBegin = s.FogDepthBegin; _env.FogDepthEnd = s.FogDepthEnd; _env.FogDepthCurve = s.FogDepthCurve;
    }
}
