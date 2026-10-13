using Godot;

namespace Flash.Look;

/// <summary>
/// Mirror reflections on the wet street that read from the high game camera. Screen-space
/// reflections only see what is on screen, and from 65 degrees up the street mirrors the facades
/// and sky above the top of the frame. So a second camera, mirrored in the road plane, renders the
/// scene from below into a smaller HDR target every frame, and the surface shader samples it at the
/// mirrored screen position (surface.gdshaderinc). High and Ultra quality only.
/// </summary>
public partial class PlanarReflection : Node
{
    /// <summary>The road surface. Sidewalks sit 0.15 m higher; at that offset the error does not show.</summary>
    public const float PlaneY = 0f;
    /// <summary>The mirror image is stored darker and the shader scales it back, so neon and lamps keep their HDR headroom.</summary>
    private const float Exposure = 0.25f;

    /// <summary>The world's environment: sky, ambient light and fog are copied from it every frame.</summary>
    public Godot.Environment Source { get; set; } = null!;
    /// <summary>Mirror resolution relative to the screen.</summary>
    public float Scale { get; set; } = 0.5f;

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
        _view = new SubViewport
        {
            // Transparent: the sky stays out of the mirror image (alpha 0) and the shader adds it per surface.
            Name = "MirrorView", RenderTargetUpdateMode = SubViewport.UpdateMode.Always, UseHdr2D = true, TransparentBg = true,
            Msaa3D = Viewport.Msaa.Disabled, ScreenSpaceAA = Viewport.ScreenSpaceAAEnum.Disabled,
            PositionalShadowAtlasSize = 1024, Size = new Vector2I(8, 8),
        };
        AddChild(_view);
        _camera = new Camera3D { Name = "MirrorCamera", Environment = _env };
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

    public override void _Process(double delta)
    {
        var main = GetViewport();
        var source = main.GetCamera3D();
        if (source is null) return;
        var size = (Vector2I)(main.GetVisibleRect().Size * Scale);
        if (_view.Size != size) _view.Size = size;
        _camera.Fov = source.Fov; _camera.Near = source.Near; _camera.Far = source.Far; _camera.KeepAspect = source.KeepAspect;
        // Mirror the camera in the plane, then flip its x axis so the basis stays right-handed: the
        // image comes out mirrored left to right, which the shader undoes by sampling at 1 - x.
        var t = source.GlobalTransform;
        // Tells the shaders which camera is the game's, so probes and the mirror itself skip the mirror.
        RenderingServer.GlobalShaderParameterSet("main_camera", new Vector4(t.Origin.X, t.Origin.Y, t.Origin.Z, 1));
        static Vector3 M(Vector3 v) => new(v.X, -v.Y, v.Z);
        var origin = t.Origin with { Y = 2 * PlaneY - t.Origin.Y };
        _camera.GlobalTransform = new Transform3D(new Basis(-M(t.Basis.X), M(t.Basis.Y), M(t.Basis.Z)), origin);
        CopyEnvironment();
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
    }
}
