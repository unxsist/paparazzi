using Flash.Sim.Content;

namespace Flash.Tests;

/// <summary>Finds the repo's content directory from the test binary's location.</summary>
public static class TestContent
{
    public static string Dir
    {
        get
        {
            var dir = new DirectoryInfo(AppContext.BaseDirectory);
            while (dir is not null && !Directory.Exists(Path.Combine(dir.FullName, "content", "celebs"))) dir = dir.Parent;
            return dir is null ? throw new DirectoryNotFoundException("content/ not found above " + AppContext.BaseDirectory) : Path.Combine(dir.FullName, "content");
        }
    }

    private static ContentDb? _db;
    public static ContentDb Db => _db ??= ContentDb.Load(Dir);
}
