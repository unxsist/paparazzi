using Flash.App;
using Godot;

namespace Flash.Look;

/// <summary>One art-directed moment of the day. Values between keys are blended.</summary>
public sealed record LookKey(
    float Hour,
    float SunElevation, float SunAzimuth, Color SunColour, float SunEnergy,
    Color SkyTop, Color SkyHorizon, Color Ambient, float AmbientEnergy,
    Color Fog, float FogDensity, float FogSunScatter,
    float Glow, float Exposure, float Saturation, float Contrast,
    Color Shadows, Color Highlights, float Lamps);

/// <summary>
/// Drives sun, sky, ambient, fog, glow and the colour grade from the game clock through a table of
/// art-directed keys. Golden hour is the hero look (from docs/art/concept/01_boulevard_golden_hour.png:
/// warm brown shadows, cream highlights); noon is bright but never flat, blue hour and night are
/// cool with warm lamps.
/// </summary>
public partial class TimeOfDay : Node
{
    public DirectionalLight3D Sun { get; set; } = null!;
    public Godot.Environment Env { get; set; } = null!;
    public IReadOnlyList<OmniLight3D> Lamps { get; set; } = Array.Empty<OmniLight3D>();
    /// <summary>Warm spill from shop windows onto the sidewalk after dark.</summary>
    public IReadOnlyList<OmniLight3D> ShopLights { get; set; } = Array.Empty<OmniLight3D>();

    /// <summary>A cutscene's wide shot: how many times further the haze and the shadows reach (1 in play; Cinema sets it per shot).</summary>
    public static float WideLift { get; set; } = 1;

    /// <summary>The sky's colour at the horizon now: the far land fades toward it (County's aerial haze).</summary>
    public static Color Horizon { get; private set; } = new(0.8f, 0.88f, 0.98f);

