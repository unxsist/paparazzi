using Godot;

namespace Flash.World;

/// <summary>
/// The Boulevard test block for milestone 1, assembled from the kit on a 4 m grid. The road runs
/// along X (12 m wide: two lanes and a centre strip), sidewalks north (-Z) and south (+Z), a row
/// of shops on each side. Waypoint ids here are the ones celebrity routines refer to.
/// </summary>
public partial class TestStreet : Node3D
{
    public const float Tile = 4f;
    public readonly Dictionary<string, Vector3> Waypoints = new();
    public Vector3 PlayerStart { get; private set; } = new(-4, 0, 6.8f);
    public Vector3 RivalStart { get; private set; } = new(16, 0, 8.5f);
    public readonly List<OmniLight3D> Lamps = new();

    public override void _Ready()
    {
        BuildGround();
        BuildRoadAndSidewalks();
        BuildBuildings();
        BuildProps();
        BuildWaypoints();
    }

    private void BuildGround()
    {
        var ground = new MeshInstance3D
        {
            Mesh = new PlaneMesh { Size = new Vector2(400, 400) },
            Position = new Vector3(0, -0.07f, 0),
            MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("#8a7d6a"), Roughness = 0.9f },
        };
        AddChild(ground);
        var body = new StaticBody3D { Name = "GroundBody", CollisionLayer = 1, CollisionMask = 0 };
        body.AddChild(new CollisionShape3D { Shape = new WorldBoundaryShape3D { Plane = new Plane(Vector3.Up, 0) } });
        AddChild(body);
        // Sidewalk steps: 15 cm boxes so feet stand on the kerb, not in it.
        foreach (var z in new[] { -8f, 8f })
            AddChild(With(Kit.Collider(new Vector3(48, 0.15f, 4)), new Vector3(0, 0, z)));
    }

    private void BuildRoadAndSidewalks()
    {
        for (var i = 0; i < 12; i++)
        {
            var x = -22f + i * Tile;
            var crossing = i == 5; // the column at x = -2: crosswalk
            Place(crossing ? "road_crosswalk" : "road_straight", new Vector3(x, 0, -4), 0, new Vector3(4, 0.06f, 4), "asphalt");
            Place(crossing ? "road_crosswalk" : "road_lane_line", new Vector3(x, 0, 0), 0, new Vector3(4, 0.06f, 4), "asphalt");
            Place(crossing ? "road_crosswalk" : "road_straight", new Vector3(x, 0, 4), 0, new Vector3(4, 0.06f, 4), "asphalt");
            var treePit = i % 3 == 1;
            var star = !treePit && i % 2 == 0;
            // North sidewalk: kerb toward +Z (the road) is the kit's default facing. South: turned around.
            Place(treePit ? "sidewalk_tree_pit" : star ? "sidewalk_star" : "sidewalk", new Vector3(x, 0, -8), 0, new Vector3(4, 0.15f, 4), "sidewalk");
            Place(i % 4 == 2 ? "sidewalk_tree_pit" : "sidewalk", new Vector3(x, 0, 8), Mathf.Pi, new Vector3(4, 0.15f, 4), "sidewalk");
        }
    }

    private void BuildBuildings()
    {
        // North row: facades face +Z (south, toward the road): the kit's front (-Z) turned around.
        Building("shop_corner_12m", -18, -14, Mathf.Pi, 12, 7, "sky");
        Building("shop_cafe_8m", -8, -14, Mathf.Pi, 8, 7, "mint");
        Building("shop_boutique_8m", 0, -14, Mathf.Pi, 8, 7, "coral");
        Building("shop_record_store_8m", 8, -14, Mathf.Pi, 8, 10.5f, "mustard");
        Building("apartments_12m", 18, -14, Mathf.Pi, 12, 14, "lilac");
        // South row: facades face -Z (north, toward the road): the kit's default.
        Building("shop_cinema_16m", -16, 14, 0, 16, 10.5f, "cream");
        Building("apartments_12m", -2, 14, 0, 12, 14, "lilac");
        Building("shop_boutique_8m", 8, 14, 0, 8, 7, "coral");
        Building("shop_corner_12m", 18, 14, 0, 12, 7, "sky");
    }

    private void BuildProps()
    {
        // Palms in the tree pits (north: i % 3 == 1 -> x = -18, -6, 6, 18; south: i % 4 == 2 -> x = -14, 2, 18).
        foreach (var x in new[] { -18f, -6f, 6f, 18f }) Prop(x % 12 == 6 ? "palm_tree_tall" : "palm_tree_short", new Vector3(x, 0, -8), 0, new Vector3(0.5f, 6, 0.5f), "palm_trunk", collider: new Vector3(0.5f, 3, 0.5f));
        foreach (var x in new[] { -14f, 2f, 18f }) Prop("palm_tree_tall", new Vector3(x, 0, 8), 0.7f, new Vector3(0.5f, 8, 0.5f), "palm_trunk", collider: new Vector3(0.5f, 3, 0.5f));
        // Lamps along both kerbs.
        foreach (var x in new[] { -20f, -10f, 0f, 10f, 20f })
        {
            Prop("street_lamp", new Vector3(x, 0, -6.5f), 0, new Vector3(0.25f, 4.5f, 0.25f), "dark_metal", collider: new Vector3(0.3f, 4.5f, 0.3f));
            Prop("street_lamp", new Vector3(x + 4, 0, 6.5f), Mathf.Pi, new Vector3(0.25f, 4.5f, 0.25f), "dark_metal", collider: new Vector3(0.3f, 4.5f, 0.3f));
            Lamp(new Vector3(x, 4.3f, -6.0f)); Lamp(new Vector3(x + 4, 4.3f, 6.0f));
        }
        // Cafe Luna terrace, in front of the cafe (north, x -12..-4).
        Prop("cafe_table_set", new Vector3(-10.5f, 0, -8.6f), 0.3f, new Vector3(1.6f, 0.75f, 1.6f), "white", collider: new Vector3(1.4f, 0.8f, 1.4f));
        Prop("cafe_table_set", new Vector3(-6.5f, 0, -8.6f), -0.4f, new Vector3(1.6f, 0.75f, 1.6f), "white", collider: new Vector3(1.4f, 0.8f, 1.4f));
        Prop("sidewalk_sign_a", new Vector3(-8.5f, 0, -9.2f), 0.2f, new Vector3(0.6f, 1.0f, 0.6f), "wood", collider: new Vector3(0.6f, 1, 0.6f));
        // Street furniture.
        Prop("bench", new Vector3(14, 0, -9.2f), Mathf.Pi, new Vector3(1.8f, 0.5f, 0.6f), "wood", collider: new Vector3(1.8f, 0.5f, 0.6f));
        Prop("trash_can", new Vector3(12, 0, -6.6f), 0, new Vector3(0.5f, 0.9f, 0.5f), "dark_metal", collider: new Vector3(0.5f, 0.9f, 0.5f));
        Prop("trash_can", new Vector3(-4, 0, 6.6f), 0, new Vector3(0.5f, 0.9f, 0.5f), "dark_metal", collider: new Vector3(0.5f, 0.9f, 0.5f));
        Prop("newspaper_box", new Vector3(4.5f, 0, -6.6f), 0, new Vector3(0.5f, 1.1f, 0.5f), "red", collider: new Vector3(0.5f, 1.1f, 0.5f));
        Prop("fire_hydrant", new Vector3(-16, 0, -6.6f), 0, new Vector3(0.3f, 0.7f, 0.3f), "red", collider: new Vector3(0.3f, 0.7f, 0.3f));
        Prop("planter_box", new Vector3(-2, 0, -9.3f), 0, new Vector3(1.2f, 0.7f, 0.5f), "mint", collider: new Vector3(1.2f, 0.7f, 0.5f));
        Prop("planter_box", new Vector3(2, 0, -9.3f), 0, new Vector3(1.2f, 0.7f, 0.5f), "mint", collider: new Vector3(1.2f, 0.7f, 0.5f));
        // Cinema entrance: velvet rope; bus stop on the south side.
        Prop("velvet_rope_stanchion", new Vector3(-16, 0, 8.8f), Mathf.Pi / 2, new Vector3(1.5f, 1.0f, 0.2f), "red", collider: new Vector3(1.5f, 1f, 0.2f));
        Prop("bus_stop_shelter", new Vector3(12, 0, 8.4f), Mathf.Pi, new Vector3(4, 2.6f, 1.5f), "glass", collider: new Vector3(4, 2.6f, 0.3f), colliderOffset: new Vector3(0, 0, 0.6f));
        // Parked cars along the north kerb (nose +X).
        Prop("car_sedan", new Vector3(-10, 0, -4.8f), -Mathf.Pi / 2, new Vector3(1.8f, 1.4f, 4.4f), "sky", collider: new Vector3(1.8f, 1.4f, 4.4f));
        Prop("car_hatch", new Vector3(2, 0, -4.8f), -Mathf.Pi / 2, new Vector3(1.7f, 1.45f, 3.9f), "mustard", collider: new Vector3(1.7f, 1.45f, 3.9f));
        Prop("car_suv", new Vector3(14, 0, -4.8f), -Mathf.Pi / 2, new Vector3(1.9f, 1.7f, 4.6f), "dark_metal", collider: new Vector3(1.9f, 1.7f, 4.6f));
        Prop("car_sports_low", new Vector3(-14, 0, 4.8f), Mathf.Pi / 2, new Vector3(1.9f, 1.2f, 4.4f), "red", collider: new Vector3(1.9f, 1.2f, 4.4f));
    }

    private void Lamp(Vector3 at)
    {
        var light = new OmniLight3D { Position = at, OmniRange = 11, LightEnergy = 0, LightColor = new Color(1, 0.85f, 0.6f), ShadowEnabled = false };
        Lamps.Add(light);
        AddChild(light);
    }

    private void BuildWaypoints()
    {
        Waypoints["boutique"] = new Vector3(0, 0, -8.3f);
        Waypoints["cafe"] = new Vector3(-8.5f, 0, -7.4f);
        Waypoints["record_store"] = new Vector3(8, 0, -8.3f);
        Waypoints["star_walk"] = new Vector3(-4, 0, -7.6f);
        Waypoints["corner"] = new Vector3(-20, 0, -8);
        Waypoints["car_aria"] = new Vector3(-10, 0, -7f);
        Waypoints["bench"] = new Vector3(14, 0, -8.3f);
        Waypoints["crosswalk"] = new Vector3(-2, 0, 0);
        Waypoints["cinema"] = new Vector3(-16, 0, 7.4f);
        Waypoints["bus_stop"] = new Vector3(9, 0, 7.4f);
        Waypoints["alley"] = new Vector3(22, 0, 7.6f);
        Waypoints["south_boutique"] = new Vector3(8, 0, 7.6f);
    }

    public Vector3 Waypoint(string id) => Waypoints.TryGetValue(id, out var p) ? p : PlayerStart;

    private void Place(string asset, Vector3 at, float yaw, Vector3 standInSize, string palette)
    {
        var node = Kit.Instance(asset, standInSize, palette);
        node.Position = at; node.Rotation = new Vector3(0, yaw, 0);
        AddChild(node);
    }

    private void Building(string asset, float x, float z, float yaw, float width, float height, string palette)
    {
        var visual = Kit.Instance(asset, new Vector3(width, height, 8), palette);
        visual.Position = new Vector3(x, 0, z); visual.Rotation = new Vector3(0, yaw, 0);
        AddChild(visual);
        var body = With(Kit.Collider(new Vector3(width, height, 8)), new Vector3(x, 0, z));
        body.SetMeta("visual", visual); // the roaming camera fades what blocks its view of Lou
        AddChild(body);
    }

    private void Prop(string asset, Vector3 at, float yaw, Vector3 standInSize, string palette, Vector3? collider = null, Vector3 colliderOffset = default)
    {
        Place(asset, at, yaw, standInSize, palette);
        if (collider is { } c)
        {
            var body = Kit.Collider(c, colliderOffset);
            body.Position = at; body.Rotation = new Vector3(0, yaw, 0);
            AddChild(body);
        }
    }

    private static T With<T>(T node, Vector3 position) where T : Node3D { node.Position = position; return node; }
}
