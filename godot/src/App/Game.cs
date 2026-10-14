using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Godot;

namespace Flash.App;

/// <summary>
/// The one game state (autoload "Game"): content, clock, album, money, strings, settings.
/// Everything the sim owns lives here; scenes read it and submit to it. It outlives the street
/// scene, which the main menu reloads for a new game (NewGame resets the state).
/// </summary>
public partial class Game : Node
{
    public static Game Instance { get; private set; } = null!;

    public ContentDb Content { get; private set; } = null!;
    public static readonly GameTime Start = GameTime.At(0, 11, 30);

    public Clock Clock { get; set; } = new(Start);
    /// <summary>The clock stands still on the title screen.</summary>
    public bool ClockRunning { get; set; } = true;
    /// <summary>Lou takes input (false on the title screen; the pause menu pauses the tree instead).</summary>
    public bool InPlay { get; set; } = true;
    public Album Album { get; private set; } = new();
    public Rng Rng { get; private set; } = new(20261011);
    public int Money { get; set; } = 20;
    public string Locale => Settings.Current.Locale;
    public string LensId { get; set; } = "grandpa_compact";
    /// <summary>The build's tag (content/version.txt, written by scripts/export.sh), or "dev".</summary>
    public string Version { get; private set; } = "dev";
    public LensDef Lens => Content.Lenses[LensId];

    /// <summary>Photos as pictures, by album entry id.</summary>
    public Dictionary<int, ImageTexture> Pictures { get; } = new();

    [Signal] public delegate void MoneyChangedEventHandler(int money);
    [Signal] public delegate void PhotoTakenEventHandler(int photoId);

    public override void _Ready()
    {
        Instance = this;
        var dir = ContentDir();
        Content = ContentDb.Load(dir);
        var problems = Content.Validate();
        foreach (var p in problems) GD.PushWarning($"content: {p}");
        Strings.Load(Path.Combine(dir, "strings"));
        var version = Path.Combine(dir, "version.txt");
        if (File.Exists(version)) Version = File.ReadAllText(version).Trim();
        Settings.Load();
        // Controls under a CanvasLayer (the HUD, the album, the menus) never see the window's theme:
        // they fall back to Godot's default theme, so the game's theme is merged into that.
        var theme = Flash.Ui.UiStyle.Build();
        GetTree().Root.Theme = theme;
        var fallback = ThemeDB.GetDefaultTheme();
        fallback.MergeWith(theme);
        fallback.DefaultFont = theme.DefaultFont; fallback.DefaultFontSize = theme.DefaultFontSize;
        ThemeDB.FallbackFont = theme.DefaultFont; ThemeDB.FallbackFontSize = theme.DefaultFontSize;
        GD.Print($"content: {Content.Celebs.Count} celebs, {Content.Moments.Count} moments, {Content.Outlets.Count} outlets from {dir}; locale {Locale}");
    }

    public override void _Process(double delta)
    {
        if (ClockRunning) Clock.Advance(delta);
    }

    /// <summary>A fresh day one: the morning clock, no photos, the starting cash and camera.</summary>
    public void NewGame()
    {
        Clock = new Clock(Start);
        ClockRunning = true;
        Album = new Album();
        Pictures.Clear();
        Flash.Npc.Pedestrian.PhoneShots.Clear();
        Rng = new Rng(20261011);
        Money = 20;
        LensId = "grandpa_compact";
        EmitSignal(SignalName.MoneyChanged, Money);
    }

    /// <summary>`../content` next to the Godot project in development, `content/` next to the executable in an export
    /// (scripts/export.sh); on macOS inside the app bundle, `Flash.app/Contents/Resources/content`, so the signed bundle
    /// is self-contained.</summary>
    public static string ContentDir()
    {
        if (!OS.HasFeature("template"))
            return Path.GetFullPath(Path.Combine(ProjectSettings.GlobalizePath("res://"), "..", "content"));
        var exeDir = OS.GetExecutablePath().GetBaseDir();
        if (OS.HasFeature("macos"))
        {
            var bundled = Path.GetFullPath(Path.Combine(exeDir, "..", "Resources", "content"));
            if (Directory.Exists(bundled)) return bundled;
        }
        return Path.Combine(exeDir, "content");
    }

    public PhotoEntry AddPhoto(PhotoScore score, ImageTexture picture)
    {
        var entry = Album.Add(score);
        Pictures[entry.Id] = picture;
        EmitSignal(SignalName.PhotoTaken, entry.Id);
        return entry;
    }

    public void Sell(int photoId, int dollars)
    {
        Album.MarkSold(photoId);
        Money += dollars;
        EmitSignal(SignalName.MoneyChanged, Money);
    }
}
