using System.Text.Json;
using System.Text.Json.Serialization;
using Flash.Sim.Content;

namespace Flash.Sim.World;

/// <summary>
/// The county's fixed skeleton (content/world/county.jsonc): what every playthrough shares, so the
/// map feels familiar from one game to the next. The coast and terrain, the neighbourhoods (outline,
/// grid angle, block size, style), the authored roads (freeways, Sunset Boulevard, the hill roads),
/// the landmarks. Coordinates in metres, X east, Z south, the county's north-west corner at 0,0.
/// The seeded detail is made by <see cref="CountyGenerator"/>.
/// </summary>
public sealed class CountyDef
{
    public double Width { get; init; } = 8000;
    public double Height { get; init; } = 6000;
    /// <summary>The county point at the game world's origin: the middle of the detailed street.</summary>
    public Vec2 Origin { get; init; }
    /// <summary>The shore, the sea to its west and south; the land closes round the map's east side.</summary>
    public List<Vec2> Coast { get; init; } = new();
    public List<AreaDef> Areas { get; init; } = new();
    public List<HoodDef> Neighbourhoods { get; init; } = new();
    public List<RoadDef> Roads { get; init; } = new();
    public List<SwitchbackDef> Switchbacks { get; init; } = new();
    public List<LandmarkDef> Landmarks { get; init; } = new();
    public Dictionary<string, StyleDef> Styles { get; init; } = new();
    /// <summary>Places the seed assigns: the role and which kind of building it goes to (e.g. a star's mansion).</summary>
    public List<SeededRoleDef> SeededRoles { get; init; } = new();
    /// <summary>Rectangles where nothing is generated (the hand-built street), [minX, minZ, maxX, maxZ].</summary>
    public List<double[]> KeepOut { get; init; } = new();
    /// <summary>The hand-built street's own roads (not drawn here: the street has them), so the road network runs through it.</summary>
    public List<HandBuiltRoadDef> HandBuilt { get; init; } = new();

    public static readonly JsonSerializerOptions Json = new(ContentDb.JsonOptions) { Converters = { new Vec2Converter(), new JsonStringEnumConverter(JsonNamingPolicy.CamelCase) } };

    public static CountyDef Load(string path) =>
        JsonSerializer.Deserialize<CountyDef>(File.ReadAllText(path), Json) ?? throw new InvalidDataException($"empty: {path}");

    /// <summary>Problems with the skeleton, as lines; empty means valid.</summary>
    public List<string> Validate()
    {
        var p = new List<string>();
        if (Coast.Count < 3) p.Add("county: the coast needs at least 3 points");
        foreach (var a in Areas)
        {
            if (a.Points.Count < 3) p.Add($"county area {a.Kind}: fewer than 3 points");
            if (!AreaDef.Kinds.Contains(a.Kind)) p.Add($"county area: unknown kind '{a.Kind}'");
        }
        foreach (var h in Neighbourhoods)
        {
            if (h.Points.Count < 3) p.Add($"county hood {h.Id}: fewer than 3 points");
            if (!Styles.ContainsKey(h.Style)) p.Add($"county hood {h.Id}: unknown style '{h.Style}'");
            if (h.Block.Length != 2 || h.Block.Any(b => b < 30)) p.Add($"county hood {h.Id}: block must be [width, depth], at least 30 m");
            if (string.IsNullOrWhiteSpace(h.Name.En)) p.Add($"county hood {h.Id}: missing English name");
        }
        foreach (var r in Roads)
        {
            if (r.Points.Count < 2) p.Add($"county road {r.Id}: fewer than 2 points");
            if (!Enum.IsDefined(r.Kind)) p.Add($"county road {r.Id}: unknown kind");
            if (r.Frontage is { } f && !Styles.ContainsKey(f)) p.Add($"county road {r.Id}: unknown frontage style '{f}'");
            if (r.Estates > 0 && r.EstatesIn is null) p.Add($"county road {r.Id}: estates need 'estatesIn' (an area kind)");
        }
        foreach (var l in Landmarks)
        {
            if (l.Size.Length != 3) p.Add($"county landmark {l.Id}: size must be [width, depth, height]");
            if (string.IsNullOrWhiteSpace(l.Name.En)) p.Add($"county landmark {l.Id}: missing English name");
            if (l.At.X < 0 || l.At.Z < 0 || l.At.X > Width || l.At.Z > Height) p.Add($"county landmark {l.Id}: outside the map");
        }
        if (Landmarks.Select(l => l.Id).Distinct().Count() != Landmarks.Count) p.Add("county: duplicate landmark ids");
        foreach (var s in SeededRoles)
            if (!Styles.ContainsKey(s.Style)) p.Add($"county seeded role {s.Role}: unknown style '{s.Style}'");
        foreach (var k in KeepOut)
            if (k.Length != 4) p.Add("county keepOut: each must be [minX, minZ, maxX, maxZ]");
        return p;
    }
}

