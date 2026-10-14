using Godot;

namespace Flash.Ui;

/// <summary>A polaroid: a cream frame with a drop shadow, a coloured backdrop and a picture (a live portrait), tilted.</summary>
public partial class Polaroid : Control
{
    public Texture2D? Photo { get; set; }
    public Color Top { get; set; } = new("#ff6fb1");
    public Color Bottom { get; set; } = new("#4b2780");
    public float Tilt { get; set; }

    private const float W = 232, H = 274, Margin = 14;
    private StyleBoxFlat _frame = null!;
    private GradientTexture2D _backdrop = null!;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        CustomMinimumSize = Size = new Vector2(W, H);
        PivotOffset = Size / 2;
        RotationDegrees = Tilt;
        _frame = UiStyle.Box(new Color("#fbf7ee"), 3, 0);
        _frame.ShadowSize = 16; _frame.ShadowColor = new Color(0, 0, 0, 0.5f); _frame.ShadowOffset = new Vector2(5, 10);
        _backdrop = new GradientTexture2D
        {
            Width = 64, Height = 64, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.35f), FillTo = new Vector2(1.1f, 1.1f),
            Gradient = new Gradient { Offsets = new[] { 0f, 1f }, Colors = new[] { Top, Bottom } },
        };
    }

    public override void _Draw()
    {
        DrawStyleBox(_frame, new Rect2(Vector2.Zero, Size));
        var photo = new Rect2(Margin, Margin, W - 2 * Margin, W - 2 * Margin);
        DrawTextureRect(_backdrop, photo, false);
        // a few soft lights behind the subject, like a night street out of focus
        var rng = new RandomNumberGenerator { Seed = (ulong)(Top.ToRgba32() ^ 0x5eed) };
        for (var i = 0; i < 9; i++)
        {
            var c = new Vector2(photo.Position.X + rng.RandfRange(0, photo.Size.X), photo.Position.Y + rng.RandfRange(0, photo.Size.Y * 0.7f));
            DrawCircle(c, rng.RandfRange(6, 18), new Color(1, rng.RandfRange(0.75f, 1f), rng.RandfRange(0.6f, 0.95f), rng.RandfRange(0.12f, 0.3f)));
        }
        if (Photo is not null) DrawTextureRect(Photo, photo, false);
        DrawRect(photo, new Color(0, 0, 0, 0.18f), false, 1.5f);
    }
}

/// <summary>The press pass's red lanyard (its own layer, so it can run behind the polaroids): a strap through the given points.</summary>
public partial class Lanyard : Control
{
    public Vector2[] Through { get; set; } = Array.Empty<Vector2>();

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; }

    public override void _Draw()
    {
        if (Through.Length < 3) return;
        var curve = new Curve2D();
        for (var i = 0; i < Through.Length; i++)
        {
            var prev = Through[Math.Max(0, i - 1)]; var next = Through[Math.Min(Through.Length - 1, i + 1)];
            var tangent = (next - prev) * 0.25f;
            curve.AddPoint(Through[i], -tangent, tangent);
        }
        var pts = curve.Tessellate();
        DrawPolyline(pts, new Color("#5a0e12"), 19, true);
        DrawPolyline(pts, new Color("#c8202a"), 14, true);
        DrawPolyline(pts.Select(p => p + new Vector2(-2, -2)).ToArray(), new Color(1, 1, 1, 0.16f), 2, true);
    }
}

/// <summary>Lou's press pass: PRESS, his picture, his name and a scrawl, on a metal clip (the strap is a Lanyard behind).</summary>
public partial class PressPass : Control
{
    public Texture2D? Photo { get; set; }
    public float Tilt { get; set; } = -8f;

