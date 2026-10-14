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
        // (docs/art/concept/10_title.png: PLAY sits on a slanted red banner like a headline)
        t.SetTypeVariation(TitleButton, "Button");
        var flat = new StyleBoxEmpty { ContentMarginLeft = 26, ContentMarginRight = 30, ContentMarginTop = 0, ContentMarginBottom = 0 };
        var tag = Box(Tabloid, 4, 18); tag.ContentMarginLeft = 26; tag.ContentMarginRight = 30; tag.ContentMarginTop = 0; tag.ContentMarginBottom = 0;
        tag.Skew = new Vector2(0.16f, 0); tag.ShadowSize = 10; tag.ShadowColor = new Color(0, 0, 0, 0.45f); tag.ShadowOffset = new Vector2(4, 6);
        tag.BorderColor = new Color("#8f1118"); tag.BorderWidthBottom = 5; tag.BorderWidthRight = 3;
        var pressedTag = (StyleBoxFlat)tag.Duplicate(); pressedTag.BgColor = Gold; pressedTag.BorderColor = new Color("#a8741c");
        t.SetStylebox("normal", TitleButton, flat);
        t.SetStylebox("disabled", TitleButton, flat);
        t.SetStylebox("hover", TitleButton, tag);
        t.SetStylebox("focus", TitleButton, tag);
        t.SetStylebox("pressed", TitleButton, pressedTag);
        t.SetFont("font", TitleButton, Anton);
        t.SetFontSize("font_size", TitleButton, 54);
        t.SetColor("font_color", TitleButton, Cream);
        t.SetColor("font_hover_color", TitleButton, Colors.White);
        t.SetColor("font_focus_color", TitleButton, Colors.White);
        t.SetColor("font_hover_pressed_color", TitleButton, Ink);
        t.SetColor("font_pressed_color", TitleButton, Ink);
        t.SetColor("font_disabled_color", TitleButton, new Color(Cream, 0.42f));
        t.SetColor("font_outline_color", TitleButton, new Color(0.08f, 0.05f, 0.03f, 0.85f));
        t.SetConstant("outline_size", TitleButton, 8);

        // Outlined pills (the settings' reset and back).
        t.SetTypeVariation(OutlineButton, "Button");
        var ring = Box(Colors.Transparent, 20, 22, new Color(Cream, 0.65f), 2); ring.ShadowSize = 0; ring.ContentMarginTop = ring.ContentMarginBottom = 6;
        var ringHover = (StyleBoxFlat)ring.Duplicate(); ringHover.BgColor = new Color(Cream, 0.1f); ringHover.BorderColor = Cream;
        var ringFocus = (StyleBoxFlat)ring.Duplicate(); ringFocus.BorderColor = Gold; ringFocus.BgColor = new Color(Gold, 0.12f);
        var ringPressed = (StyleBoxFlat)ring.Duplicate(); ringPressed.BgColor = Gold; ringPressed.BorderColor = Gold;
        t.SetStylebox("normal", OutlineButton, ring);
        t.SetStylebox("hover", OutlineButton, ringHover);
        t.SetStylebox("focus", OutlineButton, ringFocus);
        t.SetStylebox("pressed", OutlineButton, ringPressed);
        t.SetFont("font", OutlineButton, Nunito(800));
        t.SetFontSize("font_size", OutlineButton, 15);
        t.SetColor("font_color", OutlineButton, Cream);
        t.SetColor("font_hover_color", OutlineButton, Colors.White);
        t.SetColor("font_focus_color", OutlineButton, Colors.White);
        t.SetColor("font_pressed_color", OutlineButton, Ink);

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
        t.SetIcon("grabber", "HSlider", Knob(22, Cream, Gold));
        t.SetIcon("grabber_highlight", "HSlider", Knob(22, Colors.White, Gold));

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

    public const string TitleButton = "TitleButton", TabButton = "TabButton", ArrowButton = "ArrowButton", OutlineButton = "OutlineButton";

    /// <summary>A round slider knob: a filled disc with a ring, antialiased.</summary>
    public static ImageTexture Knob(int size, Color fill, Color ring)
    {
        var img = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
        var c = (size - 1) / 2f;
        for (var y = 0; y < size; y++)
            for (var x = 0; x < size; x++)
            {
                var d = new Vector2(x - c, y - c).Length();
                var outer = Mathf.Clamp(c - d + 0.5f, 0, 1);
                var inner = Mathf.Clamp(c - 3 - d + 0.5f, 0, 1);
                var col = ring.Lerp(fill, inner);
                img.SetPixel(x, y, new Color(col, outer));
            }
        return ImageTexture.CreateFromImage(img);
    }

    /// <summary>A rounded outline with no fill (focus rings).</summary>
    public static StyleBoxFlat Outline(Color colour, int radius, int width = 3)
    {
        var b = Box(Colors.Transparent, radius, 0, colour, width);
        b.DrawCenter = false; b.ShadowSize = 0;
        b.ExpandMarginLeft = b.ExpandMarginRight = b.ExpandMarginTop = b.ExpandMarginBottom = 2;
        return b;
    }
}
