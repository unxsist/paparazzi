using Godot;

namespace Flash.Ui;

/// <summary>
/// The HUD's look, one language for every piece of it: warm dark glass cards with a coloured
/// accent (gold the status, tabloid red the mission, teal the jobs and the phone), keys drawn as
/// keycaps beside their gamepad buttons, a colour for each person who speaks.
/// </summary>
public static class HudKit
{
    public static readonly Color Night = new(0.075f, 0.063f, 0.058f, 0.88f);
    public static readonly Color NightSoft = new(0.075f, 0.063f, 0.058f, 0.7f);
    public static readonly Color Coral = new("#ff8a73");
    public static readonly Color Mint = new("#7fd1b9");
    public static readonly Color Lilac = new("#c9a8f0");
    public static readonly Color Pink = new("#ff7bc2");

    /// <summary>A card: dark glass, rounded, a stripe of the accent down its left (or along its top), a soft shadow under it.</summary>
    public static StyleBoxFlat Card(Color accent, bool top = false, int radius = 16, int padX = 18, int padY = 13, Color? bg = null)
    {
        var s = new StyleBoxFlat
        {
            BgColor = bg ?? Night, AntiAliasing = true,
            CornerRadiusTopLeft = radius, CornerRadiusTopRight = radius, CornerRadiusBottomLeft = radius, CornerRadiusBottomRight = radius,
            ContentMarginLeft = padX + (top ? 0 : 4), ContentMarginRight = padX, ContentMarginTop = padY + (top ? 3 : 0), ContentMarginBottom = padY,
            BorderColor = accent, ShadowColor = new Color(0, 0, 0, 0.38f), ShadowSize = 16, ShadowOffset = new Vector2(0, 7),
        };
        if (top) s.BorderWidthTop = 3; else s.BorderWidthLeft = 5;
        return s;
    }

    /// <summary>The HUD's dark warm glass (the status card, the hint pills, the minimap's name).</summary>
    public static readonly Color Panel = new(0.085f, 0.068f, 0.056f, 0.86f);

    /// <summary>A pill: dark warm glass, a thin gold edge, rounded (the control hints, the place name, Close).</summary>
    public static StyleBoxFlat Pill(int radius = 16, int padX = 9, int padY = 7, float edge = 0.55f)
    {
        var s = new StyleBoxFlat
        {
            BgColor = Panel, AntiAliasing = true, BorderColor = new Color(UiStyle.Gold, edge),
            ContentMarginLeft = padX, ContentMarginRight = padX + 7, ContentMarginTop = padY, ContentMarginBottom = padY,
            ShadowColor = new Color(0, 0, 0, 0.3f), ShadowSize = 10, ShadowOffset = new Vector2(0, 4),
        };
        s.SetCornerRadiusAll(radius); s.SetBorderWidthAll(2);
        return s;
    }

    /// <summary>A control hint: the key as a keycap (its gamepad button when a pad was used last), an icon perhaps, what it does.</summary>
    public static HintPill Hint(string key, string? pad, string text, string? icon = null) => new() { Key = key, Pad = pad, Caption = text, Glyph = icon };

    /// <summary>The colour a person's name is in (subtitles, the phone, the choices).</summary>
    public static Color Of(string? who) => who switch
    {
        "lou" => UiStyle.Gold, "rosa" => Coral, "benny" => Mint, "dolores" => Lilac, "vic" => UiStyle.Tabloid,
        "aria_vale" or "kiki_belmont" => Pink, "dirk_steelman" => new Color("#ffb347"), _ => UiStyle.Cream,
    };

    /// <summary>The model a person's portrait is made from.</summary>
    public static string? ModelOf(string? who) => who switch
    {
        "lou" => "lou", "rosa" => "crowd_local_f_b", "benny" => "crowd_vendor_b", "dolores" => "crowd_local_f_c", "vic" => "rival_vic",
        "aria_vale" => "celeb_aria", "dirk_steelman" => "celeb_dirk", "kiki_belmont" => "celeb_kiki", _ => null,
    };