    private const float W = 166, H = 212;
    private StyleBoxFlat _card = null!, _header = null!;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        CustomMinimumSize = Size = new Vector2(W, H);
        PivotOffset = new Vector2(W / 2, 0);
        RotationDegrees = Tilt;
        _card = UiStyle.Box(new Color("#f7f2e8"), 10, 0);
        _card.ShadowSize = 14; _card.ShadowColor = new Color(0, 0, 0, 0.5f); _card.ShadowOffset = new Vector2(4, 8);
        _header = UiStyle.Box(UiStyle.Tabloid, 10, 0); _header.ShadowSize = 0;
        _header.CornerRadiusBottomLeft = _header.CornerRadiusBottomRight = 0;
    }

    public override void _Draw()
    {
        // the clip
        DrawRect(new Rect2(W / 2 - 9, -22, 18, 26), new Color("#9aa1a8"));
        DrawRect(new Rect2(W / 2 - 9, -22, 18, 26), new Color("#5d646b"), false, 2);
        DrawRect(new Rect2(W / 2 - 22, 8, 44, 8), new Color(0, 0, 0, 0.18f));
        // the card
        DrawStyleBox(_card, new Rect2(0, 0, W, H));
        DrawStyleBox(_header, new Rect2(0, 0, W, 50));
        DrawRect(new Rect2(W / 2 - 22, 9, 44, 7), new Color("#f7f2e8"));   // the slot
        DrawString(UiStyle.Anton, new Vector2(0, 46), "PRESS", HorizontalAlignment.Center, W, 34, Colors.White);
        var photo = new Rect2(14, 62, 70, 86);
        DrawRect(photo, new Color("#d9d2c4"));
        if (Photo is not null) DrawTextureRect(Photo, photo, false);
        DrawRect(photo, new Color(0, 0, 0, 0.25f), false, 1.5f);
        DrawString(UiStyle.Mono, new Vector2(92, 76), "LOU", HorizontalAlignment.Left, -1, 13, UiStyle.Ink);
        DrawString(UiStyle.Mono, new Vector2(92, 92), "MARCONI", HorizontalAlignment.Left, -1, 13, UiStyle.Ink);
        DrawString(UiStyle.Mono, new Vector2(92, 110), "PHOTO", HorizontalAlignment.Left, -1, 10, new Color(UiStyle.Ink, 0.6f));
        // a scrawled signature and a barcode
        var sig = new[] { new Vector2(92, 140), new Vector2(100, 126), new Vector2(104, 142), new Vector2(112, 128), new Vector2(118, 141), new Vector2(128, 130), new Vector2(150, 138) };
        DrawPolyline(sig, new Color("#1f3d8a"), 2, true);
        for (var x = 16f; x < W - 16; x += 4)
            DrawLine(new Vector2(x, 166), new Vector2(x, 196), UiStyle.Ink, (int)(x * 7) % 3 == 0 ? 2.5f : 1.2f);
    }
}

/// <summary>A strip of film: dark stock, sprocket holes down both edges, frames that may hold pictures (dimmed amber).</summary>
public partial class FilmStrip : Control
{
    public float Length { get; set; } = 600;
    public float Thickness { get; set; } = 74;
    public Texture2D[] Pictures { get; set; } = Array.Empty<Texture2D>();
    public float Tilt { get; set; }

    private StyleBoxFlat _hole = null!;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        CustomMinimumSize = Size = new Vector2(Thickness, Length);
        RotationDegrees = Tilt;
        _hole = UiStyle.Box(new Color("#d8c9a6"), 3, 0); _hole.ShadowSize = 0;
    }

    public override void _Draw()
    {
        DrawRect(new Rect2(0, 0, Thickness, Length), new Color("#1b120c"));
        DrawRect(new Rect2(0, 0, Thickness, Length), new Color(1, 0.8f, 0.5f, 0.08f), false, 2);
        for (var y = 8f; y < Length - 12; y += 22)
        {
            DrawStyleBox(_hole, new Rect2(5, y, 10, 13));
            DrawStyleBox(_hole, new Rect2(Thickness - 15, y, 10, 13));
        }
        var i = 0;
        for (var y = 14f; y < Length - 70; y += 76, i++)
        {
            var frame = new Rect2(21, y, Thickness - 42, 64);
            DrawRect(frame, new Color("#3a2416"));
            if (Pictures.Length > 0) DrawTextureRect(Pictures[i % Pictures.Length], frame, false, new Color(1f, 0.72f, 0.42f, 0.55f));
            DrawRect(frame, new Color(1, 0.75f, 0.45f, 0.18f), false, 1);
        }
    }
}

/// <summary>A key cap with a label beside it (the menus' hints): a glyph or short key name in an outlined rounded box.</summary>
public partial class KeyHint : HBoxContainer
{
    public string Key { get; set; } = "ESC";
    public string? Glyph { get; set; }
    private Label? _label;
    private string _caption = "";
    public string Caption { get => _caption; set { _caption = value; if (_label is not null) _label.Text = value; } }

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        AddThemeConstantOverride("separation", 10);
        var cap = new PanelContainer { CustomMinimumSize = new Vector2(34, 30), MouseFilter = MouseFilterEnum.Ignore };
        var box = UiStyle.Box(new Color(0, 0, 0, 0.35f), 6, 6, new Color(UiStyle.Cream, 0.8f), 2); box.ShadowSize = 0;
        cap.AddThemeStyleboxOverride("panel", box);
        if (Glyph is not null) cap.AddChild(new Icon { Glyph = Glyph, CustomMinimumSize = new Vector2(20, 20), Colour = UiStyle.Cream });
        else cap.AddChild(new Label { Text = Key, HorizontalAlignment = HorizontalAlignment.Center, LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 12, UiStyle.Cream) });
        AddChild(cap);
        _label = new Label { Text = _caption, VerticalAlignment = VerticalAlignment.Center, LabelSettings = UiStyle.Text(UiStyle.Nunito(700), 18, UiStyle.Cream, 0, null, 4) };
        AddChild(_label);
    }
}