    public static readonly LookKey[] Keys =
    {
        // az: light travels along (-sin az, -cos az): east 90, south 0, west -90 (keep it continuous across keys).
        //        hour  elev  az    sun colour                       energy sky top                    horizon                      ambient                      amb   fog                          dens    scat  glow  exp   sat   con   shadows                      highlights                   lamps
        new(0.0f, 38, 160, new Color(0.55f, 0.65f, 1.00f), 0.18f, new Color(0.03f, 0.05f, 0.14f), new Color(0.10f, 0.13f, 0.28f), new Color(0.30f, 0.34f, 0.62f), 0.45f, new Color(0.08f, 0.10f, 0.22f), 0.006f, 0.0f, 1.1f, 1.00f, 1.10f, 1.05f, new Color(0.05f, 0.06f, 0.16f), new Color(1.00f, 0.90f, 0.78f), 1),
        new(5.2f, 2, 100, new Color(0.70f, 0.60f, 0.90f), 0.10f, new Color(0.10f, 0.14f, 0.32f), new Color(0.75f, 0.55f, 0.60f), new Color(0.45f, 0.45f, 0.70f), 0.40f, new Color(0.55f, 0.48f, 0.62f), 0.012f, 0.2f, 0.7f, 1.00f, 1.05f, 1.00f, new Color(0.10f, 0.09f, 0.20f), new Color(1.00f, 0.88f, 0.80f), 0.8f),
        new(6.5f, 10, 88, new Color(1.00f, 0.68f, 0.42f), 1.60f, new Color(0.35f, 0.50f, 0.80f), new Color(1.00f, 0.74f, 0.55f), new Color(0.85f, 0.70f, 0.65f), 0.55f, new Color(1.00f, 0.80f, 0.62f), 0.009f, 0.6f, 0.6f, 1.05f, 1.15f, 1.05f, new Color(0.25f, 0.15f, 0.12f), new Color(1.00f, 0.86f, 0.66f), 0),
        // The day warm too (2026-10-23, to come closer to the title screen): warm sun and fill, a
        // noon sun no higher than 52 degrees (long shadows all day), mauve shadows, saturated colour.
        new(9.0f, 34, 45, new Color(1.00f, 0.86f, 0.68f), 1.90f, new Color(0.32f, 0.55f, 0.92f), new Color(0.95f, 0.88f, 0.82f), new Color(0.84f, 0.78f, 0.82f), 0.72f, new Color(0.92f, 0.86f, 0.82f), 0.004f, 0.35f, 0.45f, 1.10f, 1.20f, 1.07f, new Color(0.22f, 0.14f, 0.20f), new Color(1.00f, 0.92f, 0.80f), 0),
        new(13.0f, 52, 10, new Color(1.00f, 0.91f, 0.78f), 2.00f, new Color(0.28f, 0.52f, 0.92f), new Color(0.90f, 0.88f, 0.90f), new Color(0.82f, 0.78f, 0.86f), 0.74f, new Color(0.90f, 0.87f, 0.88f), 0.003f, 0.25f, 0.42f, 1.08f, 1.20f, 1.08f, new Color(0.20f, 0.14f, 0.24f), new Color(1.00f, 0.94f, 0.84f), 0),
        new(16.5f, 32, -45, new Color(1.00f, 0.80f, 0.60f), 2.40f, new Color(0.32f, 0.50f, 0.86f), new Color(1.00f, 0.82f, 0.68f), new Color(0.88f, 0.72f, 0.74f), 0.72f, new Color(1.00f, 0.84f, 0.70f), 0.004f, 0.40f, 0.50f, 1.18f, 1.26f, 1.09f, new Color(0.24f, 0.13f, 0.16f), new Color(1.00f, 0.88f, 0.70f), 0),
        // The hero: golden hour. Warmth comes from the light, not a wash: thin haze, local colours kept,
        // deep warm-brown shadows against cream highlights (the concept's value range).
        // (2026-10-14, after docs/art/concept/10_title.png: the sun round to the south-west so it lights
        // the shopfronts, more warm fill so the shadows stay rosy rather than dark, a touch more exposure.)
        // Measured against it: brighter overall, hot peach highlights, mauve (not brown-black) shadows, more saturated.
        // The sun 26 degrees up: low enough for long warm shadows, high enough that the far row's
        // shadows stop short of the north sidewalk, which stays sunlit with palm-shadow stripes.
        new(18.8f, 26, -70, new Color(1.00f, 0.70f, 0.54f), 3.60f, new Color(0.58f, 0.52f, 0.72f), new Color(1.00f, 0.70f, 0.52f), new Color(0.86f, 0.60f, 0.76f), 0.74f, new Color(1.00f, 0.80f, 0.62f), 0.0012f, 0.25f, 0.55f, 1.42f, 1.34f, 1.12f, new Color(0.24f, 0.11f, 0.14f), new Color(1.00f, 0.86f, 0.66f), 0.15f),
        new(19.9f, 4, -88, new Color(1.00f, 0.52f, 0.34f), 1.30f, new Color(0.25f, 0.28f, 0.58f), new Color(1.00f, 0.55f, 0.45f), new Color(0.55f, 0.48f, 0.68f), 0.45f, new Color(0.90f, 0.58f, 0.52f), 0.004f, 0.7f, 0.85f, 1.05f, 1.12f, 1.10f, new Color(0.17f, 0.11f, 0.16f), new Color(1.00f, 0.82f, 0.68f), 0.6f),
        // Blue hour: cool sky, warm windows and lamps.
        new(20.8f, 20, -100, new Color(0.55f, 0.62f, 1.00f), 0.25f, new Color(0.10f, 0.16f, 0.42f), new Color(0.42f, 0.38f, 0.72f), new Color(0.40f, 0.45f, 0.80f), 0.50f, new Color(0.30f, 0.32f, 0.62f), 0.010f, 0.2f, 0.95f, 1.05f, 1.18f, 1.05f, new Color(0.08f, 0.08f, 0.24f), new Color(1.00f, 0.86f, 0.70f), 1),
        new(24.0f, 38, -200, new Color(0.55f, 0.65f, 1.00f), 0.18f, new Color(0.03f, 0.05f, 0.14f), new Color(0.10f, 0.13f, 0.28f), new Color(0.30f, 0.34f, 0.62f), 0.45f, new Color(0.08f, 0.10f, 0.22f), 0.006f, 0.0f, 1.1f, 1.00f, 1.10f, 1.05f, new Color(0.05f, 0.06f, 0.16f), new Color(1.00f, 0.90f, 0.78f), 1),
    };

