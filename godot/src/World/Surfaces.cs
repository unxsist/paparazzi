using Godot;

namespace Flash.World;

/// <summary>
/// Turns imported materials into the Flash! surface shader, by material name (`<surface>_<colour>`,
/// see docs/art/ASSET_SPEC.md). Characters never get the see-through hole.
/// </summary>
public static class Surfaces
{
    private static readonly Shader Single = GD.Load<Shader>("res://assets/shaders/surface.gdshader");
    private static readonly Shader Double = GD.Load<Shader>("res://assets/shaders/surface_double.gdshader");
    private static readonly Shader GlassShader = GD.Load<Shader>("res://assets/shaders/glass.gdshader");
    private static readonly Dictionary<string, ShaderMaterial> Cache = new();
    // (the glass shader is a ShaderMaterial too, so the cache type stays)
    private static readonly Dictionary<string, (Texture2D Tex, Vector3 Mean)?> Textures = new();

    private sealed record Recipe(
        string? DetailAlbedo = null, string? DetailNormal = null, float Repeat = 4, float AlbedoMix = 1, float NormalStrength = 0.7f,
        float Wear = 0.25f, float Grime = 0.5f, float BaseGrime = 0, int Emission = 0, float EmissionEnergy = 1,
        float? Roughness = null, float? Metallic = null, float Specular = 0.5f, float Sss = 0, float Clearcoat = 0, float Rim = 0,
        bool DoubleSided = false, float AoAlbedo = 0.35f,
        float Wet = 0, float Porosity = 0.5f, float Puddles = 0, float ClearcoatRoughness = 0.08f);

    private static readonly Dictionary<string, Recipe> Recipes = new()
    {
        ["asphalt"] = new("asphalt_albedo", "asphalt_normal", Repeat: 4, Wear: 0, Grime: 0.35f, Roughness: 0.88f, Specular: 0.3f, Wet: 1, Porosity: 0.6f, Puddles: 0.35f),
        ["concrete"] = new("sidewalk_albedo", "sidewalk_normal", Repeat: 4, Wear: 0.15f, Grime: 0.4f, Roughness: 0.8f, Specular: 0.4f, Wet: 0.8f, Porosity: 0.55f, Puddles: 0.06f),
        ["tile"] = new("sidewalk_albedo", "sidewalk_normal", Repeat: 4, Wear: 0.15f, Grime: 0.4f, Roughness: 0.6f, Wet: 0.8f, Porosity: 0.4f, Puddles: 0.06f),
        ["terrazzo"] = new(Wear: 0.25f, Grime: 0.2f, Roughness: 0.18f, Specular: 0.6f, Wet: 0.6f, Porosity: 0.2f),
        ["stucco"] = new(null, "stucco_normal", Repeat: 2, NormalStrength: 0.45f, Grime: 0.55f, BaseGrime: 0.45f, Wet: 0.5f, Porosity: 0.5f),
        ["brick"] = new(null, "stucco_normal", Repeat: 2, NormalStrength: 0.5f, Grime: 0.55f, BaseGrime: 0.45f),
        ["paint"] = new(Wear: 0, Grime: 0.3f, Roughness: 0.7f, Specular: 0.35f, Wet: 1, Porosity: 0.3f, Puddles: 0.2f),
        ["roof"] = new("roof_albedo", "roof_normal", Repeat: 4, Wear: 0.1f, Grime: 0.45f, Roughness: 0.9f, Specular: 0.35f, Wet: 0.7f, Porosity: 0.5f, Puddles: 0.08f),
        ["gravel"] = new("gravel_albedo", null, Repeat: 2, Wear: 0, Grime: 0.3f),
        ["metal"] = new(Wear: 0.35f, Grime: 0.35f, Metallic: 0.65f, Roughness: 0.38f, Wet: 0.4f, Porosity: 0.1f),
        ["brass"] = new(Wear: 0.4f, Grime: 0.2f, Metallic: 1f, Roughness: 0.16f),
        ["gold"] = new(Wear: 0.3f, Grime: 0.1f, Metallic: 1f, Roughness: 0.12f),
        ["chrome"] = new(Wear: 0.15f, Grime: 0.08f, Metallic: 1f, Roughness: 0.05f, AoAlbedo: 0.15f),
        ["mirror"] = new(Wear: 0, Grime: 0.05f, Metallic: 1f, Roughness: 0.02f, AoAlbedo: 0.1f),
        ["marble"] = new(Wear: 0.1f, Grime: 0.15f, Roughness: 0.1f, Specular: 0.65f, Wet: 0.3f, Porosity: 0.1f),
        ["glaze"] = new(Wear: 0.1f, Grime: 0.2f, Roughness: 0.07f, Specular: 0.7f),
        ["lacquer"] = new(Wear: 0.25f, Grime: 0.2f, Roughness: 0.12f, Specular: 0.6f, Clearcoat: 0.6f),
        ["glass"] = new(Wear: 0, Grime: 0.15f, Roughness: 0.04f, Specular: 0.85f, AoAlbedo: 0.1f),
        ["carpaint"] = new(Wear: 0.1f, Grime: 0.08f, Clearcoat: 1f, ClearcoatRoughness: 0.03f, Roughness: 0.3f, Metallic: 0.35f, AoAlbedo: 0.3f),
        ["rubber"] = new(Wear: 0.1f, Grime: 0.3f, Roughness: 0.85f, Wet: 0.5f),
        ["plastic"] = new(Wear: 0.2f, Grime: 0.2f, Roughness: 0.5f),
        ["wood"] = new(Wear: 0.3f, Grime: 0.35f, Roughness: 0.75f),
        ["fabric"] = new(Wear: 0.1f, Grime: 0.2f, Roughness: 0.9f, DoubleSided: true),
        ["cloth"] = new(Wear: 0.1f, Grime: 0.12f, Roughness: 0.85f, Rim: 0.15f),
        ["leather"] = new(Wear: 0.35f, Grime: 0.15f, Roughness: 0.5f, Rim: 0.1f),
        ["foliage"] = new(Wear: 0, Grime: 0.1f, Roughness: 0.5f, Specular: 0.45f, DoubleSided: true, Sss: 0.3f, AoAlbedo: 0.5f),
        ["bark"] = new(Wear: 0.2f, Grime: 0.3f, Roughness: 0.85f),
        ["soil"] = new(Wear: 0, Grime: 0.2f, Roughness: 0.95f),
        ["skin"] = new(Wear: 0, Grime: 0, Roughness: 0.48f, Sss: 0.35f, Rim: 0.25f, AoAlbedo: 0.45f),
        ["hair"] = new(Wear: 0.15f, Grime: 0, Roughness: 0.42f, Rim: 0.2f),
        ["eye"] = new(Wear: 0, Grime: 0, Roughness: 0.05f, Specular: 0.9f, AoAlbedo: 0.1f),
        ["neon"] = new(Wear: 0, Grime: 0, Emission: 1, EmissionEnergy: 1.2f, Roughness: 0.3f),
        ["window"] = new(Wear: 0, Grime: 0.1f, Emission: 2, Roughness: 0.1f, Specular: 0.8f),
    };

