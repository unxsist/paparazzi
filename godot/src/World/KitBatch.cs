using Godot;

namespace Flash.World;

/// <summary>
/// Kit models made cheap to draw many of (the county's detailed districts): a model's surfaces that
/// share everything but their colour become one surface, each vertex carrying its colour in CUSTOM0
/// (linear), on a copy of their material with albedo_from_custom (surface.gdshaderinc). A building
/// drops from about 75 surfaces to about 10; MultiMeshes of them are a few draws per kind per chunk.
/// Materials of other shaders (glass) merge only with themselves.
/// </summary>
public static class KitBatch
{
    /// <summary>A model's meshes (merged) with where each sits in the model.</summary>
    public sealed record Part(ArrayMesh Mesh, Transform3D Local);

    private static readonly Dictionary<string, Part[]?> Cache = new();
    private static readonly Dictionary<string, Material> MergedMaterials = new();

    /// <summary>The merged parts of a kit model, or null when it does not exist.</summary>
    public static Part[]? Parts(string asset)
    {
        if (Cache.TryGetValue(asset, out var cached)) return cached;
        if (!Kit.Exists(asset)) return Cache[asset] = null;
        var root = Kit.Instance(asset, Vector3.One);   // its materials already the Flash! surface (Surfaces.Apply)
        var meshes = root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToList();
        if (root is MeshInstance3D r) meshes.Insert(0, r);
        var sources = new List<(MeshInstance3D Mi, Transform3D Local)>();
        foreach (var mi in meshes)
        {
            if (mi.Mesh is not ArrayMesh) continue;
            var local = Transform3D.Identity;
            for (Node? n = mi; n is not null && n != root; n = n.GetParent()) if (n is Node3D n3) local = n3.Transform * local;
            sources.Add((mi, local));
        }
        var parts = new List<Part>();
        if (Merge(sources) is { } merged) parts.Add(new Part(merged, Transform3D.Identity));
        root.Free();
        return Cache[asset] = parts.ToArray();
    }

    private sealed class Group
    {
        public Material Material = null!;
        public bool Custom;
        public bool HasN, HasT, HasC, HasUV, HasUV2;
        public readonly List<Vector3> V = new(), N = new();
        public readonly List<float> T = new(), Cus = new();
        public readonly List<Color> C = new();
        public readonly List<Vector2> UV = new(), UV2 = new();
        public readonly List<int> I = new();
    }

    private static bool IsSurfaceShader(Material? m) => m is ShaderMaterial sm && sm.Shader is { } s
        && (s.ResourcePath.EndsWith("/surface.gdshader") || s.ResourcePath.EndsWith("/surface_double.gdshader"));

    /// <summary>Everything about a material but its colour: what decides whether two surfaces can share a draw.</summary>
    /// <summary>(Roughness, metallic and specular rounded to tenths: surfaces that close share a material.)</summary>
    private static string Signature(ShaderMaterial m) =>
        m.Shader.ResourcePath + "|" + string.Join("|", m.Shader.GetShaderUniformList().Select(u => u.AsGodotDictionary()["name"].AsString())
            .Where(n => n != "albedo").Select(n => n is "roughness" or "metallic" or "specular"
                ? $"{n}={Math.Round(m.GetShaderParameter(n).AsSingle() * 10) / 10}" : $"{n}={m.GetShaderParameter(n)}"));

