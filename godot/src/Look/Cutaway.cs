using Godot;

namespace Flash.Look;

/// <summary>
/// The see-through hole around Lou (assets/shaders/cutaway.gdshaderinc). The opaque pass of every
/// street surface leaves out all the hole touches; the soft rim is drawn back in by a blended
/// twin of each mesh (surface_ring.gdshader), and only for the meshes inside the hole this frame,
/// found by asking the renderer what lies in the cone from the camera to the circle. Drawing every
/// mesh twice would double the street's draw calls; this adds a handful.
/// </summary>
public static class Cutaway
{
    private static readonly Shader Ring = GD.Load<Shader>("res://assets/shaders/surface_ring.gdshader");
    private static readonly Shader RingDouble = GD.Load<Shader>("res://assets/shaders/surface_ring_double.gdshader");
    private static readonly Shader Single = GD.Load<Shader>("res://assets/shaders/surface.gdshader");
    private static readonly Shader Double = GD.Load<Shader>("res://assets/shaders/surface_double.gdshader");
    private static readonly Dictionary<ShaderMaterial, Material> Rings = new();
    /// <summary>For surfaces with no rim to draw (glass fades by itself).</summary>
    private static readonly ShaderMaterial Nothing = new() { Shader = new Shader { Code = "shader_type spatial;\nrender_mode unshaded;\nvoid fragment() { discard; }" } };
    private static readonly Dictionary<ulong, GeometryInstance3D> Twins = new();
    /// <summary>The county's blockout blocks (MultiMeshes, one colour per instance) share one rim material.</summary>
    private static readonly Lazy<ShaderMaterial> BlockoutRing = new(() => RimMaterial("res://assets/shaders/blockout_ring.gdshader"));
    private static readonly Lazy<ShaderMaterial> TwoSidedRing = new(() => RimMaterial("res://assets/shaders/blockout_twosided_ring.gdshader"));
    private static readonly Shader BlockoutSolid = GD.Load<Shader>("res://assets/shaders/blockout.gdshader");
    private static readonly Shader BlockoutTwoSided = GD.Load<Shader>("res://assets/shaders/blockout_twosided.gdshader");

    private static ShaderMaterial RimMaterial(string shader)
    {
        var m = new ShaderMaterial { Shader = GD.Load<Shader>(shader) };
        m.SetShaderParameter("cutaway", true);
        return m;
    }
    private static HashSet<ulong> _shown = new(), _next = new();
    private static readonly Vector2[] Square = { new(-1, -1), new(1, -1), new(1, 1), new(-1, 1) };
    private static readonly Vector3[] Corners = new Vector3[4];
    private static readonly Godot.Collections.Array<Plane> Planes = new();

    /// <summary>Marks a mesh as one the hole may cut (street surfaces, not characters).</summary>
    public const string Meta = "cutaway";

    /// <summary>The hole this frame (no camera when there is none): what else must leave it out, like the cars on a deck over Lou.</summary>
    public static (Camera3D? Camera, Vector2 Centre, float Radius) Hole { get; private set; }

    /// <summary>Show the rim on the meshes inside the hole: centre in pixels, radius in pixels, Lou's depth (m).</summary>
    public static void Update(Camera3D camera, Vector2 centrePx, float radiusPx, float depth)
    {
        Hole = radiusPx > 0 ? (camera, centrePx, radiusPx) : (null, Vector2.Zero, 0);
        _next.Clear();
        if (radiusPx > 0 && camera.IsInsideTree())
        {
            // The cone through the square around the circle, cut off just past Lou's depth.
            var o = camera.GlobalPosition;
            for (var i = 0; i < 4; i++) Corners[i] = camera.ProjectRayNormal(centrePx + Square[i] * radiusPx);
            var inside = o + camera.ProjectRayNormal(centrePx) * 5;
            var planes = Planes;   // (kept from frame to frame: no new arrays sixty times a second)
            planes.Clear();
            for (var i = 0; i < 4; i++)
            {
                var p = new Plane(o, o + Corners[i], o + Corners[(i + 1) % 4]);
                planes.Add(p.DistanceTo(inside) > 0 ? -p : p);
            }
            var forward = -camera.GlobalBasis.Z;
            planes.Add(new Plane(forward, forward.Dot(o) + depth));
            foreach (var id in RenderingServer.InstancesCullConvex(planes, camera.GetWorld3D().Scenario))
            {
                if (GodotObject.InstanceFromId((ulong)id) is not GeometryInstance3D gi || gi is not (MeshInstance3D or MultiMeshInstance3D)
                    || !gi.HasMeta(Meta) || !gi.IsVisibleInTree()) continue;
                var key = gi.GetInstanceId();
                if (Twins.TryGetValue(key, out var old) && GodotObject.IsInstanceValid(old) && old is MultiMeshInstance3D { Multimesh.InstanceCount: 0 } && gi is MultiMeshInstance3D { Multimesh.InstanceCount: > 0 })
                {
                    old.QueueFree();   // its instances were not readable when it was made: again
                    Twins.Remove(key);
                }
                if (!Twins.TryGetValue(key, out var twin) || !GodotObject.IsInstanceValid(twin))
                    Twins[key] = twin = gi is MeshInstance3D mi ? MakeTwin(mi) : MakeTwin((MultiMeshInstance3D)gi);
                twin.Visible = true;
                _next.Add(key);
            }
        }
        foreach (var key in _shown)
            if (!_next.Contains(key) && Twins.TryGetValue(key, out var twin) && GodotObject.IsInstanceValid(twin)) twin.Visible = false;
        (_shown, _next) = (_next, _shown);
    }