    /// <summary>Old `pal_<key>` names from the first kit, mapped onto surfaces.</summary>
    private static readonly Dictionary<string, string> Legacy = new()
    {
        ["asphalt"] = "asphalt", ["asphalt_edge"] = "asphalt", ["sidewalk"] = "concrete", ["curb"] = "concrete", ["star_brass"] = "brass",
        ["glass"] = "glass", ["chrome"] = "chrome", ["dark_metal"] = "metal", ["rubber"] = "rubber", ["palm_leaf"] = "foliage",
        ["palm_trunk"] = "bark", ["soil"] = "soil", ["bush"] = "foliage", ["wood"] = "wood", ["gold"] = "gold", ["leather"] = "leather",
        ["denim"] = "cloth", ["eye_dark"] = "eye",
    };

    public static Material For(Material? source, string name, bool character, bool hasMasks)
    {
        var key = $"{name}|{character}|{hasMasks}";
        if (Cache.TryGetValue(key, out var cached)) return cached;
        var lower = name.ToLowerInvariant();
        string surface;
        if (lower.StartsWith("pal_"))
        {
            var k = lower[4..];
            surface = Legacy.TryGetValue(k, out var s) ? s : k.StartsWith("skin") ? "skin" : k.StartsWith("hair") ? "hair" : k.StartsWith("shirt") || k.StartsWith("dress") || k.StartsWith("suit") || k.StartsWith("vest") || k.StartsWith("cap") ? "cloth" : "stucco";
        }
        else surface = lower.Split('_')[0];
        var std = source as BaseMaterial3D;
        if (surface == "glass" && (lower.StartsWith("glass_shop") || lower.StartsWith("glass_window") || lower.StartsWith("glass_car")))
        {
            var g = new ShaderMaterial { Shader = GlassShader, ResourceName = name };
            var tint = std?.AlbedoColor ?? new Color(0.75f, 0.85f, 0.9f);
            g.SetShaderParameter("tint", tint);
            g.SetShaderParameter("base_alpha", lower.StartsWith("glass_car") ? 0.45f : lower.StartsWith("glass_window") ? 0.3f : 0.1f);
            g.SetShaderParameter("cutaway", !character);
            g.SetShaderParameter("night_glow", lower.StartsWith("glass_window") ? 1f : 0f);
            Cache[key] = g;
            return g;
        }
        var recipe = Recipes.GetValueOrDefault(surface, new Recipe());
        var m = new ShaderMaterial { Shader = recipe.DoubleSided || std?.CullMode == BaseMaterial3D.CullModeEnum.Disabled ? Double : Single, ResourceName = name };
        var colour = std?.AlbedoColor ?? new Color(0.8f, 0.8f, 0.8f);
        m.SetShaderParameter("albedo", colour);
        if (std?.AlbedoTexture is { } at) { m.SetShaderParameter("albedo_texture", at); m.SetShaderParameter("use_albedo_texture", true); }
        m.SetShaderParameter("roughness", recipe.Roughness ?? std?.Roughness ?? 0.7f);
        m.SetShaderParameter("metallic", recipe.Metallic ?? std?.Metallic ?? 0f);
        m.SetShaderParameter("specular", recipe.Specular);
        if (recipe.DetailAlbedo is { } da && Tex(da) is { } dat)
        {
            m.SetShaderParameter("detail_albedo", dat.Tex); m.SetShaderParameter("detail_mean", dat.Mean); m.SetShaderParameter("use_detail_albedo", true);
            m.SetShaderParameter("detail_albedo_mix", recipe.AlbedoMix);
        }
        if (recipe.DetailNormal is { } dn && Tex(dn) is { } dnt)
        {
            m.SetShaderParameter("detail_normal", dnt.Tex); m.SetShaderParameter("use_detail_normal", true);
            m.SetShaderParameter("detail_normal_strength", recipe.NormalStrength);
        }
        m.SetShaderParameter("detail_repeat_m", recipe.Repeat);
        m.SetShaderParameter("has_masks", hasMasks);
        m.SetShaderParameter("ao_albedo", recipe.AoAlbedo);
        m.SetShaderParameter("wear_strength", recipe.Wear);
        m.SetShaderParameter("grime_strength", recipe.Grime);
        m.SetShaderParameter("base_grime", character ? 0f : recipe.BaseGrime);
        var emission = recipe.Emission;
        if (surface == "glass" && (lower.Contains("shop") || lower.Contains("window"))) emission = 2;
        m.SetShaderParameter("emission_mode", emission);
        m.SetShaderParameter("emission_energy", recipe.EmissionEnergy);
        m.SetShaderParameter("cutaway", !character);
        m.SetShaderParameter("sss", recipe.Sss);
        m.SetShaderParameter("clearcoat", recipe.Clearcoat);
        m.SetShaderParameter("rim", character ? recipe.Rim : 0f);
        m.SetShaderParameter("alpha_is_sway", surface == "foliage");
        m.SetShaderParameter("wet_capable", recipe.Wet);
        m.SetShaderParameter("porosity", recipe.Porosity);
        m.SetShaderParameter("puddle_amount", recipe.Puddles);
        if (recipe.Puddles > 0) m.SetShaderParameter("puddle_noise", Puddles.Noise);
        m.SetShaderParameter("clearcoat_roughness", recipe.ClearcoatRoughness);
        Cache[key] = m;
        return m;
    }