    /// <summary>A key and its gamepad button side by side ("Space", "A").</summary>
    public static HBoxContainer Keys(string key, string? pad = null, int size = 15)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        row.AddThemeConstantOverride("separation", 4);
        row.AddChild(new Keycap { Text = key, FontSize = size });
        if (pad is not null) row.AddChild(new PadButton { Text = pad, FontSize = size - 2 });
        return row;
    }

    /// <summary>A label in a font and size, with its colour.</summary>
    public static Label Text(string text, Font font, int size, Color colour, HorizontalAlignment align = HorizontalAlignment.Left) =>
        new() { Text = text, LabelSettings = UiStyle.Text(font, size, colour), HorizontalAlignment = align, MouseFilter = Control.MouseFilterEnum.Ignore };
}

/// <summary>Which glyphs the hints show: the keyboard's, or the gamepad's once a pad is used (and back on a key or a click).</summary>
public static class Glyphs
{
    public static bool Pad { get; private set; }
    public static event Action? Changed;

    public static void Feed(InputEvent e)
    {
        var pad = e switch
        {
            InputEventJoypadButton => true,
            InputEventJoypadMotion m when Mathf.Abs(m.AxisValue) > 0.4f => true,
            InputEventKey or InputEventMouseButton => false,
            _ => Pad,
        };
        if (pad == Pad) return;
        Pad = pad;
        Changed?.Invoke();
    }
}

/// <summary>A hint pill: dark glass with a gold edge, the keycap (or the pad's button), an icon, the words.</summary>
public partial class HintPill : PanelContainer
{
    public string Key { get; set; } = "";
    public string? Pad { get; set; }
    public string? Glyph { get; set; }
    private string _caption = "";
    public string Caption { get => _caption; set { _caption = value; if (_label is not null) _label.Text = value; } }
    public int FontSize { get; set; } = 19;
    /// <summary>Clicked (it takes the mouse then: the mission screen's Close).</summary>
    public event Action? Clicked;
    private Label? _label;
    private HBoxContainer _row = null!;
    private Control? _cap;

    public override void _Ready()
    {
        MouseFilter = Clicked is null ? MouseFilterEnum.Ignore : MouseFilterEnum.Stop;
        if (Clicked is not null) MouseDefaultCursorShape = CursorShape.PointingHand;
        AddThemeStyleboxOverride("panel", HudKit.Pill(radius: 15, padX: 9, padY: 8));
        _row = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        _row.AddThemeConstantOverride("separation", 11);
        AddChild(_row);
        if (Glyph is not null) _row.AddChild(new Icon { Glyph = Glyph, Colour = UiStyle.Cream, CustomMinimumSize = new Vector2(FontSize + 8, FontSize + 8), SizeFlagsVertical = SizeFlags.ShrinkCenter });
        _label = new Label { Text = _caption, VerticalAlignment = VerticalAlignment.Center, LabelSettings = UiStyle.Text(UiStyle.Nunito(800), FontSize, UiStyle.Cream), MouseFilter = MouseFilterEnum.Ignore };
        _row.AddChild(_label);
        Cap();
        Glyphs.Changed += Cap;
    }

    public override void _ExitTree() => Glyphs.Changed -= Cap;

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) { Clicked?.Invoke(); AcceptEvent(); }
    }

    private void Cap()
    {
        _cap?.QueueFree();
        _cap = Glyphs.Pad && Pad is not null
            ? new PadButton { Text = Pad, FontSize = FontSize - 3, SizeFlagsVertical = SizeFlags.ShrinkCenter }
            : new Keycap { Text = Key, FontSize = FontSize - 3, SizeFlagsVertical = SizeFlags.ShrinkCenter };
        _row.AddChild(_cap);
        _row.MoveChild(_cap, 0);
    }
}

