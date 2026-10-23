using Godot;

namespace Flash.World;

/// <summary>
/// Scatters the kit's decals (godot/assets/decals, see docs/art/ASSET_SPEC.md) over the Boulevard:
/// oil and tyre marks on the road, cracks, gum, petals and leaves on the sidewalks, flyers by the bus
/// stop, posters and tags on alley walls. Missing textures are skipped. Characters (visual layer 2)
/// never receive decals.
/// </summary>
public static class Decals
{
    public const uint CharacterLayer = 2;
    private static readonly Dictionary<string, (Texture2D Albedo, Texture2D? Normal)?> Cache = new();

    private static (Texture2D Albedo, Texture2D? Normal)? Load(string name)
    {
        if (Cache.TryGetValue(name, out var c)) return c;
        var path = $"res://assets/decals/{name}.png";
        (Texture2D, Texture2D?)? result = null;
        if (ResourceLoader.Exists(path))
        {
            var normal = $"res://assets/decals/{name}_normal.png";
            result = (GD.Load<Texture2D>(path), ResourceLoader.Exists(normal) ? GD.Load<Texture2D>(normal) : null);
        }
        Cache[name] = result;
        return result;
    }

    /// <summary>Ground decal (projected down) at <paramref name="at"/>, size in metres along X and Z.</summary>
    public static Decal? Ground(Node3D parent, string name, Vector3 at, Vector2 size, float yaw, float opacity = 1f, uint cullMask = 1, float fadeFrom = 0)
    {
        if (Load(name) is not { } tex) return null;
        var d = new Decal
        {
            TextureAlbedo = tex.Albedo, TextureNormal = tex.Normal, Size = new Vector3(size.X, 0.6f, size.Y),
            Position = at + new Vector3(0, 0.15f, 0), Rotation = new Vector3(0, yaw, 0), AlbedoMix = opacity,
            CullMask = cullMask, UpperFade = 0.3f, LowerFade = 0.3f, NormalFade = 0.5f,
            // gone past fadeFrom (a few pixels each by then; the renderer skips them)
            DistanceFadeEnabled = fadeFrom > 0, DistanceFadeBegin = fadeFrom, DistanceFadeLength = 25,
        };
        parent.AddChild(d);
        return d;
    }

    /// <summary>Wall decal facing along <paramref name="normal"/> (+X or -X or +Z or -Z), centred at <paramref name="at"/>.</summary>
    public static Decal? Wall(Node3D parent, string name, Vector3 at, Vector2 size, Vector3 normal)
    {
        if (Load(name) is not { } tex) return null;
        // A decal projects along its local -Y: turn -Y into -normal.
        var basis = new Basis(new Quaternion(Vector3.Down, -normal.Normalized()));
        var d = new Decal
        {
            TextureAlbedo = tex.Albedo, TextureNormal = tex.Normal, Size = new Vector3(size.X, 0.5f, size.Y), CullMask = 1,
            UpperFade = 0.2f, LowerFade = 0.2f, NormalFade = 0.6f,
        };
        parent.AddChild(d);
        d.GlobalTransform = new Transform3D(basis, at);
        return d;
    }

