using Flash.Sim.World;
using Godot;

namespace Flash.World;

/// <summary>
/// The detailed districts (Starlight and Eastside, docs/PLAN.md county step 3) close up. Their
/// streets are built once, for real: asphalt with lane lines, raised sidewalks with kerbs (Lou steps
/// up them), crosswalks at the junctions, Sunset's planted median. Near Lou the kit buildings, the
/// street furniture and the parked cars stream in chunk by chunk as batched MultiMeshes (KitBatch),
/// and the chunk's blockout blocks hide; further off the blocks stand in. Placement is fixed by the
/// layout and hashes of the place, so a street looks the same every time you come back.
/// </summary>
public partial class CountyDetail : Node3D
{
    public static CountyDetail? Instance { get; private set; }
    public County County { get; init; } = null!;

    /// <summary>On a district road's asphalt (or within <paramref name="margin"/> m of it): a traffic light must not stand there.</summary>
    public bool OnAsphalt(Vector3 p, float margin = 0.3f) => OnOtherAsphalt(new Vector2(p.X, p.Z), "", -margin);

    /// <summary>Chunks whose nearest point is this close to Lou are detailed; they go again past <see cref="Far"/>.</summary>
    private const float Near = 190, Far = 280;
    private const float Kerb = 0.15f;

    private readonly record struct Item(string Asset, Transform3D Xf);
    /// <summary>A ground decal: cracks, oil, gum, leaves (World.Decals), made when its chunk streams in.</summary>
    private readonly record struct Mark(string Name, Vector3 At, Vector2 Size, float Yaw, float Opacity);
    private readonly Dictionary<(int, int), List<Mark>> _marks = new();

    private void Stain(string name, Vector3 surface, Vector2 size, float yaw, float opacity)
    {
        var key = CellOf(surface);
        if (!_marks.TryGetValue(key, out var list)) _marks[key] = list = new();
        list.Add(new Mark(name, surface - new Vector3(0, 0.15f, 0), size, yaw, opacity));
    }
    private readonly Dictionary<(int, int), List<Item>> _items = new();
    private readonly Dictionary<(int, int), Node3D> _loaded = new();
    private double _checkIn;

    private static readonly string[] Cars = { "car_sedan", "car_taxi", "car_suv", "car_convertible", "van_delivery" };

    public override void _Ready()
    {
        var started = Time.GetTicksMsec();
        var layout = County.Layout!;
        Instance = this;
        Stands.Clear();
        BusStops.Clear();
        Obstacles.Clear();
        foreach (var b in layout.Buildings)
            if (b.Asset is not null && County.InDetail(b.Centre))
                Put(b.Asset, County.ToWorld(b.Centre, (float)b.Base), b.Front);
        foreach (var b in layout.Buildings)
            if (b.Asset is not null && County.InDetail(b.Centre)) Canopy(b);
        var landmarks = Landmarks(layout);
        foreach (var b in landmarks)
        {
            Put(b.Asset!, County.ToWorld(b.Centre, (float)b.Base), b.Front);
            var door = County.ToWorld(b.Centre + b.Front * (b.D / 2 + 1.5));
            _doors.Add(new Vector2(door.X, door.Z));
        }
        BuildStreets(layout);
        foreach (var b in layout.Buildings.Concat(landmarks))
            if (b.Asset is not null && County.InDetail(b.Centre)) Frontage(b);
        // every model merged now, on the title screen, not the first time Lou rides past one
        foreach (var asset in _items.Values.SelectMany(l => l).Select(i => i.Asset).Distinct().ToList()) KitBatch.Parts(asset);
        GD.Print($"county detail: {_items.Values.Sum(l => l.Count)} pieces in {_items.Count} chunks, streets in {Time.GetTicksMsec() - started} ms (models merged, with LODs, in {KitBatch.LodMs:0} ms so far)");
    }

    /// <summary>
    /// The landmarks that are kit buildings here (Rosa's, Benny's: county.jsonc "kit"), as buildings
    /// facing the nearest road along one of their own sides.
    /// </summary>
    private List<Building> Landmarks(CountyLayout layout)
    {
        var list = new List<Building>();
        foreach (var l in layout.Landmarks)
        {
            if (layout.Def.Landmarks.FirstOrDefault(d => d.Id == l.Id)?.Kit is not { } kit || !County.InDetail(l.At)) continue;
            var (road, _) = County.NearestRoad(l.At);
            var to = (road - l.At).Normalized();
            var u = l.Along.Normalized();
            var front = new[] { u.Perp, u.Perp * -1, u, u * -1 }.MaxBy(f => f.Dot(to));
            list.Add(new Building(l.At, Math.Abs(front.Dot(u)) > 0.5 ? u.Perp : u, l.W, l.D, l.H, "", l.Colour, "", l.Base, kit, front));
        }
        return list;
    }

    /// <summary>
    /// Detail streams in cells of the county's chunk size: one MultiMesh per model per cell. (Bigger
    /// cells were fewer MultiMeshes but more draws: a cell that wide reaches into every shadow split.)
    /// </summary>
    private const float Cell = County.ChunkSize;
    private static (int, int) CellOf(Vector3 w) => ((int)Mathf.Floor(w.X / Cell), (int)Mathf.Floor(w.Z / Cell));
    private static IEnumerable<(int, int)> ChunksOf((int, int) cell) { yield return cell; }

    /// <summary>Small street furniture: no shadow (dozens of draws in every shadow pass for a few dark pixels).</summary>
    private static readonly HashSet<string> Small = new() { "trash_can_metal", "fire_hydrant", "newspaper_box", "parking_meter", "bollard", "mailbox", "street_sign", "bike_rack", "sandwich_board", "atm", "bus_bench" };

    /// <summary>The bus stops (shelters and benches) and the way to the road from each: Lou can take a bus from them (MissionDirector).</summary>
    public static readonly List<(Vector3 At, Vector3 ToRoad)> BusStops = new();

    /// <summary>What reaches out over the sidewalk from a building's front (awnings, canopies, marquees), as rectangles: centre, along, out, half sizes.</summary>
    private readonly List<(Vector2 C, Vector2 U, Vector2 F, float HalfW, float HalfD)> _canopies = new();
    private readonly Dictionary<(int, int), List<int>> _canopyGrid = new();

    /// <summary>A building's front overhang (from its model's bounds), for <see cref="UnderCanopy"/>.</summary>
    private void Canopy(Building b)
    {
        if (b.Asset is null || KitBatch.Parts(b.Asset) is not { Length: > 0 } parts) return;
        var reach = -parts[0].Mesh.GetAabb().Position.Z - (float)b.D / 2;   // (the model faces -Z)
        if (reach < 0.8f) return;
        var f = (b.Front == default ? new Vec2(0, -1) : b.Front).Normalized();
        var fw = new Vector2((float)f.X, (float)f.Z);
        var uw = new Vector2(-fw.Y, fw.X);
        var turned = Math.Abs(f.Dot(b.Along.Normalized())) > 0.5;
        var half = (float)(turned ? b.W : b.D) / 2;
        var width = (float)(turned ? b.D : b.W);
        var c3 = County.ToWorld(b.Centre);
        var c = new Vector2(c3.X, c3.Z) + fw * (half + reach / 2);
        _canopies.Add((c, uw, fw, width / 2 + 0.4f, reach / 2 + 0.4f));
        for (var dx = -1; dx <= 1; dx++)
            for (var dz = -1; dz <= 1; dz++)
            {
                var key = ((int)Mathf.Floor(c.X / 16) + dx, (int)Mathf.Floor(c.Y / 16) + dz);
                if (!_canopyGrid.TryGetValue(key, out var list)) _canopyGrid[key] = list = new();
                list.Add(_canopies.Count - 1);
            }
    }

    /// <summary>Under a building's awning or canopy: no lamp, tree or shelter grows through it there.</summary>
    private bool UnderCanopy(Vector3 p)
    {
        var q = new Vector2(p.X, p.Z);
        if (!_canopyGrid.TryGetValue(((int)Mathf.Floor(q.X / 16), (int)Mathf.Floor(q.Y / 16)), out var list)) return false;
        foreach (var i in list)
        {
            var (c, u, f, hw, hd) = _canopies[i];
            var d = q - c;
            if (Mathf.Abs(d.Dot(u)) < hw && Mathf.Abs(d.Dot(f)) < hd) return true;
        }
        return false;
    }

    /// <summary>Where someone may stand and wait (a bus stop, a cart, a kiosk) and which way they face; the crowd fills some.</summary>
    public static readonly List<(Vector3 At, float Yaw)> Stands = new();

    /// <summary>Spots in front of a thing people wait at: <paramref name="n"/> along it, <paramref name="out_"/> m toward <paramref name="face"/>.</summary>
    private static void AddStands(Vector3 at, Vec2 face, int n, float out_, float spacing)
    {
        var f = new Vector3((float)face.X, 0, (float)face.Z).Normalized();
        var along = new Vector3(-f.Z, 0, f.X);
        // they face the thing (a cart) or, at a stop, the road the bus comes along
        var yaw = Mathf.Atan2(f.X, f.Z);
        for (var i = 0; i < n; i++) Stands.Add((at + f * out_ + along * ((i - (n - 1) / 2f) * spacing), yaw));
    }

    /// <summary>In front of the story's shopfronts (Rosa's, Benny's): no street tree or lamp there, the door stays in view.</summary>
    private readonly List<Vector2> _doors = new();

    /// <summary>Where the sidewalk's trees, lamps, bins and hydrants stand (the shops' things keep clear of them).</summary>
    private readonly Dictionary<(int, int), List<Vector2>> _taken = new();

