using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Economy;
using Flash.Sim.Photo;

// `flash`: content validation and headless checks.
//   flash content validate <dir>   exit 1 and list problems if the content is invalid
//   flash content summary <dir>    the cast, outlets and lenses at a glance, with example prices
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
            foreach (var p in problems) Console.Error.WriteLine($"content: {p}");
            Console.WriteLine(problems.Count == 0
                ? $"content: ok ({db.Celebs.Count} celebs, {db.Moments.Count} moments, {db.Outlets.Count} outlets, {db.Lenses.Count} lenses)"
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
Console.Error.WriteLine("usage: flash content validate <dir> | flash content summary <dir>");
return 2;
