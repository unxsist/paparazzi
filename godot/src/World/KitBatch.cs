using Godot;

namespace Flash.World;

/// <summary>
/// Kit models made cheap to draw many of (the county's detailed districts): a model's surfaces that
/// share everything but their colour become one surface, each vertex carrying its colour in CUSTOM0
/// (linear), on a copy of their material with albedo_from_custom (surface.gdshaderinc). A building
/// drops from about 75 surfaces to about 10; MultiMeshes of them are a few draws per kind per chunk.
/// Materials of other shaders (glass) merge only with themselves. Each merged mesh gets simpler
/// versions for the distance (mesh LODs, which the renderer picks per MultiMesh), and a shadow
/// mesh: every opaque surface welded into one, also with LODs, drawn only into the shadow maps by
/// its own MultiMesh (<see cref="Add"/>), so a building is one draw per shadow split, not thirty,
/// with the cheapest shader there is. And a far version: the plain surfaces of each shader in one,
/// on the walls' material, the colours kept per vertex (the lit windows, neon, pictures and glass as
/// they are), which takes over past a distance (a visibility range): a wide shot or a look down
/// the street through the viewfinder draws a few surfaces per building, not thirty.
/// </summary>
public static class KitBatch
{
    /// <summary>A model's meshes (merged) with where each sits in the model.</summary>
    public sealed record Part(ArrayMesh Mesh, Transform3D Local, ArrayMesh? Shadow, ArrayMesh? Far);

    /// <summary>Harness (--nolods): the merged meshes as they were, every surface casting its own shadow.</summary>
    public static bool Plain { get; set; }
    /// <summary>Harness (--kitdump): print each merged surface's material key.</summary>
    public static bool Dump { get; set; }

    /// <summary>
    /// What the shadow meshes are drawn with: one-sided, as the surfaces they stand for (a roof seen
    /// from a street lamp below casts nothing); the two-sided surfaces are in them both ways round.
    /// </summary>
    private static readonly StandardMaterial3D ShadowMaterial = new() { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded };

    /// <summary>
    /// Copies of a part under <paramref name="parent"/>: a MultiMesh of its surfaces (no shadow of
    /// their own when it has a shadow mesh) and, if <paramref name="shadows"/>, one of its shadow
    /// mesh that only the shadow maps see. Returns the visible one.
    /// </summary>
    public static MultiMeshInstance3D Add(Node3D parent, string name, Part part, IReadOnlyList<Transform3D> xfs, bool shadows, uint layers = 1, float farFrom = 0)
    {
        var inst = Instances(name, part.Mesh, part.Local, xfs, layers);
        inst.CastShadow = shadows && part.Shadow is null ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
        parent.AddChild(inst);
        if (farFrom > 0 && part.Far is not null)
        {
            // the far version from farFrom (to the batch's centre); the full one is its child in
            // the visibility tree, so exactly one of the two shows (no fade: no dithered grain)
            var far = Instances(name + "_far", part.Far, part.Local, xfs, layers);
            far.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            far.VisibilityRangeBegin = farFrom;
            far.VisibilityRangeBeginMargin = 8;
            parent.AddChild(far);
            inst.VisibilityParent = inst.GetPathTo(far);
        }
        if (shadows && part.Shadow is not null)
        {
            var shadow = Instances(name + "_shadow", part.Shadow, part.Local, xfs, layers);
            shadow.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
            shadow.GIMode = GeometryInstance3D.GIModeEnum.Disabled;
            parent.AddChild(shadow);
        }
        return inst;
    }