    private void Put(string asset, Vector3 at, Vec2 front)
    {
        var f = front == default ? new Vec2(0, -1) : front;
        var basis = new Basis(Vector3.Up, Mathf.Atan2(-(float)f.X, -(float)f.Z));
        var key = CellOf(at);
        if (!_items.TryGetValue(key, out var list)) _items[key] = list = new();
        list.Add(new Item(asset, new Transform3D(basis, at)));
        if (!asset.StartsWith("bldg_") && !Flat.Contains(asset))
        {
            var t = ((int)Mathf.Floor(at.X / 8), (int)Mathf.Floor(at.Z / 8));
            if (!_taken.TryGetValue(t, out var spots)) _taken[t] = spots = new();
            spots.Add(new Vector2(at.X, at.Z));
        }
        // what people walk round (and Lou bumps into): its footprint
        if (Footprint(asset) is { } fp)
        {
            var t = ((int)Mathf.Floor(at.X / 8), (int)Mathf.Floor(at.Z / 8));
            if (!Obstacles.TryGetValue(t, out var obs)) Obstacles[t] = obs = new();
            obs.Add((new Vector2(at.X, at.Z), Mathf.Max(fp.X, fp.Y) / 2));
        }
    }

    /// <summary>Flat things (on the ground: nobody walks round them).</summary>
    private static readonly HashSet<string> Flat = new() { "manhole_cover", "storm_drain", "tree_grate" };

    /// <summary>The sidewalk things people walk round, by 8 m cell: where and how far they reach.</summary>
    public static readonly Dictionary<(int, int), List<(Vector2 At, float Radius)>> Obstacles = new();

    /// <summary>A model's solid footprint at the ground (width along its face, depth), or null for flat or overhead things and buildings.</summary>
    private static Vector2? Footprint(string asset) => asset switch
    {
        _ when asset.StartsWith("bldg_") || asset.StartsWith("house_") || asset.StartsWith("tower_") || asset.StartsWith("billboard_") => null,
        "manhole_cover" or "storm_drain" or "tree_grate" or "lamp_banner" or "cafe_umbrella" or "string_lights_8m" or "bougainvillea_wall" => null,
        "lamp_ornate" or "streetlight_cobra" => new Vector2(0.45f, 0.45f),
        "parking_meter" or "bollard" or "street_sign" or "parking_sign" => new Vector2(0.25f, 0.25f),
        "fire_hydrant" or "patio_heater" => new Vector2(0.45f, 0.45f),
        "trash_can_metal" or "newspaper_box" or "mailbox" or "sandwich_board" or "atm" => new Vector2(0.65f, 0.6f),
        _ when asset.StartsWith("palm_") || asset == "jacaranda" => new Vector2(0.6f, 0.6f),
        "potted_palm" or "planter_topiary" or "planter_bird_of_paradise" or "star_map_stand" => new Vector2(0.8f, 0.8f),
        "bench_slats" => new Vector2(1.9f, 0.7f),
        "bus_bench" => new Vector2(2.4f, 0.7f),
        "bus_stop_shelter" => new Vector2(4.0f, 1.5f),
        "cafe_set" => new Vector2(1.5f, 1.5f),
        "planter_flowers" => new Vector2(1.4f, 0.6f),
        "bike_rack" => new Vector2(2.0f, 0.6f),
        "scooter_parked" => new Vector2(0.6f, 1.6f),
        "curb_bins" => new Vector2(2.0f, 0.7f),
        "newsstand_kiosk" => new Vector2(2.4f, 1.6f),
        "flower_stand" => new Vector2(2.2f, 1.2f),
        "hotdog_cart" => new Vector2(1.8f, 1.0f),
        "fruit_cart" => new Vector2(2.6f, 1.4f),
        "velvet_rope_pair" => new Vector2(1.5f, 0.3f),
        "car_sedan" or "car_taxi" or "car_convertible" => new Vector2(1.9f, 4.6f),
        "car_suv" => new Vector2(2.0f, 4.9f),
        "van_delivery" => new Vector2(2.1f, 5.6f),
        "truck_tacos" => new Vector2(2.3f, 6.9f),
        _ => new Vector2(0.6f, 0.6f),
    };

    /// <summary>The sidewalk things near a point (for the crowd to walk round).</summary>
    public static IEnumerable<(Vector2 At, float Radius)> ObstaclesNear(Vector2 p)
    {
        var cx = (int)Mathf.Floor(p.X / 8); var cz = (int)Mathf.Floor(p.Y / 8);
        for (var dx = -1; dx <= 1; dx++)
            for (var dz = -1; dz <= 1; dz++)
                if (Obstacles.TryGetValue((cx + dx, cz + dz), out var list))
                    foreach (var o in list) yield return o;
    }

    private bool Taken(Vector2 p, float clear)
    {
        for (var dx = -1; dx <= 1; dx++)
            for (var dz = -1; dz <= 1; dz++)
                if (_taken.TryGetValue(((int)Mathf.Floor(p.X / 8) + dx, (int)Mathf.Floor(p.Y / 8) + dz), out var spots))
                    foreach (var q in spots)
                        if (q.DistanceTo(p) < clear) return true;
        return false;
    }

