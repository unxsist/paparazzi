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
        // Keyboard and gamepad focus shows as a gold outline (the menus are driven without a mouse too).
        t.SetStylebox("focus", "Button", Outline(Gold, 12));
        t.SetColor("font_color", "Button", Cream);
        t.SetColor("font_hover_color", "Button", Colors.White);
        t.SetColor("font_pressed_color", "Button", Colors.White);
        t.SetColor("font_disabled_color", "Button", new Color(1, 1, 1, 0.45f));
        t.SetColor("font_color", "Label", Ink);

        // The menus' big words: flat cream type; hovered or focused, a tabloid-red tag behind it.
        t.SetTypeVariation(TitleButton, "Button");
        var flat = new StyleBoxEmpty { ContentMarginLeft = 18, ContentMarginRight = 22, ContentMarginTop = 2, ContentMarginBottom = 2 };
        var tag = Box(Tabloid, 6, 18); tag.ContentMarginLeft = 18; tag.ContentMarginRight = 22; tag.ContentMarginTop = 2; tag.ContentMarginBottom = 2;
        tag.Skew = new Vector2(0.12f, 0);
        t.SetStylebox("normal", TitleButton, flat);
        t.SetStylebox("hover", TitleButton, tag);
        t.SetStylebox("focus", TitleButton, tag);
        t.SetStylebox("pressed", TitleButton, Box(Gold, 6, 18));
        t.SetFont("font", TitleButton, Anton);
        t.SetFontSize("font_size", TitleButton, 46);
        t.SetColor("font_color", TitleButton, Cream);
        t.SetColor("font_hover_color", TitleButton, Colors.White);
        t.SetColor("font_focus_color", TitleButton, Colors.White);
        t.SetColor("font_hover_pressed_color", TitleButton, Ink);
        t.SetColor("font_pressed_color", TitleButton, Ink);
        t.SetConstant("outline_size", TitleButton, 0);

        // Settings tabs: pills, the open one cream.
        t.SetTypeVariation(TabButton, "Button");
        t.SetStylebox("normal", TabButton, Box(new Color(1, 1, 1, 0.06f), 18, 18));
        t.SetStylebox("hover", TabButton, Box(new Color(1, 1, 1, 0.14f), 18, 18));
        t.SetStylebox("pressed", TabButton, Box(Cream, 18, 18));
        t.SetStylebox("hover_pressed", TabButton, Box(Cream, 18, 18));
        t.SetStylebox("focus", TabButton, Outline(Gold, 18));
        t.SetFont("font", TabButton, Nunito(900));
        t.SetFontSize("font_size", TabButton, 18);
        t.SetColor("font_color", TabButton, Cream);
        t.SetColor("font_pressed_color", TabButton, Ink);
        t.SetColor("font_hover_pressed_color", TabButton, Ink);

        // The steppers' arrows in the settings rows.
        t.SetTypeVariation(ArrowButton, "Button");
        t.SetStylebox("normal", ArrowButton, new StyleBoxEmpty());
        t.SetStylebox("hover", ArrowButton, Box(new Color(1, 1, 1, 0.12f), 8, 8));
        t.SetStylebox("pressed", ArrowButton, Box(Gold, 8, 8));
        t.SetStylebox("focus", ArrowButton, new StyleBoxEmpty());
        t.SetFont("font", ArrowButton, Nunito(900));
        t.SetFontSize("font_size", ArrowButton, 38);
        t.SetColor("font_color", ArrowButton, Gold);
        t.SetColor("font_hover_color", ArrowButton, Colors.White);

        // Sliders: a thin track, the filled part gold.
        var track = new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.16f), ContentMarginTop = 3, ContentMarginBottom = 3, CornerRadiusTopLeft = 3, CornerRadiusTopRight = 3, CornerRadiusBottomLeft = 3, CornerRadiusBottomRight = 3 };
        var fill = (StyleBoxFlat)track.Duplicate(); fill.BgColor = Gold;
        t.SetStylebox("slider", "HSlider", track);
        t.SetStylebox("grabber_area", "HSlider", fill);
        t.SetStylebox("grabber_area_highlight", "HSlider", fill);
        t.SetStylebox("focus", "HSlider", new StyleBoxEmpty());

        // Scroll bars: a slim cream grabber.
        var bar = new StyleBoxFlat { BgColor = new Color(1, 1, 1, 0.05f), ContentMarginLeft = 4, ContentMarginRight = 4, CornerRadiusTopLeft = 4, CornerRadiusTopRight = 4, CornerRadiusBottomLeft = 4, CornerRadiusBottomRight = 4 };
        var grab = (StyleBoxFlat)bar.Duplicate(); grab.BgColor = new Color(Cream, 0.35f);
        var grabHi = (StyleBoxFlat)bar.Duplicate(); grabHi.BgColor = new Color(Cream, 0.6f);
        t.SetStylebox("scroll", "VScrollBar", bar);
        t.SetStylebox("grabber", "VScrollBar", grab);
        t.SetStylebox("grabber_highlight", "VScrollBar", grabHi);
        t.SetStylebox("grabber_pressed", "VScrollBar", grabHi);
        return t;
    }

    public const string TitleButton = "TitleButton", TabButton = "TabButton", ArrowButton = "ArrowButton";

    /// <summary>A rounded outline with no fill (focus rings).</summary>
    public static StyleBoxFlat Outline(Color colour, int radius, int width = 3)
    {
        var b = Box(Colors.Transparent, radius, 0, colour, width);
        b.DrawCenter = false; b.ShadowSize = 0;
        b.ExpandMarginLeft = b.ExpandMarginRight = b.ExpandMarginTop = b.ExpandMarginBottom = 2;
        return b;
    }
}