    /// <summary>
    /// How damp the street is, 0..1 (the wet_level shader global): dry and clean by day, damp once
    /// the city lights come on, so the neon nights get their wet-street reflections.
    /// </summary>
    public static float Wetness { get; private set; }
    /// <summary>How far the evening is on: 0 by day, 1 with every lamp lit (car lights, windows).</summary>
    public static float LampsOn { get; private set; }
    /// <summary>The hour the light shows instead of the clock's (a cutscene's golden hour), or null.</summary>
    public static float? HourOverride { get; set; }
    /// <summary>How thick the haze is (1 the street's): a cutscene high over the county thins it, or the city would vanish in it.</summary>
    public static float HazeScale { get; set; } = 1;
    /// <summary>The exposure's scale (1 the street's): from high over the county the pale ground needs less.</summary>
    public static float ExposureScale { get; set; } = 1;

    /// <summary>Where the distance haze is full (m from the camera).</summary>
    private const float FogReach = 500;

    /// <summary>Probes re-capture when the light has moved this much (game hours).</summary>
    public IReadOnlyList<ReflectionProbe> Probes { get; set; } = Array.Empty<ReflectionProbe>();
    private float _probeHour = -10;

    private GradientTexture1D _grade = null!;
    private Gradient _gradient = null!;
    private ProceduralSkyMaterial? _sky;
    private ShaderMaterial? _cloudSky;
    private double _lastGradeHour = -1;
    private bool _compat;
    private float? _hazeOverride; // harness: --haze <amount>

    public override void _Ready()
    {
        ProcessMode = ProcessModeEnum.Always;   // settings changed in the pause menu show at once
        _gradient = new Gradient();
        _grade = new GradientTexture1D { Gradient = _gradient, Width = 256 };
        Env.TonemapMode = Godot.Environment.ToneMapper.Agx;
        // The Compatibility renderer (what this VM can play at speed) has no SSIL or SSAO and tonemaps
        // differently: give it Filmic and a little less exposure so it lands near the Forward+ look.
        _compat = RenderingServer.GetCurrentRenderingMethod() == "gl_compatibility";
        if (_compat) Env.TonemapMode = Godot.Environment.ToneMapper.Filmic;
        Env.AdjustmentEnabled = true;
        Env.AdjustmentColorCorrection = _grade;
        // Haze in the distance only: none over the play area (the roaming frame reaches about 50 m
        // from the camera), so the street stays crisp and clean, then thickening down the boulevard
        // for the long lenses.
        Env.FogEnabled = true;
        Env.FogMode = Godot.Environment.FogModeEnum.Depth;
        Env.FogDepthBegin = 55; Env.FogDepthEnd = FogReach; Env.FogDepthCurve = 0.7f;
        Env.FogAerialPerspective = 0.35f;
        Env.FogSkyAffect = 0.35f;   // the sky keeps its own colours over the haze
        Env.SsaoRadius = 1.6f; Env.SsaoIntensity = 2.2f; Env.SsaoDetail = 0.6f;
        // No screen-space bounce light (SSIL): it added little and its half-resolution sampling
        // left checkered blotches that crawl as the camera moves.
        Env.SsilEnabled = false;
        Env.GlowBloom = 0.015f; Env.GlowHdrThreshold = 1.25f;
        var hz = System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--haze");
        if (hz >= 0 && hz + 1 < OS.GetCmdlineUserArgs().Length) _hazeOverride = float.Parse(OS.GetCmdlineUserArgs()[hz + 1], System.Globalization.CultureInfo.InvariantCulture);
        var tm = System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--tonemap");
        if (tm >= 0 && tm + 1 < OS.GetCmdlineUserArgs().Length)
            Env.TonemapMode = OS.GetCmdlineUserArgs()[tm + 1] switch { "aces" => Godot.Environment.ToneMapper.Aces, "filmic" => Godot.Environment.ToneMapper.Filmic, _ => Godot.Environment.ToneMapper.Agx };
        Env.AmbientLightSource = Godot.Environment.AmbientSource.Color;
        Env.SsrFadeIn = 0.12f; Env.SsrFadeOut = 2.5f; Env.SsrDepthTolerance = 0.25f;
        Env.SdfgiCascades = 4; Env.SdfgiMinCellSize = 0.25f; Env.SdfgiUseOcclusion = true;
        Env.SdfgiBounceFeedback = 0.4f; Env.SdfgiEnergy = 0.9f; Env.SdfgiReadSkyLight = true;
        _sky = Env.Sky?.SkyMaterial as ProceduralSkyMaterial;
        if (_sky is not null) { _sky.SunAngleMax = 8; _sky.SunCurve = 0.4f; }
        // the painted sky with clouds (sky.gdshader) in place of the plain gradient
        if (Env.Sky is { } skyRes && !OS.GetCmdlineUserArgs().Contains("--plainsky"))
        {
            _cloudSky = new ShaderMaterial { Shader = GD.Load<Shader>("res://assets/shaders/sky.gdshader") };
            skyRes.SkyMaterial = _cloudSky;
            skyRes.ProcessMode = Sky.ProcessModeEnum.Incremental;
            _sky = null;
        }
        // Clean shadows: a crisp edge with a little filtering. No angular size: its contact-hardening
        // penumbras are sampled with per-pixel noise, which read as grain.
        Sun.LightAngularDistance = 0;
        Sun.PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;   // turned every frame by the clock
        ApplySettings();
        Settings.Changed += OnSettings;
        // harness: --nofx ssr,ssao,soft,glow,fog,sdfgi switches screen effects off (for A/B captures)
        var nf = System.Array.IndexOf(OS.GetCmdlineUserArgs(), "--nofx");
        if (nf >= 0 && nf + 1 < OS.GetCmdlineUserArgs().Length)
            foreach (var fx in OS.GetCmdlineUserArgs()[nf + 1].Split(','))
                switch (fx)
                {
                    case "ssr": Env.SsrEnabled = false; break;
                    case "ssao": Env.SsaoEnabled = false; break;
                    case "glow": Env.GlowEnabled = false; break;
                    case "fog": Env.FogEnabled = false; break;
                    case "sdfgi": Env.SdfgiEnabled = false; break;
                    case "soft": Sun.LightAngularDistance = 0; Sun.ShadowBlur = 0; break;
                    case "sunshadow": Sun.ShadowEnabled = false; break;
                    case "skyrefl": Env.ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled; break;
                    case "probes": foreach (var p in Probes) p.Visible = false; break;
                    case "skyhq": if (Env.Sky is { } sky) sky.ProcessMode = Sky.ProcessModeEnum.Quality; break;
                }
        Apply(true);
    }