/// <summary>A region of terrain or water, or a special ground (park, airport...).</summary>
public sealed class AreaDef
{
    public static readonly HashSet<string> Kinds = new()
    {
        "hills", "mountains", "desert", "island", "peninsula", "beach",                 // land
        "lake", "marina", "harbour",                                                    // water (cut out of the land)
        "park", "golf", "cemetery", "airport", "port", "oilfield", "dry_lake", "track", "stadium", "lot",
        "parking",   // (made by the generator: the lots behind the shops in the detailed hoods)
    };
    public static readonly HashSet<string> WaterKinds = new() { "lake", "marina", "harbour" };
    /// <summary>Land of its own, outside the coast's polygon (an island).</summary>
    public static readonly HashSet<string> ExtraLand = new() { "island" };
    /// <summary>Nothing is built on these (roads may cross some).</summary>
    public static readonly HashSet<string> NoBuild = new() { "lake", "marina", "harbour", "park", "golf", "cemetery", "airport", "port", "oilfield", "dry_lake", "track", "stadium", "lot" };

    public string Kind { get; init; } = "";
    public string? Id { get; init; }
    public List<Vec2> Points { get; init; } = new();
    public bool Smooth { get; init; } = true;
}

/// <summary>A neighbourhood of city blocks: its outline and how its grid runs.</summary>
public sealed class HoodDef
{
    public string Id { get; init; } = "";
    public LocText Name { get; init; } = new();
    public List<Vec2> Points { get; init; } = new();
    /// <summary>The grid's angle in degrees, clockwise from east as seen from above.</summary>
    public double Angle { get; init; }
    /// <summary>[along, across] metres between street centres.</summary>
    public double[] Block { get; init; } = { 120, 90 };
    public double Street { get; init; } = 12;
    /// <summary>An avenue's width: 24 m, four lanes either side of a planted median (RoadGraph.LanesOf leaves it the middle).</summary>
    public double Avenue { get; init; } = 24;
    /// <summary>Every how many streets one is an avenue.</summary>
    public int AvenueEvery { get; init; } = 4;
    /// <summary>How far block sizes wander per playthrough (0.15 = up to 15% either way).</summary>
    public double Jitter { get; init; } = 0.15;
    /// <summary>The chance two neighbouring blocks merge into one (a street dropped).</summary>
    public double Merge { get; init; } = 0.08;
    public string Style { get; init; } = "houses";
    /// <summary>Drawn in full detail near Lou (kit buildings, props, real streets), not just as blocks.</summary>
    public bool Detail { get; init; }
}

/// <summary>Channel: the Wash, a concrete river you can ride along.</summary>
public enum RoadKind { Lane, Street, Avenue, Boulevard, Freeway, Channel }

/// <summary>An authored road: control points, smoothed unless it is straight.</summary>
public sealed class RoadDef
{
    public string Id { get; init; } = "";
    public LocText? Name { get; init; }
    public RoadKind Kind { get; init; } = RoadKind.Avenue;
    public double Width { get; init; }
    public List<Vec2> Points { get; init; } = new();
    public bool Smooth { get; init; } = true;
    public bool Closed { get; init; }
    /// <summary>Buildings along both sides in this style (organic streets), or none.</summary>
    public string? Frontage { get; init; }
    /// <summary>Cul-de-sacs with a mansion at the end, branching off this road, inside areas of this kind.</summary>
    public int Estates { get; init; }
    public string? EstatesIn { get; init; }
    /// <summary>Not generated inside the keep-outs (the hand-built street carries on there).</summary>
    public bool ClipKeepOut { get; init; } = true;
}

/// <summary>A winding road up a slope: zigzags between two points.</summary>
public sealed class SwitchbackDef
{
    public string Id { get; init; } = "";
    public Vec2 From { get; init; }
    public Vec2 To { get; init; }
    public double Amplitude { get; init; } = 80;
    public int Turns { get; init; } = 7;
    public RoadKind Kind { get; init; } = RoadKind.Street;
    public double Width { get; init; } = 10;
}

