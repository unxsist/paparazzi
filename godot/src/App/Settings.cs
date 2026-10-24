using Flash.Look;
using Godot;

namespace Flash.App;

/// <summary>
/// The player's settings, saved in user://settings.cfg: graphics (with Low to Ultra presets),
/// display, audio and game. Every setting is a number under a key; <see cref="Defs"/> lists them
/// (the settings screen is built from it) and the typed properties read them. <see cref="Set"/>
/// applies a change at once: the window, the root viewport and the renderer's globals here, the
/// rest through <see cref="Changed"/> (TimeOfDay, the street mirror, the render scale, the
/// viewfinder). Harness runs (--shot, --quit, --faces, --fixedres) never read or write the file:
/// they take the platform's preset or --quality and a fixed full render scale, so captures repeat.
/// </summary>
public sealed class Settings
{
    public enum Kind { Choice, Slider, Toggle }

    /// <summary>
    /// One setting. Its label is the string settings.&lt;key&gt; and its explanation
    /// settings.&lt;key&gt;.desc; choice labels go through Tr() too (plain text like "4x" passes).
    /// <paramref name="Graphics"/>: part of the presets. <paramref name="ForwardOnly"/>: needs the
    /// Forward+ renderer. <paramref name="Restart"/>: takes effect when the street is next built.
    /// <paramref name="Offer"/>: which choice values this machine can use.
    /// </summary>
    public sealed record Def(string Key, string Tab, string Group, Kind Kind, (string Label, float Value)[] Choices,
        float Min = 0, float Max = 1, float Step = 0.05f, bool Graphics = false, bool ForwardOnly = false, bool Restart = false,
        Func<float, bool>? Offer = null);

    private static readonly (string, float)[] OffToUltra = { ("settings.v.off", 0), ("settings.v.low", 1), ("settings.v.medium", 2), ("settings.v.high", 3), ("settings.v.ultra", 4) };
    private static readonly (string, float)[] OffToHigh = { ("settings.v.off", 0), ("settings.v.low", 1), ("settings.v.medium", 2), ("settings.v.high", 3) };
    private static readonly (string, float)[] LowToUltra = { ("settings.v.low", 0), ("settings.v.medium", 1), ("settings.v.high", 2), ("settings.v.ultra", 3) };
    private static readonly (string, float)[] None = Array.Empty<(string, float)>();

    public const int Custom = 4;

