namespace Flash.Sim.Content;

/// <summary>The string tables (content/strings/*.csv: key, then a column per locale), for checks; the game loads them into Godot's TranslationServer.</summary>
public static class StringTable
{
    /// <summary>Every key with its text per locale.</summary>
    public static Dictionary<string, Dictionary<string, string>> Load(string dir)
    {
        var table = new Dictionary<string, Dictionary<string, string>>();
        if (!Directory.Exists(dir)) return table;
        foreach (var file in Directory.GetFiles(dir, "*.csv").OrderBy(f => f, StringComparer.Ordinal))
        {
            var lines = File.ReadAllLines(file);
            if (lines.Length == 0) continue;
            var header = Split(lines[0]);
            foreach (var line in lines.Skip(1))
            {
                if (string.IsNullOrWhiteSpace(line)) continue;
                var cells = Split(line);
                var row = table[cells[0]] = new Dictionary<string, string>();
                for (var c = 1; c < header.Count && c < cells.Count; c++) row[header[c]] = cells[c];
            }
        }
        return table;
    }

    /// <summary>Problems: keys without English or Dutch.</summary>
    public static List<string> Validate(Dictionary<string, Dictionary<string, string>> table) =>
        table.Where(kv => !kv.Value.TryGetValue("en", out var en) || en.Length == 0 || !kv.Value.TryGetValue("nl", out var nl) || nl.Length == 0)
            .Select(kv => $"strings: '{kv.Key}' needs English and Dutch").ToList();

    /// <summary>Minimal CSV, as the game reads it: commas separate, double quotes wrap, doubled quotes escape.</summary>
    public static List<string> Split(string line)
    {
        var cells = new List<string>();
        var cur = new System.Text.StringBuilder();
        var quoted = false;
        for (var i = 0; i < line.Length; i++)
        {
            var ch = line[i];
            if (quoted)
            {
                if (ch == '"' && i + 1 < line.Length && line[i + 1] == '"') { cur.Append('"'); i++; }
                else if (ch == '"') quoted = false;
                else cur.Append(ch);
            }
            else if (ch == '"') quoted = true;
            else if (ch == ',') { cells.Add(cur.ToString()); cur.Clear(); }
            else cur.Append(ch);
        }
        cells.Add(cur.ToString());
        return cells;
    }
}
