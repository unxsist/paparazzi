using Godot;

namespace Flash.Ui;

/// <summary>Fonts, colours and the game's theme. Diegetic: a phone, a camera, a tabloid.</summary>
public static class UiStyle
{
    public static readonly Color Ink = new("#1d1a17");
    public static readonly Color Paper = new("#f4ede0");
    public static readonly Color Cream = new("#fff7e8");
    public static readonly Color Tabloid = new("#d7262e");
    public static readonly Color Gold = new("#f2b544");
    public static readonly Color Teal = new("#2bb3a3");
    public static readonly Color Glass = new(0.08f, 0.07f, 0.07f, 0.72f);

    private static FontFile? _nunito, _anton, _mono;
    public static FontFile NunitoFile => _nunito ??= GD.Load<FontFile>("res://assets/fonts/Nunito-Variable.ttf");
    public static FontFile Anton => _anton ??= GD.Load<FontFile>("res://assets/fonts/Anton-Regular.ttf");
    public static FontFile Mono => _mono ??= GD.Load<FontFile>("res://assets/fonts/IBMPlexMono-Medium.ttf");

    private static readonly Dictionary<int, FontVariation> Weights = new();
    public static Font Nunito(int weight = 700)
    {
        if (Weights.TryGetValue(weight, out var f)) return f;
        f = new FontVariation { BaseFont = NunitoFile };
        var tag = TextServerManager.GetPrimaryInterface().NameToTag("wght");
        f.VariationOpentype = new Godot.Collections.Dictionary { { tag, weight } };
        Weights[weight] = f;
        return f;
    }

    public static LabelSettings Text(Font font, int size, Color colour, int outline = 0, Color? outlineColour = null, int shadow = 0) => new()
    {
        Font = font, FontSize = size, FontColor = colour, OutlineSize = outline, OutlineColor = outlineColour ?? new Color(0, 0, 0, 0.6f),
        ShadowSize = shadow, ShadowColor = new Color(0, 0, 0, 0.35f), ShadowOffset = new Vector2(0, 2),
    };

    public static StyleBoxFlat Box(Color bg, int radius = 14, int pad = 12, Color? border = null, int borderWidth = 0) => new()
    {
        BgColor = bg, CornerRadiusTopLeft = radius, CornerRadiusTopRight = radius, CornerRadiusBottomLeft = radius, CornerRadiusBottomRight = radius,
        ContentMarginLeft = pad, ContentMarginRight = pad, ContentMarginTop = pad * 0.6f, ContentMarginBottom = pad * 0.6f,
        BorderColor = border ?? Colors.Transparent, BorderWidthLeft = borderWidth, BorderWidthRight = borderWidth, BorderWidthTop = borderWidth, BorderWidthBottom = borderWidth,
        ShadowColor = new Color(0, 0, 0, 0.18f), ShadowSize = 6, ShadowOffset = new Vector2(0, 3), AntiAliasing = true,
    };

    public static Theme Build()
    {
        var t = new Theme { DefaultFont = Nunito(700), DefaultFontSize = 20 };
        t.SetStylebox("normal", "Button", Box(Ink, 12, 14));
        t.SetStylebox("hover", "Button", Box(new Color("#3a332d"), 12, 14));
        t.SetStylebox("pressed", "Button", Box(Tabloid, 12, 14));
        t.SetStylebox("disabled", "Button", Box(new Color(0.3f, 0.28f, 0.26f, 0.5f), 12, 14));
        t.SetStylebox("focus", "Button", new StyleBoxEmpty());
        t.SetColor("font_color", "Button", Cream);
        t.SetColor("font_hover_color", "Button", Colors.White);
        t.SetColor("font_pressed_color", "Button", Colors.White);
        t.SetColor("font_disabled_color", "Button", new Color(1, 1, 1, 0.45f));
        t.SetColor("font_color", "Label", Ink);
        return t;
    }
}
