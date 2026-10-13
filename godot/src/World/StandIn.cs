using Godot;

namespace Flash.World;

/// <summary>Capsule characters for when a character .glb is not there yet: a body, a head, a nose that shows the facing.</summary>
public static class StandIn
{
    public static Node3D Character(float height, string bodyColour, string headColour = "skin_tan", string? hat = null)
    {
        var root = new Node3D { Name = "StandIn" };
        var bodyH = height * 0.62f; var headR = height * 0.14f;
        root.AddChild(new MeshInstance3D
        {
            Mesh = new CapsuleMesh { Radius = height * 0.17f, Height = bodyH },
            Position = new Vector3(0, bodyH / 2, 0),
            MaterialOverride = Kit.Material(bodyColour),
        });
        root.AddChild(new MeshInstance3D
        {
            Mesh = new SphereMesh { Radius = headR, Height = headR * 2 },
            Position = new Vector3(0, bodyH + headR * 0.9f, 0),
            MaterialOverride = Kit.Material(headColour),
        });
        // The nose points along -Z: the model's front, Godot's forward.
        root.AddChild(new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = new Vector3(headR * 0.5f, headR * 0.4f, headR * 0.6f) },
            Position = new Vector3(0, bodyH + headR * 0.9f, -headR),
            MaterialOverride = Kit.Material("dark_metal"),
        });
        if (hat is not null)
            root.AddChild(new MeshInstance3D
            {
                Mesh = new CylinderMesh { TopRadius = headR * 1.05f, BottomRadius = headR * 1.05f, Height = headR * 0.5f },
                Position = new Vector3(0, bodyH + headR * 1.75f, 0),
                MaterialOverride = Kit.Material(hat),
            });
        foreach (var g in root.GetChildren().OfType<GeometryInstance3D>()) g.Layers = Decals.CharacterLayer;
        return root;
    }
}
