using Godot;

namespace Flash.World;

/// <summary>Floating names over characters: a development aid, hidden from photographs.</summary>
public static class DevLabels
{
    private static readonly List<Label3D> All = new();

    public static Label3D Make(string text, float height, Color? colour = null, int size = 56)
    {
        var l = new Label3D
        {
            Text = text, FontSize = size, PixelSize = 0.004f, OutlineSize = size / 4,
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, NoDepthTest = true,
            Position = new Vector3(0, height, 0), Modulate = colour ?? Colors.White,
        };
        All.Add(l);
        l.TreeExited += () => All.Remove(l);
        return l;
    }

    public static void SetVisible(bool visible) { foreach (var l in All) l.Visible = visible; }
}
