using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Economy;
using Flash.Sim.Photo;
using Flash.Sim.Story;
using Flash.Sim.World;
using System.Diagnostics;
using System.Globalization;
using System.Text;

// `flash`: content validation and headless checks.
//   flash content validate <dir>   exit 1 and list problems if the content is invalid
//   flash content summary <dir>    the cast, outlets and lenses at a glance, with example prices
//   flash county svg <dir> <seed> <out.svg> [x0,z0,x1,z1] [px per m]   a generated county drawn as a map (all of it, or a box)
if (args.Length >= 5 && args[0] == "county" && args[1] == "svg")
{
    var def = CountyDef.Load(Path.Combine(args[2], "world", "county.jsonc"));
    var seed = ulong.Parse(args[3], CultureInfo.InvariantCulture);
    var sw = Stopwatch.StartNew();
    var layout = CountyGenerator.Generate(def, seed);
    Console.WriteLine($"county: seed {seed}, {layout.Roads.Count} roads ({layout.Roads.Sum(r => Geo.Length(r.Points)) / 1000:0} km), {layout.Buildings.Count} buildings, {layout.Places.Count} places, {sw.ElapsedMilliseconds} ms");
    var box = args.Length > 5 ? args[5].Split(',').Select(v => double.Parse(v, CultureInfo.InvariantCulture)).ToArray() : new[] { 0.0, 0, def.Width, def.Height };
    var scale = args.Length > 6 ? double.Parse(args[6], CultureInfo.InvariantCulture) : 0.25;
    File.WriteAllText(args[4], CountySvg.Draw(layout, box, scale));
    return 0;
}
//   flash county near <dir> <seed> <x,z> <radius> [--without id,id]   the roads near a point (id, kind, width, nearest point, distance, direction)
if (args.Length >= 5 && args[0] == "county" && args[1] == "near")
{
    var def = CountyDef.Load(Path.Combine(args[2], "world", "county.jsonc"));
    var wi = Array.IndexOf(args, "--without");
    if (wi >= 0) def = new CountyDef
    {
        Width = def.Width, Height = def.Height, Origin = def.Origin, Coast = def.Coast, Areas = def.Areas, Neighbourhoods = def.Neighbourhoods,
        Roads = def.Roads, Switchbacks = def.Switchbacks, Styles = def.Styles, SeededRoles = def.SeededRoles, KeepOut = def.KeepOut, HandBuilt = def.HandBuilt,
        Landmarks = def.Landmarks.Where(l => !args[wi + 1].Split(',').Contains(l.Id)).ToList(),
    };
    var layout = CountyGenerator.Generate(def, ulong.Parse(args[3], CultureInfo.InvariantCulture));
    var at = args[4].Split(',').Select(v => double.Parse(v, CultureInfo.InvariantCulture)).ToArray();
    var p = new Vec2(at[0], at[1]);
    var radius = double.Parse(args[5], CultureInfo.InvariantCulture);
    foreach (var r in layout.Roads)
    {
        var (bd, bt, bi) = (double.MaxValue, 0.0, 0);
        for (var i = 0; i < r.Points.Count - 1; i++) { var (d, t) = Geo.SegmentDistance(p, r.Points[i], r.Points[i + 1]); if (d < bd) (bd, bt, bi) = (d, t, i); }
        if (bd > radius) continue;
        var q = Vec2.Lerp(r.Points[bi], r.Points[bi + 1], bt);
        var dir = (r.Points[bi + 1] - r.Points[bi]).Normalized();
        Console.WriteLine($"{r.Id} {r.Kind} w{r.Width:0} nearest [{q.X:0.0}, {q.Z:0.0}] d {bd:0.0} dir ({dir.X:0.000}, {dir.Z:0.000})");
    }
    return 0;
}
if (args.Length >= 3 && args[0] == "content")
{
    var dir = args[2];
    ContentDb db;
    try { db = ContentDb.Load(dir); }
    catch (Exception e) { Console.Error.WriteLine($"content: cannot load {dir}: {e.Message}"); return 2; }
    switch (args[1])
    {
        case "validate":
            var problems = db.Validate();
            var countyPath = Path.Combine(dir, "world", "county.jsonc");
            IReadOnlyDictionary<string, Place>? places = null;
            if (File.Exists(countyPath))
            {
                try
                {
                    var county = CountyDef.Load(countyPath);
                    problems.AddRange(county.Validate());
                    var layout = CountyGenerator.Generate(county, 1);
                    if (layout.Buildings.Count == 0) problems.Add("county: generated no buildings");
                    places = layout.Places;
                }
                catch (Exception e) { problems.Add($"county: {e.Message}"); }
            }
            var strings = StringTable.Load(Path.Combine(dir, "strings"));
            problems.AddRange(StringTable.Validate(strings));
            MissionLibrary missions;
            try
            {
                missions = MissionLibrary.Load(dir);
                problems.AddRange(missions.Validate(db, places, strings.Keys.ToHashSet()));
                problems.AddRange(JobDefs.Load(dir).Validate(db, places, strings.Keys.ToHashSet()));
                var musicPath = Path.Combine(dir, "music.jsonc");
                var tracks = File.Exists(musicPath)
                    ? System.Text.Json.JsonDocument.Parse(File.ReadAllText(musicPath), new System.Text.Json.JsonDocumentOptions { CommentHandling = System.Text.Json.JsonCommentHandling.Skip, AllowTrailingCommas = true })
                        .RootElement.GetProperty("tracks").EnumerateObject().Select(x => x.Name).ToHashSet()
                    : null;
                problems.AddRange(Cutscenes.Validate(Cutscenes.Load(dir), missions, places, strings.Keys.ToHashSet(), tracks));
                var barksPath = Path.Combine(dir, "barks.jsonc");
                if (File.Exists(barksPath))
                    foreach (var (set, keys) in System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, List<string>>>(File.ReadAllText(barksPath), ContentDb.JsonOptions) ?? new())
                        foreach (var k in keys.Where(k => !strings.ContainsKey(k))) problems.Add($"barks {set}: no string '{k}'");
                foreach (var o in db.Outlets.Values)
                    if (o.At is not null && places is not null && !places.ContainsKey(o.At)) problems.Add($"outlet {o.Id}: unknown place '{o.At}'");
            }
            catch (Exception e) { problems.Add($"missions: {e.Message}"); missions = new MissionLibrary([], []); }
            foreach (var p in problems) Console.Error.WriteLine($"content: {p}");
            Console.WriteLine(problems.Count == 0
                ? $"content: ok ({db.Celebs.Count} celebs, {db.Moments.Count} moments, {db.Outlets.Count} outlets, {db.Lenses.Count} lenses, {missions.Missions.Count} missions, {strings.Count} strings)"
                : $"content: {problems.Count} problem(s)");
            return problems.Count == 0 ? 0 : 1;
        case "summary":
            var noon = GameTime.At(0, 12);
            Console.WriteLine("Celebs:");
            foreach (var c in db.Celebs.Values)
            {
                Console.WriteLine($"  {c.Id,-18} fame {c.Fame:0.00}  security {c.Security}  {c.Name.En}: {c.Tagline.En}");
                foreach (var m in new[] { "walking", "pose", "stumble", "kiss" })
                {
                    var shot = new ShotDescription(noon, 50, 1.0 / 250, false, new[] { new SubjectInShot(c.Id, m, 1, 0.5, 0.1, 0.9, 1, 0, 1, 0, 1, 0, CompanionId: db.Moments[m].NeedsCompanion ? "bodyguard" : null) });
                    var score = PhotoScorer.Score(shot, db);
                    var prices = string.Join(", ", PriceModel.EstimateAll(score, db, noon).Select(p => $"{p.Outlet.Id} ${p.Dollars}"));
                    Console.WriteLine($"      perfect {m,-8} -> {prices}");
                }
            }
            Console.WriteLine("Outlets:");
            foreach (var o in db.Outlets.Values) Console.WriteLine($"  {o.Id,-16} {o.Name.En}: {o.Blurb.En}");
            Console.WriteLine("Lenses:");
            foreach (var l in db.Lenses.Values) Console.WriteLine($"  {l.Id,-16} {l.MinMm}-{l.MaxMm}mm bright {l.Brightness} shake {l.Shake} ${l.Price}  {l.Name.En}");
            return 0;
    }
}
Console.Error.WriteLine("usage: flash content validate <dir> | flash content summary <dir> | flash county svg <dir> <seed> <out.svg> [box] [scale]");
return 2;

