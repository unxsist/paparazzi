using Godot;

namespace Flash.World;

/// <summary>
/// Many copies of a kit model drawn as one: the static kit models among a node's children (mesh
/// only: no lights, animation, bodies or particles under them) become one MultiMesh per model of
/// its merged surfaces (KitBatch). Thirty palms are then a handful of draws instead of a few hundred.
/// </summary>
public static class StaticBatch
{
    /// <summary>Collapses <paramref name="parent"/>'s static kit models (except those <paramref name="keep"/> says); returns how many.</summary>
    public static int Collapse(Node3D parent, Func<Node3D, bool>? keep = null)
    {
        var groups = new Dictionary<string, List<(Transform3D Xf, bool Cut)>>();
        foreach (var child in parent.GetChildren().OfType<Node3D>().ToList())
        {
            if (!child.HasMeta(Kit.AssetMeta) || keep?.Invoke(child) == true || !MeshOnly(child)) continue;
            var asset = child.GetMeta(Kit.AssetMeta).AsString();
            if (KitBatch.Parts(asset) is null) continue;
            var cut = child.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Any(m => m.HasMeta(Flash.Look.Cutaway.Meta));
            if (!groups.TryGetValue(asset, out var list)) groups[asset] = list = new();
            list.Add((child.Transform, cut));
            parent.RemoveChild(child);
            child.Free();
        }
        var count = 0;
        foreach (var (asset, list) in groups)
            foreach (var part in KitBatch.Parts(asset)!)
            {
                var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = part.Mesh, InstanceCount = list.Count };
                for (var i = 0; i < list.Count; i++) mm.SetInstanceTransform(i, list[i].Xf * part.Local);
                var inst = new MultiMeshInstance3D { Name = $"Batch_{asset}", Multimesh = mm };
                if (list.Any(l => l.Cut)) inst.SetMeta(Flash.Look.Cutaway.Meta, true);
                parent.AddChild(inst);
                count += list.Count;
            }
        return count;
    }

    private static bool MeshOnly(Node n)
    {
        foreach (var c in n.GetChildren())
        {
            if (c is MeshInstance3D || c.GetType() == typeof(Node3D)) { if (!MeshOnly(c)) return false; continue; }
            return false;
        }
        return true;
    }
}