    public override void _ExitTree() => Settings.Changed -= OnSettings;

    private void OnSettings(string key) => ApplySettings();

    /// <summary>The player's lighting settings: shadows, SSAO, SSR, GI, glow, reflection probes.</summary>
    private float _skyHour = -1;
    private float _shadowReach = 180;

    private void ApplySettings()
    {
        var s = Settings.Current;
        Sun.ShadowEnabled = s.Shadows > 0;
        _shadowReach = s.Shadows switch { 1 => 80, 2 => 110, 3 => 140, _ => 180 };
        Sun.DirectionalShadowMaxDistance = _shadowReach;
        Sun.ShadowBlur = s.Shadows switch { 1 => 0f, 2 => 0.8f, _ => 1f };
        // two splits below Ultra: every caster near Lou is drawn into each split it reaches, and the
        // county has many; the first split stays tight round the street camera's view
        Sun.DirectionalShadowMode = s.Shadows >= 4 ? DirectionalLight3D.ShadowMode.Parallel4Splits : DirectionalLight3D.ShadowMode.Parallel2Splits;
        Sun.DirectionalShadowSplit1 = s.Shadows >= 4 ? 0.15f : 0.3f;
        Env.SsaoEnabled = s.Ssao > 0;
        Env.SsrEnabled = s.Ssr > 0;
        Env.SsrMaxSteps = s.Ssr >= 2 ? 72 : 48;
        Env.SdfgiEnabled = s.Gi;
        Env.GlowEnabled = s.Glow;
        foreach (var p in Probes) p.Visible = s.Probes;
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("TimeOfDay.frame");
        Apply(false);
    }

    public static LookKey Sample(float hour)
    {
        hour = ((hour % 24) + 24) % 24;
        for (var i = 0; i < Keys.Length - 1; i++)
        {
            var a = Keys[i]; var b = Keys[i + 1];
            if (hour < a.Hour || hour > b.Hour) continue;
            var t = (hour - a.Hour) / Mathf.Max(0.001f, b.Hour - a.Hour);
            t = t * t * (3 - 2 * t); // ease between keys
            return Lerp(a, b, t);
        }
        return Keys[0];
    }

