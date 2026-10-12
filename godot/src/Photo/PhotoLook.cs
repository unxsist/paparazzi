using Godot;

namespace Flash.Photo;

/// <summary>
/// The tabloid photo look applied to a captured frame: a punchy print grade, a vignette, film grain;
/// flash shots get the harsh flash look (a bright centre falling off into dark edges).
/// </summary>
public static class PhotoLook
{
    public static Image Apply(Image source, bool flash, int seed)
    {
        var img = (Image)source.Duplicate();
        img.Convert(Image.Format.Rgb8);
        int w = img.GetWidth(), h = img.GetHeight();
        var data = img.GetData();
        var rng = new Random(seed);
        float cx = w / 2f, cy = h / 2f, maxD = MathF.Sqrt(cx * cx + cy * cy);
        var contrast = flash ? 1.24f : 1.12f;
        for (var y = 0; y < h; y++)
        {
            for (var x = 0; x < w; x++)
            {
                var i = (y * w + x) * 3;
                float r = data[i] / 255f, g = data[i + 1] / 255f, b = data[i + 2] / 255f;
                var dx = (x - cx) / maxD; var dy = (y - cy) / maxD;
                var d = MathF.Sqrt(dx * dx + dy * dy);
                if (flash)
                {
                    var hot = 1 - Smooth(0.18f, 0.8f, d);
                    var gain = 0.5f + 0.72f * hot;
                    r *= gain; g *= gain; b *= gain * 0.97f;
                }
                var lum = 0.2126f * r + 0.7152f * g + 0.0722f * b;
                // Saturation, then contrast around mid grey, then a warm print: warm highlights, deeper shadows.
                r = lum + (r - lum) * 1.08f; g = lum + (g - lum) * 1.08f; b = lum + (b - lum) * 1.08f;
                r = 0.5f + (r - 0.5f) * contrast; g = 0.5f + (g - 0.5f) * contrast; b = 0.5f + (b - 0.5f) * contrast;
                r += 0.025f * lum; b -= 0.02f * lum;
                var vig = 1 - (flash ? 0.45f : 0.28f) * Smooth(0.42f, 1.0f, d);
                var grain = (float)(rng.NextDouble() - 0.5) * 0.055f * (1 - 0.5f * lum);
                r = r * vig + grain; g = g * vig + grain; b = b * vig + grain;
                r = r * 0.97f + 0.015f; g = g * 0.97f + 0.015f; b = b * 0.97f + 0.02f;
                data[i] = ToByte(r); data[i + 1] = ToByte(g); data[i + 2] = ToByte(b);
            }
        }
        return Image.CreateFromData(w, h, false, Image.Format.Rgb8, data);
    }

    private static float Smooth(float a, float b, float x)
    {
        var t = Math.Clamp((x - a) / (b - a), 0, 1);
        return t * t * (3 - 2 * t);
    }

    private static byte ToByte(float v) => (byte)Math.Clamp((int)(v * 255f + 0.5f), 0, 255);
}