    /// <summary>Replace every surface material under <paramref name="root"/>.</summary>
    public static void Apply(Node root, bool character)
    {
        foreach (var mi in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (mi.Mesh is null) continue;
            for (var i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            {
                var src = mi.GetSurfaceOverrideMaterial(i) ?? mi.Mesh.SurfaceGetMaterial(i);
                var name = src?.ResourceName is { Length: > 0 } rn ? rn : "stucco_default";
                var hasMasks = mi.Mesh is ArrayMesh am && (am.SurfaceGetFormat(i) & Mesh.ArrayFormat.FormatColor) != 0;
                mi.SetSurfaceOverrideMaterial(i, For(src, name, character, hasMasks));
            }
        }
    }

    /// <summary>A plain surface of a given type and colour (stand-ins, the ground).</summary>
    public static Material Plain(string surface, Color colour)
    {
        var std = new StandardMaterial3D { AlbedoColor = colour };
        return For(std, $"{surface}_{colour.ToHtml(false)}", false, false);
    }

    private static (Texture2D Tex, Vector3 Mean)? Tex(string name)
    {
        if (Textures.TryGetValue(name, out var t)) return t;
        var path = $"res://assets/textures/{name}.png";
        (Texture2D, Vector3)? result = null;
        if (ResourceLoader.Exists(path))
        {
            var tex = GD.Load<Texture2D>(path);
            var img = tex.GetImage();
            if (img.IsCompressed()) img.Decompress();
            img.Resize(4, 4, Image.Interpolation.Bilinear);
            var sum = Vector3.Zero;
            // Forward+ samples the texture sRGB-decoded (linear), so the mean must be linear too; the
            // Compatibility renderer gets the stored sRGB values, so there the mean stays sRGB.
            var compat = RenderingServer.GetCurrentRenderingMethod() == "gl_compatibility";
            for (var y = 0; y < 4; y++) for (var x = 0; x < 4; x++)
            {
                var c = compat ? img.GetPixel(x, y) : img.GetPixel(x, y).SrgbToLinear();
                sum += new Vector3(c.R, c.G, c.B);
            }
            result = (tex, sum / 16f);
        }
        Textures[name] = result;
        return result;
    }
}