    private static LookKey Lerp(LookKey a, LookKey b, float t) => new(
        Mathf.Lerp(a.Hour, b.Hour, t),
        Mathf.Lerp(a.SunElevation, b.SunElevation, t), Mathf.Lerp(a.SunAzimuth, b.SunAzimuth, t), a.SunColour.Lerp(b.SunColour, t), Mathf.Lerp(a.SunEnergy, b.SunEnergy, t),
        a.SkyTop.Lerp(b.SkyTop, t), a.SkyHorizon.Lerp(b.SkyHorizon, t), a.Ambient.Lerp(b.Ambient, t), Mathf.Lerp(a.AmbientEnergy, b.AmbientEnergy, t),
        a.Fog.Lerp(b.Fog, t), Mathf.Lerp(a.FogDensity, b.FogDensity, t), Mathf.Lerp(a.FogSunScatter, b.FogSunScatter, t),
        Mathf.Lerp(a.Glow, b.Glow, t), Mathf.Lerp(a.Exposure, b.Exposure, t), Mathf.Lerp(a.Saturation, b.Saturation, t), Mathf.Lerp(a.Contrast, b.Contrast, t),
        a.Shadows.Lerp(b.Shadows, t), a.Highlights.Lerp(b.Highlights, t), Mathf.Lerp(a.Lamps, b.Lamps, t));