/// <summary>A keyboard key, drawn as a keycap: cream, rounded, a darker edge under it.</summary>
public partial class Keycap : Control
{
    private string _text = "";
    public string Text { get => _text; set { _text = value; Resize(); QueueRedraw(); } }
    public int FontSize { get; set; } = 15;

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; Resize(); }

    private static Font Type => UiStyle.Nunito(900);

    private void Resize()
    {
        var w = Type.GetStringSize(_text, HorizontalAlignment.Left, -1, FontSize).X;
        CustomMinimumSize = new Vector2(Mathf.Max(FontSize * 2.05f, w + FontSize * 1.25f), FontSize * 2.05f);
    }

    public override void _Draw()
    {
        var r = new Rect2(Vector2.Zero, Size);
        var radius = (int)Mathf.Clamp(FontSize * 0.42f, 4, 9);
        var edge = new StyleBoxFlat { BgColor = new Color("#c4ab82"), AntiAliasing = true };
        edge.SetCornerRadiusAll(radius);
        DrawStyleBox(edge, r);
        var face = new StyleBoxFlat { BgColor = new Color("#fbf1dc"), AntiAliasing = true };
        face.SetCornerRadiusAll(radius);
        DrawStyleBox(face, new Rect2(r.Position, r.Size - new Vector2(0, 3)));
        var w = Type.GetStringSize(_text, HorizontalAlignment.Left, -1, FontSize).X;
        DrawString(Type, new Vector2((Size.X - w) / 2, (Size.Y - 3) / 2 + FontSize * 0.36f), _text, HorizontalAlignment.Left, -1, FontSize, UiStyle.Ink);
    }
}

/// <summary>A gamepad button: a coloured disc (A green, B red, X blue, Y yellow) or a pill for the shoulders and triggers.</summary>
public partial class PadButton : Control
{
    private string _text = "";
    public string Text { get => _text; set { _text = value; Resize(); QueueRedraw(); } }
    public int FontSize { get; set; } = 13;

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; Resize(); }

    private void Resize()
    {
        var w = UiStyle.Anton.GetStringSize(_text, HorizontalAlignment.Left, -1, FontSize).X;
        CustomMinimumSize = new Vector2(_text.Length <= 1 ? FontSize * 2.1f : w + FontSize * 1.4f, FontSize * 2.1f);
    }

    public override void _Draw()
    {
        var colour = _text switch
        {
            "A" => new Color("#5dbb46"), "B" => new Color("#e0473f"), "X" => new Color("#3f8fe0"), "Y" => new Color("#f2c232"), _ => new Color("#4a4440"),
        };
        var box = new StyleBoxFlat { BgColor = colour, AntiAliasing = true, BorderColor = new Color(1, 1, 1, 0.35f), BorderWidthBottom = 0 };
        box.SetCornerRadiusAll((int)(Size.Y / 2));
        DrawStyleBox(box, new Rect2(Vector2.Zero, Size));
        var w = UiStyle.Anton.GetStringSize(_text, HorizontalAlignment.Left, -1, FontSize).X;
        DrawString(UiStyle.Anton, new Vector2((Size.X - w) / 2, Size.Y / 2 + FontSize * 0.36f), _text, HorizontalAlignment.Left, -1, FontSize, Colors.White);
    }
}

/// <summary>A tabloid rubber stamp: words in a double red frame, a little crooked, slammed down.</summary>
public partial class Stamp : Control
{
    public string Title { get; set; } = "";
    public string Sub { get; set; } = "";
    public Color Ink { get; set; } = UiStyle.Tabloid;

    public override void _Draw()
    {
        var tw = UiStyle.Anton.GetStringSize(Title, HorizontalAlignment.Left, -1, 64).X;
        var sw = Sub.Length > 0 ? UiStyle.Anton.GetStringSize(Sub, HorizontalAlignment.Left, -1, 30).X : 0;
        var w = Mathf.Max(tw, sw) + 70;
        var h = Sub.Length > 0 ? 138f : 100f;
        var r = new Rect2(-w / 2, -h / 2, w, h);
        DrawRect(r, new Color(UiStyle.Paper, 0.55f));
        DrawRect(r, Ink, false, 6);
        DrawRect(r.Grow(-11), Ink, false, 2.5f);
        DrawString(UiStyle.Anton, new Vector2(-tw / 2, r.Position.Y + 76), Title, HorizontalAlignment.Left, -1, 64, Ink);
        if (Sub.Length > 0) DrawString(UiStyle.Anton, new Vector2(-sw / 2, r.Position.Y + 118), Sub, HorizontalAlignment.Left, -1, 30, Ink.Darkened(0.15f));
    }
}
