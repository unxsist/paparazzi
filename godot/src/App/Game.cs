using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;
using Godot;

namespace Flash.App;

/// <summary>
/// The one game state (autoload "Game"): content, clock, album, money, strings. Everything the sim
/// owns lives here; scenes read it and submit to it.
/// </summary>
public partial class Game : Node
{
    public static Game Instance { get; private set; } = null!;

    public ContentDb Content { get; private set; } = null!;
    public Clock Clock { get; set; } = new(GameTime.At(0, 11, 30));
    public Album Album { get; } = new();
    public Rng Rng { get; private set; } = new(20261011);
    public int Money { get; set; } = 20;
    public string Locale { get; private set; } = "en";
    public string LensId { get; set; } = "grandpa_compact";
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
        Locale = OS.GetLocaleLanguage() == "nl" ? "nl" : "en";
        TranslationServer.SetLocale(Locale);
        GetTree().Root.Theme = Flash.Ui.UiStyle.Build();
        GD.Print($"content: {Content.Celebs.Count} celebs, {Content.Moments.Count} moments, {Content.Outlets.Count} outlets from {dir}; locale {Locale}");
    }

    public override void _Process(double delta) => Clock.Advance(delta);

    /// <summary>`../content` next to the Godot project in development, `res://data/content` in an export.</summary>
    public static string ContentDir()
    {
        var dev = Path.GetFullPath(Path.Combine(ProjectSettings.GlobalizePath("res://"), "..", "content"));
        if (OS.HasFeature("editor") || Directory.Exists(dev)) return dev;
        return ProjectSettings.GlobalizePath("res://data/content");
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
