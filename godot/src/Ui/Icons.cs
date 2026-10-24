using Godot;

namespace Flash.Ui;

/// <summary>
/// Small icons drawn as vectors (crisp at any size, coloured by state): the settings tabs and rows,
/// the camera on the settings panel, the HUD's and the mission screen's glyphs (filled ones take an
/// inner colour for their cut-outs). Draw(…) paints one into a rectangle of any canvas item.
/// </summary>
public static class Icons
{
    public static void Draw(CanvasItem ci, string name, Rect2 r, Color c, Color? inner = null)
    {
        var hole = inner ?? UiStyle.Ink;
        var s = Mathf.Min(r.Size.X, r.Size.Y);
        var o = r.Position + (r.Size - new Vector2(s, s)) / 2;
        Vector2 P(float x, float y) => o + new Vector2(x, y) * s;
        var w = Mathf.Max(1.5f, s * 0.09f);
        switch (name)
        {
            case "mountains":   // a picture: two peaks and a sun
                ci.DrawPolyline(new[] { P(0.05f, 0.85f), P(0.38f, 0.32f), P(0.58f, 0.62f), P(0.7f, 0.46f), P(0.95f, 0.85f), P(0.05f, 0.85f) }, c, w, true);
                ci.DrawCircle(P(0.76f, 0.24f), s * 0.09f, c);
                break;
            case "lens":        // a lens: rings round a dot
                ci.DrawArc(P(0.5f, 0.5f), s * 0.42f, 0, Mathf.Tau, 32, c, w, true);
                ci.DrawArc(P(0.5f, 0.5f), s * 0.2f, 0, Mathf.Tau, 24, c, w, true);
                ci.DrawCircle(P(0.5f, 0.5f), s * 0.07f, c);
                break;
            case "speaker":
                ci.DrawColoredPolygon(new[] { P(0.08f, 0.38f), P(0.28f, 0.38f), P(0.52f, 0.16f), P(0.52f, 0.84f), P(0.28f, 0.62f), P(0.08f, 0.62f) }, c);
                ci.DrawArc(P(0.52f, 0.5f), s * 0.2f, -0.9f, 0.9f, 12, c, w, true);
                ci.DrawArc(P(0.52f, 0.5f), s * 0.36f, -0.9f, 0.9f, 16, c, w, true);
                break;
            case "gear":
                for (var i = 0; i < 8; i++)
                {
                    var a = i * Mathf.Tau / 8;
                    var d = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
                    var t = new Vector2(-d.Y, d.X) * s * 0.09f;
                    var b = P(0.5f, 0.5f) + d * s * 0.3f; var e = P(0.5f, 0.5f) + d * s * 0.47f;
                    ci.DrawColoredPolygon(new[] { b - t, e - t * 0.8f, e + t * 0.8f, b + t }, c);
                }
                ci.DrawArc(P(0.5f, 0.5f), s * 0.27f, 0, Mathf.Tau, 28, c, s * 0.12f, true);
                break;
            case "grid":
                ci.DrawRect(new Rect2(P(0.1f, 0.1f), new Vector2(s * 0.8f, s * 0.8f)), c, false, w);
                ci.DrawLine(P(0.37f, 0.1f), P(0.37f, 0.9f), c, w); ci.DrawLine(P(0.63f, 0.1f), P(0.63f, 0.9f), c, w);
                ci.DrawLine(P(0.1f, 0.37f), P(0.9f, 0.37f), c, w); ci.DrawLine(P(0.1f, 0.63f), P(0.9f, 0.63f), c, w);
                break;
            case "monitor":
                ci.DrawRect(new Rect2(P(0.06f, 0.14f), new Vector2(s * 0.88f, s * 0.56f)), c, false, w);
                ci.DrawLine(P(0.5f, 0.7f), P(0.5f, 0.84f), c, w); ci.DrawLine(P(0.3f, 0.86f), P(0.7f, 0.86f), c, w);
                break;
            case "sun":
                ci.DrawCircle(P(0.5f, 0.5f), s * 0.17f, c);
                for (var i = 0; i < 8; i++)
                {
                    var a = i * Mathf.Tau / 8;
                    var d = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
                    ci.DrawLine(P(0.5f, 0.5f) + d * s * 0.28f, P(0.5f, 0.5f) + d * s * 0.44f, c, w);
                }
                break;
            case "sparkle":
                ci.DrawColoredPolygon(new[] { P(0.5f, 0.04f), P(0.6f, 0.4f), P(0.96f, 0.5f), P(0.6f, 0.6f), P(0.5f, 0.96f), P(0.4f, 0.6f), P(0.04f, 0.5f), P(0.4f, 0.4f) }, c);
                break;
            case "person":
                ci.DrawCircle(P(0.5f, 0.3f), s * 0.17f, c);
                ci.DrawColoredPolygon(new[] { P(0.18f, 0.92f), P(0.24f, 0.6f), P(0.5f, 0.52f), P(0.76f, 0.6f), P(0.82f, 0.92f) }, c);
                break;
            case "camera":
                ci.DrawRect(new Rect2(P(0.05f, 0.3f), new Vector2(s * 0.9f, s * 0.58f)), c, false, w);
                ci.DrawPolyline(new[] { P(0.3f, 0.3f), P(0.38f, 0.16f), P(0.62f, 0.16f), P(0.7f, 0.3f) }, c, w, true);
                ci.DrawArc(P(0.5f, 0.59f), s * 0.17f, 0, Mathf.Tau, 24, c, w, true);
                break;
            case "money":       // a stack of green banknotes with a gold band (its own colours)
            {
                var dark = new Color("#2f7d32"); var green = new Color("#62c35a"); var light = new Color("#9be08a");
                for (var i = 2; i >= 0; i--)
                {
                    var y = 0.2f + i * 0.13f; var x = 0.04f + i * 0.04f;
                    var note = new Rect2(P(x, y), new Vector2(s * 0.84f, s * 0.42f));
                    var box = new StyleBoxFlat { BgColor = i == 0 ? green : dark.Lerp(green, 0.35f), BorderColor = dark, AntiAliasing = true };
                    box.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.06f)); box.SetBorderWidthAll((int)Mathf.Max(1, s * 0.05f));
                    ci.DrawStyleBox(box, note);
                }
                ci.DrawCircle(P(0.46f, 0.41f), s * 0.11f, light);
                ci.DrawCircle(P(0.46f, 0.41f), s * 0.06f, dark);
                ci.DrawRect(new Rect2(P(0.66f, 0.2f), new Vector2(s * 0.1f, s * 0.42f)), UiStyle.Gold);
                break;
            }
            case "pin":         // a map pin: a round head on a point, a hole in it
            {
                var head = P(0.5f, 0.38f); var rad = s * 0.3f;
                ci.DrawCircle(head, rad, c);
                ci.DrawColoredPolygon(new[] { head + new Vector2(-rad * 0.86f, rad * 0.5f), P(0.5f, 0.96f), head + new Vector2(rad * 0.86f, rad * 0.5f) }, c);
                ci.DrawCircle(head, rad * 0.42f, hole);
                break;
            }
            case "bike":        // a bicycle, side on
            {
                var wr = s * 0.2f; var back = P(0.24f, 0.68f); var front = P(0.76f, 0.68f);
                ci.DrawArc(back, wr, 0, Mathf.Tau, 24, c, w, true);
                ci.DrawArc(front, wr, 0, Mathf.Tau, 24, c, w, true);
                var crank = P(0.47f, 0.68f); var seat = P(0.38f, 0.38f); var head = P(0.66f, 0.36f);
                ci.DrawPolyline(new[] { back, crank, head, front }, c, w, true);
                ci.DrawPolyline(new[] { back, seat, crank }, c, w, true);
                ci.DrawLine(seat, P(0.6f, 0.4f), c, w, true);
                ci.DrawLine(P(0.31f, 0.33f), P(0.44f, 0.33f), c, w * 1.2f, true);
                ci.DrawLine(head, P(0.64f, 0.24f), c, w, true);
                ci.DrawLine(P(0.58f, 0.24f), P(0.74f, 0.22f), c, w * 1.1f, true);
                break;
            }
            case "clipboard":   // a clipboard with lines on its sheet
            {
                var board = new StyleBoxFlat { BgColor = c, AntiAliasing = true };
                board.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.1f));
                ci.DrawStyleBox(board, new Rect2(P(0.16f, 0.12f), new Vector2(s * 0.68f, s * 0.84f)));
                var clip = new StyleBoxFlat { BgColor = c, AntiAliasing = true, BorderColor = hole };
                clip.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.06f)); clip.SetBorderWidthAll((int)Mathf.Max(1, s * 0.05f));
                ci.DrawStyleBox(clip, new Rect2(P(0.33f, 0.03f), new Vector2(s * 0.34f, s * 0.18f)));
                for (var i = 0; i < 4; i++)
                {
                    var y = 0.36f + i * 0.14f;
                    ci.DrawCircle(P(0.3f, y), s * 0.035f, hole);
                    ci.DrawLine(P(0.39f, y), P(i == 3 ? 0.58f : 0.72f, y), hole, Mathf.Max(1.2f, s * 0.06f), true);
                }
                break;
            }
            case "map":         // a folded map, three panels, a route across it
            {
                var pts = new[] { P(0.06f, 0.22f), P(0.36f, 0.1f), P(0.64f, 0.22f), P(0.94f, 0.1f), P(0.94f, 0.78f), P(0.64f, 0.9f), P(0.36f, 0.78f), P(0.06f, 0.9f) };
                ci.DrawColoredPolygon(pts, new Color(c, 0.22f));
                ci.DrawPolyline(pts.Append(pts[0]).ToArray(), c, w, true);
                ci.DrawLine(P(0.36f, 0.1f), P(0.36f, 0.78f), c, w * 0.8f, true);
                ci.DrawLine(P(0.64f, 0.22f), P(0.64f, 0.9f), c, w * 0.8f, true);
                ci.DrawPolyline(new[] { P(0.16f, 0.7f), P(0.3f, 0.48f), P(0.5f, 0.6f), P(0.7f, 0.4f), P(0.82f, 0.3f) }, c, w * 0.9f, true);
                break;
            }
            case "picture":     // a photo: a filled frame, a sun and two peaks cut out of it
            {
                var frame = new StyleBoxFlat { BgColor = c, AntiAliasing = true };
                frame.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.1f));
                ci.DrawStyleBox(frame, new Rect2(P(0.06f, 0.14f), new Vector2(s * 0.88f, s * 0.72f)));
                ci.DrawColoredPolygon(new[] { P(0.16f, 0.76f), P(0.4f, 0.42f), P(0.56f, 0.62f), P(0.66f, 0.5f), P(0.84f, 0.76f) }, hole);
                ci.DrawCircle(P(0.7f, 0.32f), s * 0.08f, hole);
                break;
            }
            case "star":        // a five-pointed star, filled
            {
                var pts = new Vector2[10];
                for (var i = 0; i < 10; i++) pts[i] = P(0.5f, 0.54f) + new Vector2(0, -(i % 2 == 0 ? s * 0.48f : s * 0.2f)).Rotated(i * Mathf.Pi / 5);
                ci.DrawColoredPolygon(pts, c);
                break;
            }
            case "shirt":       // a T-shirt
                ci.DrawColoredPolygon(new[] { P(0.34f, 0.14f), P(0.42f, 0.2f), P(0.58f, 0.2f), P(0.66f, 0.14f), P(0.94f, 0.32f), P(0.82f, 0.5f), P(0.74f, 0.44f),
                    P(0.74f, 0.88f), P(0.26f, 0.88f), P(0.26f, 0.44f), P(0.18f, 0.5f), P(0.06f, 0.32f) }, c);
                break;
            case "camera_fill": // a camera body, filled, the lens cut out
            {
                var body = new StyleBoxFlat { BgColor = c, AntiAliasing = true };
                body.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.1f));
                ci.DrawStyleBox(body, new Rect2(P(0.04f, 0.28f), new Vector2(s * 0.92f, s * 0.6f)));
                ci.DrawColoredPolygon(new[] { P(0.3f, 0.3f), P(0.38f, 0.14f), P(0.62f, 0.14f), P(0.7f, 0.3f) }, c);
                ci.DrawCircle(P(0.5f, 0.58f), s * 0.2f, hole);
                ci.DrawCircle(P(0.5f, 0.58f), s * 0.11f, c);
                ci.DrawCircle(P(0.8f, 0.4f), s * 0.04f, hole);
                break;
            }
            case "lock":        // a padlock
            {
                ci.DrawArc(P(0.5f, 0.42f), s * 0.2f, Mathf.Pi, Mathf.Tau, 16, c, w * 1.3f, true);
                ci.DrawLine(P(0.3f, 0.42f), P(0.3f, 0.5f), c, w * 1.3f); ci.DrawLine(P(0.7f, 0.42f), P(0.7f, 0.5f), c, w * 1.3f);
                var body = new StyleBoxFlat { BgColor = c, AntiAliasing = true };
                body.SetCornerRadiusAll((int)Mathf.Max(1, s * 0.08f));
                ci.DrawStyleBox(body, new Rect2(P(0.2f, 0.48f), new Vector2(s * 0.6f, s * 0.42f)));
                ci.DrawCircle(P(0.5f, 0.66f), s * 0.06f, hole);
                break;
            }
            case "check":       // a tick
                ci.DrawPolyline(new[] { P(0.16f, 0.52f), P(0.4f, 0.76f), P(0.86f, 0.26f) }, c, w * 1.5f, true);
                break;
            case "pad":         // a select key: a rounded key with a return arrow
                ci.DrawPolyline(new[] { P(0.72f, 0.2f), P(0.72f, 0.62f), P(0.28f, 0.62f) }, c, w, true);
                ci.DrawColoredPolygon(new[] { P(0.16f, 0.62f), P(0.34f, 0.48f), P(0.34f, 0.76f) }, c);
                break;
        }
    }
}

/// <summary>A Control showing one icon; its colour can change with state.</summary>
public partial class Icon : Control
{
    public string Glyph { get; set; } = "mountains";
    private Color _colour = UiStyle.Cream;
    public Color Colour { get => _colour; set { _colour = value; QueueRedraw(); } }
    /// <summary>The cut-outs' colour in the filled glyphs (the pin's hole, the clipboard's lines).</summary>
    public Color? Inner { get; set; }

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; if (CustomMinimumSize == Vector2.Zero) CustomMinimumSize = new Vector2(22, 22); }
    public override void _Draw() => Icons.Draw(this, Glyph, new Rect2(Vector2.Zero, Size), _colour, Inner);
}
