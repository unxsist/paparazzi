using Godot;

namespace Flash.World;

/// <summary>
/// The Boulevard slice: a grand boulevard with a palm median along X (cross-section in
/// docs/art/ASSET_SPEC.md), sidewalks and buildings both sides, a second row of buildings behind.
/// Waypoint ids are the ones celebrity routines use. Missing kit pieces show as sized stand-ins.
/// </summary>
public partial class Boulevard : Node3D
{
    public const float Segment = 16f;
    public const float Kerb = 15f;
    public const float Frontage = 21f;
    public const float MinX = -56f, MaxX = 56f;
    public static readonly float[] LaneZ = { 3.75f, 7.25f, 10.75f };
    public const float ParkingZ = 13.75f;
    public const float CrosswalkX = 0f;
    public const float CrosswalkHalf = 3f;

    public readonly Dictionary<string, Vector3> Waypoints = new();
    public readonly List<OmniLight3D> Lamps = new();
    public readonly List<OmniLight3D> ShopLights = new();
    public readonly List<ReflectionProbe> Probes = new();
    public readonly List<Node3D> TrafficLights = new();
    public Vector3 PlayerStart { get; } = new(-12, 0.15f, -17f);
    public Vector3 RivalStart { get; } = new(24, 0.15f, -17.5f);

    private readonly RandomNumberGenerator _rng = new() { Seed = 1971 };

    private static readonly (string Asset, float Width, float Height, string Colour)[] NorthRow =
    {
        ("bldg_corner_12m", 12, 10, "#7cc4f0"), ("bldg_cafe_8m", 8, 7, "#7fd1b9"), ("bldg_boutique_12m", 12, 8, "#f3ead8"),
        ("bldg_records_8m", 8, 10.5f, "#f2c14e"), ("", 4, 0, ""), ("bldg_cinema_24m", 24, 12, "#f6efe0"),
        ("bldg_hotel_16m", 16, 20, "#ff8a7a"), ("bldg_apartments_16m", 16, 16, "#c3a6e8"), ("bldg_diner_12m", 12, 5, "#e85d5d"),
    };
    private static readonly (string Asset, float Width, float Height, string Colour)[] SouthRow =
    {
        ("bldg_diner_12m", 12, 5, "#e85d5d"), ("bldg_apartments_16m", 16, 16, "#c3a6e8"), ("bldg_boutique_12m", 12, 8, "#f3ead8"),
        ("bldg_cafe_8m", 8, 7, "#7fd1b9"), ("", 4, 0, ""), ("bldg_corner_12m", 12, 10, "#7cc4f0"), ("bldg_hotel_16m", 16, 20, "#ff8a7a"),
        ("bldg_records_8m", 8, 10.5f, "#f2c14e"), ("bldg_apartments_16m", 16, 16, "#c3a6e8"), ("bldg_cafe_8m", 8, 7, "#7fd1b9"),
    };

    /// <summary>The county is built round the street (World.County): its ground shows, the far buildings get colliders.</summary>
    public bool InCounty { get; init; }

    public override void _Ready()
    {
        BuildGround();
        BuildRoad();
        BuildSidewalks();
        BuildRow(NorthRow, -1, Frontage);
        BuildRow(SouthRow, 1, Frontage);
        BuildRow(Shuffled(NorthRow), -1, Frontage + 18, back: true);
        BuildRow(Shuffled(SouthRow), 1, Frontage + 18, back: true);
        BuildMedian();
        BuildFurniture();
        BuildDetail();
        BuildParkedCars();
        BuildWaypoints();
        BuildNavigation();
        BuildReflections();
        BuildAmbientFx();
        BuildDistance();
        Decals.Scatter(this, new RandomNumberGenerator { Seed = 88 });
        // the static kit models as one MultiMesh per model (the navigation is baked from them already)
        var started = Time.GetTicksMsec();
        var batched = StaticBatch.Collapse(this, n => TrafficLights.Contains(n));
        GD.Print($"street: {batched} static pieces batched in {Time.GetTicksMsec() - started} ms");
    }