    public static void Scatter(Boulevard street, RandomNumberGenerator rng)
    {
        var root = new Node3D { Name = "Decals" };
        street.AddChild(root);
        string Pick(params string[] names) => names[(int)(rng.Randi() % (uint)names.Length)];
        // Road: oil in the parking strip and down the middle of each lane, tyre marks before the crosswalk.
        for (var i = 0; i < 36; i++)
        {
            var side = rng.Randf() < 0.5f ? -1 : 1;
            var parking = rng.Randf() < 0.45f;
            var z = parking ? side * rng.RandfRange(12.8f, 14.7f) : side * (Boulevard.LaneZ[(int)(rng.Randi() % 3)] + rng.RandfRange(-0.4f, 0.4f));
            var x = rng.RandfRange(Boulevard.MinX + 2, Boulevard.MaxX - 2);
            if (Mathf.Abs(x - Boulevard.CrosswalkX) < Boulevard.CrosswalkHalf + 0.5f) continue;
            var s = rng.RandfRange(0.9f, 2.4f);
            Ground(root, Pick("decal_oil_1", "decal_oil_2", "decal_oil_3"), new Vector3(x, -0.1f, z), new Vector2(s, s * rng.RandfRange(0.6f, 1.2f)), rng.RandfRange(0, Mathf.Tau), rng.RandfRange(0.6f, 1f));
        }
        foreach (var dir in new[] { 1, -1 })
            for (var lane = 0; lane < 3; lane++)
            {
                var x = -dir * (Boulevard.CrosswalkHalf + rng.RandfRange(2.5f, 7f));
                Ground(root, "decal_tyre_marks", new Vector3(x, -0.1f, dir * Boulevard.LaneZ[lane]), new Vector2(rng.RandfRange(3, 5), 1.6f), 0, 0.7f);
            }
        // Sidewalks: cracks and gum everywhere, leaves round the palm pits.
        foreach (var side in new[] { -1, 1 })
        {
            for (var i = 0; i < 16; i++)
            {
                var p = street.RandomSidewalkPoint(side, rng);
                Ground(root, Pick("decal_crack_1", "decal_crack_2", "decal_crack_3"), p - new Vector3(0, 0.15f, 0), new Vector2(rng.RandfRange(0.8f, 1.8f), rng.RandfRange(0.8f, 1.8f)), rng.RandfRange(0, Mathf.Tau), 0.85f);
            }
            for (var i = 0; i < 22; i++)
            {
                var p = street.RandomSidewalkPoint(side, rng);
                Ground(root, "decal_gum", p - new Vector3(0, 0.15f, 0), new Vector2(0.7f, 0.7f), rng.RandfRange(0, Mathf.Tau), 0.9f);
            }
            for (var x = Boulevard.MinX + Boulevard.Segment / 2; x < Boulevard.MaxX; x += Boulevard.Segment)
                foreach (var dx in new[] { -4f, 4f })
                    if (rng.Randf() < 0.6f)
                        Ground(root, "decal_leaves", new Vector3(x + dx + rng.RandfRange(-0.8f, 0.8f), 0, side * (Boulevard.Kerb + 1.2f + rng.RandfRange(-0.6f, 0.9f))), new Vector2(1.8f, 1.8f), rng.RandfRange(0, Mathf.Tau), 0.9f);
        }
        // Petals under the north facades that carry bougainvillea, flyers round the bus stop.
        foreach (var x in new[] { -38f, -33f, -29f, -21f, -18f })
            Ground(root, "decal_petals", new Vector3(x + rng.RandfRange(-1, 1), 0, -(Boulevard.Frontage - 0.9f)), new Vector2(2.6f, 1.6f), rng.RandfRange(-0.3f, 0.3f), 0.95f);
        for (var i = 0; i < 5; i++)
            Ground(root, Pick("decal_flyer_1", "decal_flyer_2"), new Vector3(34 + rng.RandfRange(-3, 3), 0, -16.6f + rng.RandfRange(-0.8f, 0.8f)), new Vector2(0.5f, 0.7f), rng.RandfRange(0, Mathf.Tau), 0.95f);
        // The north alley (x -16 to -12): posters and tags on both walls.
        foreach (var (wallX, normal) in new[] { (-16f, Vector3.Right), (-12f, Vector3.Left) })
        {
            for (var i = 0; i < 3; i++)
                Wall(root, Pick("decal_poster_1", "decal_poster_2", "decal_poster_3", "decal_poster_4"), new Vector3(wallX + normal.X * 0.05f, 2.0f, -(Boulevard.Frontage + 1.2f + i * 2.4f)), new Vector2(1.2f, 1.7f), normal);
            Wall(root, Pick("decal_graffiti_1", "decal_graffiti_2"), new Vector3(wallX + normal.X * 0.05f, 1.2f, -(Boulevard.Frontage + 8.5f)), new Vector2(3.2f, 1.8f), normal);
        }
        GD.Print($"decals: {root.GetChildCount()}");
    }
}
