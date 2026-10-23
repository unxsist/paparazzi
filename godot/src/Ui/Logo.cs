using Godot;

namespace Flash.Ui;

/// <summary>
/// The title logo: the artwork at res://assets/ui/logo.png (Lou on the FLASH!
/// lockup) with its two flashes, his camera's and the exclamation dot,
/// going off every few seconds; without the artwork a typographic stand-in: FLASH! in Anton with
/// a starburst behind the exclamation mark.
/// </summary>
public partial class Logo : Control
{
    public const string ArtPath = "res://assets/ui/logo.png";
    /// <summary>Where the artwork's flashes are, as fractions of its size: the camera, the "!" dot.</summary>
    private static readonly Vector2[] Flashes = { new(0.43f, 0.19f), new(0.845f, 0.71f) };

    private Label? _word;
    private Control? _glow;
    private double _t;

    public override void _Ready()
    {
        if (CustomMinimumSize == Vector2.Zero) CustomMinimumSize = new Vector2(640, 250);
        MouseFilter = MouseFilterEnum.Ignore;
        if (ResourceLoader.Exists(ArtPath))
        {
            var art = new TextureRect
            {
                Texture = GD.Load<Texture2D>(ArtPath), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered, MouseFilter = MouseFilterEnum.Ignore,
                TextureFilter = TextureFilterEnum.LinearWithMipmaps,
            };
            art.SetAnchorsPreset(LayoutPreset.FullRect);
            AddChild(art);
            // the flashes: light added on top of the artwork
            _glow = new Control { MouseFilter = MouseFilterEnum.Ignore, Material = new CanvasItemMaterial { BlendMode = CanvasItemMaterial.BlendModeEnum.Add } };
            _glow.SetAnchorsPreset(LayoutPreset.FullRect);
            _glow.Draw += DrawFlashes;
            AddChild(_glow);
            return;
        }
        _word = new Label
        {
            Text = "FLASH!", Position = new Vector2(0, -18),
            LabelSettings = new LabelSettings
            {
                Font = UiStyle.Anton, FontSize = 196, FontColor = UiStyle.Cream,
                OutlineSize = 22, OutlineColor = UiStyle.Ink,
                ShadowSize = 0, ShadowColor = UiStyle.Tabloid, ShadowOffset = new Vector2(10, 12),
            },
        };
        AddChild(_word);
    }

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Logo.frame");
        _t += delta;
        if (_word is not null) QueueRedraw();
        _glow?.QueueRedraw();
    }

    /// <summary>A pop of light every few seconds, the camera first and the dot a beat later.</summary>
    private void DrawFlashes()
    {
        if (_glow is null) return;
        var art = Size;
        var scale = Mathf.Min(art.X / 1101f, art.Y / 664f);       // the artwork's own aspect, centred
        var drawn = new Vector2(1101, 664) * scale;
        var origin = (art - drawn) / 2;
        for (var i = 0; i < Flashes.Length; i++)
        {
            var cycle = (float)((_t + 3.6 - i * 0.22) % 3.6);
            var a = cycle < 0.5f ? Mathf.Sin(cycle / 0.5f * Mathf.Pi) : 0f;
            if (a <= 0) continue;
            var c = origin + Flashes[i] * drawn;
            for (var k = 5; k >= 1; k--)
                _glow.DrawCircle(c, k * 14 * scale * 3.2f * (0.6f + 0.4f * a), new Color(1f, 0.85f, 0.55f, 0.05f * a));
            _glow.DrawCircle(c, 18 * scale * 3.2f * a, new Color(1, 1, 1, 0.5f * a));
        }
    }

    public override void _Draw()
    {
        if (_word is null) return;
        // The stand-in's flash behind the "!": a gold burst with a white core, firing every few seconds.
        var centre = new Vector2(_word.Size.X - 40, 92);
        var cycle = (float)(_t % 3.2);
        var pop = cycle < 0.18f ? 1f + 0.35f * Mathf.Sin(cycle / 0.18f * Mathf.Pi) : 1f;
        var spin = (float)_t * 0.15f;
        DrawBurst(centre, 150 * pop, 96 * pop, 14, spin, new Color(UiStyle.Gold, 0.95f));
        DrawBurst(centre, 92 * pop, 58 * pop, 14, spin + 0.11f, new Color(1f, 0.97f, 0.86f, 0.95f));
    }

    private void DrawBurst(Vector2 c, float outer, float inner, int spikes, float angle, Color colour)
    {
        var pts = new Vector2[spikes * 2];
        for (var i = 0; i < pts.Length; i++)
        {
            var a = angle + i * Mathf.Pi / spikes;
            var r = i % 2 == 0 ? outer : inner;
            pts[i] = c + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * r;
        }
        DrawColoredPolygon(pts, colour);
    }
}