/// <summary>A hand-placed place every playthrough has: the Grand, the sign, the Pier...</summary>
public sealed class LandmarkDef
{
    public string Id { get; init; } = "";
    public LocText Name { get; init; } = new();
    public Vec2 At { get; init; }
    /// <summary>[width, depth, height] in metres.</summary>
    public double[] Size { get; init; } = { 40, 40, 12 };
    /// <summary>Degrees, clockwise from east.</summary>
    public double Rotation { get; init; }
    /// <summary>The blockout colour (#rrggbb).</summary>
    public string Colour { get; init; } = "#e8b04a";
    /// <summary>False when the hand-built street already has it (nothing is drawn for it).</summary>
    public bool Built { get; init; } = true;
    /// <summary>In a detailed district: the kit building it is close up (its own shopfront, facing its street), not a block.</summary>
    public string? Kit { get; init; }
    /// <summary>Mission place roles it plays ("the_grand", "home"...); its id when empty.</summary>
    public List<string> Roles { get; init; } = new();
}

/// <summary>A road of the hand-built street: its centreline, width and kind, at height 0.</summary>
public sealed class HandBuiltRoadDef
{
    public string Id { get; init; } = "";
    public RoadKind Kind { get; init; } = RoadKind.Boulevard;
    public double Width { get; init; } = 30;
    public List<Vec2> Points { get; init; } = new();
}

/// <summary>How a kind of block fills: lot sizes, heights, colours.</summary>
public sealed class StyleDef
{
    /// <summary>[min, max] lot frontage in metres.</summary>
    public double[] Lot { get; init; } = { 10, 16 };
    /// <summary>[min, max] building depth.</summary>
    public double[] Depth { get; init; } = { 10, 14 };
    /// <summary>[min, max] height.</summary>
    public double[] Height { get; init; } = { 4, 8 };
    /// <summary>Front setback from the street edge (a front yard, a sidewalk).</summary>
    public double Setback { get; init; } = 3;
    /// <summary>Gap between neighbouring buildings, [min, max].</summary>
    public double[] Gap { get; init; } = { 0, 2 };
    /// <summary>The chance a lot is built on.</summary>
    public double Fill { get; init; } = 0.9;
    /// <summary>The chance of an odd one out, 1.4 to 2.2 times as tall (mid-rise and towers; low-rise stays under the street camera).</summary>
    public double Tall { get; init; }
    public List<string> Colours { get; init; } = new() { "#f4b49c" };
    /// <summary>Kit buildings this style is made of (the lots take their widths); empty for plain blocks.</summary>
    public List<KitPiece> Kit { get; init; } = new();
    /// <summary>Between kit buildings in a row, [min, max] metres (side yards between houses); null: wall to wall, as shops.</summary>
    public double[]? KitGap { get; init; }
    /// <summary>Kit blocks: a parking lot in the middle, behind the rows (shops); false: back yards (houses).</summary>
    public bool Parking { get; init; } = true;
    /// <summary>People live here rather than shop: quieter sidewalks, yards (the game's crowd and dressing).</summary>
    public bool Residential { get; init; }
}

/// <summary>A kit building a style can use: its asset (godot/assets/models), frontage, depth, height, how often.</summary>
public sealed class KitPiece
{
    public string Asset { get; init; } = "";
    public double Width { get; init; } = 12;
    public double Depth { get; init; } = 12;
    public double Height { get; init; } = 8;
    public double Weight { get; init; } = 1;
    /// <summary>Made for a block's corner (it goes at the ends of a row).</summary>
    public bool Corner { get; init; }
    /// <summary>How far its front reaches past its footprint (a canopy, a marquee): it stands back so that stays over the sidewalk.</summary>
    public double Overhang { get; init; }
}

public sealed class SeededRoleDef
{
    public string Role { get; init; } = "";
    /// <summary>The building style it picks from (e.g. "mansion").</summary>
    public string Style { get; init; } = "";
    /// <summary>Only buildings inside this neighbourhood, if set.</summary>
    public string? Hood { get; init; }
}

/// <summary>[x, z] arrays in the content files.</summary>
public sealed class Vec2Converter : JsonConverter<Vec2>
{
    public override Vec2 Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        if (reader.TokenType != JsonTokenType.StartArray) throw new JsonException("a point is [x, z]");
        reader.Read(); var x = reader.GetDouble();
        reader.Read(); var z = reader.GetDouble();
        reader.Read();
        if (reader.TokenType != JsonTokenType.EndArray) throw new JsonException("a point is [x, z]");
        return new Vec2(x, z);
    }

    public override void Write(Utf8JsonWriter writer, Vec2 value, JsonSerializerOptions options)
    {
        writer.WriteStartArray(); writer.WriteNumberValue(value.X); writer.WriteNumberValue(value.Z); writer.WriteEndArray();
    }
}