    /// <summary>
    /// What stands on the sidewalk in front of each kind of shop, as on the Boulevard: (model, metres
    /// along the facade, metres out from it, quarter turns from facing the street, height). A random
    /// half of the extras (the second column) per building, so a row of cafes is not a pattern.
    /// </summary>
    private static readonly Dictionary<string, ((string Model, float X, float Z, int Turn, float Y)[] Always, (string Model, float X, float Z, int Turn, float Y)[] Maybe)> Fronts = new()
    {
        ["bldg_cafe_8m"] = (new[] { ("cafe_set", -2.2f, 1.8f, 0, 0f), ("cafe_umbrella", -2.2f, 1.8f, 0, 0f), ("cafe_set", 1.5f, 1.9f, 1, 0f), ("cafe_umbrella", 1.5f, 1.9f, 0, 0f) },
            new[] { ("sandwich_board", 3.4f, 2.7f, 0, 0f), ("string_lights_8m", 0f, 1.3f, 0, 3.15f), ("patio_heater", -3.6f, 0.6f, 0, 0f) }),
        ["bldg_diner_12m"] = (new[] { ("bench_slats", -3.4f, 1.3f, 0, 0f) },
            new[] { ("newspaper_box", 4f, 1.1f, 0, 0f), ("planter_flowers", 1f, 0.55f, 0, 0f), ("sandwich_board", -0.8f, 2.6f, 0, 0f) }),
        ["bldg_boutique_12m"] = (new[] { ("planter_topiary", -1.7f, 0.7f, 0, 0f), ("planter_topiary", 1.7f, 0.7f, 0, 0f) },
            new[] { ("bougainvillea_wall", -4.3f, 0.3f, 0, 0f), ("planter_bird_of_paradise", 4.3f, 0.75f, 0, 0f) }),
        ["bldg_records_8m"] = (new[] { ("bike_rack", -1.6f, 2.4f, 0, 0f) },
            new[] { ("scooter_parked", 1.6f, 2.5f, 1, 0f), ("sandwich_board", 3f, 1.3f, 0, 0f), ("planter_flowers", -3f, 0.55f, 0, 0f) }),
        ["bldg_corner_12m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("newsstand_kiosk", 2.6f, 2.3f, 0, 0f), ("flower_stand", -2.4f, 2.2f, 0, 0f), ("atm", -4.6f, 0.35f, 0, 0f), ("hotdog_cart", 0.4f, 2.6f, 1, 0f) }),
        ["bldg_hotel_16m"] = (new[] { ("potted_palm", -2.4f, 0.7f, 0, 0f), ("potted_palm", 2.4f, 0.7f, 0, 0f) },
            new[] { ("velvet_rope_pair", 0f, 1.7f, 0, 0f), ("bollard", -5f, 2.6f, 0, 0f), ("bollard", 5f, 2.6f, 0, 0f) }),
        ["bldg_apartments_16m"] = (new[] { ("planter_flowers", -4f, 0.55f, 0, 0f) },
            new[] { ("planter_flowers", 4f, 0.55f, 0, 0f), ("mailbox", 6.2f, 2.4f, 0, 0f), ("bench_slats", 0f, 2.4f, 0, 0f) }),
        ["bldg_laundromat_12m"] = (new[] { ("bench_slats", -3.4f, 1.4f, 0, 0f) },
            new[] { ("planter_flowers", 4.7f, 0.55f, 0, 0f), ("newspaper_box", -5.2f, 2.4f, 0, 0f) }),
        ["bldg_pawnshop_12m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("sandwich_board", 2.6f, 1.5f, 0, 0f), ("bollard", -5.4f, 2.6f, 0, 0f) }),
        // the beach towns
        ["bldg_surfshop_8m"] = (new[] { ("bike_rack", 2.2f, 2.2f, 0, 0f) },
            new[] { ("sandwich_board", -2.6f, 1.6f, 0, 0f), ("scooter_parked", -1f, 2.5f, 1, 0f) }),
        // (the taco stand's patio, the cottage's yard and the motel's walk are inside their models)
        ["bldg_tacos_8m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("sandwich_board", 3.4f, 1.2f, 0, 0f), ("trash_can_metal", -3.6f, 1.6f, 0, 0f) }),
        ["bldg_icecream_8m"] = (new[] { ("bench_slats", -2.4f, 1.3f, 0, 0f) },
            new[] { ("cafe_set", 2f, 1.9f, 0, 0f), ("cafe_umbrella", 2f, 1.9f, 0, 0f), ("planter_flowers", -3.6f, 0.55f, 0, 0f) }),
        ["bldg_beachhouse_10m"] = (new[] { ("mailbox", -3.4f, 0.7f, 0, 0f) },
            new[] { ("bike_rack", 3f, 1.2f, 0, 0f) }),
        ["bldg_motel_16m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("newspaper_box", 4.6f, 1.4f, 0, 0f), ("bench_slats", -1.4f, 1.2f, 0, 0f) }),
        // Mid City
        ["bldg_deco_16m"] = (new[] { ("planter_flowers", -5f, 0.55f, 0, 0f) },
            new[] { ("newspaper_box", 6.4f, 2.2f, 0, 0f), ("bollard", -7f, 2.6f, 0, 0f), ("planter_flowers", 5f, 0.55f, 0, 0f) }),
        // (the loft has its own sandwich board, planters and a bench under the cafe window)
        ["bldg_loft_16m"] = (new[] { ("bike_rack", 4.2f, 2.3f, 0, 0f) },
            new[] { ("scooter_parked", -6.6f, 2.5f, 1, 0f), ("newspaper_box", 7.4f, 2.2f, 0, 0f) }),
        ["bldg_office_20m"] = (new[] { ("potted_palm", -3f, 0.7f, 0, 0f), ("potted_palm", 3f, 0.7f, 0, 0f) },
            new[] { ("bench_slats", -7f, 1.6f, 0, 0f), ("bollard", -1.5f, 2.6f, 0, 0f), ("bollard", 1.5f, 2.6f, 0, 0f), ("newspaper_box", 8f, 2.2f, 0, 0f) }),
        ["bldg_market_12m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("flower_stand", -4.6f, 2.2f, 0, 0f), ("sandwich_board", 3.8f, 2.4f, 0, 0f) }),
        // Downtown's towers (their lobbies, planters and canopies are in the models)
        ["tower_glass_24m"] = (Array.Empty<(string, float, float, int, float)>(),
            new[] { ("newspaper_box", 10.6f, 1.8f, 0, 0f), ("bollard", -6f, 2.4f, 0, 0f), ("bollard", 6f, 2.4f, 0, 0f) }),
        ["tower_deco_24m"] = (new[] { ("potted_palm", -3.8f, 0.6f, 0, 0f), ("potted_palm", 3.8f, 0.6f, 0, 0f) },
            new[] { ("newsstand_kiosk", -10.4f, 2.4f, 0, 0f), ("hotdog_cart", 10.4f, 2.6f, 1, 0f) }),
        ["tower_hotel_24m"] = (new[] { ("velvet_rope_pair", -2.6f, 1.2f, 0, 0f), ("velvet_rope_pair", 2.6f, 1.2f, 0, 0f) },
            Array.Empty<(string, float, float, int, float)>()),
        // houses: a mailbox by the sidewalk at the path, now and then a car in the drive (in the side yard
        // or the ranch's carport, nose to the house), pots by the porch
        ["house_bungalow_12m"] = (new[] { ("mailbox", -0.9f, 4.5f, 0, 0f) },
            new[] { ("curb_bins", -4.2f, 4.6f, 0, 0f), ("car_sedan", 7.5f, 0.6f, 2, 0f), ("potted_palm", -3.4f, 0.4f, 0, 0f) }),
        ["house_spanish_12m"] = (new[] { ("mailbox", 2.2f, 4.5f, 0, 0f) },
            new[] { ("curb_bins", -4.2f, 4.6f, 0, 0f), ("car_convertible", -7.6f, 0.6f, 2, 0f), ("planter_bird_of_paradise", 3.2f, 0.5f, 0, 0f) }),
        ["house_ranch_16m"] = (new[] { ("mailbox", -0.4f, 4.5f, 0, 0f) },
            new[] { ("curb_bins", -4.2f, 4.6f, 0, 0f), ("car_suv", 5.3f, -3.8f, 2, 0f), ("potted_palm", -5f, 0.5f, 0, 0f) }),
        ["house_twostory_12m"] = (new[] { ("mailbox", 1f, 4.5f, 0, 0f) },
            new[] { ("curb_bins", -4.2f, 4.6f, 0, 0f), ("car_suv", 7.4f, 0.6f, 2, 0f), ("bench_slats", -3.6f, 0.5f, 0, 0f) }),
        ["bldg_cinema_24m"] = (new[] { ("velvet_rope_pair", -3f, 2f, 0, 0f), ("velvet_rope_pair", 3f, 2f, 0, 0f) },
            new[] { ("star_map_stand", 7f, 2.6f, 0, 0f), ("hotdog_cart", -8f, 2.6f, 1, 0f) }),
    };

    /// <summary>The shop's things on the sidewalk in front of it (<see cref="Fronts"/>), where there is sidewalk and room.</summary>
    private void Frontage(Building b)
    {
        if (b.Asset is null || !Fronts.TryGetValue(b.Asset, out var recipe)) return;
        var f = (b.Front == default ? new Vec2(0, -1) : b.Front).Normalized();
        var u = b.Along.Normalized();
        // the facade: half the depth out from the middle (a corner piece turned to the cross street: half the width)
        var turned = Math.Abs(f.Dot(u)) > 0.5;
        var half = turned ? b.W / 2 : b.D / 2;
        var extent = turned ? b.D : b.W;
        var along = new Vec2(-f.Z, f.X);
        var seed = (long)(b.Centre.X * 13) ^ (long)(b.Centre.Z * 7);
        var n = 0;
        // facing an avenue or the boulevard: now and then a billboard on the roof, a fruit cart by the kerb
        var probe = County.ToWorld(b.Centre + f * (half + 4));
        if (KindNear(new Vector2(probe.X, probe.Z), 8) is RoadKind.Avenue or RoadKind.Boulevard)
        {
            var bill = Rand(seed, 3, 61);
            if (bill < 0.24 && b.H is > 5 and < 15 && extent >= 8)
            {
                var name = bill < 0.08 ? "billboard_rooftop_8m" : bill < 0.16 ? "billboard_rooftop_8m_b" : "billboard_rooftop_8m_c";
                Put(name, County.ToWorld(b.Centre + f * (half - 3.5), (float)(b.Base + b.H) - 0.9f), f);
            }
            if (Rand(seed, 4, 62) < 0.18)
            {
                var cart = County.ToWorld(b.Centre + f * (half + 2.4) + along * (Rand(seed, 5, 63) - 0.5) * extent * 0.6, (float)b.Base + Kerb);
                if (!OnOtherAsphalt(new Vector2(cart.X, cart.Z), "", -0.5f) && !Taken(new Vector2(cart.X, cart.Z), 1.6f))
                {
                    Put("fruit_cart", cart, f);
                    AddStands(cart, f, 2, 1.2f, 0.9f);
                }
            }
        }
        foreach (var (spot, maybe) in recipe.Always.Select(r => (r, false)).Concat(recipe.Maybe.Select(r => (r, true))))
        {
            n++;
            if (maybe && Rand(seed, n, 31) < 0.5) continue;
            // (up to a side yard's width past the walls: a house's car in its drive)
            if (Math.Abs(spot.X) > extent / 2 + 2.4) continue;
            var p = b.Centre + f * (half + spot.Z) + along * spot.X;
            var w = County.ToWorld(p, (float)b.Base + Kerb + spot.Y);
            var flat = new Vector2(w.X, w.Z);
            // on the sidewalk (clear of every road by half a metre), not on a tree, a lamp or a bin
            var car = spot.Model.StartsWith("car_");
            if (OnOtherAsphalt(flat, "", -0.5f) || Taken(flat, car ? 3.2f : 1.1f)) continue;
            var face = spot.Turn switch { 1 => along, 2 => f * -1, 3 => along * -1, _ => f };
            Put(spot.Model, w, face);
            // customers at the carts and kiosks: in front, facing them
            if (spot.Model is "hotdog_cart" or "newsstand_kiosk" or "flower_stand" or "fruit_cart") AddStands(w, face, 2, 1.3f, 0.9f);
        }
    }

    // ---------------------------------------------------------------- streaming

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("detail stream");
        var lou = Flash.Player.Player.Instance;
        if (lou is null) return;
        _checkIn -= delta;
        if (_checkIn <= 0)
        {
            _checkIn = 0.25;
            var at = County.Focus ?? lou.GlobalPosition;
            foreach (var key in _loaded.Keys.Where(k => Distance(k, at) > Far).ToList())
            {
                _loaded[key].QueueFree();
                _loaded.Remove(key);
                foreach (var chunk in ChunksOf(key)) County.SetDetailShown(chunk, false);
            }
            // the nearest wanted chunk first, one a frame (a chunk is a few dozen MultiMeshes)
            _pending = _items.Keys.Where(k => !_loaded.ContainsKey(k) && Distance(k, at) < Near).OrderBy(k => Distance(k, at)).ToList();
        }
        if (_pending.Count > 0)
        {
            var key = _pending[0];
            _pending.RemoveAt(0);
            if (!_loaded.ContainsKey(key)) Load(key);
        }
    }

    private List<(int, int)> _pending = new();

    /// <summary>From a point to the nearest point of a cell, on the ground.</summary>
    private static float Distance((int, int) key, Vector3 at)
    {
        var s = Cell;
        var x = Mathf.Clamp(at.X, key.Item1 * s, (key.Item1 + 1) * s);
        var z = Mathf.Clamp(at.Z, key.Item2 * s, (key.Item2 + 1) * s);
        return new Vector2(at.X - x, at.Z - z).Length();
    }

    /// <summary>Loads everything at once (harness captures).</summary>
    public void LoadAllNear(Vector3 at)
    {
        foreach (var key in _items.Keys.Where(k => !_loaded.ContainsKey(k) && Distance(k, at) < Near)) Load(key);
    }

    /// <summary>
    /// A chunk's pieces are batched in squares this wide (one MultiMesh per model per square). The
    /// renderer culls, picks a mesh LOD and fills the shadow splits per MultiMesh, so a batch as wide
    /// as the chunk drew a whole 256 m of buildings, three times, for a view a hundred metres across
    /// (Eastside: 47 million triangles a frame; 1.4 million in 64 m squares). Smaller squares cut a
    /// little more in play but multiply the draws of a wide shot (32 m: 3,700 over Starlight).
    /// </summary>
    public static float Batch { get; set; } = 64;

    /// <summary>
    /// From this far (camera to a batch's centre) a batch draws its models' far versions (KitBatch):
    /// never in the street camera's view, which ends nearer; through the viewfinder down a street
    /// and in a cutscene's wide shot, where a building is a few pixels, a few surfaces instead of thirty.
    /// </summary>
    public static float FarFrom { get; set; } = 150;

    private void Load((int, int) key)
    {
        using var timer = Flash.App.Perf.Time("detail cell");
        var node = new Node3D { Name = $"Cell_{key.Item1}_{key.Item2}" };
        AddChild(node);
        var batch = Batch;
        foreach (var square in _items[key].GroupBy(i => ((int)Mathf.Floor(i.Xf.Origin.X / batch), (int)Mathf.Floor(i.Xf.Origin.Z / batch))))
        {
            var o = new Vector3(square.Key.Item1 * batch, 0, square.Key.Item2 * batch);
            var holder = new Node3D { Name = $"Batch_{square.Key.Item1}_{square.Key.Item2}", Position = o };
            node.AddChild(holder);
            foreach (var group in square.GroupBy(i => i.Asset))
            {
                var parts = KitBatch.Parts(group.Key);
                if (parts is null) continue;
                var xfs = group.Select(i => new Transform3D(i.Xf.Basis, i.Xf.Origin - o)).ToList();
                // only the buildings open in the see-through hole; cars, props and trees stay whole
                var building = KitBatch.Cuts(group.Key);
                foreach (var part in parts)
                {
                    var inst = KitBatch.Add(holder, group.Key, part, xfs, shadows: !Small.Contains(group.Key), County.Layer, FarFrom);
                    if (building) inst.SetMeta(Flash.Look.Cutaway.Meta, true);   // (the rest are uncut materials: KitBatch)
                }
            }
        }
        // the props' collision (Lou bumps into lamps, trees, benches and parked cars instead of riding through)
        var body = new StaticBody3D { Name = "Props", CollisionLayer = 1, CollisionMask = 0 };
        foreach (var item in _items[key])
        {
            if (Footprint(item.Asset) is not { } fp) continue;
            var round = fp.X < 0.7f && Mathf.IsEqualApprox(fp.X, fp.Y);
            Shape3D shape = round ? new CylinderShape3D { Radius = fp.X / 2, Height = 2.4f } : new BoxShape3D { Size = new Vector3(fp.X, 1.3f, fp.Y) };
            body.AddChild(new CollisionShape3D { Shape = shape, Transform = new Transform3D(item.Xf.Basis, item.Xf.Origin + Vector3.Up * (round ? 1.2f : 0.65f)) });
        }
        if (body.GetChildCount() > 0) node.AddChild(body); else body.Free();
        if (_marks.TryGetValue(key, out var marks))
        {
            var decals = new Node3D { Name = "Decals" };
            node.AddChild(decals);
            foreach (var m in marks) Decals.Ground(decals, m.Name, m.At, m.Size, m.Yaw, m.Opacity, County.Layer, fadeFrom: 90);
        }
        _loaded[key] = node;
        foreach (var chunk in ChunksOf(key)) County.SetDetailShown(chunk, true);
    }

    // ---------------------------------------------------------------- streets

    private static Color C(string html) => Color.FromHtml(html);
    /// <summary>A chunk's triangles of one street material (built as arrays: a SurfaceTool call per vertex was most of the boot).</summary>
    private sealed class Strip
    {
        public readonly List<Vector3> V = new(), N = new();
        public readonly List<Vector2> UV = new();
    }

    private readonly Dictionary<((int, int) Key, string Material), Strip> _strips = new();
    private readonly Dictionary<string, Material> _materials = new();

    private void Tri(string material, Vector3 a, Vector3 b, Vector3 c, Vector3 normal, List<Vector3>? collide = null)
    {
        // a face lying flat faces the sky, whichever way round its corners came (the crosswalks' bars
        // came the other way: culled from above, they never showed)
        var n = (b - a).Cross(c - a);
        if (n.Y > 0 && n.Y > 0.5f * n.Length()) (b, c) = (c, b);
        var key = (CellOf((a + b + c) / 3), material);
        if (!_strips.TryGetValue(key, out var st)) _strips[key] = st = new Strip();
        st.V.Add(a); st.V.Add(b); st.V.Add(c);
        st.N.Add(normal); st.N.Add(normal); st.N.Add(normal);
        st.UV.Add(new Vector2(a.X, a.Z) / 4); st.UV.Add(new Vector2(b.X, b.Z) / 4); st.UV.Add(new Vector2(c.X, c.Z) / 4);
        if (collide is not null) { collide.Add(a); collide.Add(b); collide.Add(c); }
    }

    private void Quad(string material, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, List<Vector3>? collide = null)
    {
        Tri(material, a, b, c, normal, collide);
        Tri(material, a, c, d, normal, collide);
    }

    /// <summary>A run of a road inside a detailed district, at grade.</summary>
    private readonly record struct Run(Road Road, List<int> Idx);

    private List<Run> DetailRuns(CountyLayout layout)
    {
        var runs = new List<Run>();
        foreach (var road in layout.Roads.Where(r => r.Kind is not (RoadKind.Freeway or RoadKind.Channel)))
        {
            var cur = new List<int>();
            for (var i = 0; i < road.Points.Count; i++)
            {
                var p = road.Points[i];
                var ok = County.InDetail(p) && road.HeightAt(i) - layout.Terrain.Height(p) < 1.5;
                if (ok) cur.Add(i);
                else { if (cur.Count > 0) { cur.Add(i); if (cur.Count > 1) runs.Add(new Run(road, cur)); } cur = new List<int>(); if (i + 1 < road.Points.Count && County.InDetail(road.Points[i + 1])) cur.Add(i); }
            }
            if (cur.Count > 1) runs.Add(new Run(road, cur));
        }
        return runs;
    }

    /// <summary>Offsets of a polyline at a distance either side (mitred), at the given heights.</summary>
    private static (Vector3[] Left, Vector3[] Right) Offsets(IReadOnlyList<Vector2> p, IReadOnlyList<float> y, float d)
    {
        var n = p.Count;
        var l = new Vector3[n]; var r = new Vector3[n];
        for (var i = 0; i < n; i++)
        {
            var din = (p[i] - p[Math.Max(0, i - 1)]).Normalized(); var dout = (p[Math.Min(n - 1, i + 1)] - p[i]).Normalized();
            if (din == Vector2.Zero) din = dout;
            if (dout == Vector2.Zero) dout = din;
            var t = (din + dout).Normalized();
            if (t == Vector2.Zero) t = dout;
            var normal = new Vector2(-t.Y, t.X);
            var m = d / Mathf.Max(0.45f, t.Dot(dout));
            var a = p[i] + normal * m; var b = p[i] - normal * m;
            l[i] = new Vector3(a.X, y[i], a.Y); r[i] = new Vector3(b.X, y[i], b.Y);
        }
        return (l, r);
    }

    internal static readonly Dictionary<RoadKind, float> SidewalkWidth = new() { [RoadKind.Lane] = 1.5f, [RoadKind.Street] = 3f, [RoadKind.Avenue] = 4f, [RoadKind.Boulevard] = 6f };

    private void BuildStreets(CountyLayout layout)
    {
        _materials["asphalt"] = Surfaces.Plain("asphalt", C("#5f5853"));
        _materials["sidewalk"] = Surfaces.Plain("concrete", C("#d8ccb4"));
        _materials["kerb"] = Surfaces.Plain("concrete", C("#bdb3a2"));
        _materials["kerb_red"] = Surfaces.Plain("paint", C("#c4473d"));
        _materials["paint"] = Surfaces.Plain("paint", C("#f2efe6"));
        _materials["paint_yellow"] = Surfaces.Plain("paint", C("#e9c24e"));
        _materials["median"] = Surfaces.Plain("soil", C("#6f5a45"));
        _materials["median_grass"] = Surfaces.Plain("soil", C("#6f9a48"));   // an avenue's median: lawn under its palms
        var collide = new List<Vector3>();
        var sw = System.Diagnostics.Stopwatch.StartNew();
        double tRuns, tSide = 0, tWear = 0, tFurn = 0, tLines = 0;
        var runs = DetailRuns(layout);
        IndexAsphalt(layout, runs);
        tRuns = sw.Elapsed.TotalMilliseconds;
        foreach (var run in runs)
        {
            var road = run.Road;
            var pts = run.Idx.Select(i => new Vector2((float)(road.Points[i].X - layout.Def.Origin.X), (float)(road.Points[i].Z - layout.Def.Origin.Z))).ToList();
            var ys = run.Idx.Select(i => (float)road.HeightAt(i)).ToList();
            var half = (float)road.Width / 2;
            var walk = SidewalkWidth.GetValueOrDefault(road.Kind, 2.5f);
            var (rl, rr) = Offsets(pts, ys.Select(v => v + 0.02f).ToList(), half);
            var (kl, kr) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), half);
            var (ol, or) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), half + walk);
            for (var i = 0; i < pts.Count - 1; i++)
                Quad("asphalt", rl[i], rr[i], rr[i + 1], rl[i + 1], Vector3.Up);
            var t0 = sw.Elapsed.TotalMilliseconds;
            Sidewalk(road, pts, rl, kl, ol, collide);
            Sidewalk(road, pts, rr, kr, or, collide);
            var t1 = sw.Elapsed.TotalMilliseconds;
            RoadWear(road, pts, ys, half);
            var t2 = sw.Elapsed.TotalMilliseconds;
            // a planted median down a boulevard and down an avenue wide enough (the lanes leave it the middle)
            if (road.Kind == RoadKind.Boulevard || road.Kind == RoadKind.Avenue && road.Width >= 24) Median(road, run, pts, ys, collide);
            if (road.Kind is RoadKind.Street or RoadKind.Avenue) Lines(road, pts, ys, half);
            var t3 = sw.Elapsed.TotalMilliseconds;
            Furniture(layout, road, run, pts, ys, half, walk);
            tSide += t1 - t0; tWear += t2 - t1; tLines += t3 - t2; tFurn += sw.Elapsed.TotalMilliseconds - t3;
        }
        var tc = sw.Elapsed.TotalMilliseconds;
        Crosswalks(layout, runs);
        var tCross = sw.Elapsed.TotalMilliseconds - tc;
        foreach (var lot in layout.Areas.Where(a => a.Kind == "parking" && County.InDetail(a.Polygon[0]))) ParkingLot(layout, lot);
        foreach (var ((key, material), st) in _strips)
        {
            var arr = new Godot.Collections.Array();
            arr.Resize((int)Mesh.ArrayType.Max);
            arr[(int)Mesh.ArrayType.Vertex] = st.V.ToArray();
            arr[(int)Mesh.ArrayType.Normal] = st.N.ToArray();
            arr[(int)Mesh.ArrayType.TexUV] = st.UV.ToArray();
            var mesh = new ArrayMesh();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arr);
            AddChild(new MeshInstance3D
            {
                Name = $"Street_{material}_{key.Item1}_{key.Item2}", Mesh = mesh, MaterialOverride = _materials[material],
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, VisibilityRangeEnd = 900, Layers = County.Layer,
            });
        }
        _strips.Clear();
        var tm = sw.Elapsed.TotalMilliseconds;
        var byChunk = new Dictionary<(int, int), List<Vector3>>();
        for (var i = 0; i + 2 < collide.Count; i += 3)
        {
            var key = County.KeyOf(collide[i]);
            if (!byChunk.TryGetValue(key, out var tris)) byChunk[key] = tris = new();
            tris.Add(collide[i]); tris.Add(collide[i + 1]); tris.Add(collide[i + 2]);
        }
        foreach (var (key, tris) in byChunk) County.AddSurfaces(key, tris);
        GD.Print($"county detail streets: runs {tRuns:0} ms, sidewalks {tSide:0}, wear {tWear:0}, lines {tLines:0}, furniture {tFurn:0}, crosswalks {tCross:0}, meshes {tm - tCross - tc:0}, collision {sw.Elapsed.TotalMilliseconds - tm:0}");
    }

    /// <summary>The at-grade roads of the districts, as segments (world x, z), for <see cref="OnOtherAsphalt"/>.</summary>
    private readonly List<(Vector2 A, Vector2 B, float Half, string Id, RoadKind Kind, float Walk)> _asphalt = new();
    private readonly Dictionary<(int, int), List<int>> _asphaltGrid = new();
    private const float AsphaltCell = 32;

    private void IndexAsphalt(CountyLayout layout, List<Run> runs)
    {
        var o = layout.Def.Origin;
        foreach (var run in runs)
            for (var k = 0; k + 1 < run.Idx.Count; k++)
            {
                var a = run.Road.Points[run.Idx[k]]; var b = run.Road.Points[run.Idx[k + 1]];
                var seg = (new Vector2((float)(a.X - o.X), (float)(a.Z - o.Z)), new Vector2((float)(b.X - o.X), (float)(b.Z - o.Z)), (float)run.Road.Width / 2, run.Road.Id, run.Road.Kind,
                    SidewalkWidth.GetValueOrDefault(run.Road.Kind, 2.5f));
                _asphalt.Add(seg);
                var pad = seg.Item3 + seg.Item6 + 4;
                for (var x = (int)Mathf.Floor((Mathf.Min(seg.Item1.X, seg.Item2.X) - pad) / AsphaltCell); x <= (int)Mathf.Floor((Mathf.Max(seg.Item1.X, seg.Item2.X) + pad) / AsphaltCell); x++)
                for (var z = (int)Mathf.Floor((Mathf.Min(seg.Item1.Y, seg.Item2.Y) - pad) / AsphaltCell); z <= (int)Mathf.Floor((Mathf.Max(seg.Item1.Y, seg.Item2.Y) + pad) / AsphaltCell); z++)
                {
                    if (!_asphaltGrid.TryGetValue((x, z), out var list)) _asphaltGrid[(x, z)] = list = new();
                    list.Add(_asphalt.Count - 1);
                }
            }
    }

    /// <summary>The kind of the district road nearest a point, within <paramref name="within"/> m of its edge, or null.</summary>
    private RoadKind? KindNear(Vector2 p, float within)
    {
        if (!_asphaltGrid.TryGetValue(((int)Mathf.Floor(p.X / AsphaltCell), (int)Mathf.Floor(p.Y / AsphaltCell)), out var list)) return null;
        RoadKind? best = null;
        var bestD = float.MaxValue;
        foreach (var k in list)
        {
            var (a, b, half, _, kind, _) = _asphalt[k];
            var ab = b - a;
            var t = ab.LengthSquared() < 1e-6f ? 0 : Mathf.Clamp((p - a).Dot(ab) / ab.LengthSquared(), 0, 1);
            var d = p.DistanceTo(a + ab * t) - half;
            if (d < within && d < bestD) { bestD = d; best = kind; }
        }
        return best;
    }

    /// <summary>
    /// On another road's sidewalk that wins the corner (the wider kind, or the same kind and the
    /// first by name): where two sidewalks overlap at a junction only one is drawn, or the two (and
    /// a red kerb strip) flickered against each other.
    /// </summary>
    private bool OnOwnedSidewalk(Vector2 p, Road self, float margin = 0.05f)
    {
        if (!_asphaltGrid.TryGetValue(((int)Mathf.Floor(p.X / AsphaltCell), (int)Mathf.Floor(p.Y / AsphaltCell)), out var list)) return false;
        foreach (var k in list)
        {
            var (a, b, half, id, kind, walk) = _asphalt[k];
            if (id == self.Id) continue;
            var wins = kind > self.Kind || kind == self.Kind && string.CompareOrdinal(id, self.Id) < 0;
            if (!wins) continue;
            var ab = b - a;
            var t = ab.LengthSquared() < 1e-6f ? 0 : Mathf.Clamp((p - a).Dot(ab) / ab.LengthSquared(), 0, 1);
            if (p.DistanceTo(a + ab * t) < half + walk + margin) return true;
        }
        return false;
    }

    /// <summary>Within <paramref name="reach"/> m of another road's sidewalk edge (a junction is near: finer pieces).</summary>
    private bool NearJunction(Vector2 p, string self, float reach)
    {
        if (!_asphaltGrid.TryGetValue(((int)Mathf.Floor(p.X / AsphaltCell), (int)Mathf.Floor(p.Y / AsphaltCell)), out var list)) return false;
        foreach (var k in list)
        {
            var (a, b, half, id, _, walk) = _asphalt[k];
            if (id == self) continue;
            var ab = b - a;
            var t = ab.LengthSquared() < 1e-6f ? 0 : Mathf.Clamp((p - a).Dot(ab) / ab.LengthSquared(), 0, 1);
            if (p.DistanceTo(a + ab * t) < half + walk + reach) return true;
        }
        return false;
    }

    /// <summary>On another district road's asphalt (more than <paramref name="inset"/> m in from its edge).</summary>
    private bool OnOtherAsphalt(Vector2 p, string self, float inset)
    {
        if (!_asphaltGrid.TryGetValue(((int)Mathf.Floor(p.X / AsphaltCell), (int)Mathf.Floor(p.Y / AsphaltCell)), out var list)) return false;
        foreach (var k in list)
        {
            var (a, b, half, id, _, _) = _asphalt[k];
            if (id == self) continue;
            var ab = b - a;
            var t = ab.LengthSquared() < 1e-6f ? 0 : Mathf.Clamp((p - a).Dot(ab) / ab.LengthSquared(), 0, 1);
            if (p.DistanceTo(a + ab * t) < half - inset) return true;
        }
        return false;
    }

    /// <summary>
    /// One side's sidewalk (its top at kerb height), the kerb up to it and its outer edge, in 2 m
    /// pieces; none where it would lie on another road's asphalt (a side street's sidewalk drawn
    /// straight across the boulevard), with an end where it stops. Tops and kerbs collide.
    /// </summary>
    private void Sidewalk(Road road, List<Vector2> pts, Vector3[] road_, Vector3[] kerb, Vector3[] outer, List<Vector3> collide)
    {
        var down = new Vector3(0, -Kerb - 0.06f, 0);
        var drawn = false;
        (Vector3 K, Vector3 O) last = default;
        void Cap(Vector3 k, Vector3 o)
        {
            // both ways round: the kerb material has one face
            Quad("kerb", k, o, o + down, k + down, Vector3.Up);
            Quad("kerb", o, k, k + down, o + down, Vector3.Up);
        }
        var spans = new List<(float T0, float T1)>();
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = pts[i].DistanceTo(pts[i + 1]);
            var pieces = Math.Max(1, (int)Math.Ceiling(len / 2));
            Vector3 R(float t) => road_[i].Lerp(road_[i + 1], t);
            Vector3 K(float t) => kerb[i].Lerp(kerb[i + 1], t);
            Vector3 O(float t) => outer[i].Lerp(outer[i + 1], t);
            // 2 m pieces, a quarter of that near a junction (so a sidewalk ends where the crossing begins, not up to 2 m into it)
            spans.Clear();
            for (var n = 0; n < pieces; n++)
            {
                float a0 = n / (float)pieces, a1 = (n + 1) / (float)pieces;
                var m0 = (K((a0 + a1) / 2) + O((a0 + a1) / 2)) / 2;
                if (NearJunction(new Vector2(m0.X, m0.Z), road.Id, 3))
                    for (var q = 0; q < 4; q++) spans.Add((Mathf.Lerp(a0, a1, q / 4f), Mathf.Lerp(a0, a1, (q + 1) / 4f)));
                else spans.Add((a0, a1));
            }
            for (var n = 0; n < spans.Count; n++)
            {
                var (t0, t1) = spans[n];
                var mid = (K((t0 + t1) / 2) + O((t0 + t1) / 2)) / 2;
                var mid2 = new Vector2(mid.X, mid.Z);
                if (OnOtherAsphalt(mid2, road.Id, 0.3f) || OnOwnedSidewalk(mid2, road))
                {
                    if (drawn) Cap(last.K, last.O);
                    drawn = false;
                    continue;
                }
                if (!drawn) Cap(K(t0), O(t0));
                drawn = true;
                last = (K(t1), O(t1));
                // red-painted kerbs at the corners (no stopping there), as on the Boulevard: the
                // kerb face and a strip of its top (the sidewalk's own quad starts after the strip,
                // so the paint never lies on top of another surface)
                if (OnOtherAsphalt(new Vector2(mid.X, mid.Z), road.Id, -7f))
                {
                    Vector3 S(float t) => K(t) + (O(t) - K(t)).Normalized() * 0.28f;
                    Quad("kerb_red", K(t0), S(t0), S(t1), K(t1), Vector3.Up, collide);
                    Quad("sidewalk", S(t0), O(t0), O(t1), S(t1), Vector3.Up, collide);
                    Quad("kerb_red", R(t0), R(t1), K(t1), K(t0), Vector3.Up, collide);
                }
                else
                {
                    Quad("sidewalk", K(t0), O(t0), O(t1), K(t1), Vector3.Up, collide);
                    Quad("kerb", R(t0), R(t1), K(t1), K(t0), Vector3.Up, collide);
                }
                Quad("kerb", O(t0), O(t1), O(t1) + down, O(t0) + down, Vector3.Up);
                // the sidewalk's wear: a crack now and then, gum
                var h = (long)(mid.X * 3.1f) * 7919 + (long)(mid.Z * 2.7f);
                var r = Rand(h, n + i * 97, 41);
                if (r < 0.05) Stain(Rand(h, n, 42) < 0.5 ? "decal_crack_1" : "decal_crack_2", mid, new Vector2(1.4f, 1.2f), (float)(r * 120), 0.8f);
                else if (r < 0.13) Stain("decal_gum", mid + (O(t0) - K(t0)) * (float)(Rand(h, n, 43) - 0.5), new Vector2(0.7f, 0.7f), (float)(r * 77), 0.9f);
            }
        }
    }

    /// <summary>
    /// The asphalt's wear, as on the Boulevard: oil where cars stand and drive, cracks, a stain
    /// under each storm drain at the kerb; not in the junctions.
    /// </summary>
    private void RoadWear(Road road, List<Vector2> pts, List<float> ys, float half)
    {
        var id = road.Id.Aggregate(17L, (h, ch) => h * 31 + ch);
        double run = 0;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = pts[i].DistanceTo(pts[i + 1]);
            if (len < 1e-3) continue;
            var dir = (pts[i + 1] - pts[i]) / len;
            var normal = new Vector2(-dir.Y, dir.X);
            var yaw = Mathf.Atan2(-dir.X, -dir.Y);
            for (var step = 2f; step < len; step += 4)
            {
                var cell = (long)((run + step) / 4);
                var p2 = pts[i] + dir * step;
                if (OnOtherAsphalt(p2, road.Id, -1)) continue;
                var y = Mathf.Lerp(ys[i], ys[i + 1], step / len) + 0.02f;
                Vector3 At(float across) { var q = p2 + normal * across; return new Vector3(q.X, y, q.Y); }
                var r = Rand(id, cell, 51);
                var side = Rand(id, cell, 52) < 0.5 ? -1 : 1;
                var size = 1f + (float)Rand(id, cell, 53) * 1.4f;
                if (r < 0.11) Stain(r < 0.04 ? "decal_oil_1" : r < 0.08 ? "decal_oil_2" : "decal_oil_3", At(side * half * (0.35f + (float)Rand(id, cell, 54) * 0.4f)), new Vector2(size, size * 0.8f), (float)(r * 300), 0.75f);
                else if (r < 0.17) Stain(r < 0.14 ? "decal_crack_3" : "decal_crack_1", At(side * (float)Rand(id, cell, 55) * (half - 1)), new Vector2(size * 1.6f, size * 1.3f), (float)(r * 200), 0.8f);
                if (cell % 7 == 3) Stain("decal_drain_stain", At(side * (half - 0.45f)), new Vector2(1.3f, 0.9f), yaw, 0.85f);
            }
            run += len;
        }
    }

    /// <summary>
    /// A painted line along a road, <paramref name="offset"/> m from its middle: dashed (3 m painted,
    /// 6 m gap) or solid (gap 0, in 2 m pieces); stopping <paramref name="clear"/> m short of a
    /// crossing road, as paint does before the crosswalk.
    /// </summary>
    private void Line(Road road, List<Vector2> pts, List<float> ys, float offset, string material, float dash, float gap, float width, float clear = 6)
    {
        var solid = gap <= 0;
        var period = solid ? 2f : dash + gap;
        double carried = 0;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var a = pts[i]; var b = pts[i + 1];
            var len = a.DistanceTo(b);
            if (len < 1e-3) continue;
            var dir = (b - a) / len;
            var normal = new Vector2(-dir.Y, dir.X);
            var across = normal * offset; var side = normal * (width / 2);
            for (var s = solid ? 0 : carried; s < len; s += period)
            {
                var e = Mathf.Min(len, (float)s + (solid ? 2 : dash));
                var p0 = a + dir * (float)s + across; var p1 = a + dir * e + across;
                if (OnOtherAsphalt((p0 + p1) / 2, road.Id, -clear)) continue;
                var y0 = Mathf.Lerp(ys[i], ys[i + 1], (float)s / len) + 0.035f; var y1 = Mathf.Lerp(ys[i], ys[i + 1], e / len) + 0.035f;
                Quad(material, new Vector3(p0.X + side.X, y0, p0.Y + side.Y), new Vector3(p0.X - side.X, y0, p0.Y - side.Y),
                    new Vector3(p1.X - side.X, y1, p1.Y - side.Y), new Vector3(p1.X + side.X, y1, p1.Y + side.Y), Vector3.Up);
            }
            if (!solid) carried = ((carried - len) % period + period) % period;
        }
    }

    /// <summary>
    /// A street's dashed white centre line; an avenue's double yellow (or, with a median, a solid
    /// yellow along each side of it) and the white dashes between its lanes.
    /// </summary>
    private void Lines(Road road, List<Vector2> pts, List<float> ys, float half)
    {
        if (road.Kind == RoadKind.Street) { Line(road, pts, ys, 0, "paint", 3, 6, 0.16f); return; }
        var (lanes, inner) = RoadGraph.LanesOf(road.Kind, road.Width);
        var median = road.Width >= 24;
        foreach (var sgn in new[] { -1f, 1f })
        {
            Line(road, pts, ys, sgn * (median ? 2.25f : 0.16f), "paint_yellow", 0, 0, 0.11f);
            for (var k = 1; k < lanes; k++) Line(road, pts, ys, sgn * (float)(inner - 1.75 + 3.5 * k), "paint", 3, 6, 0.13f);
        }
    }

    /// <summary>
    /// Sunset's planted median: a raised strip of soil down the middle with palms, in 2 m pieces,
    /// stopping short of every crossing road (its top is at kerb height, like the crossing's
    /// sidewalks: drawn through a junction the two flickered against each other), with ends.
    /// </summary>
    private void Median(Road road, Run run, List<Vector2> pts, List<float> ys, List<Vector3> collide)
    {
        var (ml, mr) = Offsets(pts, ys.Select(v => v + Kerb).ToList(), 2);
        var (bl, br) = Offsets(pts, ys.Select(v => v + 0.02f).ToList(), 2);
        var origin = County.Layout!.Def.Origin;
        var open = false;
        (Vector3 Ml, Vector3 Mr, Vector3 Bl, Vector3 Br) last = default;
        void Cap((Vector3 Ml, Vector3 Mr, Vector3 Bl, Vector3 Br) e) => Quad("kerb", e.Bl, e.Br, e.Mr, e.Ml, Vector3.Up, collide);
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = pts[i].DistanceTo(pts[i + 1]);
            var pieces = Math.Max(1, (int)Math.Ceiling(len / 2));
            for (var k = 0; k < pieces; k++)
            {
                float t0 = k / (float)pieces, t1 = (k + 1) / (float)pieces;
                var mid = pts[i].Lerp(pts[i + 1], (t0 + t1) / 2);
                var clear = !County.NearOtherRoad(new Vec2(mid.X + origin.X, mid.Y + origin.Z), road, 9);
                (Vector3, Vector3, Vector3, Vector3) At(float t) => (ml[i].Lerp(ml[i + 1], t), mr[i].Lerp(mr[i + 1], t), bl[i].Lerp(bl[i + 1], t), br[i].Lerp(br[i + 1], t));
                var a = At(t0); var b = At(t1);
                if (!clear)
                {
                    if (open) Cap((last.Mr, last.Ml, last.Br, last.Bl));   // the end facing the junction
                    open = false;
                    continue;
                }
                if (!open) Cap(a);
                open = true;
                last = b;
                Quad(road.Kind == RoadKind.Avenue ? "median_grass" : "median", a.Item1, a.Item2, b.Item2, b.Item1, Vector3.Up, collide);
                Quad("kerb", a.Item3, b.Item3, b.Item1, a.Item1, Vector3.Up, collide);
                Quad("kerb", a.Item4, b.Item4, b.Item2, a.Item2, Vector3.Up, collide);
            }
        }
        if (open) Cap((last.Mr, last.Ml, last.Br, last.Bl));
    }

    /// <summary>Zebra stripes across a road either side of where a detailed road crosses it.</summary>
    private void Crosswalks(CountyLayout layout, List<Run> runs)
    {
        var origin = layout.Def.Origin;
        // each run's bounds, so a segment only looks at the runs it could cross (all pairs took a fifth of the boot)
        var boxes = runs.Select(r => Box2.Of(r.Idx.Select(i => r.Road.Points[i]))).ToList();
        foreach (var run in runs)
        {
            var road = run.Road;
            if (road.Kind == RoadKind.Lane) continue;
            for (var k = 0; k < run.Idx.Count - 1; k++)
            {
                var a = road.Points[run.Idx[k]]; var b = road.Points[run.Idx[k + 1]];
                var seg = Box2.Of(new[] { a, b });
                for (var ri = 0; ri < runs.Count; ri++)
                {
                    var other = runs[ri];
                    if (other.Road.Id == road.Id || other.Road.Kind == RoadKind.Lane || !boxes[ri].Overlaps(seg)) continue;
                    for (var j = 0; j < other.Idx.Count - 1; j++)
                    {
                        var c = other.Road.Points[other.Idx[j]]; var d = other.Road.Points[other.Idx[j + 1]];
                        if (Cross(a, b, c, d) is not { } t) continue;
                        var at = Vec2.Lerp(a, b, t);
                        var dir = (b - a).Normalized();
                        var y = (float)(road.HeightAt(run.Idx[k]) + (road.HeightAt(run.Idx[k + 1]) - road.HeightAt(run.Idx[k])) * t) + 0.04f;
                        // past the crossing road and its sidewalk, further for a slanted crossing (measured along this road)
                        var od = (d - c).Normalized();
                        var sin = Math.Max(0.35, Math.Abs(dir.X * od.Z - dir.Z * od.X));
                        var back = (other.Road.Width / 2 + SidewalkWidth.GetValueOrDefault(other.Road.Kind, 2.5f)) / sin + 1.2;
                        foreach (var sign in new[] { -1.0, 1.0 })
                        {
                            var centre = at + dir * (sign * (back + 1.6));
                            if (!County.InDetail(centre)) continue;
                            // bars along the road, across its width
                            var across = dir.Perp;
                            for (var o = -road.Width / 2 + 0.8; o < road.Width / 2 - 0.4; o += 1.3)
                            {
                                var m = centre + across * o;
                                // not out on the crossing road's own asphalt (two crosswalks overlapped there and flickered)
                                if (OnOtherAsphalt(new Vector2((float)(m.X - origin.X), (float)(m.Z - origin.Z)), road.Id, -0.2f)) continue;
                                var p0 = m - dir * 1.4 - across * 0.3; var p1 = m + dir * 1.4 - across * 0.3;
                                var p2 = m + dir * 1.4 + across * 0.3; var p3 = m - dir * 1.4 + across * 0.3;
                                Vector3 V(Vec2 p) => new((float)(p.X - origin.X), y, (float)(p.Z - origin.Z));
                                Quad("paint", V(p0), V(p1), V(p2), V(p3), Vector3.Up);
                            }
                        }
                    }
                }
            }
        }
    }

    private static double? Cross(Vec2 a, Vec2 b, Vec2 c, Vec2 d)
    {
        var r = b - a; var q = d - c;
        var den = r.X * q.Z - r.Z * q.X;
        if (Math.Abs(den) < 1e-9) return null;
        var ac = c - a;
        var t = (ac.X * q.Z - ac.Z * q.X) / den;
        var u = (ac.X * r.Z - ac.Z * r.X) / den;
        // (a side street ends on the main road's centreline: its end touches, a hair either side)
        return t is >= -0.02 and <= 1.02 && u is >= -0.02 and <= 1.02 ? Math.Clamp(t, 0, 1) : null;
    }

    /// <summary>Stalls painted along the lot's long sides and down its middle, about six in ten with a car.</summary>
    private void ParkingLot(CountyLayout layout, Area lot)
    {
        var o = layout.Def.Origin;
        Vec2 a = lot.Polygon[0], b = lot.Polygon[1], d = lot.Polygon[3];
        var along = b - a; var across = d - a;
        if (along.Length < across.Length) (along, across) = (across, along);
        var u = along.Normalized(); var v = across.Normalized();
        double lenU = along.Length, lenV = across.Length;
        var y = (float)layout.Terrain.Height(a) + 0.03f;
        Vector3 W(Vec2 p, float lift = 0) => new((float)(p.X - o.X), y + lift, (float)(p.Z - o.Z));
        var rows = new List<(double V, int Facing)> { (2.8, 1), (lenV - 2.8, -1) };
        if (lenV > 34) { rows.Add((lenV / 2 - 2.8, -1)); rows.Add((lenV / 2 + 2.8, 1)); }
        var start = lot.Polygon.Count > 0 ? (long)(a.X * 7 + a.Z * 13) : 0;
        foreach (var (rv, facing) in rows)
            for (double x = 1.5; x + 2.6 < lenU - 1.5; x += 2.7)
            {
                var c = a + u * (x + 1.35) + v * rv;
                // the stall's lines
                foreach (var side in new[] { -1.35, 1.35 })
                {
                    var p0 = c + u * side - v * (2.7 * facing); var p1 = c + u * side + v * (2.7 * facing);
                    var w2 = u * 0.06;
                    Quad("paint", W(p0 - w2, 0.005f), W(p1 - w2, 0.005f), W(p1 + w2, 0.005f), W(p0 + w2, 0.005f), Vector3.Up);
                }
                var cell = (long)(x / 2.7);
                if (Rand(start, cell, (int)(rv * 10)) < 0.6)
                    Put(Cars[(int)(Rand(start, cell, 99 + (int)rv) * Cars.Length) % Cars.Length], W(c), v * (-facing));
            }
    }

    // ---------------------------------------------------------------- street furniture and parked cars

    private static double Rand(long x, long z, int salt)
    {
        unchecked
        {
            var h = (ulong)x * 0x9E3779B97F4A7C15UL ^ (ulong)z * 0xC2B2AE3D27D4EB4FUL ^ (ulong)salt * 0x165667B19E3779F9UL;
            h ^= h >> 31; h *= 0xBF58476D1CE4E5B9UL; h ^= h >> 27; h *= 0x94D049BB133111EBUL; h ^= h >> 31;
            return (h >> 11) * (1.0 / (1UL << 53));
        }
    }

    /// <summary>
    /// Along a detailed street, by its kind: palms, jacarandas and lamps on the sidewalks, bins,
    /// hydrants and news boxes, parked cars at the kerb; none at the junctions or over the hand-built street.
    /// </summary>
    /// <summary>A model exists in the kit (new ones may not have been built on an older checkout).</summary>
    private static bool Has(string asset) => Kit.Exists(asset);

    /// <summary>
    /// A shopping street's sidewalk, one 2 m cell of one side, laid out as the Boulevard is: a lamp
    /// every 16 m (bannered on the avenues), a tree in a grate between each two, parking meters
    /// every 6 m along the kerb where cars park, bins and news boxes, a hydrant, a bench, a bike rack
    /// now and then; in the road, a storm drain at the kerb every 40 m and a manhole between the lanes.
    /// </summary>
    private void ShopStreet(Road road, long cell, int side, long idHash, Func<float, float, Vector3> W, Vec2 facing, Vector2 off, float half, float walk, string[] trees, bool parking)
    {
        var c = cell + (side > 0 ? 4 : 0);   // the two sides staggered
        var r = Rand(idHash, cell, 20 + side);
        var outward = new Vec2(off.X, off.Y);
        if (c % 8 == 0 && !UnderCanopy(W(half + 0.6f, Kerb)))
        {
            Put("lamp_ornate", W(half + 0.6f, Kerb), facing);
            if (road.Kind is RoadKind.Avenue or RoadKind.Boulevard && c % 16 == 0 && Has("lamp_banner")) Put("lamp_banner", W(half + 0.6f, Kerb), facing);
        }
        else if (c % 8 == 4 && trees.Length > 0 && !UnderCanopy(W(half + Mathf.Min(1.1f, walk * 0.3f), Kerb)))
        {
            var at = W(half + Mathf.Min(1.1f, walk * 0.3f), Kerb);
            var tree = trees[(int)(Rand(idHash, cell, 2 + side) * trees.Length) % trees.Length];
            Put(tree, at, facing);
            // an iron grate round a jacaranda's trunk (its opening is too small for a palm)
            if (tree == "jacaranda" && Has("tree_grate")) Put("tree_grate", at + Vector3.Up * 0.002f, facing);
            if (r < 0.5) Stain("decal_leaves", at, new Vector2(2f, 2f), (float)(Rand(idHash, cell, 10) * Mathf.Tau), 0.9f);
        }
        else if (parking && c % 3 == 0)
            Put("parking_meter", W(half + 0.45f, Kerb), facing);
        else if (c % 12 == 6 && r < 0.75)
            Put(r < 0.45 ? "trash_can_metal" : "newspaper_box", W(half + 1.0f, Kerb), facing);
        else if (c % 25 == 10)
            Put("fire_hydrant", W(half + 0.5f, Kerb), facing);
        else if (c % 20 == 15 && walk >= 3 && r < 0.6)
            Put("bench_slats", W(half + walk * 0.45f, Kerb), facing);
        else if (c % 30 == 21 && r < 0.5)
            Put(r < 0.25 ? "bike_rack" : "planter_flowers", W(half + 1.1f, Kerb), facing);
        else if (!parking && c % 20 == 2 && Has("parking_sign"))
            Put("parking_sign", W(half + 0.4f, Kerb), facing);
        // a taco truck parked at the kerb now and then on the avenues, its hatch to the sidewalk, a queue at it
        if (parking && road.Kind is RoadKind.Avenue or RoadKind.Boulevard && cell % 90 == (side > 0 ? 45 : 0) && Has("truck_tacos"))
        {
            var along = new Vector3(off.Y, 0, -off.X);   // (the way the traffic goes on this side: its kerb on the right)
            var truck = W(half - 1.3f, 0.02f);
            if (!Taken(new Vector2(truck.X, truck.Z), 4.5f))
            {
                Put("truck_tacos", truck, new Vec2(along.X, along.Z));
                var hatch = truck - along * 0.95f + new Vector3(off.X, 0, off.Y) * 2.3f;
                for (var k = 0; k < 3; k++) Stands.Add((hatch + along * ((k - 1) * 0.95f) + new Vector3(off.X, 0, off.Y) * (k == 1 ? 0.5f : 0), Mathf.Atan2(off.X, off.Y)));
            }
        }
        // in the road
        // (2 cm proud of the kerb face and of the asphalt: never one surface on another)
        if (c % 20 == 7 && Has("storm_drain")) Put("storm_drain", W(half - 0.30f, 0.02f), outward);
        if (side > 0 && cell % 15 == 9 && Has("manhole_cover"))
        {
            var (lanes, inner) = RoadGraph.LanesOf(road.Kind, road.Width);
            Put("manhole_cover", W((float)(inner + 3.5 * Math.Min(lanes - 1, (int)(r * lanes))) - 1.5f, 0.022f), facing);
        }
    }

    /// <summary>A house street's side: a street tree in the parkway every 12 m, a cobra-head light every 36 m, a hydrant now and then, a drain.</summary>
    private void HouseStreet(Road road, long cell, int side, long idHash, Func<float, float, Vector3> W, Vec2 facing, Vector2 off, float half, float walk)
    {
        var c = cell + (side > 0 ? 9 : 0);
        var r = Rand(idHash, cell, 30 + side);
        if (c % 6 == 3 && !UnderCanopy(W(half + walk * 0.3f, Kerb)))
        {
            string[] kinds = { "jacaranda", "palm_medium", "jacaranda", "palm_skinny" };
            Put(kinds[(int)(r * kinds.Length) % kinds.Length], W(half + walk * 0.3f, Kerb), facing);
        }
        else if (c % 18 == 0)
            Put(Has("streetlight_cobra") ? "streetlight_cobra" : "lamp_ornate", W(half + 0.5f, Kerb), facing);
        else if (c % 40 == 20)
            Put("fire_hydrant", W(half + 0.5f, Kerb), facing);
        if (c % 25 == 12 && Has("storm_drain")) Put("storm_drain", W(half - 0.30f, 0.02f), new Vec2(off.X, off.Y));
    }

    private void Furniture(CountyLayout layout, Road road, Run run, List<Vector2> pts, List<float> ys, float half, float walk)
    {
        var keepOut = layout.Def.KeepOut.Select(k => new Box2(k[0] - 8, k[1] - 8, k[2] + 8, k[3] + 8)).ToList();
        // spacings in 2 m cells: trees, lamps, parked cars (0: none)
        var (trees, treeEvery, lampEvery, carEvery) = road.Kind switch
        {
            RoadKind.Boulevard => (new[] { "palm_medium", "palm_skinny" }, 12, 16, 0),
            RoadKind.Avenue => (new[] { "jacaranda", "palm_medium" }, 11, 15, 4),
            RoadKind.Street => (new[] { "jacaranda", "palm_medium" }, 13, 17, 3),
            _ => (Array.Empty<string>(), 0, 20, 0),
        };
        var idHash = road.Id.Aggregate(17L, (h, ch) => h * 31 + ch);
        // parked cars only where they are clear of the outer traffic lane (on a road about 16 m wide
        // the traffic drove through them)
        var (lanes, inner) = RoadGraph.LanesOf(road.Kind, road.Width);
        if (half < inner + 3.5 * (lanes - 1) + 3.4) carEvery = 0;
        double s = 0;
        for (var i = 0; i < pts.Count - 1; i++)
        {
            var len = pts[i].DistanceTo(pts[i + 1]);
            if (len < 1e-3) continue;
            var dir = (pts[i + 1] - pts[i]) / len;
            var normal = new Vector2(-dir.Y, dir.X);
            for (var step = Math.Ceiling(s / 2) * 2 - s; step < len; step += 2)
            {
                var cell = (long)Math.Round((s + step) / 2);   // which 2 m cell along the run
                var p2 = pts[i] + dir * (float)step;
                var y = Mathf.Lerp(ys[i], ys[i + 1], (float)step / len);
                var county = new Vec2(p2.X + layout.Def.Origin.X, p2.Y + layout.Def.Origin.Z);
                var kept = false;
                foreach (var k in keepOut) if (k.Contains(county)) { kept = true; break; }
                if (kept) continue;
                // the median's planting: palms down the boulevard, palms and jacarandas down an avenue
                if ((road.Kind == RoadKind.Boulevard || road.Kind == RoadKind.Avenue && road.Width >= 24) && cell % 8 == 0 && !County.NearOtherRoad(county, road, 9))
                    Put(road.Kind == RoadKind.Avenue && Rand(idHash, cell, 3) < 0.35 ? "jacaranda" : Rand(idHash, cell, 1) < 0.5 ? "palm_tall" : "palm_skinny",
                        new Vector3(p2.X, y + Kerb, p2.Y), new Vec2(dir.X, dir.Y));
                foreach (var side in new[] { -1, 1 })
                {
                    var off = normal * side;
                    Vec2 C2(float d) => new(p2.X + off.X * d + layout.Def.Origin.X, p2.Y + off.Y * d + layout.Def.Origin.Z);
                    Vector3 W(float d, float lift) => new(p2.X + off.X * d, y + lift, p2.Y + off.Y * d);
                    var facing = new Vec2(-off.X, -off.Y);   // toward the road
                    var walkSpot = half + walk * 0.25f;
                    bool Every(int n, int shift) => n > 0 && (cell + (side > 0 ? shift : 0)) % n == 0;
                    if (County.NearOtherRoad(C2(walkSpot), road, 6)) continue;
                    // a bus stop every 120 m on avenues and the boulevard, the sides taking turns
                    if (road.Kind is RoadKind.Avenue or RoadKind.Boulevard && cell % 60 == (side > 0 ? 30 : 0) && walk >= 3.5f && !UnderCanopy(W(half + walk * 0.62f, Kerb)))
                    {
                        Put("bus_stop_shelter", W(half + walk * 0.62f, Kerb), facing);
                        BusStops.Add((W(half + walk * 0.62f, Kerb), new Vector3(-off.X, 0, -off.Y)));
                        // waiting under and beside it, facing the road
                        var stop = W(half + walk * 0.62f, Kerb);
                        for (var k = -1; k <= 1; k++) Stands.Add((stop + new Vector3(dir.X, 0, dir.Y) * (k * 1.3f) + new Vector3(off.X, 0, off.Y) * -0.4f, Mathf.Atan2(off.X, off.Y)));
                        continue;
                    }
                    // a bus bench on the shopping streets every 140 m (their stop post at its end)
                    if (road.Kind == RoadKind.Street && cell % 70 == (side > 0 ? 35 : 0) && walk >= 2.5f && !County.Residential(C2(walkSpot)))
                    {
                        var bench = W(half + walk * 0.55f, Kerb);
                        Put("bus_bench", bench, facing);
                        BusStops.Add((bench, new Vector3(-off.X, 0, -off.Y)));
                        for (var k = 0; k < 2; k++) Stands.Add((bench + new Vector3(dir.X, 0, dir.Y) * (1.6f + k * 0.9f), Mathf.Atan2(off.X, off.Y)));
                        continue;
                    }
                    var spot = W(walkSpot, 0);
                    var atDoor = false;
                    foreach (var d in _doors) if (d.DistanceTo(new Vector2(spot.X, spot.Z)) < 7) { atDoor = true; break; }
                    if (atDoor) continue;
                    var homes = County.Residential(C2(walkSpot));
                    if (homes) HouseStreet(road, cell, side, idHash, W, facing, off, half, walk);
                    else ShopStreet(road, cell, side, idHash, W, facing, off, half, walk, trees, carEvery > 0);
                    // parked cars along the kerb, pointing the way the traffic goes on that side
                    // (fewer on the house streets: the cars are in the drives)
                    if (carEvery > 0 && Every(carEvery, 1) && Rand(idHash, cell, 11 + side) < (County.Residential(C2(half)) ? 0.16 : 0.45) && !County.NearOtherRoad(C2(half - 1.3f), road, 9))
                        Put(Cars[(int)(Rand(idHash, cell, 13 + side) * Cars.Length) % Cars.Length], W(half - 1.25f, 0.02f), new Vec2(dir.X * side, dir.Y * side));
                }
            }
            s += len;
        }
    }
}
