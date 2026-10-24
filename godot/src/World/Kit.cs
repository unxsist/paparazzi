using Godot;

namespace Flash.World;

/// <summary>
/// Instances assets from the Blender kit (`res://assets/models/<name>.glb`). When a model is missing
/// (the generator has not produced it yet) a box of the right footprint stands in, so the level
/// can be built and played before the art exists.
/// </summary>
public static class Kit
{
    private static readonly Dictionary<string, PackedScene?> Cache = new();
    private static readonly Dictionary<string, Material> Materials = new();

    public static readonly Dictionary<string, Color> Palette = new()
    {
        ["asphalt"] = new Color("#6d6a66"), ["sidewalk"] = new Color("#e9dfc8"), ["curb"] = new Color("#cfc8b8"),
        ["star_brass"] = new Color("#d9a441"), ["coral"] = new Color("#ff7a6b"), ["mint"] = new Color("#7fd1b9"),
        ["mustard"] = new Color("#f2c14e"), ["sky"] = new Color("#7cc4f0"), ["lilac"] = new Color("#c3a6e8"),
        ["cream"] = new Color("#f6efe0"), ["palm_leaf"] = new Color("#4fae5a"), ["palm_trunk"] = new Color("#a9825a"),
        ["glass"] = new Color("#a7d8f0"), ["dark_metal"] = new Color("#3b3b42"), ["chrome"] = new Color("#d8dde3"),
        ["white"] = new Color("#f4f4f4"), ["red"] = new Color("#e0393e"), ["wood"] = new Color("#b5804f"),
        ["skin_tan"] = new Color("#d9a07a"), ["denim"] = new Color("#3f5f8f"), ["suit_black"] = new Color("#1e1e24"),
        ["pink"] = new Color("#ff7bc2"), ["leather"] = new Color("#4a3426"), ["khaki"] = new Color("#b9a77a"),
    };

    /// <summary>
    /// The vehicles' sizes: width, height, length in metres (the Meshy models, measured from
    /// blender/meshy_vehicle.py's exports). Traffic spacing, colliders and parking all read these.
    /// </summary>
    public static readonly Dictionary<string, Vector3> Vehicles = new()
    {
        ["car_sedan"] = new(1.86f, 1.76f, 4.24f), ["car_taxi"] = new(2.16f, 1.98f, 3.95f), ["car_suv"] = new(1.97f, 2.29f, 4.0f),
        ["car_convertible"] = new(1.97f, 1.63f, 4.08f), ["car_limo"] = new(2.26f, 1.74f, 6.7f), ["van_delivery"] = new(2.05f, 2.94f, 4.83f),
        ["truck_tacos"] = new(3.0f, 3.98f, 5.06f), ["bus_city"] = new(3.4f, 3.91f, 10.87f), ["bus_tour"] = new(3.08f, 4.12f, 7.87f),
        ["scooter_parked"] = new(0.81f, 1.28f, 1.74f),
    };

    /// <summary>Meta on an instanced kit model's root: the asset's name.</summary>
    public const string AssetMeta = "kit_asset";

    public static bool Exists(string name) => ScenePath(name) is not null || Variant(name) is not null;

    /// <summary>The model's file: a .glb (the Blender kit) or a .gltf with its textures beside it (the Meshy models).</summary>
    public static string? ScenePath(string name)
    {
        var glb = $"res://assets/models/{name}.glb";
        if (ResourceLoader.Exists(glb)) return glb;
        var gltf = $"res://assets/models/{name}.gltf";
        return ResourceLoader.Exists(gltf) ? gltf : null;
    }

    /// <summary>
    /// A crowd variant: a name with no model of its own but a texture in assets/models/variants (the
    /// same Meshy person in other clothes, blender/meshy_variants.py), drawn on the model of the same
    /// name ending in _a. Its base model and texture path, or null.
    /// </summary>
    public static (string Base, string Albedo)? Variant(string name)
    {
        var tex = $"res://assets/models/variants/{name}.jpg";
        if (name.Length < 3 || name[^2] != '_' || !ResourceLoader.Exists(tex) || ScenePath(name) is not null) return null;
        var baseName = name[..^1] + "a";
        return ScenePath(baseName) is not null ? (baseName, tex) : null;
    }

