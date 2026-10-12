using Godot;

namespace Flash.Npc;

/// <summary>Line-of-sight queries against the world (layer 1) and characters (layer 2).</summary>
public static class Los
{
    public static bool Clear(Node3D from, Vector3 a, Vector3 b, params CollisionObject3D[] exclude)
    {
        var space = from.GetWorld3D().DirectSpaceState;
        var query = PhysicsRayQueryParameters3D.Create(a, b, 1 | 2 | Walker.Bystanders);
        var ex = new Godot.Collections.Array<Rid>();
        foreach (var e in exclude) ex.Add(e.GetRid());
        query.Exclude = ex;
        return space.IntersectRay(query).Count == 0;
    }
}
