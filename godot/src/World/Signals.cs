using Godot;

namespace Flash.World;

/// <summary>The crosswalk's signal cycle. Real seconds, so a red light never lasts a game hour.</summary>
public partial class Signals : Node
{
    public enum Phase { CarsGreen, CarsAmber, AllRed, Walk, WalkFlash, AllRedAfter }

    private static readonly (Phase Phase, double Seconds)[] Cycle =
    {
        (Phase.CarsGreen, 20), (Phase.CarsAmber, 3), (Phase.AllRed, 1.5), (Phase.Walk, 9), (Phase.WalkFlash, 4), (Phase.AllRedAfter, 1.5),
    };

    public IReadOnlyList<Node3D> Heads { get; set; } = Array.Empty<Node3D>();
    public Phase Current => Cycle[_index].Phase;
    public bool CarsGreen => Current == Phase.CarsGreen;
    public bool CarsAmber => Current == Phase.CarsAmber;
    public bool WalkOn => Current == Phase.Walk;
    public bool PedestriansMayStart => Current == Phase.Walk;

    private int _index;
    private double _t;
    private double _blink;

    public override void _Process(double delta)
    {
        _t += delta; _blink += delta;
        if (_t >= Cycle[_index].Seconds) { _t = 0; _index = (_index + 1) % Cycle.Length; }
        var flashOn = _blink % 1.0 < 0.5;
        foreach (var head in Heads)
        {
            Set(head, "green", CarsGreen);
            Set(head, "amber", CarsAmber);
            Set(head, "red", !CarsGreen && !CarsAmber);
            Set(head, "walk", WalkOn);
            Set(head, "dont_walk", Current switch { Phase.Walk => false, Phase.WalkFlash => flashOn, _ => true });
        }
    }

    private static void Set(Node3D head, string lamp, bool on)
    {
        if (head.FindChild(lamp, true, false) is not Node3D n) return;
        var value = on ? 1f : 0.06f;
        foreach (var mi in n.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>().Append(n as MeshInstance3D).OfType<MeshInstance3D>())
        {
            if (mi.Mesh is null) continue;
            for (var i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            {
                if (mi.GetSurfaceOverrideMaterial(i) is not ShaderMaterial m) continue;
                // Each lamp gets its own copy once, so switching one never lights every lamp of that colour.
                if (!m.HasMeta("lamp_copy"))
                {
                    m = (ShaderMaterial)m.Duplicate();
                    m.SetMeta("lamp_copy", true);
                    mi.SetSurfaceOverrideMaterial(i, m);
                }
                if ((float)m.GetShaderParameter("lit") != value) m.SetShaderParameter("lit", value);
            }
        }
    }
}
