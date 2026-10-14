using Godot;

namespace Flash.Ui;

/// <summary>
/// The title logo: the artwork at res://assets/ui/logo.png when there is one, otherwise a typographic stand-in: FLASH! in
/// Anton, cream with an ink outline and a tabloid-red drop, a camera-flash starburst going off
/// behind the exclamation mark.
/// </summary>
public partial class Logo : Control
{
    public const string ArtPath = "res://assets/ui/logo.png";

    private Label? _word;
    private double _t;

    public override void _Ready()
    {
        CustomMinimumSize = new Vector2(640, 250);
        MouseFilter = MouseFilterEnum.Ignore;
        if (ResourceLoader.Exists(ArtPath))
        {
            var art = new TextureRect
            {
                Texture = GD.Load<Texture2D>(ArtPath), ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
                StretchMode = TextureRect.StretchModeEnum.KeepAspect, MouseFilter = MouseFilterEnum.Ignore,
            };
            art.SetAnchorsPreset(LayoutPreset.FullRect);
            AddChild(art);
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
        if (_word is null) return;
        _t += delta;
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_word is null) return;
        // The flash behind the "!": a gold burst with a white core, firing every few seconds.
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
