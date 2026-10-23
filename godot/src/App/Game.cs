using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Flash.Sim.Save;
using Flash.Sim.Story;
using Godot;
using FileAccess = Godot.FileAccess;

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
    /// <summary>A conversation, a message or a choice is on screen (Story.MissionDirector): Lou stands and listens.</summary>
    public bool Talking { get; set; }
    /// <summary>The player steers Lou: in play and nobody talking.</summary>
    public bool HasControl => InPlay && !Talking;

    /// <summary>The story's missions and contacts (content/missions, content/contacts.jsonc).</summary>
    public MissionLibrary Missions { get; private set; } = null!;
    /// <summary>The kinds of daily job (content/jobs.jsonc): briefs and sightings.</summary>
    public JobDefs Jobs { get; private set; } = new();
    /// <summary>The story so far: saved with the game, a fresh one for a new game.</summary>
    public MissionBook Story { get; private set; } = new();
    /// <summary>Where a loaded game had Lou (world metres); null for a new game: he starts at home.</summary>
    public Vector3? SavedLou { get; private set; }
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

    /// <summary>
    /// The playthrough's county (World.County, docs/DESIGN.md section 2): kept in the save, so the
    /// county is the same every time you come back; a new game makes a new one. Harness runs use 1
    /// (or --seed n) so captures compare.
    /// </summary>
    public ulong CountySeed { get; private set; }
    public event Action<ulong>? CountySeedChanged;
    private bool _countyUsed;

    private void SetCountySeed(ulong seed)
    {
        if (seed == CountySeed) return;
        CountySeed = seed;
        CountySeedChanged?.Invoke(seed);
    }

    private static ulong FreshSeed() => ((ulong)DateTime.UtcNow.Ticks * 0x9E3779B97F4A7C15UL) ^ ((ulong)GD.Randi() << 32 | GD.Randi());

    [Signal] public delegate void MoneyChangedEventHandler(int money);
    [Signal] public delegate void PhotoTakenEventHandler(int photoId);
    /// <summary>A photo sold: the album entry, the outlet's id, the dollars.</summary>
    public event Action<PhotoEntry, string, int>? PhotoSold;

    public override void _Ready()
    {
        // no blocking full collections while playing: the collector works alongside (a full
        // collection of the county's heap would stop a frame for tens of milliseconds)
        System.Runtime.GCSettings.LatencyMode = System.Runtime.GCLatencyMode.SustainedLowLatency;
        Instance = this;
        var dir = ContentDir();
        Content = ContentDb.Load(dir);
        var problems = Content.Validate();
        foreach (var p in problems) GD.PushWarning($"content: {p}");
        Strings.Load(Path.Combine(dir, "strings"));
        Missions = MissionLibrary.Load(dir);
        Jobs = JobDefs.Load(dir);
        foreach (var p in Missions.Validate(Content, null, new HashSet<string>(Flash.Sim.Content.StringTable.Load(Path.Combine(dir, "strings")).Keys)))
            GD.PushWarning($"missions: {p}");
        var version = Path.Combine(dir, "version.txt");
        if (File.Exists(version)) Version = File.ReadAllText(version).Trim();
        Settings.Load();
        CountySeed = StartingSeed();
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
        using var perfTimer = global::Flash.App.Perf.Time("Game.frame");
        if (ClockRunning && !Talking) Clock.Advance(delta);   // conversations take no time
    }

    private const string SaveDir = "user://save";
    private const string SavePath = SaveDir + "/game.json";

    /// <summary>There is a saved game to continue.</summary>
    public static bool HasSave => FileAccess.FileExists(SavePath);

    /// <summary>Writes the game (the title's Continue picks it up): the state as JSON, each photo's picture as a PNG beside it.</summary>
    public void Save()
    {
        if (Settings.Harness) return;
        DirAccess.MakeDirRecursiveAbsolute(SaveDir);
        var lou = Flash.Player.Player.Instance?.GlobalPosition;
        var state = new SaveState(SaveState.CurrentVersion, Clock.Now, Money, LensId, Album.Photos.ToList(), CountySeed, Flash.Sim.World.CountyGenerator.Version,
            Story, lou is { } l ? new double[] { l.X, l.Y, l.Z } : null);
        using (var f = FileAccess.Open(SavePath, FileAccess.ModeFlags.Write))
        {
            if (f is null) { GD.PushWarning($"save: cannot write {SavePath}: {FileAccess.GetOpenError()}"); return; }
            f.StoreString(state.ToJson());
        }
        // the pictures, rewritten each time (a new game reuses ids), and the old ones cleared away
        foreach (var (id, picture) in Pictures) picture.GetImage().SavePng($"{SaveDir}/photo_{id}.png");
        foreach (var f in DirAccess.GetFilesAt(SaveDir))
            if (f.StartsWith("photo_") && int.TryParse(f[6..^4], out var id) && !Pictures.ContainsKey(id))
                DirAccess.RemoveAbsolute($"{SaveDir}/{f}");
    }

    /// <summary>The county on the title screen: the saved game's (Continue shows the city you left), or a new one.</summary>
    private static ulong StartingSeed()
    {
        var args = OS.GetCmdlineUserArgs();
        var i = Array.IndexOf(args, "--seed");
        if (i >= 0 && i + 1 < args.Length && ulong.TryParse(args[i + 1], out var forced)) return forced;
        if (Settings.Harness) return 1;
        if (HasSave && SaveState.FromJson(FileAccess.GetFileAsString(SavePath)) is { CountySeed: > 0 } s) return s.CountySeed;
        return FreshSeed();
    }

    /// <summary>Loads the saved game; false when there is none or it cannot be read.</summary>
    public bool Load()
    {
        if (!HasSave) return false;
        var state = SaveState.FromJson(FileAccess.GetFileAsString(SavePath));
        if (state is null) { GD.PushWarning($"save: {SavePath} is not a save this version can read"); return false; }
        if (state.CountySeed > 0 && state.CountyVersion != Flash.Sim.World.CountyGenerator.Version)
            GD.Print($"save: its county was made by generator version {state.CountyVersion}; this build makes version {Flash.Sim.World.CountyGenerator.Version} from the same seed (before 1.0 the county may change between builds)");
        NewGame(state.CountySeed > 0 ? state.CountySeed : null);
        Clock = new Clock(state.Now);
        Money = state.Money;
        if (Content.Lenses.ContainsKey(state.LensId)) LensId = state.LensId;
        if (state.Story is not null) Story = state.Story;
        SavedLou = state.Lou is [var x, var y, var z] ? new Vector3((float)x, (float)y, (float)z) : null;
        var kept = new List<PhotoEntry>();
        foreach (var p in state.Photos)
        {
            var path = $"{SaveDir}/photo_{p.Id}.png";
            var img = FileAccess.FileExists(path) ? Image.LoadFromFile(ProjectSettings.GlobalizePath(path)) : null;
            if (img is null) continue;   // a photo without its picture is dropped
            Pictures[p.Id] = ImageTexture.CreateFromImage(img);
            kept.Add(p);
        }
        Album.Restore(kept);
        EmitSignal(SignalName.MoneyChanged, Money);
        return true;
    }

    public override void _Notification(int what)
    {
        // closing the window mid-game saves it
        if (what == NotificationWMCloseRequest && InPlay) Save();
    }

    /// <summary>
    /// A fresh day one: the morning clock, no photos, the starting cash and camera, and a county:
    /// the one given (a loaded game's), else the one on the title screen the first time, a new one after.
    /// </summary>
    public void NewGame(ulong? countySeed = null)
    {
        SetCountySeed(countySeed ?? (Settings.Harness || !(_countyUsed || HasSave) ? CountySeed : FreshSeed()));
        _countyUsed = true;
        Clock = new Clock(Start);
        ClockRunning = true;
        Album = new Album();
        Pictures.Clear();
        Flash.Npc.Pedestrian.PhoneShots.Clear();
        Rng = new Rng(20261011);
        Money = 20;
        LensId = "grandpa_compact";
        Story = new MissionBook();
        SavedLou = null;
        Talking = false;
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

    public void Sell(int photoId, string outlet, int dollars)
    {
        Album.MarkSold(photoId);
        Money += dollars;
        Flash.Audio.Sounds.Play("till", -6);
        EmitSignal(SignalName.MoneyChanged, Money);
        PhotoSold?.Invoke(Album.Photos.First(p => p.Id == photoId), outlet, dollars);
    }

    /// <summary>Money in or out that is not a sale (a mission's fee, the rent).</summary>
    public void AddMoney(int dollars)
    {
        if (dollars == 0) return;
        Money += dollars;
        EmitSignal(SignalName.MoneyChanged, Money);
    }
}