    public static readonly Def[] Defs =
    {
        new("preset", "graphics", "quality", Kind.Choice, new[] { ("settings.v.low", 0f), ("settings.v.medium", 1f), ("settings.v.high", 2f), ("settings.v.ultra", 3f), ("settings.v.custom", 4f) }),
        new("render_scale", "graphics", "resolution", Kind.Choice, new[] { ("settings.v.dynamic", 0f), ("50%", 0.5f), ("67%", 0.67f), ("75%", 0.75f), ("85%", 0.85f), ("100%", 1f), ("150%", 1.5f), ("200%", 2f) }, Graphics: true, ForwardOnly: true),
        new("upscaler", "graphics", "resolution", Kind.Choice, new[] { ("settings.v.bilinear", 0f), ("AMD FSR 1", 1f), ("settings.v.fsr2", 2f), ("settings.v.metalfx", 3f), ("settings.v.metalfx_temporal", 4f) }, Graphics: true, ForwardOnly: true, Offer: v => v < 3 || Quality.Metal),
        new("sharpness", "graphics", "resolution", Kind.Slider, None, 0, 1, 0.05f, Graphics: true, ForwardOnly: true),
        new("msaa", "graphics", "antialiasing", Kind.Choice, new[] { ("settings.v.off", 0f), ("2x", 1f), ("4x", 2f), ("8x", 3f) }, Graphics: true),
        new("screen_aa", "graphics", "antialiasing", Kind.Choice, new[] { ("settings.v.off", 0f), ("FXAA", 1f), ("SMAA", 2f) }, Graphics: true, ForwardOnly: true),
        new("taa", "graphics", "antialiasing", Kind.Toggle, None, Graphics: true, ForwardOnly: true),
        new("debanding", "graphics", "antialiasing", Kind.Toggle, None, Graphics: true),
        new("lod", "graphics", "detail", Kind.Choice, LowToUltra, Graphics: true),
        new("anisotropy", "graphics", "detail", Kind.Choice, new[] { ("settings.v.off", 0f), ("2x", 1f), ("4x", 2f), ("8x", 3f), ("16x", 4f) }, Graphics: true),
        new("crowd", "graphics", "detail", Kind.Choice, new[] { ("settings.v.low", 0f), ("settings.v.medium", 1f), ("settings.v.high", 2f) }, Graphics: true, Restart: true),
        new("shadows", "graphics", "lighting", Kind.Choice, OffToUltra, Graphics: true),
        new("ssao", "graphics", "lighting", Kind.Choice, OffToUltra, Graphics: true, ForwardOnly: true),
        new("ssr", "graphics", "lighting", Kind.Choice, new[] { ("settings.v.off", 0f), ("settings.v.on", 1f), ("settings.v.high", 2f) }, Graphics: true, ForwardOnly: true),
        new("street_reflections", "graphics", "lighting", Kind.Choice, OffToHigh, Graphics: true, ForwardOnly: true),
        new("probes", "graphics", "lighting", Kind.Toggle, None, Graphics: true, ForwardOnly: true),
        new("gi", "graphics", "lighting", Kind.Toggle, None, Graphics: true, ForwardOnly: true),
        new("sss", "graphics", "lighting", Kind.Choice, OffToHigh, Graphics: true, ForwardOnly: true),
        new("glow", "graphics", "lighting", Kind.Toggle, None, Graphics: true),

        new("window_mode", "display", "window", Kind.Choice, new[] { ("settings.v.windowed", 0f), ("settings.v.borderless", 1f), ("settings.v.exclusive", 2f) }),
        new("vsync", "display", "window", Kind.Choice, new[] { ("settings.v.off", 0f), ("settings.v.on", 1f), ("settings.v.adaptive", 2f) }),
        new("max_fps", "display", "window", Kind.Choice, new[] { ("settings.v.unlimited", 0f), ("30", 30f), ("60", 60f), ("90", 90f), ("120", 120f), ("144", 144f), ("165", 165f), ("240", 240f) }),
        new("ui_scale", "display", "picture", Kind.Choice, new[] { ("75%", 0.75f), ("90%", 0.9f), ("100%", 1f), ("110%", 1.1f), ("125%", 1.25f), ("150%", 1.5f) }),
        new("brightness", "display", "picture", Kind.Slider, None, 0.7f, 1.3f, 0.02f),
        new("show_fps", "display", "picture", Kind.Toggle, None),

        new("master_volume", "audio", "volume", Kind.Slider, None, 0, 1, 0.05f),
        new("effects_volume", "audio", "volume", Kind.Slider, None, 0, 1, 0.05f),
        new("music_volume", "audio", "volume", Kind.Slider, None, 0, 1, 0.05f),
        new("voice_volume", "audio", "volume", Kind.Slider, None, 0, 1, 0.05f),

        new("language", "game", "general", Kind.Choice, new[] { ("settings.v.system", 0f), ("English", 1f), ("Nederlands", 2f) }),
        new("camera_view", "game", "controls", Kind.Choice, new[] { ("settings.v.camera_high", 0f), ("settings.v.camera_low", 1f) }),
        new("look_sensitivity", "game", "controls", Kind.Slider, None, 0.25f, 3f, 0.05f),
        new("invert_look", "game", "controls", Kind.Toggle, None),
    };

    public static readonly string[] Tabs = { "graphics", "display", "audio", "game" };