    /// <summary>The mesh again, its surfaces in the rim's blended materials, riding along as its child.</summary>
    private static MeshInstance3D MakeTwin(MeshInstance3D mi)
    {
        var twin = new MeshInstance3D
        {
            Name = "CutRim", Mesh = mi.Mesh, Layers = mi.Layers, Skin = mi.Skin,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, GIMode = GeometryInstance3D.GIModeEnum.Disabled,
            VisibilityRangeBegin = mi.VisibilityRangeBegin, VisibilityRangeEnd = mi.VisibilityRangeEnd,
        };
        twin.SetMeta(Meta + "_twin", true);
        for (var i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            twin.SetSurfaceOverrideMaterial(i, RingOf(mi.MaterialOverride ?? mi.GetSurfaceOverrideMaterial(i) ?? mi.Mesh.SurfaceGetMaterial(i)));
        mi.AddChild(twin);
        return twin;
    }

    private static readonly Dictionary<ulong, Mesh> RingMeshes = new();

    /// <summary>
    /// A batch again (county blocks, the detailed districts' kit buildings), in rim materials: the
    /// block material's rim as an override, or the merged mesh copied with each surface's rim material.
    /// </summary>
    private static MultiMeshInstance3D MakeTwin(MultiMeshInstance3D mmi)
    {
        var src = mmi.Multimesh;
        MultiMesh mm = src;
        Material? over = null;
        if (mmi.MaterialOverride is { } m) over = RingOf(m);
        else
        {
            var id = src.Mesh.GetInstanceId();
            if (!RingMeshes.TryGetValue(id, out var ringMesh))
            {
                var copy = (Mesh)src.Mesh.Duplicate();
                for (var i = 0; i < copy.GetSurfaceCount(); i++) copy.SurfaceSetMaterial(i, RingOf(src.Mesh.SurfaceGetMaterial(i)));
                RingMeshes[id] = ringMesh = copy;
            }
            mm = new MultiMesh { TransformFormat = src.TransformFormat, UseColors = src.UseColors, UseCustomData = src.UseCustomData, Mesh = ringMesh, InstanceCount = src.InstanceCount };
            // the instances in one go (one by one, each read waits on the renderer: seconds for a big batch)
            var buffer = src.Buffer;
            var stride = (src.TransformFormat == MultiMesh.TransformFormatEnum.Transform3D ? 12 : 8) + (src.UseColors ? 4 : 0) + (src.UseCustomData ? 4 : 0);
            if (buffer.Length == src.InstanceCount * stride) mm.Buffer = buffer;
            else mm.InstanceCount = 0;   // not readable yet: no rim this time
        }
        var twin = new MultiMeshInstance3D
        {
            Name = "CutRim", Multimesh = mm, Layers = mmi.Layers, MaterialOverride = over,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, GIMode = GeometryInstance3D.GIModeEnum.Disabled,
            VisibilityRangeEnd = mmi.VisibilityRangeEnd,
        };
        twin.SetMeta(Meta + "_twin", true);
        mmi.AddChild(twin);
        return twin;
    }

    /// <summary>The rim material for a street surface: the same shader and settings, blended.</summary>
    private static Material RingOf(Material? m)
    {
        if (m is ShaderMaterial bm && bm.Shader == BlockoutSolid) return BlockoutRing.Value;        // the county blockout
        if (m is ShaderMaterial tm && tm.Shader == BlockoutTwoSided) return TwoSidedRing.Value;
        if (m is not ShaderMaterial sm || (sm.Shader != Single && sm.Shader != Double) || !sm.GetShaderParameter("cutaway").AsBool()) return Nothing;
        if (Rings.TryGetValue(sm, out var ring)) return ring;
        var r = new ShaderMaterial { Shader = sm.Shader == Double ? RingDouble : Ring, ResourceName = sm.ResourceName + "_rim" };
        foreach (var u in sm.Shader.GetShaderUniformList())
        {
            var name = u.AsGodotDictionary()["name"].AsString();
            r.SetShaderParameter(name, sm.GetShaderParameter(name));
        }
        Rings[sm] = r;
        return r;
    }
}