    private static readonly Dictionary<(Material, string), Material> Retextured = new();

    /// <summary>The model's materials with another colour map (each material once per variant, shared).</summary>
    private static void Retexture(Node3D inst, string variant, string albedo)
    {
        var tex = GD.Load<Texture2D>(albedo);
        foreach (var mi in inst.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            for (var i = 0; i < mi.GetSurfaceOverrideMaterialCount(); i++)
            {
                if (mi.GetSurfaceOverrideMaterial(i) is not ShaderMaterial m) continue;
                if (!Retextured.TryGetValue((m, variant), out var own))
                {
                    var copy = (ShaderMaterial)m.Duplicate();
                    copy.SetShaderParameter("albedo_texture", tex);
                    Retextured[(m, variant)] = own = copy;
                }
                mi.SetSurfaceOverrideMaterial(i, own);
            }
    }

    /// <summary>The first of the names that exists, or null.</summary>
    public static string? First(params string[] names) => names.FirstOrDefault(Exists);

    /// <summary>A stand-in material in the surface shader, from the old palette keys.</summary>
    public static Material Material(string key)
    {
        if (Materials.TryGetValue(key, out var m)) return m;
        var surface = key switch
        {
            "asphalt" => "asphalt", "sidewalk" or "curb" => "concrete", "glass" => "glass", "chrome" => "chrome", "dark_metal" => "metal",
            "palm_leaf" => "foliage", "palm_trunk" => "bark", "wood" => "wood", "skin_tan" => "skin", "denim" or "khaki" or "suit_black" or "pink" or "leather" => "cloth",
            _ => "stucco",
        };
        m = Surfaces.Plain(surface, Palette.GetValueOrDefault(key, new Color("#ff00ff")));
        Materials[key] = m;
        return m;
    }

    /// <summary>The asset, or a stand-in box of <paramref name="size"/> (x, y, z metres) sitting on the ground.</summary>
    public static Node3D Instance(string name, Vector3 size, string palette = "cream", bool character = false)
    {
        if (Variant(name) is { } variant)
        {
            var drawn = Instance(variant.Base, size, palette, character);
            drawn.Name = name;
            drawn.SetMeta(AssetMeta, name);
            Retexture(drawn, name, variant.Albedo);
            return drawn;
        }
        if (!Cache.TryGetValue(name, out var scene))
        {
            scene = ScenePath(name) is { } file ? GD.Load<PackedScene>(file) : null;
            Cache[name] = scene;
        }
        if (scene is not null)
        {
            var inst = scene.Instantiate<Node3D>();
            inst.Name = name;
            inst.SetMeta(AssetMeta, name);   // StaticBatch: which model this is (a sibling of the same name gets renamed)
            Surfaces.Apply(inst, character);
            // Characters live on visual layer 2 so street decals never land on them.
            if (character) foreach (var g in inst.FindChildren("*", "GeometryInstance3D", true, false).OfType<GeometryInstance3D>()) g.Layers = Decals.CharacterLayer;
            if (character) Anim.SetupLoops(inst);
            return inst;
        }
        var root = new Node3D { Name = name };
        var mesh = new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = size },
            Position = new Vector3(0, size.Y / 2, 0),
            MaterialOverride = Material(palette),
        };
        root.AddChild(mesh);
        return root;
    }

    /// <summary>Attach a prop to a bone of a character model (the first Skeleton3D found), if both exist.</summary>
    public static void AttachToBone(Node3D model, string bone, string prop)
    {
        if (!Exists(prop)) return;
        var skeleton = model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        if (skeleton is null) return;
        if (skeleton.FindBone(bone) < 0) return;
        var attach = new BoneAttachment3D { BoneName = bone };
        skeleton.AddChild(attach);
        attach.AddChild(Instance(prop, Vector3.One, character: true));
    }

    /// <summary>A static collision box for stand-ins and kit pieces alike (the glbs carry no physics).</summary>
    public static StaticBody3D Collider(Vector3 size, Vector3 offset = default, uint layer = 1)
    {
        var body = new StaticBody3D { CollisionLayer = layer, CollisionMask = 0 };
        body.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = offset + new Vector3(0, size.Y / 2, 0) });
        return body;
    }
}