    /// <summary>
    /// The boulevard carries on past the playable slice so long lenses see a real street fading into
    /// haze: more road, sidewalks, buildings, median palms and lamps out to 184 m each way. No navigation
    /// or props; colliders for the buildings when the county is round it (Lou can ride out there).
    /// </summary>
    private void BuildDistance()
    {
        const float Far = 184f;
        var rows = NorthRow.Concat(SouthRow).Where(r => r.Asset != "").ToList();
        foreach (var dir in new[] { -1, 1 })
        {
            for (var x = dir < 0 ? MinX - Segment / 2 : MaxX + Segment / 2; Mathf.Abs(x) < Far; x += dir * Segment)
            {
                Place(Mathf.Abs(x) % 64 < 1 ? "blvd_road_crosswalk_16m" : "blvd_road_16m", new Vector3(x, 0, 0), 0, new Vector3(Segment, 0.05f, Kerb * 2), "asphalt");
                Place("blvd_sidewalk_16m", new Vector3(x, 0, -(Kerb + Frontage) / 2), Mathf.Pi, new Vector3(Segment, 0.15f, Frontage - Kerb), "sidewalk");
                Place("blvd_sidewalk_16m", new Vector3(x, 0, (Kerb + Frontage) / 2), 0, new Vector3(Segment, 0.15f, Frontage - Kerb), "sidewalk");
                Place("palm_tall", new Vector3(x - 2, 0.15f, 0), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.6f, 12, 0.6f), "palm_trunk");
                Place("palm_skinny", new Vector3(x + 6, 0.15f, 0), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.4f, 20, 0.4f), "palm_trunk");
                Place("palm_medium", new Vector3(x + 4, 0.15f, dir < 0 ? -(Kerb + 1.2f) : Kerb + 1.2f), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.5f, 8, 0.5f), "palm_trunk");
                Place("lamp_ornate", new Vector3(x - 6, 0.15f, -(Kerb + 0.6f)), Mathf.Pi, new Vector3(0.3f, 5, 0.3f), "dark_metal");
                Place("lamp_ornate", new Vector3(x - 6, 0.15f, Kerb + 0.6f), 0, new Vector3(0.3f, 5, 0.3f), "dark_metal");
            }
            foreach (var side in new[] { -1, 1 })
            {
                var x = dir < 0 ? MinX : MaxX;
                while (Mathf.Abs(x) < Far)
                {
                    var b = rows[(int)(_rng.Randi() % (uint)rows.Count)];
                    var centre = x + dir * b.Width / 2;
                    var node = Kit.Instance(b.Asset, new Vector3(b.Width, b.Height, 12), "cream");
                    node.Position = new Vector3(centre, 0, side * (Frontage + 6));
                    node.Rotation = new Vector3(0, side < 0 ? Mathf.Pi : 0, 0);
                    AddChild(node);
                    if (InCounty) AddChild(At(Kit.Collider(new Vector3(b.Width, Mathf.Max(b.Height, 4), 12)), new Vector3(centre, 0, side * (Frontage + 6))));
                    x += dir * b.Width;
                }
            }
        }
    }

    /// <summary>Box-projected probes along the street so chrome, car paint, glass and wet asphalt reflect the right facades (Forward+; the settings show or hide them).</summary>
    private void BuildReflections()
    {
        if (!Flash.Look.Quality.ForwardPlus) return;
        for (var x = MinX + Segment / 2; x < MaxX; x += Segment)
        {
            var probe = new ReflectionProbe
            {
                Name = $"Probe_{x:0}", Position = new Vector3(x, 6, 0), Size = new Vector3(Segment + 2, 24, (Frontage + 1) * 2),
                OriginOffset = new Vector3(0, -4.5f, 0), BoxProjection = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once,
                Interior = false, EnableShadows = true, MaxDistance = 140, Intensity = 1, BlendDistance = 2,
                AmbientMode = ReflectionProbe.AmbientModeEnum.Disabled,
            };
            Probes.Add(probe);
            AddChild(probe);
        }
    }

    /// <summary>Steam off the hot-dog cart.</summary>
    private void BuildAmbientFx()
    {
        var puff = new GradientTexture2D
        {
            Width = 64, Height = 64, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(0.5f, 0f),
            Gradient = new Gradient { Offsets = new[] { 0f, 1f }, Colors = new[] { new Color(1, 1, 1, 0.55f), new Color(1, 1, 1, 0) } },
        };
        var mat = new StandardMaterial3D
        {
            AlbedoTexture = puff, Transparency = BaseMaterial3D.TransparencyEnum.Alpha, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles, VertexColorUseAsAlbedo = true,
        };
        var steam = new GpuParticles3D
        {
            Name = "HotdogSteam", Position = new Vector3(8, 1.25f, -17.2f), Amount = 24, Lifetime = 2.6, Preprocess = 3,
            DrawPass1 = new QuadMesh { Size = new Vector2(0.45f, 0.45f), Material = mat },
            ProcessMaterial = new ParticleProcessMaterial
            {
                EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box, EmissionBoxExtents = new Vector3(0.35f, 0.05f, 0.2f),
                Direction = Vector3.Up, Spread = 12, InitialVelocityMin = 0.35f, InitialVelocityMax = 0.6f, Gravity = new Vector3(0.12f, 0.05f, 0),
                ScaleMin = 0.6f, ScaleMax = 1.6f, Color = new Color(1, 1, 1, 0.5f),
                ScaleCurve = new CurveTexture { Curve = CurveOf((0, 0.4f), (1, 1.6f)) },
                ColorRamp = new GradientTexture1D { Gradient = new Gradient { Offsets = new[] { 0f, 0.2f, 1f }, Colors = new[] { new Color(1, 1, 1, 0), new Color(1, 1, 1, 0.45f), new Color(1, 1, 1, 0) } } },
            },
        };
        AddChild(steam);
    }

    private static Curve CurveOf(params (float X, float Y)[] points)
    {
        var c = new Curve { MaxValue = 2 };
        foreach (var (x, y) in points) c.AddPoint(new Vector2(x, y));
        return c;
    }

    /// <summary>Bakes where people may walk: both sidewalks and the crosswalk, around every prop and building.</summary>
    private void BuildNavigation()
    {
        var map = GetWorld3D().NavigationMap;
        NavigationServer3D.MapSetCellSize(map, 0.2f);
        NavigationServer3D.MapSetCellHeight(map, 0.1f);
        // The crosswalk is part of the road, so give it its own thin walkable strip.
        var strip = Kit.Collider(new Vector3(CrosswalkHalf * 2 - 0.6f, 0.02f, Kerb * 2 + 0.4f));
        strip.Position = new Vector3(CrosswalkX, 0, 0);
        AddChild(strip);
        foreach (var body in GetChildren().OfType<StaticBody3D>().Where(b => b.Name != "GroundBody")) body.AddToGroup("nav");
        var mesh = new NavigationMesh
        {
            CellSize = 0.2f, CellHeight = 0.1f, AgentRadius = 0.4f, AgentHeight = 1.8f, AgentMaxClimb = 0.3f, AgentMaxSlope = 40,
            GeometryParsedGeometryType = NavigationMesh.ParsedGeometryType.StaticColliders, GeometryCollisionMask = 1,
            GeometrySourceGeometryMode = NavigationMesh.SourceGeometryMode.GroupsWithChildren, GeometrySourceGroupName = "nav",
            FilterBakingAabb = new Aabb(new Vector3(MinX - 1, -1, -(Frontage + 1)), new Vector3(MaxX - MinX + 2, 6, (Frontage + 1) * 2)),
            RegionMinSize = 4,
        };
        var region = new NavigationRegion3D { Name = "Navigation", NavigationMesh = mesh };
        AddChild(region);
        region.BakeNavigationMesh(false);
        GD.Print($"navigation: {mesh.GetPolygonCount()} polygons");
        if (OS.GetCmdlineUserArgs().Contains("--navdebug"))
        {
            var verts = mesh.GetVertices();
            var bands = new Dictionary<string, (int n, float area)>();
            for (var i = 0; i < mesh.GetPolygonCount(); i++)
            {
                var poly = mesh.GetPolygon(i);
                var c = Vector3.Zero; foreach (var vi in poly) c += verts[vi]; c /= poly.Length;
                var band = $"y{Mathf.Round(c.Y * 10) / 10:0.0} z{(c.Z < -15 ? "north-sidewalk" : c.Z > 15 ? "south-sidewalk" : "road")}";
                var b = bands.GetValueOrDefault(band); bands[band] = (b.n + 1, 0);
            }
            foreach (var kv in bands.OrderBy(k => k.Key)) GD.Print($"  nav band {kv.Key}: {kv.Value.n} polygons");
        }
        SnapWaypointsWhenReady(map);
    }

    /// <summary>True once the baked mesh answers queries; walkers go straight until then.</summary>
    public static bool NavReady { get; private set; }

    private async void SnapWaypointsWhenReady(Rid map)
    {
        NavReady = false;
        // The map reports an iteration before the region's polygons are in it: wait for a real answer.
        var probe = PlayerStart;
        for (var i = 0; i < 600; i++)
        {
            if (NavigationServer3D.MapGetIterationId(map) > 0)
            {
                var c = NavigationServer3D.MapGetClosestPoint(map, probe);
                if (c != Vector3.Zero && c.DistanceTo(probe) < 2f) break;
            }
            await ToSignal(GetTree(), SceneTree.SignalName.PhysicsFrame);
        }
        foreach (var id in Waypoints.Keys.ToList())
        {
            var p = Waypoints[id];
            var snapped = NavigationServer3D.MapGetClosestPoint(map, p);
            if (OS.GetCmdlineUserArgs().Contains("--navdebug")) GD.Print($"  waypoint {id}: {p} -> {snapped}");
            if (snapped.DistanceTo(p) > 0.05f && snapped.DistanceTo(p) < 3f) Waypoints[id] = new Vector3(snapped.X, p.Y, snapped.Z);
        }
        NavReady = true;
    }

    // ---------- ground and colliders ----------

    private void BuildGround()
    {
        if (!InCounty)
            AddChild(new MeshInstance3D
            {
                Name = "Ground", Mesh = new PlaneMesh { Size = new Vector2(400, 400) }, Position = new Vector3(0, -0.02f, 0),
                MaterialOverride = Surfaces.Plain("concrete", new Color("#b9a68e")),
            });
        var body = new StaticBody3D { Name = "GroundBody", CollisionLayer = 1, CollisionMask = 0 };
        body.AddChild(new CollisionShape3D { Shape = new WorldBoundaryShape3D { Plane = new Plane(Vector3.Up, 0) } });
        AddChild(body);
        var len = MaxX - MinX;
        foreach (var side in new[] { -1f, 1f })
            AddChild(At(Kit.Collider(new Vector3(len, 0.15f, Frontage - Kerb)), new Vector3(0, 0, side * (Kerb + Frontage) / 2)));
        // The median, with a gap at the crosswalk.
        var west = CrosswalkX - CrosswalkHalf - MinX; var east = MaxX - (CrosswalkX + CrosswalkHalf);
        AddChild(At(Kit.Collider(new Vector3(west, 0.15f, 4)), new Vector3(MinX + west / 2, 0, 0)));
        AddChild(At(Kit.Collider(new Vector3(east, 0.15f, 4)), new Vector3(MaxX - east / 2, 0, 0)));
    }

    private void BuildRoad()
    {
        for (var x = MinX + Segment / 2; x < MaxX; x += Segment)
        {
            var crossing = Mathf.Abs(x - CrosswalkX) < 0.1f;
            var name = crossing ? "blvd_road_crosswalk_16m" : "blvd_road_16m";
            if (Kit.Exists(name)) Place(name, new Vector3(x, 0, 0), 0, Vector3.One, "asphalt");
            else
            {
                AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(Segment, 0.05f, Kerb * 2) }, Position = new Vector3(x, -0.025f, 0), MaterialOverride = Surfaces.Plain("asphalt", new Color("#5f5853")) });
                AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(Segment, 0.15f, 4) }, Position = new Vector3(x, 0.075f, 0), MaterialOverride = Surfaces.Plain("soil", new Color("#6f5a45")) });
                if (crossing)
                    for (var z = -12.5f; z <= 12.5f; z += 1.2f)
                        AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(5, 0.02f, 0.6f) }, Position = new Vector3(x, 0.005f, z), MaterialOverride = Surfaces.Plain("paint", new Color("#f2efe6")) });
            }
        }
    }

    private void BuildSidewalks()
    {
        var i = 0;
        for (var x = MinX + Segment / 2; x < MaxX; x += Segment, i++)
        {
            foreach (var side in new[] { -1, 1 })
            {
                var name = side < 0 && i % 2 == 1 ? "blvd_sidewalk_stars_16m" : "blvd_sidewalk_16m";
                var z = side * (Kerb + Frontage) / 2;
                if (Kit.Exists(name)) Place(name, new Vector3(x, 0, z), side < 0 ? Mathf.Pi : 0, Vector3.One, "sidewalk");
                else AddChild(new MeshInstance3D { Mesh = new BoxMesh { Size = new Vector3(Segment, 0.15f, Frontage - Kerb) }, Position = new Vector3(x, 0.075f, z), MaterialOverride = Surfaces.Plain("concrete", new Color("#e8dcc6")) });
                // The north sidewalk is palm-lined, a palm in every tree pit: a tall one with its crown at
                // 12 m, then a slim Washingtonia with its crown far up (docs/art/concept/10_title.png); the
                // south one has a palm in the first pit of every other piece.
                if (side < 0)
                {
                    Prop("palm_tall", new Vector3(x - 4, 0.15f, side * (Kerb + 1.2f)), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.6f, 12, 0.6f), "palm_trunk", new Vector3(0.6f, 3, 0.6f));
                    Prop("palm_skinny", new Vector3(x + 4, 0.15f, side * (Kerb + 1.2f)), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.4f, 20, 0.4f), "palm_trunk", new Vector3(0.5f, 4, 0.5f));
                }
                else if (i % 2 == 0)
                    Prop("palm_medium", new Vector3(x - 4, 0.15f, side * (Kerb + 1.2f)), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.5f, 8, 0.5f), "palm_trunk", new Vector3(0.6f, 3, 0.6f));
            }
        }
    }

    private void BuildRow((string Asset, float Width, float Height, string Colour)[] row, int side, float frontage, bool back = false)
    {
        var x = MinX;
        foreach (var b in row)
        {
            if (b.Asset == "") { x += b.Width; continue; }
            var centreX = x + b.Width / 2;
            // Front rows face the boulevard; back rows face away from it.
            var faceRoad = !back;
            var yaw = (side < 0) == faceRoad ? Mathf.Pi : 0f;
            var z = side * (frontage + 6);
            var visual = Kit.Instance(b.Asset, new Vector3(b.Width, b.Height, 12), "cream");
            if (!Kit.Exists(b.Asset))
                foreach (var mi in visual.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
                    mi.MaterialOverride = Surfaces.Plain("stucco", new Color(b.Colour));
            visual.Position = new Vector3(centreX, 0, z); visual.Rotation = new Vector3(0, yaw, 0);
            AddChild(visual);
            AddChild(At(Kit.Collider(new Vector3(b.Width, Mathf.Max(b.Height, 4), 12)), new Vector3(centreX, 0, z)));
            if (!back)
                for (var lx = x + 2.5f; lx < x + b.Width - 1; lx += 5)
                {
                    var spill = new OmniLight3D { Position = new Vector3(lx, 2.2f, side * (frontage - 0.6f)), OmniRange = 6.5f, LightEnergy = 0, LightColor = new Color(1, 0.74f, 0.45f), ShadowEnabled = false, OmniAttenuation = 1.4f };
                    ShopLights.Add(spill);
                    AddChild(spill);
                }
            x += b.Width;
        }
    }

    private (string, float, float, string)[] Shuffled((string, float, float, string)[] row)
    {
        var list = row.Where(r => r.Item1 != "").ToList();
        for (var i = list.Count - 1; i > 0; i--) { var j = (int)(_rng.Randi() % (uint)(i + 1)); (list[i], list[j]) = (list[j], list[i]); }
        list.Insert(list.Count / 2, ("", MaxX - MinX - list.Sum(r => r.Item2), 0, ""));
        return list.ToArray();
    }

    private void BuildMedian()
    {
        for (var x = MinX + 6; x < MaxX; x += 12)
        {
            if (Mathf.Abs(x - CrosswalkX) < CrosswalkHalf + 3) continue;
            Prop("palm_tall", new Vector3(x, 0.15f, 0), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.6f, 12, 0.6f), "palm_trunk", new Vector3(0.7f, 4, 0.7f));
        }
    }

    // ---------- street furniture ----------

    private void BuildFurniture()
    {
        foreach (var side in new[] { -1, 1 })
        {
            var face = side < 0 ? Mathf.Pi : 0f; // things on the north sidewalk face +Z (the road)
            for (var x = MinX + 8; x < MaxX; x += 16)
            {
                Prop("lamp_ornate", new Vector3(x, 0.15f, side * (Kerb + 0.6f)), face, new Vector3(0.3f, 5, 0.3f), "dark_metal", new Vector3(0.35f, 5, 0.35f));
                Lamp(new Vector3(x, 4.8f, side * (Kerb + 0.6f)));
            }
            for (var x = MinX + 3; x < MaxX; x += 6)
            {
                if (Mathf.Abs(x - CrosswalkX) < 6 || ((x - MinX - 8) % 16 + 16) % 16 < 1.5f) continue;
                Prop("parking_meter", new Vector3(x, 0.15f, side * (Kerb + 0.45f)), face, new Vector3(0.2f, 1.3f, 0.2f), "dark_metal", new Vector3(0.2f, 1.3f, 0.2f));
            }
        }
        // Traffic lights at the crosswalk: on both kerbs and on the median, each facing its approaching traffic.
        foreach (var (x, z, yaw) in new[] { (CrosswalkX + 4.5f, -(Kerb + 0.5f), -Mathf.Pi / 2), (CrosswalkX - 4.5f, Kerb + 0.5f, Mathf.Pi / 2), (CrosswalkX + 4.5f, -1.4f, -Mathf.Pi / 2), (CrosswalkX - 4.5f, 1.4f, Mathf.Pi / 2) })
        {
            var tl = Prop("traffic_light", new Vector3(x, 0.15f, z), yaw, new Vector3(0.3f, 4.5f, 0.3f), "dark_metal", new Vector3(0.3f, 4.5f, 0.3f));
            TrafficLights.Add(tl);
        }
        // Cinema: the hot-dog cart, the velvet ropes, a star-map stand.
        Prop("hotdog_cart", new Vector3(8, 0.15f, -17.2f), Mathf.Pi, new Vector3(1.8f, 2.4f, 1), "red", new Vector3(1.8f, 1.1f, 1));
        Prop("velvet_rope_pair", new Vector3(-3, 0.15f, -19.6f), Mathf.Pi, new Vector3(1.5f, 1, 0.2f), "red", new Vector3(1.5f, 1, 0.2f));
        Prop("velvet_rope_pair", new Vector3(3, 0.15f, -19.6f), Mathf.Pi, new Vector3(1.5f, 1, 0.2f), "red", new Vector3(1.5f, 1, 0.2f));
        Prop("star_map_stand", new Vector3(-7, 0.15f, -16.4f), Mathf.Pi * 0.9f, new Vector3(0.8f, 1.8f, 0.8f), "mustard", new Vector3(0.8f, 1.8f, 0.8f));
        // Boutique: topiary planters by the door.
        Prop("planter_topiary", new Vector3(-31.8f, 0.15f, -20.3f), 0, new Vector3(0.7f, 1.6f, 0.7f), "palm_leaf", new Vector3(0.7f, 1, 0.7f));
        Prop("planter_topiary", new Vector3(-28.2f, 0.15f, -20.3f), 0, new Vector3(0.7f, 1.6f, 0.7f), "palm_leaf", new Vector3(0.7f, 1, 0.7f));
        // Cafe Luna's terrace.
        Prop("cafe_set", new Vector3(-42, 0.15f, -18.6f), 0.3f, new Vector3(1.6f, 0.8f, 1.6f), "white", new Vector3(1.4f, 0.8f, 1.4f));
        Prop("cafe_set", new Vector3(-38.5f, 0.15f, -18.9f), -0.4f, new Vector3(1.6f, 0.8f, 1.6f), "white", new Vector3(1.4f, 0.8f, 1.4f));
        // Bench, bus stop, bins, papers, flowers, a hydrant.
        Prop("bench_slats", new Vector3(20, 0.15f, -16.4f), Mathf.Pi, new Vector3(1.8f, 0.8f, 0.6f), "wood", new Vector3(1.8f, 0.6f, 0.6f));
        Prop("bus_stop_shelter", new Vector3(36, 0.15f, -16.9f), Mathf.Pi, new Vector3(4, 2.6f, 1.5f), "glass", new Vector3(4, 2.6f, 0.3f), new Vector3(0, 0, -0.6f));
        foreach (var (x, z) in new[] { (-5.5f, -15.8f), (5.5f, 15.8f), (-22f, -15.8f), (30f, 15.8f), (44f, -15.8f) })
            Prop("trash_can_metal", new Vector3(x, 0.15f, z), 0, new Vector3(0.6f, 1, 0.6f), "dark_metal", new Vector3(0.6f, 1, 0.6f));
        foreach (var (x, z) in new[] { (-14f, -20.4f), (14f, 20.4f), (26f, -20.4f) })
            Prop("newspaper_box", new Vector3(x, 0.15f, z), z < 0 ? Mathf.Pi : 0, new Vector3(0.5f, 1.1f, 0.5f), "red", new Vector3(0.5f, 1.1f, 0.5f));
        foreach (var (x, z) in new[] { (-46f, -20.3f), (-25f, 20.3f), (12f, -20.3f), (40f, 20.3f) })
            Prop("planter_flowers", new Vector3(x, 0.15f, z), 0, new Vector3(1.4f, 0.8f, 0.6f), "palm_leaf", new Vector3(1.4f, 0.7f, 0.6f));
        Prop("fire_hydrant", new Vector3(-50, 0.15f, -15.6f), 0, new Vector3(0.35f, 0.8f, 0.35f), "red", new Vector3(0.35f, 0.8f, 0.35f));
    }

    /// <summary>The v3 detail pass: the street furniture, planting and life that make the concept dense.</summary>
    private void BuildDetail()
    {
        const float N = Mathf.Pi; // north-side things face +Z, the road
        // Backdrop: hills, the distant city and the SUNSET BAY sign, about 560 m out.
        // the ring of hills and far blocks round the street (not when the county is there: it is the real thing)
        if (!InCounty) Surfaces.Apply(Place("backdrop_hills", Vector3.Zero, 0, Vector3.One, "palm_leaf"), false, far: true);
        // Cafe Luna's terrace: umbrellas over the tables, a heater, a menu board, lights overhead.
        foreach (var (x, z) in new[] { (-42f, -18.6f), (-38.5f, -18.9f) }) Place("cafe_umbrella", new Vector3(x, 0.15f, z), 0, new Vector3(2.4f, 2.4f, 2.4f), "white");
        Prop("patio_heater", new Vector3(-36.8f, 0.15f, -20.2f), 0, new Vector3(0.5f, 2.2f, 0.5f), "dark_metal", new Vector3(0.5f, 2.2f, 0.5f));
        Prop("sandwich_board", new Vector3(-35.4f, 0.15f, -17.8f), N * 0.95f, new Vector3(0.6f, 1, 0.5f), "wood", new Vector3(0.6f, 1, 0.5f));
        Place("string_lights_8m", new Vector3(-40, 3.3f, -19.4f), 0, new Vector3(8, 0.1f, 0.1f), "white");
        // The boutique: a bougainvillea curtain, birds of paradise, the florist's cart.
        Place("bougainvillea_wall", new Vector3(-26.5f, 0.15f, -20.85f), N, new Vector3(4, 4, 0.5f), "palm_leaf");
        Prop("planter_bird_of_paradise", new Vector3(-34.8f, 0.15f, -20.25f), N, new Vector3(1, 1.6f, 1), "palm_leaf", new Vector3(0.9f, 0.9f, 0.9f));
        Prop("planter_bird_of_paradise", new Vector3(-25.2f, 0.15f, -20.25f), N, new Vector3(1, 1.6f, 1), "palm_leaf", new Vector3(0.9f, 0.9f, 0.9f));
        Prop("flower_stand", new Vector3(-24.6f, 0.15f, -17.2f), N, new Vector3(2.2f, 2, 1.2f), "wood", new Vector3(2.2f, 1.2f, 1.2f));
        // Records and the alley: the newsstand, bikes, a scooter.
        Prop("newsstand_kiosk", new Vector3(-18.6f, 0.15f, -17.6f), N, new Vector3(2.4f, 2.6f, 1.6f), "mint", new Vector3(2.4f, 2.6f, 1.6f));
        Prop("bike_rack", new Vector3(-13.8f, 0.15f, -16.3f), N, new Vector3(2, 1, 0.6f), "chrome", new Vector3(2, 1, 0.6f));
        Prop("scooter_parked", new Vector3(-11.2f, 0.15f, -15.95f), N * 0.55f, new Vector3(0.6f, 1.1f, 1.6f), "mint", new Vector3(0.5f, 1.1f, 1.5f));
        // The crosswalk corners: bollards and street signs.
        foreach (var side in new[] { -1, 1 })
        {
            var face = side < 0 ? N : 0f;
            foreach (var bx in new[] { -3.3f, 3.3f }) Prop("bollard", new Vector3(bx, 0.15f, side * (Kerb + 0.5f)), 0, new Vector3(0.25f, 0.9f, 0.25f), "dark_metal", new Vector3(0.25f, 0.9f, 0.25f));
            Prop("street_sign", new Vector3(side * -4.2f, 0.15f, side * (Kerb + 0.55f)), face, new Vector3(0.2f, 3, 0.2f), "dark_metal", new Vector3(0.2f, 3, 0.2f));
        }
        // Hotel doors, the ATM, a mailbox, a phone booth at the corner.
        foreach (var x in new[] { 17.5f, 22.5f }) Prop("potted_palm", new Vector3(x, 0.15f, -20.4f), 0, new Vector3(0.8f, 2, 0.8f), "palm_leaf", new Vector3(0.7f, 0.9f, 0.7f));
        foreach (var x in new[] { 13.5f, 18.5f }) Prop("potted_palm", new Vector3(x, 0.15f, 20.4f), 0, new Vector3(0.8f, 2, 0.8f), "palm_leaf", new Vector3(0.7f, 0.9f, 0.7f));
        Prop("atm", new Vector3(46.5f, 0.15f, -20.6f), N, new Vector3(0.8f, 1.8f, 0.6f), "dark_metal", new Vector3(0.8f, 1.8f, 0.6f));
        Prop("mailbox", new Vector3(14, 0.15f, -16.3f), N, new Vector3(0.6f, 1.2f, 0.6f), "sky", new Vector3(0.6f, 1.2f, 0.6f));
        Prop("phone_booth", new Vector3(-50.5f, 0.15f, -16.5f), N * 1.5f, new Vector3(1, 2.4f, 1), "red", new Vector3(1, 2.4f, 1));
        // The south side: bikes, a cafe terrace, a menu board.
        Prop("bike_rack", new Vector3(22, 0.15f, 16.3f), 0, new Vector3(2, 1, 0.6f), "chrome", new Vector3(2, 1, 0.6f));
        foreach (var (x, z) in new[] { (-13.5f, 18.6f), (-10.5f, 18.8f) })
        {
            Prop("cafe_set", new Vector3(x, 0.15f, z), 0.4f, new Vector3(1.6f, 0.8f, 1.6f), "white", new Vector3(1.4f, 0.8f, 1.4f));
            Place("cafe_umbrella", new Vector3(x, 0.15f, z), 0, new Vector3(2.4f, 2.4f, 2.4f), "white");
        }
        Prop("sandwich_board", new Vector3(-8.6f, 0.15f, 17.8f), 0.1f, new Vector3(0.6f, 1, 0.5f), "wood", new Vector3(0.6f, 1, 0.5f));
        // Jacarandas in the south tree pits that have no palm, skinny Washingtonias between the median palms.
        var i = 0;
        for (var x = MinX + Segment / 2; x < MaxX; x += Segment, i++)
            if (i % 2 == 0 && Mathf.Abs(x + 4) > 6)
                Prop("jacaranda", new Vector3(x + 4, 0.15f, Kerb + 1.2f), _rng.RandfRange(0, Mathf.Tau), new Vector3(3, 7, 3), "lilac", new Vector3(0.5f, 3, 0.5f));
            else if (i % 2 == 1)
                Prop("jacaranda", new Vector3(x - 4, 0.15f, Kerb + 1.2f), _rng.RandfRange(0, Mathf.Tau), new Vector3(3, 7, 3), "lilac", new Vector3(0.5f, 3, 0.5f));
        for (var x = MinX + 12; x < MaxX; x += 12)
        {
            if (Mathf.Abs(x - CrosswalkX) < CrosswalkHalf + 3) continue;
            Prop("palm_skinny", new Vector3(x, 0.15f, 0), _rng.RandfRange(0, Mathf.Tau), new Vector3(0.4f, 20, 0.4f), "palm_trunk", new Vector3(0.5f, 4, 0.5f));
        }
    }

    private void BuildParkedCars()
    {
        var models = new[] { "car_sedan", "car_suv", "car_convertible", "car_taxi", "car_limo" };
        // Kept clear for celebrity cars: x = -34 (car_aria), 10 (cinema_kerb), 24 (hotel_kerb) on the north kerb.
        foreach (var (x, side) in new[] { (-48f, -1), (-22f, -1), (38f, -1), (50f, -1), (-40f, 1), (-16f, 1), (22f, 1), (44f, 1) })
        {
            var model = models[(int)(_rng.Randi() % (uint)models.Length)];
            // North parking faces -X (the north half drives west), south faces +X.
            var yaw = side < 0 ? Mathf.Pi / 2 : -Mathf.Pi / 2;
            Prop(model, new Vector3(x, 0, side * ParkingZ), yaw, new Vector3(1.9f, 1.5f, 4.6f), model == "car_taxi" ? "mustard" : "sky", new Vector3(1.9f, 1.5f, 4.6f));
        }
    }

    private void BuildWaypoints()
    {
        Waypoints["corner"] = new Vector3(-54, 0.15f, -18);
        Waypoints["cafe"] = new Vector3(-40.2f, 0.15f, -17.0f);
        Waypoints["car_aria"] = new Vector3(-34, 0.15f, -15.9f);
        Waypoints["cinema_kerb"] = new Vector3(10, 0.15f, -15.9f);
        Waypoints["hotel_kerb"] = new Vector3(24, 0.15f, -15.9f);
        Waypoints["boutique"] = new Vector3(-30, 0.15f, -19.8f);
        Waypoints["record_store"] = new Vector3(-20, 0.15f, -19.8f);
        Waypoints["alley"] = new Vector3(-14, 0.15f, -20.6f);
        Waypoints["star_walk"] = new Vector3(-9, 0.15f, -18);
        Waypoints["crosswalk"] = new Vector3(-2, 0.15f, -15.8f);
        Waypoints["cinema"] = new Vector3(0, 0.15f, -19.4f);
        Waypoints["hotdog"] = new Vector3(8, 0.15f, -18.2f);
        Waypoints["star_map"] = new Vector3(-7.8f, 0.15f, -17.2f);
        Waypoints["bench"] = new Vector3(20, 0.15f, -17.2f);
        Waypoints["hotel"] = new Vector3(20, 0.15f, -20);
        Waypoints["bus_stop"] = new Vector3(34.2f, 0.15f, -17.6f);
        Waypoints["apartments"] = new Vector3(36, 0.15f, -20);
    }

    public Vector3 Waypoint(string id) => Waypoints.TryGetValue(id, out var p) ? p : PlayerStart;

    /// <summary>A random point on a sidewalk: side -1 north, +1 south.</summary>
    public Vector3 RandomSidewalkPoint(int side, RandomNumberGenerator rng) =>
        new(rng.RandfRange(MinX + 3, MaxX - 3), 0.15f, side * rng.RandfRange(Kerb + 1.3f, Frontage - 0.8f));

    // ---------- helpers ----------

    private void Lamp(Vector3 at)
    {
        var light = new OmniLight3D { Position = at, OmniRange = 12, LightEnergy = 0, LightColor = new Color(1, 0.84f, 0.58f), ShadowEnabled = false };
        Lamps.Add(light);
        AddChild(light);
    }

    private Node3D Place(string asset, Vector3 at, float yaw, Vector3 standInSize, string palette)
    {
        var node = Kit.Instance(asset, standInSize, palette);
        node.Position = at; node.Rotation = new Vector3(0, yaw, 0);
        AddChild(node);
        return node;
    }

    private Node3D Prop(string asset, Vector3 at, float yaw, Vector3 standInSize, string palette, Vector3? collider = null, Vector3 colliderOffset = default)
    {
        var node = Place(asset, at, yaw, standInSize, palette);
        if (collider is { } c)
        {
            var body = Kit.Collider(c, colliderOffset);
            body.Position = at; body.Rotation = new Vector3(0, yaw, 0);
            AddChild(body);
        }
        return node;
    }

    private static T At<T>(T node, Vector3 position) where T : Node3D { node.Position = position; return node; }
}
