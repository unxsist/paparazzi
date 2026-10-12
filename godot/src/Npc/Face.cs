using Godot;

namespace Flash.Npc;

/// <summary>
/// Drives a character's face shape keys (ARKit-style names from docs/art/ASSET_SPEC.md): blinking,
/// talking, and expressions set by what the character is doing. Does nothing on models without them.
/// </summary>
public sealed class Face
{
    private static readonly Dictionary<string, Dictionary<string, float>> Expressions = new()
    {
        ["neutral"] = new(),
        ["smile"] = new() { ["mouthSmile"] = 0.8f, ["cheekPuff"] = 0.1f },
        ["cheer"] = new() { ["mouthSmile"] = 0.9f, ["jawOpen"] = 0.5f, ["eyeWide"] = 0.3f },
        ["shock"] = new() { ["eyeWide"] = 1f, ["jawOpen"] = 0.55f, ["browInnerUp"] = 0.8f },
        ["anger"] = new() { ["browDown"] = 1f, ["mouthFrown"] = 0.7f },
        ["sad"] = new() { ["browInnerUp"] = 1f, ["mouthFrown"] = 0.9f },
        ["kiss"] = new() { ["mouthPucker"] = 1f, ["eyeBlinkLeft"] = 0.7f, ["eyeBlinkRight"] = 0.7f },
        ["smug"] = new() { ["mouthSmile"] = 0.45f, ["browDown"] = 0.25f },
    };

    private readonly List<(MeshInstance3D Mesh, Dictionary<string, int> Index)> _meshes = new();
    private readonly Dictionary<string, float> _current = new();
    private Dictionary<string, float> _target = new();
    private bool _talking;
    private double _blinkIn = 2, _blink, _time;
    private readonly Random _rng = new();

    public static Face? Find(Node model)
    {
        var face = new Face();
        foreach (var mi in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (mi.Mesh is null) continue;
            var count = mi.GetBlendShapeCount();
            if (count == 0) continue;
            var index = new Dictionary<string, int>();
            if (mi.Mesh is ArrayMesh am)
                for (var i = 0; i < count; i++) index[am.GetBlendShapeName(i)] = i;
            if (index.ContainsKey("eyeBlinkLeft") || index.ContainsKey("mouthSmile")) face._meshes.Add((mi, index));
        }
        return face._meshes.Count > 0 ? face : null;
    }

    public void Set(string expression, bool talking = false)
    {
        _target = Expressions.GetValueOrDefault(expression, Expressions["neutral"]);
        _talking = talking;
    }

    public void Update(float dt)
    {
        _time += dt;
        _blinkIn -= dt;
        if (_blinkIn <= 0) { _blink = 0.16; _blinkIn = 1.5 + _rng.NextDouble() * 4; }
        _blink = Math.Max(0, _blink - dt);
        var keys = new HashSet<string>(_current.Keys.Concat(_target.Keys)) { "eyeBlinkLeft", "eyeBlinkRight", "jawOpen" };
        foreach (var k in keys)
        {
            var goal = _target.GetValueOrDefault(k);
            if (k is "eyeBlinkLeft" or "eyeBlinkRight" && _blink > 0) goal = 1;
            if (k == "jawOpen" && _talking) goal = Math.Max(goal, 0.25f + 0.25f * (float)Math.Abs(Math.Sin(_time * 11) * Math.Sin(_time * 3.7)));
            var v = Mathf.Lerp(_current.GetValueOrDefault(k), goal, 1 - Mathf.Exp(-(k.StartsWith("eyeBlink") ? 40 : 10) * dt));
            _current[k] = v;
            foreach (var (mesh, index) in _meshes)
                if (index.TryGetValue(k, out var i)) mesh.SetBlendShapeValue(i, v);
        }
    }
}
