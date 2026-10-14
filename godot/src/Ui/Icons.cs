using Godot;

namespace Flash.Ui;

/// <summary>
/// Small line icons drawn as vectors (crisp at any size, coloured by state): the settings tabs and
/// rows, the camera on the settings panel. Draw(…) paints one into a rectangle of any canvas item.
/// </summary>
public static class Icons
{
    public static void Draw(CanvasItem ci, string name, Rect2 r, Color c)
    {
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

    public override void _Ready() { MouseFilter = MouseFilterEnum.Ignore; if (CustomMinimumSize == Vector2.Zero) CustomMinimumSize = new Vector2(22, 22); }
    public override void _Draw() => Icons.Draw(this, Glyph, new Rect2(Vector2.Zero, Size), _colour);
}
