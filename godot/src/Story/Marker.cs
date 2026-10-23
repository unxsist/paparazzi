using Godot;

namespace Flash.Story;

/// <summary>
/// Over the objective: a gold diamond bobbing above it, seen through buildings, and a ring on the
/// ground. Hidden behind the viewfinder, so it never ends up in a photo.
/// </summary>
public partial class Marker : Node3D
{
    private MeshInstance3D _diamond = null!, _ring = null!;
    private double _t;

    public override void _Ready()
    {
        PhysicsInterpolationMode = PhysicsInterpolationModeEnum.Off;   // it bobs every frame and jumps to the next objective
        var gold = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = new Color("#ffc94a"),
            NoDepthTest = true, RenderPriority = 20, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
        };
        _diamond = new MeshInstance3D { Name = "Diamond", Mesh = Octahedron(0.55f, 0.8f), MaterialOverride = gold, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        AddChild(_diamond);
        var ringMat = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = new Color(1, 0.79f, 0.29f, 0.55f),
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha, CullMode = BaseMaterial3D.CullModeEnum.Disabled,
        };
        _ring = new MeshInstance3D
        {
            Name = "Ring", Mesh = new TorusMesh { InnerRadius = 1.15f, OuterRadius = 1.45f, Rings = 32, RingSegments = 4 },
            MaterialOverride = ringMat, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Scale = new Vector3(1, 0.05f, 1), Position = new Vector3(0, 0.08f, 0),
        };
        AddChild(_ring);
    }

    /// <summary>A diamond: two four-sided pyramids, base to base.</summary>
    private static ArrayMesh Octahedron(float r, float h)
    {
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var top = new Vector3(0, h, 0); var bottom = new Vector3(0, -h, 0);
        var ring = new[] { new Vector3(r, 0, 0), new Vector3(0, 0, r), new Vector3(-r, 0, 0), new Vector3(0, 0, -r) };
        for (var i = 0; i < 4; i++)
        {
            var a = ring[i]; var b = ring[(i + 1) % 4];
            st.AddVertex(top); st.AddVertex(b); st.AddVertex(a);
            st.AddVertex(bottom); st.AddVertex(a); st.AddVertex(b);
        }
        st.GenerateNormals();
        return st.Commit();
    }

    /// <summary>Over a point (null hides it); <paramref name="height"/>: how high the diamond floats over it.</summary>
    public void Show(Vector3? at, float height = 3.2f, bool viewfinder = false)
    {
        Visible = at is not null && !viewfinder;
        if (at is not { } p) return;
        GlobalPosition = p;
        _diamond.Position = new Vector3(0, height + 0.25f * Mathf.Sin((float)_t * 2.6f), 0);
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Marker.frame");
        _t += delta;
        _diamond.RotateY((float)delta * 1.8f);
        var pulse = 1 + 0.08f * Mathf.Sin((float)_t * 3.2f);
        _ring.Scale = new Vector3(pulse, 0.05f, pulse);
    }
}
