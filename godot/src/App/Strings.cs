using Godot;

namespace Flash.App;

/// <summary>Loads `content/strings/*.csv` (key,en,nl,...) into the TranslationServer so `Tr()` works.</summary>
public static class Strings
{
    public static void Load(string dir)
    {
        if (!Directory.Exists(dir)) { GD.PushWarning($"strings: no directory {dir}"); return; }
        var byLocale = new Dictionary<string, Translation>();
        foreach (var file in Directory.GetFiles(dir, "*.csv").OrderBy(f => f, StringComparer.Ordinal))
        {
            var lines = File.ReadAllLines(file);
            if (lines.Length == 0) continue;
            var header = SplitCsv(lines[0]);
            for (var i = 1; i < lines.Length; i++)
            {
                if (string.IsNullOrWhiteSpace(lines[i])) continue;
                var cells = SplitCsv(lines[i]);
                for (var c = 1; c < header.Count && c < cells.Count; c++)
                {
                    if (!byLocale.TryGetValue(header[c], out var t))
                    {
                        t = new Translation { Locale = header[c] };
                        byLocale[header[c]] = t;
                    }
                    t.AddMessage(cells[0], cells[c]);
                }
            }
        }
        foreach (var t in byLocale.Values) TranslationServer.AddTranslation(t);
    }

    /// <summary>Minimal CSV: commas separate, double quotes wrap, doubled quotes escape.</summary>
    public static List<string> SplitCsv(string line)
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