    private static MultiMeshInstance3D Instances(string name, Mesh mesh, Transform3D local, IReadOnlyList<Transform3D> xfs, uint layers)
    {
        var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = xfs.Count };
        for (var i = 0; i < xfs.Count; i++) mm.SetInstanceTransform(i, xfs[i] * local);
        return new MultiMeshInstance3D { Name = name, Multimesh = mm, Layers = layers };
    }

    private static readonly Dictionary<string, Part[]?> Cache = new();
    private static readonly Dictionary<string, Material> MergedMaterials = new();

    /// <summary>
    /// The see-through hole around Lou opens buildings and trees only (bldg_, house_, tower_, the
    /// street's blvd_ pieces, palms, jacarandas): every other model (cars, buses, bikes, props) is
    /// merged onto copies of its materials with the cut off, so it stays whole in front of him.
    /// </summary>
    public static bool Cuts(string asset) => asset.StartsWith("bldg_") || asset.StartsWith("house_") || asset.StartsWith("tower_") || asset.StartsWith("blvd_")
        || asset.StartsWith("palm_") || asset == "jacaranda";   // (and the trees: a canopy over Lou would hide him)

    /// <summary>The merged parts of a kit model, or null when it does not exist.</summary>
    public static Part[]? Parts(string asset) => Parts(asset, null);

    /// <summary>The merged parts of a kit model without its child meshes of these names (a signal's lamps, drawn on their own).</summary>
    public static Part[]? Parts(string asset, IReadOnlyCollection<string>? without)
    {
        var key = without is null ? asset : asset + "|without:" + string.Join(",", without);
        if (Cache.TryGetValue(key, out var cached)) return cached;
        if (!Kit.Exists(asset)) return Cache[key] = null;
        var root = Kit.Instance(asset, Vector3.One);   // its materials already the Flash! surface (Surfaces.Apply)
        var meshes = root.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().ToList();
        if (root is MeshInstance3D r) meshes.Insert(0, r);
        if (without is not null) meshes.RemoveAll(m => without.Contains(m.Name.ToString()));
        var sources = new List<(MeshInstance3D Mi, Transform3D Local)>();
        foreach (var mi in meshes)
        {
            if (mi.Mesh is not ArrayMesh) continue;
            var local = Transform3D.Identity;
            for (Node? n = mi; n is not null && n != root; n = n.GetParent()) if (n is Node3D n3) local = n3.Transform * local;
            sources.Add((mi, local));
        }
        var parts = new List<Part>();
        var started = Time.GetTicksUsec();
        if (Merge(sources, Cuts(asset)) is var (merged, shadow, far) && merged is not null) parts.Add(new Part(merged, Transform3D.Identity, shadow, far));
        root.Free();
        LodMs += (Time.GetTicksUsec() - started) / 1000.0;
        return Cache[key] = parts.ToArray();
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

    /// <summary>Time spent merging and making LODs so far (the boot log reports it).</summary>
    public static double LodMs { get; private set; }

    private static (ArrayMesh? Mesh, ArrayMesh? Shadow, ArrayMesh? Far) Merge(List<(MeshInstance3D Mi, Transform3D Local)> sources, bool cut)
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
                    Material = custom ? MergedMaterial(key, (ShaderMaterial)mat!, cut) : Uncut(mat, cut) ?? new StandardMaterial3D(),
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
        if (groups.Count == 0) return (null, null, null);
        if (Dump) foreach (var (key, g) in groups) GD.Print($"kitbatch: {g.I.Count / 3,6} tris  {key}");
        if (Plain)
        {
            var plain = new ArrayMesh();
            foreach (var g in groups.Values)
            {
                plain.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, Arrays(g), null, null, Flags(g));
                plain.SurfaceSetMaterial(plain.GetSurfaceCount() - 1, g.Material);
            }
            return (plain, null, null);
        }
        var far = FarGroups(groups);
        return (Lodded(groups.Values), ShadowMesh(groups.Values.Where(g => !Transparent(g.Material))), far.Count < groups.Count ? Lodded(far) : null);
    }

    private static Godot.Collections.Array Arrays(Group g)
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
        return arr;
    }

    private static Mesh.ArrayFormat Flags(Group g) => g.Custom ? (Mesh.ArrayFormat)((long)Mesh.ArrayCustomFormat.RgbaFloat << (int)Mesh.ArrayFormat.FormatCustom0Shift) : 0;

    /// <summary>The groups as one mesh with LODs (the renderer swaps to simpler ones with the distance).</summary>
    private static ArrayMesh Lodded(IEnumerable<Group> groups)
    {
        var lods = new ImporterMesh();
        foreach (var g in groups) lods.AddSurface(Mesh.PrimitiveType.Triangles, Arrays(g), null, null, g.Material, "", (ulong)Flags(g));
        lods.GenerateLods(60, 0, new Godot.Collections.Array());
        return lods.GetMesh();
    }

    /// <summary>
    /// The far version's surfaces: every plain group of the surface shaders (no emission, no
    /// picture) of one shader merged, on the material of the biggest of them (the walls: their
    /// grime and texture, so a building looks the same when it changes over); the rest (lit
    /// windows, neon, pictures, glass, other shaders) as they are.
    /// </summary>
    private static List<Group> FarGroups(Dictionary<string, Group> groups)
    {
        static bool Plain(Group g) => g.Custom && g.HasN && g.Material is ShaderMaterial sm
            && sm.GetShaderParameter("emission_mode").AsInt32() == 0 && !sm.GetShaderParameter("use_albedo_texture").AsBool();
        var far = new Dictionary<string, Group>();
        foreach (var (key, g) in groups)
        {
            if (!Plain(g)) { far[key] = g; continue; }
            var shader = ((ShaderMaterial)g.Material).Shader.ResourcePath;
            if (!far.TryGetValue(shader, out var f))
            {
                var walls = groups.Values.Where(o => Plain(o) && ((ShaderMaterial)o.Material).Shader.ResourcePath == shader).MaxBy(o => o.I.Count)!;
                far[shader] = f = new Group { Custom = true, HasN = true, HasC = true, Material = walls.Material };
            }
            var start = f.V.Count;
            f.V.AddRange(g.V); f.N.AddRange(g.N); f.Cus.AddRange(g.Cus);
            // the masks (ambient occlusion, wear, grime) where the surface had them; none elsewhere
            var masks = g.HasC && ((ShaderMaterial)g.Material).GetShaderParameter("has_masks").AsBool();
            if (masks) f.C.AddRange(g.C);
            else for (var k = 0; k < g.V.Count; k++) f.C.Add(new Color(1, 0, 0, 1));
            foreach (var i in g.I) f.I.Add(start + i);
        }
        return far.Values.ToList();
    }

    /// <summary>Drawn from both sides (foliage, awnings): such a surface casts a shadow either way round.</summary>
    private static bool TwoSided(Material m) => m switch
    {
        BaseMaterial3D b => b.CullMode == BaseMaterial3D.CullModeEnum.Disabled,
        ShaderMaterial sm => sm.Shader?.Code.Contains("cull_disabled") == true,
        _ => false,
    };

    /// <summary>Glass and the like: no shadow (as before: the renderer leaves blended surfaces out of the shadow maps).</summary>
    private static bool Transparent(Material m) => m switch
    {
        BaseMaterial3D b => b.Transparency != BaseMaterial3D.TransparencyEnum.Disabled,
        ShaderMaterial sm => sm.Shader?.Code.Contains("blend_") == true || sm.Shader?.ResourcePath.Contains("glass") == true,
        _ => false,
    };

    /// <summary>
    /// The opaque surfaces as one, positions only, welded where they meet (to the millimetre) so
    /// the simplifier can fold small parts away, with LODs. Null when nothing is opaque.
    /// </summary>
    private static ArrayMesh? ShadowMesh(IEnumerable<Group> opaque)
    {
        var at = new Dictionary<(long, long, long), int>();
        var verts = new List<Vector3>();
        var idx = new List<int>();
        int Weld(Vector3 v)
        {
            var key = ((long)Math.Round(v.X * 1000), (long)Math.Round(v.Y * 1000), (long)Math.Round(v.Z * 1000));
            if (!at.TryGetValue(key, out var w)) { at[key] = w = verts.Count; verts.Add(v); }
            return w;
        }
        foreach (var g in opaque)
        {
            var both = TwoSided(g.Material);
            for (var t = 0; t + 2 < g.I.Count; t += 3)
            {
                int a = Weld(g.V[g.I[t]]), b = Weld(g.V[g.I[t + 1]]), c = Weld(g.V[g.I[t + 2]]);
                idx.Add(a); idx.Add(b); idx.Add(c);
                if (both) { idx.Add(a); idx.Add(c); idx.Add(b); }
            }
        }
        if (idx.Count < 3) return null;
        var normals = new Vector3[verts.Count];
        for (var t = 0; t + 2 < idx.Count; t += 3)
        {
            var n = (verts[idx[t + 1]] - verts[idx[t]]).Cross(verts[idx[t + 2]] - verts[idx[t]]);
            normals[idx[t]] += n; normals[idx[t + 1]] += n; normals[idx[t + 2]] += n;
        }
        for (var k = 0; k < normals.Length; k++) normals[k] = normals[k].LengthSquared() > 1e-12f ? normals[k].Normalized() : Vector3.Up;
        var arr = new Godot.Collections.Array();
        arr.Resize((int)Mesh.ArrayType.Max);
        arr[(int)Mesh.ArrayType.Vertex] = verts.ToArray();
        arr[(int)Mesh.ArrayType.Normal] = normals;
        arr[(int)Mesh.ArrayType.Index] = idx.ToArray();
        var im = new ImporterMesh();
        im.AddSurface(Mesh.PrimitiveType.Triangles, arr, null, null, ShadowMaterial);
        im.GenerateLods(180, 0, new Godot.Collections.Array());
        return im.GetMesh();
    }

    /// <summary>One material per kind of surface, shared by every merged model: the colour comes from the vertices.</summary>
    private static Material MergedMaterial(string key, ShaderMaterial source, bool cut)
    {
        var id = cut ? key : key + "|uncut";
        if (MergedMaterials.TryGetValue(id, out var m)) return m;
        var copy = (ShaderMaterial)source.Duplicate();
        copy.SetShaderParameter("albedo_from_custom", true);
        copy.SetShaderParameter("albedo", Colors.White);
        if (!cut) copy.SetShaderParameter("cutaway", false);
        return MergedMaterials[id] = copy;
    }

    private static readonly Dictionary<ulong, Material> UncutMaterials = new();

    /// <summary>A material as it is, or (not cut) a copy with the see-through hole off (a car's glass).</summary>
    private static Material? Uncut(Material? m, bool cut)
    {
        if (cut || m is not ShaderMaterial sm || !sm.GetShaderParameter("cutaway").AsBool()) return m;
        if (UncutMaterials.TryGetValue(sm.GetInstanceId(), out var u)) return u;
        var copy = (ShaderMaterial)sm.Duplicate();
        copy.SetShaderParameter("cutaway", false);
        return UncutMaterials[sm.GetInstanceId()] = copy;
    }
}