/// <summary>A generated county as an SVG map (design checks; the game draws it in 3D).</summary>
static class CountySvg
{
    private static readonly Dictionary<string, string> AreaColour = new()
    {
        ["hills"] = "#c4bd86", ["mountains"] = "#a99d78", ["desert"] = "#ecd3a0", ["island"] = "#d3e3a6", ["peninsula"] = "#cdc48e",
        ["lake"] = "#5fb4d0", ["marina"] = "#4fa9c8", ["harbour"] = "#4fa9c8", ["park"] = "#b2cf8c", ["golf"] = "#a9d68a",
        ["cemetery"] = "#b5cf98", ["airport"] = "#dcd6ca", ["port"] = "#cfcac2", ["oilfield"] = "#d9c9a6", ["dry_lake"] = "#f4ead6",
        ["track"] = "#c9a77a", ["stadium"] = "#e8e2d4", ["lot"] = "#e8dcc4", ["pool"] = "#7ed3e6", ["beach"] = "#f4dba2",
    };

    public static string Draw(CountyLayout c, double[] box, double s)
    {
        var sb = new StringBuilder();
        double w = (box[2] - box[0]) * s, h = (box[3] - box[1]) * s;
        string P(Vec2 p) => $"{((p.X - box[0]) * s).ToString("0.#", CultureInfo.InvariantCulture)},{((p.Z - box[1]) * s).ToString("0.#", CultureInfo.InvariantCulture)}";
        string Path_(IEnumerable<Vec2> pts, bool close) => "M" + string.Join(" L", pts.Select(P)) + (close ? " Z" : "");
        string F(double v) => v.ToString("0.##", CultureInfo.InvariantCulture);
        sb.Append($"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"{F(w)}\" height=\"{F(h)}\">");
        sb.Append($"<rect width=\"{F(w)}\" height=\"{F(h)}\" fill=\"#4fa9c8\"/>");
        sb.Append($"<path d=\"{Path_(c.Land.Points, true)}\" fill=\"#efe3c8\"/>");
        foreach (var a in c.Areas.Where(a => a.Kind != "pool")) sb.Append($"<path d=\"{Path_(a.Polygon, true)}\" fill=\"{AreaColour.GetValueOrDefault(a.Kind, "#ccc")}\"/>");
        foreach (var hd in c.Hoods) sb.Append($"<path d=\"{Path_(hd.Polygon, true)}\" fill=\"#fbf5ea\" opacity=\"0.7\"/>");
        foreach (var a in c.Areas.Where(a => AreaDef.WaterKinds.Contains(a.Kind))) sb.Append($"<path d=\"{Path_(a.Polygon, true)}\" fill=\"{AreaColour[a.Kind]}\"/>");
        var order = new[] { RoadKind.Channel, RoadKind.Lane, RoadKind.Street, RoadKind.Avenue, RoadKind.Boulevard, RoadKind.Freeway };
        var fill = new Dictionary<RoadKind, string> { [RoadKind.Channel] = "#d8d2c6", [RoadKind.Lane] = "#fbf3e2", [RoadKind.Street] = "#ffffff", [RoadKind.Avenue] = "#fff6e4", [RoadKind.Boulevard] = "#ffe9c8", [RoadKind.Freeway] = "#f2a444" };
        foreach (var k in order)
            foreach (var r in c.Roads.Where(r => r.Kind == k))
                sb.Append($"<path d=\"{Path_(r.Points, r.Closed)}\" stroke=\"{fill[k]}\" stroke-width=\"{F(Math.Max(0.8, r.Width * s))}\" fill=\"none\" stroke-linejoin=\"round\" stroke-linecap=\"round\"/>");
        foreach (var b in c.Buildings) sb.Append($"<path d=\"{Path_(b.Corners, true)}\" fill=\"{b.Colour}\" stroke=\"#6b4a3a\" stroke-width=\"0.3\"/>");
        foreach (var a in c.Areas.Where(a => a.Kind == "pool")) sb.Append($"<path d=\"{Path_(a.Polygon, true)}\" fill=\"#7ed3e6\"/>");
        foreach (var l in c.Landmarks)
        {
            sb.Append($"<path d=\"{Path_(l.Corners, true)}\" fill=\"{l.Colour}\" stroke=\"#2b1d16\" stroke-width=\"1.2\"/>");
            var p = P(l.At).Split(',');
            sb.Append($"<text x=\"{p[0]}\" y=\"{p[1]}\" font-family=\"Nunito\" font-weight=\"900\" font-size=\"11\" fill=\"#2b1d16\" stroke=\"#fff6e4\" stroke-width=\"2.5\" paint-order=\"stroke\" text-anchor=\"middle\">{System.Security.SecurityElement.Escape(l.Name.En)}</text>");
        }
        foreach (var pl in c.Places.Values.Where(p => p.Landmark is null))
        {
            var p = P(pl.At).Split(',');
            sb.Append($"<circle cx=\"{p[0]}\" cy=\"{p[1]}\" r=\"4\" fill=\"#e55aa0\"/><text x=\"{p[0]}\" y=\"{p[1]}\" dy=\"-6\" font-family=\"Nunito\" font-size=\"9\" fill=\"#a0285e\" text-anchor=\"middle\">{pl.Role}</text>");
        }
        sb.Append("</svg>");
        return sb.ToString();
    }
}