    /// <summary>
    /// The graphics presets, by preset index. The render scale is dynamic in all of them. GI (SDFGI)
    /// is off in all of them: it turns the county's shade near-black (2026-10-23); the toggle stays.
    /// </summary>
    private static readonly Dictionary<string, float>[] Presets =
    {
        Preset(msaa: 1, lod: 0, aniso: 2, crowd: 0, shadows: 1, ssao: 0, ssr: 0, street: 0, probes: 0, gi: 0, sss: 1),
        Preset(msaa: 1, lod: 1, aniso: 3, crowd: 1, shadows: 2, ssao: 1, ssr: 0, street: 1, probes: 1, gi: 0, sss: 2),
        Preset(msaa: 2, lod: 2, aniso: 4, crowd: 2, shadows: 3, ssao: 3, ssr: 1, street: 2, probes: 1, gi: 0, sss: 3),
        Preset(msaa: 2, lod: 3, aniso: 4, crowd: 2, shadows: 4, ssao: 4, ssr: 2, street: 3, probes: 1, gi: 0, sss: 3),
    };

    private static Dictionary<string, float> Preset(float msaa, float lod, float aniso, float crowd, float shadows, float ssao, float ssr, float street, float probes, float gi, float sss) => new()
    {
        ["render_scale"] = 0, ["upscaler"] = 1, ["sharpness"] = 0.6f, ["msaa"] = msaa, ["screen_aa"] = 0, ["taa"] = 0, ["debanding"] = 1,
        ["lod"] = lod, ["anisotropy"] = aniso, ["crowd"] = crowd, ["shadows"] = shadows, ["ssao"] = ssao, ["ssr"] = ssr,
        ["street_reflections"] = street, ["probes"] = probes, ["gi"] = gi, ["sss"] = sss, ["glow"] = 1,
    };

    private static readonly Dictionary<string, float> Base = new()
    {
        ["window_mode"] = 0, ["vsync"] = 1, ["max_fps"] = 0, ["ui_scale"] = 1, ["brightness"] = 1, ["show_fps"] = 0,
        ["master_volume"] = 0.9f, ["effects_volume"] = 1, ["music_volume"] = 0.7f, ["voice_volume"] = 1, ["language"] = 0, ["camera_view"] = 0, ["look_sensitivity"] = 1, ["invert_look"] = 0,
    };

    private const string Path = "user://settings.cfg";

    public static Settings Current { get; private set; } = new();
    /// <summary>After any change (the key that changed).</summary>
    public static event Action<string>? Changed;
    /// <summary>A harness run (captures, headless tests): the settings file is left alone.</summary>
    public static bool Harness { get; } = OS.GetCmdlineUserArgs().Any(a => a is "--shot" or "--quit" or "--faces" or "--fixedres");

    private readonly Dictionary<string, float> _v = new();

    public float this[string key] => _v.TryGetValue(key, out var v) ? v : 0;
    public static Def DefOf(string key) => Defs.First(d => d.Key == key);

