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
    private static readonly Shader FarShader = GD.Load<Shader>("res://assets/shaders/surface_far.gdshader");
    private static readonly Shader GlassShader = GD.Load<Shader>("res://assets/shaders/glass.gdshader");
    private static readonly Shader FaceShader = GD.Load<Shader>("res://assets/shaders/surface_face.gdshader");
    private static readonly Shader MeshyFaceShader = GD.Load<Shader>("res://assets/shaders/surface_meshyface.gdshader");
    private static readonly Dictionary<string, ShaderMaterial> Cache = new();
    // harness: --nofx sss (A/B captures)
    private static readonly string[] NoFx = OS.GetCmdlineUserArgs() is var a && Array.IndexOf(a, "--nofx") is var i && i >= 0
        && i + 1 < a.Length ? a[i + 1].Split(',') : Array.Empty<string>();
    private static readonly bool NoSss = NoFx.Contains("sss");
    // (the glass shader is a ShaderMaterial too, so the cache type stays)
    private static readonly Dictionary<string, (Texture2D Tex, Vector3 Mean)?> Textures = new();

    private sealed record Recipe(
        string? DetailAlbedo = null, string? DetailNormal = null, float Repeat = 4, float AlbedoMix = 1, float NormalStrength = 0.7f,
        float Wear = 0.25f, float Grime = 0.5f, float BaseGrime = 0, int Emission = 0, float EmissionEnergy = 1,
        float? Roughness = null, float? Metallic = null, float Specular = 0.5f, float Sss = 0, float Clearcoat = 0, float Rim = 0,
        bool DoubleSided = false, float AoAlbedo = 0.35f,
        float Wet = 0, float Porosity = 0.5f, float Puddles = 0, float ClearcoatRoughness = 0.08f, float Planar = 0,
        Color? GrimeTint = null, bool TintByAlpha = false, float NormalMap = 1f);

    // Character skin tints from the vertex colours (blender/flashchars2/character.py skin_tints): a cool
    // five o'clock shadow and a warm blush; the same colours as the Blender previews.
    private static readonly Color Stubble = new(0.46f, 0.49f, 0.62f);

    private static readonly Dictionary<string, Recipe> Recipes = new()
    {
        ["asphalt"] = new("asphalt_albedo", "asphalt_normal", Repeat: 4, Wear: 0, Grime: 0.35f, Roughness: 0.36f, Specular: 0.6f, Wet: 1, Porosity: 0.6f, Puddles: 0.22f, Planar: 1),
        ["concrete"] = new("sidewalk_albedo", "sidewalk_normal", Repeat: 4, Wear: 0.15f, Grime: 0.4f, Roughness: 0.7f, Specular: 0.45f, Wet: 0.8f, Porosity: 0.55f, Puddles: 0f, Planar: 0.3f),
        ["tile"] = new("sidewalk_albedo", "sidewalk_normal", Repeat: 4, Wear: 0.15f, Grime: 0.4f, Roughness: 0.55f, Wet: 0.8f, Porosity: 0.4f, Puddles: 0f, Planar: 0.35f),
        ["terrazzo"] = new(Wear: 0.25f, Grime: 0.2f, Roughness: 0.18f, Specular: 0.6f, Wet: 0.6f, Porosity: 0.2f, Planar: 0.4f),
        ["stucco"] = new(null, "stucco_normal", Repeat: 2, NormalStrength: 0.45f, Grime: 0.55f, BaseGrime: 0.45f, Wet: 0.5f, Porosity: 0.5f),
        ["brick"] = new(null, "stucco_normal", Repeat: 2, NormalStrength: 0.5f, Grime: 0.55f, BaseGrime: 0.45f),
        ["paint"] = new(Wear: 0, Grime: 0.3f, Roughness: 0.7f, Specular: 0.35f, Wet: 1, Porosity: 0.3f, Puddles: 0f, Planar: 0.8f),
        ["roof"] = new("roof_albedo", "roof_normal", Repeat: 4, Wear: 0.1f, Grime: 0.45f, Roughness: 0.9f, Specular: 0.35f, Wet: 0.7f, Porosity: 0.5f, Puddles: 0f),
        ["gravel"] = new("gravel_albedo", null, Repeat: 2, Wear: 0, Grime: 0.3f),
        ["metal"] = new(Wear: 0.35f, Grime: 0.35f, Metallic: 0.65f, Roughness: 0.38f, Wet: 0.4f, Porosity: 0.1f),
        ["brass"] = new(Wear: 0.4f, Grime: 0.2f, Metallic: 1f, Roughness: 0.16f),
        ["gold"] = new(Wear: 0.3f, Grime: 0.1f, Metallic: 1f, Roughness: 0.12f),
        ["chrome"] = new(Wear: 0.15f, Grime: 0.08f, Metallic: 1f, Roughness: 0.05f, AoAlbedo: 0.15f),
        ["mirror"] = new(Wear: 0, Grime: 0.05f, Metallic: 1f, Roughness: 0.02f, AoAlbedo: 0.1f),
        ["marble"] = new(Wear: 0.1f, Grime: 0.15f, Roughness: 0.1f, Specular: 0.65f, Wet: 0.3f, Porosity: 0.1f, Planar: 0.5f),
        ["glaze"] = new(Wear: 0.1f, Grime: 0.2f, Roughness: 0.07f, Specular: 0.7f),
        ["lacquer"] = new(Wear: 0.25f, Grime: 0.2f, Roughness: 0.12f, Specular: 0.6f, Clearcoat: 0.6f),
        ["glass"] = new(Wear: 0, Grime: 0.15f, Roughness: 0.04f, Specular: 0.85f, AoAlbedo: 0.1f),
        ["carpaint"] = new(Wear: 0.1f, Grime: 0.08f, Clearcoat: 1f, ClearcoatRoughness: 0.03f, Roughness: 0.3f, Metallic: 0.35f, AoAlbedo: 0.3f),
        ["rubber"] = new(Wear: 0.1f, Grime: 0.3f, Roughness: 0.85f, Wet: 0.5f),
        ["plastic"] = new(Wear: 0.2f, Grime: 0.2f, Roughness: 0.5f),
        ["wood"] = new(Wear: 0.3f, Grime: 0.35f, Roughness: 0.75f),
        ["fabric"] = new(Wear: 0.1f, Grime: 0.2f, Roughness: 0.9f, DoubleSided: true),
        ["cloth"] = new(Wear: 0.1f, Grime: 0.12f, Roughness: 0.85f, Rim: 0.06f),
        ["leather"] = new(Wear: 0.35f, Grime: 0.15f, Roughness: 0.68f, Specular: 0.4f, Rim: 0.1f),   // a soft sheen, not lacquer
        ["foliage"] = new(Wear: 0, Grime: 0.1f, Roughness: 0.5f, Specular: 0.45f, DoubleSided: true, Sss: 0.3f, AoAlbedo: 0.5f),
        ["bark"] = new(Wear: 0.2f, Grime: 0.3f, Roughness: 0.85f),
        ["soil"] = new(Wear: 0, Grime: 0.2f, Roughness: 0.95f),
        // grime 1/0.55: the shader scales B by 0.55 when there is no detail texture, so B is the tint amount
        ["skin"] = new(Wear: 0, Grime: 1.8f, Sss: 0.22f, Rim: 0.08f, AoAlbedo: 0.45f, GrimeTint: Stubble, TintByAlpha: true),
        // the Meshy models (blender/meshy_import.py): one baked colour map and a normal map for the whole body
        ["meshy"] = new(Wear: 0, Grime: 0, Roughness: 0.72f, Specular: 0.4f, Sss: 0.12f, Rim: 0.07f, AoAlbedo: 0f, NormalMap: 0.8f),
        // the Meshy vehicles: their own roughness and metal maps, a light clearcoat on the paint
        ["meshyvehicle"] = new(Wear: 0, Grime: 0.05f, Specular: 0.5f, Clearcoat: 0.35f, ClearcoatRoughness: 0.08f, AoAlbedo: 0f, NormalMap: 0.8f),
        // sunglasses lenses: glossy and dark; near-mirror smooth so a low sun shows as a small glint, not a lens-wide glow
        ["lens"] = new(Wear: 0, Grime: 0, Roughness: 0.04f, Specular: 0.1f, AoAlbedo: 0f),
        ["hair"] = new(Wear: 0.15f, Grime: 0, Rim: 0.08f),
        ["eye"] = new(Wear: 0, Grime: 0, Specular: 0.45f, AoAlbedo: 0.15f),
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

    public static Material For(Material? source, string name, bool character, bool hasMasks, bool far = false, bool face = false)
    {
        var key = $"{name}|{character}|{hasMasks}|{far}|{face}";
        if (character && NoFx.Contains("plainchar")) return new StandardMaterial3D { AlbedoColor = (source as BaseMaterial3D)?.AlbedoColor ?? Colors.White, Roughness = 0.5f };
        if (Cache.TryGetValue(key, out var cached)) return cached;
        var lower = name.ToLowerInvariant();
        string surface;
        if (lower.StartsWith("pal_"))
        {
            var k = lower[4..];
            surface = Legacy.TryGetValue(k, out var s) ? s : k.StartsWith("skin") ? "skin" : k.StartsWith("hair") ? "hair" : k.StartsWith("shirt") || k.StartsWith("dress") || k.StartsWith("suit") || k.StartsWith("vest") || k.StartsWith("cap") ? "cloth" : "stucco";
        }
        else surface = lower.StartsWith("plastic_lens") ? "lens" : lower.Split('_')[0];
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
        var m = new ShaderMaterial { Shader = face ? FaceShader : far ? FarShader : recipe.DoubleSided || std?.CullMode == BaseMaterial3D.CullModeEnum.Disabled ? Double : Single, ResourceName = name };
        var colour = std?.AlbedoColor ?? new Color(0.8f, 0.8f, 0.8f);
        m.SetShaderParameter("albedo", colour);
        if (std?.AlbedoTexture is { } at) { m.SetShaderParameter("albedo_texture", at); m.SetShaderParameter("use_albedo_texture", true); }
        if (std?.RoughnessTexture is { } rt && surface.StartsWith("meshy")) { m.SetShaderParameter("orm_texture", rt); m.SetShaderParameter("use_orm_texture", true); }
        if (std?.NormalTexture is { } nt && std.NormalEnabled) { m.SetShaderParameter("normal_texture", nt); m.SetShaderParameter("use_normal_texture", true); m.SetShaderParameter("normal_texture_strength", recipe.NormalMap); }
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
        if (recipe.GrimeTint is { } gt) m.SetShaderParameter("grime_tint", gt);
        m.SetShaderParameter("tint_by_alpha", recipe.TintByAlpha && character);
        m.SetShaderParameter("base_grime", character ? 0f : recipe.BaseGrime);
        var emission = recipe.Emission;
        if (surface == "glass" && (lower.Contains("shop") || lower.Contains("window"))) emission = 2;
        m.SetShaderParameter("emission_mode", emission);
        m.SetShaderParameter("emission_energy", recipe.EmissionEnergy);
        m.SetShaderParameter("cutaway", !character);
        m.SetShaderParameter("sss", NoSss ? 0f : recipe.Sss);
        m.SetShaderParameter("clearcoat", recipe.Clearcoat);
        m.SetShaderParameter("rim", character ? recipe.Rim : 0f);
        m.SetShaderParameter("alpha_is_sway", surface == "foliage");
        m.SetShaderParameter("wet_capable", recipe.Wet);
        m.SetShaderParameter("porosity", recipe.Porosity);
        m.SetShaderParameter("puddle_amount", recipe.Puddles);
        if (recipe.Puddles > 0) m.SetShaderParameter("puddle_noise", Puddles.Noise);
        m.SetShaderParameter("clearcoat_roughness", recipe.ClearcoatRoughness);
        m.SetShaderParameter("planar", far ? 0f : recipe.Planar);
        Cache[key] = m;
        return m;
    }

    /// <summary>
    /// Replace every surface material under <paramref name="root"/>. <paramref name="far"/> is for the
    /// backdrop: no scene fog, a fixed haze instead (surface_far.gdshader).
    /// </summary>
    public static void Apply(Node root, bool character, bool far = false)
    {
        foreach (var mi in root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (mi.Mesh is null || mi.HasMeta(Flash.Look.Cutaway.Meta + "_twin")) continue;
            if (!character && !far) mi.SetMeta(Flash.Look.Cutaway.Meta, true);   // the see-through hole may cut it
            var paint = character ? FacePaint(mi) : null;
            var meshyFace = character ? MeshyFace(mi) : null;
            for (var i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            {
                // The mesh's own (imported) material first, so applying twice still reads the Blender colours.
                var src = mi.Mesh.SurfaceGetMaterial(i) ?? mi.GetSurfaceOverrideMaterial(i);
                var name = src?.ResourceName is { Length: > 0 } rn ? rn : "stucco_default";
                var hasMasks = mi.Mesh is ArrayMesh am && (am.SurfaceGetFormat(i) & Mesh.ArrayFormat.FormatColor) != 0;
                var mat = paint is not null && IsFaceSkin(name) ? FaceMaterial(src, name, hasMasks, mi.Mesh, paint)
                    : meshyFace is not null ? MeshyFaceMaterial(src, name, hasMasks, mi.Mesh, meshyFace)
                    : For(src, name, character, hasMasks, far);
                mi.SetSurfaceOverrideMaterial(i, mat);
            }
        }
    }

    /// <summary>
    /// A painted face's shapes (the fp_ uniforms of face_paint.gdshaderinc): the glTF extras the
    /// Blender build puts on the character mesh (blender/flashchars2/facepaint.py), or null.
    /// </summary>
    public static Godot.Collections.Dictionary? FacePaint(MeshInstance3D mi) =>
        mi.HasMeta("extras") && mi.GetMeta("extras").AsGodotDictionary() is { } ex && ex.ContainsKey("face_paint")
            ? ex["face_paint"].AsGodotDictionary() : null;

    /// <summary>A Meshy character's face on its texture (blender/meshy_face.py: the glTF extras "meshy_face"), or null.</summary>
    public static Godot.Collections.Dictionary? MeshyFace(MeshInstance3D mi) =>
        mi.HasMeta("extras") && mi.GetMeta("extras").AsGodotDictionary() is { } ex && ex.ContainsKey("meshy_face")
            ? ex["meshy_face"].AsGodotDictionary() : null;

    /// <summary>The model's material with its face made to blink and talk: one per model; Face.cs copies it per character.</summary>
    private static Material MeshyFaceMaterial(Material? src, string name, bool hasMasks, Mesh mesh, Godot.Collections.Dictionary face)
    {
        var key = $"{name}|meshyface|{mesh.GetInstanceId()}";
        if (Cache.TryGetValue(key, out var cached)) return cached;
        if (For(src, name, true, hasMasks) is not ShaderMaterial shared) return For(src, name, true, hasMasks);
        var m = (ShaderMaterial)shared.Duplicate();
        m.Shader = MeshyFaceShader;
        float[] F(string k) => face.TryGetValue(k, out var v) ? v.AsGodotArray().Select(x => (float)x).ToArray() : Array.Empty<float>();
        if (face.TryGetValue("map", out var path) && ResourceLoader.Exists(path.AsString())) m.SetShaderParameter("mf_map", GD.Load<Texture2D>(path.AsString()));
        m.SetShaderParameter("mf_eyes", face.TryGetValue("eyes", out var e) ? (float)e : 0f);
        foreach (var (k, uniform) in new[] { ("lid", "mf_lid"), ("lash", "mf_lash"), ("inner", "mf_inner") })
            if (F(k) is { Length: >= 3 } c) m.SetShaderParameter(uniform, new Color(c[0], c[1], c[2]));
        Cache[key] = m;
        return m;
    }

    /// <summary>The skin the face is drawn on (not the nails).</summary>
    public static bool IsFaceSkin(string name) => name.StartsWith("skin_") && !name.StartsWith("skin_nail");

    /// <summary>The skin with this model's face drawn on it: one material per model (its shapes); Face.cs copies it per character to animate it.</summary>
    private static Material FaceMaterial(Material? src, string name, bool hasMasks, Mesh mesh, Godot.Collections.Dictionary paint)
    {
        var key = $"{name}|face|{mesh.GetInstanceId()}";
        if (Cache.TryGetValue(key, out var cached)) return cached;
        if (For(src, name, true, hasMasks, face: true) is not ShaderMaterial shared) return For(src, name, true, hasMasks);
        var m = (ShaderMaterial)shared.Duplicate();
        foreach (var (k, v) in paint)
        {
            var a = v.AsGodotArray();
            Variant value = a.Count switch
            {
                3 => new Color((float)a[0], (float)a[1], (float)a[2]),
                4 => new Vector4((float)a[0], (float)a[1], (float)a[2], (float)a[3]),
                _ => (float)a[0],
            };
            m.SetShaderParameter(k.AsString(), value);
        }
        Cache[key] = m;
        return m;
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