    private void Apply(bool force)
    {
        var hour = HourOverride ?? (float)(Game.Instance.Clock.Now.SecondsOfDay / 3600.0);
        var k = Sample(hour);
        Sun.RotationDegrees = new Vector3(-Mathf.Max(2f, k.SunElevation), k.SunAzimuth, 0);
        Sun.LightColor = k.SunColour;
        Sun.LightEnergy = k.SunEnergy;
        if (_sky is not null)
        {
            _sky.SkyTopColor = k.SkyTop; _sky.SkyHorizonColor = k.SkyHorizon;
            _sky.GroundHorizonColor = k.SkyHorizon; _sky.GroundBottomColor = k.SkyHorizon.Darkened(0.5f);
        }
        // the sky only when the light has moved on a little (every change re-renders its reflections
        // on the GPU; set every frame, that was every frame)
        if (_cloudSky is not null && (force || Mathf.Abs(hour - _skyHour) > 0.02f || HourOverride is not null && hour != _skyHour))
        {
            _skyHour = hour;
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("top_color"), k.SkyTop);
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("horizon_color"), k.SkyHorizon);
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("ground_color"), k.SkyHorizon.Darkened(0.45f));
            // the clouds lit by the sun's own colour, shaded toward the sky's top; drifting a little each game hour
            // (at golden hour: gold-lit edges over violet bellies, the sky's own colours but further apart)
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("cloud_lit"), k.SunColour.Lerp(Colors.White, 0.45f) * 1.12f);
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("cloud_shade"), k.SkyTop.Darkened(0.18f).Lerp(k.SkyHorizon, 0.3f));
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("night"), Mathf.Clamp(k.Lamps * 1.2f - 0.1f, 0, 1));
            // in steps, not every frame: each change re-renders the sky's reflections
            var drift = Mathf.Snapped((float)(Game.Instance.Clock.Now.TotalHours * 0.35), 0.02f);
            _cloudSky.SetShaderParameter(global::Flash.App.Names.Of("cloud_offset"), new Vector2(drift, drift * 0.4f));
        }
        Horizon = k.SkyHorizon;
        Env.AmbientLightColor = k.Ambient; Env.AmbientLightEnergy = k.AmbientEnergy;
        // The keys give an exponential density; depth fog takes the amount that reaches at FogReach.
        Env.FogLightColor = k.Fog; Env.FogDensity = (1 - Mathf.Exp(-k.FogDensity * FogReach)) * HazeScale; Env.FogSunScatter = k.FogSunScatter;
        // The haze starts beyond what the camera is looking at: 55 m out in play. A cutscene's wide
        // shot high over the county sets WideLift for the shot, and the haze and the sun's shadows
        // reach that much further, or the whole city would sit in it. Fixed for the whole shot, never
        // following the camera's height frame by frame (the shadows would crawl and the haze pulse).
        var lift = WideLift;
        Env.FogDepthBegin = 55 * lift;
        Env.FogDepthEnd = FogReach * Mathf.Lerp(1f, lift, 0.8f);
        var reach = _shadowReach * Mathf.Lerp(1f, lift, 0.75f);
        if (!Mathf.IsEqualApprox(Sun.DirectionalShadowMaxDistance, reach)) Sun.DirectionalShadowMaxDistance = reach;
        Env.GlowIntensity = k.Glow;
        // Night glows harder: a lower threshold lets neon and lamps bloom onto the pavement.
        Env.GlowHdrThreshold = Mathf.Lerp(1.25f, 0.85f, k.Lamps);
        Env.GlowBloom = Mathf.Lerp(0.015f, 0.05f, k.Lamps);
        foreach (var l in ShopLights) l.LightEnergy = 2.2f * k.Lamps;
        Env.TonemapExposure = k.Exposure * (_compat ? 0.8f : 1f) * Settings.Current.Brightness * ExposureScale;
        Env.AdjustmentSaturation = k.Saturation; Env.AdjustmentContrast = k.Contrast;
        foreach (var l in Lamps) l.LightEnergy = 4.5f * k.Lamps;
        Wetness = Mathf.SmoothStep(0.3f, 0.9f, k.Lamps);
        LampsOn = k.Lamps;
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("wet_level"), Wetness);
        if (Probes.Count > 0 && (force || Mathf.Abs(hour - _probeHour) > 0.35f))
        {
            _probeHour = hour;
            // A once-probe re-renders whenever a property changes: nudge it.
            foreach (var p in Probes) p.Intensity = p.Intensity > 0.999f ? 0.998f : 1f;
        }
        // The backdrop's own aerial perspective (surface_far.gdshader). Cooler than the sky behind it:
        // at golden hour a warm sky would swallow warm hills, so they recede into lavender instead
        // (layered silhouettes, as in a painted backdrop). Stronger at night, under the city glow.
        var haze = k.SkyTop.Lerp(k.Ambient, 0.5f).Lerp(k.SkyHorizon, 0.25f).SrgbToLinear();
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("haze_color"), new Vector4(haze.R, haze.G, haze.B, 1));
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("haze_amount"), (_hazeOverride ?? 0.3f + 0.2f * k.Lamps) * HazeScale);
        var glow = k.SkyHorizon.Lerp(k.SunColour, 0.5f).SrgbToLinear() * Mathf.Lerp(1.3f, 0.5f, k.Lamps);
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("haze_sun"), new Vector4(glow.R, glow.G, glow.B, _hazeOverride ?? 0.6f));
        var toSun = Sun.GlobalBasis.Z;
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("sun_dir"), new Vector4(toSun.X, toSun.Y, toSun.Z, 0));
        // The sky as the wet street sees it: the zenith from above, the horizon at grazing angles.
        var mirrorSky = k.SkyTop.Lerp(k.SkyHorizon, 0.2f).SrgbToLinear();
        var mirrorHorizon = k.SkyHorizon.SrgbToLinear();
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("planar_sky"), new Vector4(mirrorSky.R, mirrorSky.G, mirrorSky.B, 1));
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("planar_horizon"), new Vector4(mirrorHorizon.R, mirrorHorizon.G, mirrorHorizon.B, 1));
        // Neon comes on in the late afternoon, ahead of the street lamps: golden hour has its signs lit.
        var neon = Mathf.Max(k.Lamps, 0.55f * Mathf.SmoothStep(16.8f, 18.2f, hour) * (1f - Mathf.SmoothStep(20.4f, 21f, hour)));
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("neon_level"), neon);
        RenderingServer.GlobalShaderParameterSet(global::Flash.App.Names.Of("window_level"), Mathf.Clamp(k.Lamps * 1.2f, 0, 1));
        // The grade: shadows pushed toward the key's shadow colour, highlights toward its cream.
        // A 1D gradient is applied per channel, so each stop's channels are a tone curve.
        if (force || Mathf.Abs(hour - (float)_lastGradeHour) > 0.1f)
        {
            _lastGradeHour = hour;
            var sh = k.Shadows.Lerp(new Color(0.18f, 0.18f, 0.18f), 0.5f);
            var hi = k.Highlights.Lerp(new Color(0.85f, 0.85f, 0.85f), 0.4f);
            var mid = sh.Lerp(hi, 0.5f).Lerp(new Color(0.5f, 0.5f, 0.5f), 0.6f);
            _gradient.Offsets = new[] { 0f, 0.18f, 0.5f, 0.85f, 1f };
            _gradient.Colors = new[] { new Color(0, 0, 0), sh, mid, hi, new Color(1, 1, 1) };
        }
    }
}