    public int PresetIndex => (int)this["preset"];
    /// <summary>0: dynamic; otherwise a fixed fraction of the window.</summary>
    public float RenderScale => this["render_scale"];
    public int Upscaler => (int)this["upscaler"];
    public float Sharpness => this["sharpness"];
    public int Msaa => (int)this["msaa"];
    public int ScreenAa => (int)this["screen_aa"];
    public bool Taa => this["taa"] > 0.5f;
    public bool Debanding => this["debanding"] > 0.5f;
    public int Lod => (int)this["lod"];
    public int Anisotropy => (int)this["anisotropy"];
    public int CrowdLevel => (int)this["crowd"];
    public int Shadows => (int)this["shadows"];
    public int Ssao => (int)this["ssao"];
    public int Ssr => (int)this["ssr"];
    public int StreetReflections => (int)this["street_reflections"];
    public bool Probes => this["probes"] > 0.5f;
    public bool Gi => this["gi"] > 0.5f;
    public int Sss => (int)this["sss"];
    public bool Glow => this["glow"] > 0.5f;
    public int WindowMode => (int)this["window_mode"];
    public int VSync => (int)this["vsync"];
    public int MaxFps => (int)this["max_fps"];
    public float UiScale => this["ui_scale"];
    public float Brightness => this["brightness"];
    public bool ShowFps => this["show_fps"] > 0.5f;
    public float MasterVolume => this["master_volume"];
    public float EffectsVolume => this["effects_volume"];
    public float MusicVolume => this["music_volume"];
    public float VoiceVolume => this["voice_volume"];
    public int Language => (int)this["language"];
    /// <summary>0: the high street camera; 1: lower, nearer the title's (more facades, less roof).</summary>
    public int CameraView => (int)this["camera_view"];
    public float LookSensitivity => this["look_sensitivity"];
    public bool InvertLook => this["invert_look"] > 0.5f;

    /// <summary>Wandering pedestrians for the crowd level.</summary>
    public int Wanderers => CrowdLevel switch { 0 => 10, 1 => 18, _ => 28 };
    /// <summary>The street mirror's resolution, a fraction of the window (0: off).</summary>
    public float StreetMirrorScale => StreetReflections switch { 1 => 0.35f, 2 => 0.5f, 3 => 0.75f, _ => 0f };
    /// <summary>Mesh LOD threshold in pixels: higher swaps to simpler meshes sooner.</summary>
    public float LodThreshold => Lod switch { 0 => 4f, 1 => 2f, 2 => 1f, _ => 0.5f };
    /// <summary>The locale the language setting picks.</summary>
    public string Locale => Language switch { 1 => "en", 2 => "nl", _ => OS.GetLocaleLanguage() == "nl" ? "nl" : "en" };

    /// <summary>Loads the file (or the defaults) into <see cref="Current"/> and applies it.</summary>
    public static void Load()
    {
        var s = new Settings();
        s.Reset();
        if (Harness)
        {
            s._v["render_scale"] = 1;
        }
        else
        {
            var cfg = new ConfigFile();
            if (cfg.Load(Path) == Error.Ok)
            {
                foreach (var d in Defs)
                    if (cfg.HasSectionKey(d.Tab, d.Key)) s._v[d.Key] = (float)cfg.GetValue(d.Tab, d.Key).AsDouble();
                // 2: debanding on (the sky's and the haze's soft gradients banded in 8 bits); its
                // noise is below one step of the screen's colour, never a visible grain
                var version = (int)cfg.GetValue("meta", "version", 1).AsDouble();
                if (version < 2) s._v["debanding"] = 1;
                // 3: GI (SDFGI) off, as in every preset since it turned the county's shade near-black;
                // left on from the old Ultra it re-voxelised the districts as the camera moved (slow on Apple GPUs)
                if (version < 3) s._v["gi"] = 0;
                if (version < 3 && (int)s["preset"] == Custom) s._v["preset"] = s.MatchingPreset();
            }
        }
        Current = s;
        s.ApplyGlobal(force: true);
    }

    /// <summary>Everything back to the defaults for this machine.</summary>
    public void Reset()
    {
        foreach (var (k, v) in Base) _v[k] = v;
        UsePreset(Quality.DefaultPreset);
    }

    /// <summary>The settings screen's reset: the defaults, applied now ("*" to the listeners).</summary>
    public void ResetToDefaults()
    {
        Reset();
        ApplyGlobal(force: false);
        Changed?.Invoke("*");
    }

    public void Save()
    {
        if (Harness) return;
        var cfg = new ConfigFile();
        foreach (var d in Defs) cfg.SetValue(d.Tab, d.Key, this[d.Key]);
        cfg.SetValue("meta", "version", 3);
        var err = cfg.Save(Path);
        if (err != Error.Ok) GD.PushWarning($"settings: could not save {Path}: {err}");
    }