    private static ArrayMesh? Merge(List<(MeshInstance3D Mi, Transform3D Local)> sources)
    {
        var groups = new Dictionary<string, Group>();
        foreach (var (mi, local) in sources)
        for (var i = 0; i < ((ArrayMesh)mi.Mesh).GetSurfaceCount(); i++)
        {
            var mesh = (ArrayMesh)mi.Mesh;
            if (mesh.SurfaceGetPrimitiveType(i) != Mesh.PrimitiveType.Triangles) continue;
            var mat = mi.GetSurfaceOverrideMaterial(i) ?? mesh.SurfaceGetMaterial(i);
            var arrays = mesh.SurfaceGetArrays(i);
            bool Has(Mesh.ArrayType t) => arrays[(int)t].VariantType != Variant.Type.Nil;
            var layout = $"{Has(Mesh.ArrayType.Normal)}{Has(Mesh.ArrayType.Tangent)}{Has(Mesh.ArrayType.Color)}{Has(Mesh.ArrayType.TexUV)}{Has(Mesh.ArrayType.TexUV2)}";
            var custom = IsSurfaceShader(mat);
            var key = (custom ? Signature((ShaderMaterial)mat!) : $"solo:{mat?.GetInstanceId()}") + "|" + layout;
            if (!groups.TryGetValue(key, out var g))
            {
                groups[key] = g = new Group
                {
                    Custom = custom, HasN = Has(Mesh.ArrayType.Normal), HasT = Has(Mesh.ArrayType.Tangent), HasC = Has(Mesh.ArrayType.Color),
                    HasUV = Has(Mesh.ArrayType.TexUV), HasUV2 = Has(Mesh.ArrayType.TexUV2),
                    Material = custom ? MergedMaterial(key, (ShaderMaterial)mat!) : mat ?? new StandardMaterial3D(),
                };
            }
            var v = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var start = g.V.Count;
            g.V.AddRange(v.Select(p => local * p));
            if (g.HasN) g.N.AddRange(arrays[(int)Mesh.ArrayType.Normal].AsVector3Array().Select(n => (local.Basis * n).Normalized()));
            if (g.HasT) g.T.AddRange(arrays[(int)Mesh.ArrayType.Tangent].AsFloat32Array());
            if (g.HasC) g.C.AddRange(arrays[(int)Mesh.ArrayType.Color].AsColorArray());
            if (g.HasUV) g.UV.AddRange(arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array());
            if (g.HasUV2) g.UV2.AddRange(arrays[(int)Mesh.ArrayType.TexUV2].AsVector2Array());
            if (custom)
            {
                var albedo = ((ShaderMaterial)mat!).GetShaderParameter("albedo").AsColor().SrgbToLinear();
                for (var k = 0; k < v.Length; k++) { g.Cus.Add(albedo.R); g.Cus.Add(albedo.G); g.Cus.Add(albedo.B); g.Cus.Add(1); }
            }
            if (Has(Mesh.ArrayType.Index)) foreach (var idx in arrays[(int)Mesh.ArrayType.Index].AsInt32Array()) g.I.Add(start + idx);
            else for (var k = 0; k < v.Length; k++) g.I.Add(start + k);
        }
        if (groups.Count == 0) return null;
        var merged = new ArrayMesh();
        foreach (var g in groups.Values)
        {
            var arr = new Godot.Collections.Array();
            arr.Resize((int)Mesh.ArrayType.Max);
            arr[(int)Mesh.ArrayType.Vertex] = g.V.ToArray();
            if (g.HasN) arr[(int)Mesh.ArrayType.Normal] = g.N.ToArray();
            if (g.HasT) arr[(int)Mesh.ArrayType.Tangent] = g.T.ToArray();
            if (g.HasC) arr[(int)Mesh.ArrayType.Color] = g.C.ToArray();
            if (g.HasUV) arr[(int)Mesh.ArrayType.TexUV] = g.UV.ToArray();
            if (g.HasUV2) arr[(int)Mesh.ArrayType.TexUV2] = g.UV2.ToArray();
            if (g.Custom) arr[(int)Mesh.ArrayType.Custom0] = g.Cus.ToArray();
            arr[(int)Mesh.ArrayType.Index] = g.I.ToArray();
            var flags = g.Custom ? (Mesh.ArrayFormat)((long)Mesh.ArrayCustomFormat.RgbaFloat << (int)Mesh.ArrayFormat.FormatCustom0Shift) : 0;
            merged.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arr, null, null, flags);
            merged.SurfaceSetMaterial(merged.GetSurfaceCount() - 1, g.Material);
        }
        return merged;
    }

    /// <summary>One material per kind of surface, shared by every merged model: the colour comes from the vertices.</summary>
    private static Material MergedMaterial(string key, ShaderMaterial source)
    {
        if (MergedMaterials.TryGetValue(key, out var m)) return m;
        var copy = (ShaderMaterial)source.Duplicate();
        copy.SetShaderParameter("albedo_from_custom", true);
        copy.SetShaderParameter("albedo", Colors.White);
        return MergedMaterials[key] = copy;
    }
}