    /// <summary>Change one setting and apply it now. A preset sets all the graphics; changing one graphics setting by hand makes the preset Custom (unless it matches one).</summary>
    public void Set(string key, float value)
    {
        if (key == "preset")
        {
            if ((int)value < Custom) UsePreset((int)value);
        }
        else
        {
            _v[key] = value;
            if (DefOf(key).Graphics) _v["preset"] = MatchingPreset();
        }
        ApplyGlobal(force: false);
        Changed?.Invoke(key);
    }

    private void UsePreset(int index)
    {
        foreach (var (k, v) in Presets[Math.Clamp(index, 0, Presets.Length - 1)]) _v[k] = v;
        _v["preset"] = index;
    }

    private int MatchingPreset()
    {
        for (var i = 0; i < Presets.Length; i++)
            if (Presets[i].All(kv => Mathf.IsEqualApprox(this[kv.Key], kv.Value))) return i;
        return Custom;
    }

    // ---- applying: the window, the root viewport and the renderer's globals ----

    private int _appliedWindow = -1, _appliedVsync = -1;

    private void ApplyGlobal(bool force)
    {
        if (!Harness)
        {
            var mode = WindowMode switch { 1 => DisplayServer.WindowMode.Fullscreen, 2 => DisplayServer.WindowMode.ExclusiveFullscreen, _ => DisplayServer.WindowMode.Windowed };
            if (force && WindowMode == 0) _appliedWindow = 0; // leave a fresh window as the OS made it
            else if (_appliedWindow != WindowMode) { DisplayServer.WindowSetMode(mode); _appliedWindow = WindowMode; }
            if (force || _appliedVsync != VSync)
            {
                DisplayServer.WindowSetVsyncMode(VSync switch { 0 => DisplayServer.VSyncMode.Disabled, 2 => DisplayServer.VSyncMode.Adaptive, _ => DisplayServer.VSyncMode.Enabled });
                _appliedVsync = VSync;
            }
            Engine.MaxFps = MaxFps;
        }
        if (Engine.GetMainLoop() is SceneTree tree)
        {
            tree.Root.ContentScaleFactor = UiScale;
            ApplyViewport(tree.Root);
        }
        RenderingServer.DirectionalShadowAtlasSetSize(Shadows >= 4 ? 8192 : Shadows >= 2 ? 4096 : 2048, true);
        // Low is unfiltered (hard but clean edges): the cheap soft filters sample with visible noise.
        RenderingServer.DirectionalSoftShadowFilterSetQuality(Shadows switch
        {
            <= 1 => RenderingServer.ShadowQuality.Hard, 2 => RenderingServer.ShadowQuality.SoftMedium,
            3 => RenderingServer.ShadowQuality.SoftHigh, _ => RenderingServer.ShadowQuality.SoftUltra,
        });
        if (Quality.ForwardPlus)
        {
            if (Ssao > 0)
                RenderingServer.EnvironmentSetSsaoQuality(Ssao switch
                {
                    1 => RenderingServer.EnvironmentSsaoQuality.Low, 2 => RenderingServer.EnvironmentSsaoQuality.Medium,
                    3 => RenderingServer.EnvironmentSsaoQuality.High, _ => RenderingServer.EnvironmentSsaoQuality.Ultra,
                }, Ssao <= 2, 0.5f, 2, 50, 300);
            RenderingServer.EnvironmentSetSsrHalfSize(Ssr < 2);
            RenderingServer.SubSurfaceScatteringSetQuality(Sss switch
            {
                0 => RenderingServer.SubSurfaceScatteringQuality.Disabled, 1 => RenderingServer.SubSurfaceScatteringQuality.Low,
                2 => RenderingServer.SubSurfaceScatteringQuality.Medium, _ => RenderingServer.SubSurfaceScatteringQuality.High,
            });
        }
        ApplyAudio();
        var locale = Locale;
        if (TranslationServer.GetLocale() != locale) TranslationServer.SetLocale(locale);
    }

    /// <summary>Anti-aliasing, mesh detail and texture filtering for a viewport (the scale is RenderScale's).</summary>
    public void ApplyViewport(Viewport vp)
    {
        vp.Msaa3D = Msaa switch { 1 => Viewport.Msaa.Msaa2X, 2 => Viewport.Msaa.Msaa4X, 3 => Viewport.Msaa.Msaa8X, _ => Viewport.Msaa.Disabled };
        vp.ScreenSpaceAA = Quality.ForwardPlus ? ScreenAa switch { 1 => Viewport.ScreenSpaceAAEnum.Fxaa, 2 => Viewport.ScreenSpaceAAEnum.Smaa, _ => Viewport.ScreenSpaceAAEnum.Disabled } : Viewport.ScreenSpaceAAEnum.Disabled;
        vp.UseTaa = Quality.ForwardPlus && Taa;
        vp.UseDebanding = Debanding;
        vp.MeshLodThreshold = LodThreshold;
        vp.AnisotropicFilteringLevel = (Viewport.AnisotropicFiltering)Math.Clamp(Anisotropy, 0, 4);
    }

    private void ApplyAudio()
    {
        // a limiter on the master: many sounds at once (a cheering crowd, engines, the music) must
        // not sum past full scale and clip (clipping crackles)
        if (AudioServer.GetBusEffectCount(0) == 0)
            AudioServer.AddBusEffect(0, new AudioEffectHardLimiter { CeilingDb = -1.0f, PreGainDb = 0f, Release = 0.1f });
        SetVolume(0, MasterVolume);
        SetVolume(Bus("Effects"), EffectsVolume);
        SetVolume(Bus("Music"), MusicVolume);
        SetVolume(Bus("Voice"), VoiceVolume);
    }

    /// <summary>The audio bus of that name (made, sending to <paramref name="send"/>, the first time).</summary>
    public static int Bus(string name, string send = "Master")
    {
        var i = AudioServer.GetBusIndex(name);
        if (i >= 0) return i;
        if (send != "Master") Bus(send);
        AudioServer.AddBus();
        i = AudioServer.BusCount - 1;
        AudioServer.SetBusName(i, name);
        AudioServer.SetBusSend(i, send);
        return i;
    }

    private static void SetVolume(int bus, float linear)
    {
        AudioServer.SetBusMute(bus, linear <= 0.001f);
        AudioServer.SetBusVolumeDb(bus, Mathf.LinearToDb(Mathf.Max(linear, 0.001f)));
    }

    /// <summary>Harness (--settings-selftest): every setting through every value it offers, then the defaults again.</summary>
    public static void SelfTest()
    {
        var s = Current;
        var steps = 0;
        foreach (var d in Defs)
        {
            var values = d.Kind switch
            {
                Kind.Toggle => new[] { 0f, 1f },
                Kind.Slider => new[] { d.Min, (d.Min + d.Max) / 2, d.Max },
                _ => d.Choices.Where(c => d.Offer?.Invoke(c.Value) ?? true).Select(c => c.Value).ToArray(),
            };
            foreach (var v in values) { s.Set(d.Key, v); steps++; }
        }
        s.ResetToDefaults();
        GD.Print($"settings selftest: {steps} changes applied, back to {Quality.Name(s.PresetIndex)}");
    }

    /// <summary>The value shown for a setting: its choice label or a percentage.</summary>
    public static string Format(Def d, float v) => d.Kind switch
    {
        Kind.Slider => $"{Mathf.RoundToInt(v * 100)}%",
        Kind.Toggle => v > 0.5f ? "settings.v.on" : "settings.v.off",
        _ => d.Choices.FirstOrDefault(c => Mathf.IsEqualApprox(c.Value, v)).Label ?? v.ToString(),
    };
}
