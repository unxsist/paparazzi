using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>
/// A character's face: blinking, glancing about, looking at someone, talking, and expressions set by
/// what the character is doing. Painted faces (the cast's style, blender/flashchars2/facepaint.py)
/// animate the drawing in face_paint.gdshaderinc through the fd_ uniforms of the character's own
/// copy of its skin materials; the Meshy models' baked faces take the same uniforms (lids drawn
/// over their eyes, a mouth opening over their lips: surface.gdshaderinc MESHYFACE); modelled
/// faces drive ARKit-style shape keys (docs/art/ASSET_SPEC.md).
/// Does nothing on models with neither.
/// </summary>
public sealed class Face
{
    // modelled faces: shape key weights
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

    // painted faces: the drawing's channels (the fd_ uniforms) and each expression's targets
    // (facepaint.py EXPRESSIONS are the same for the Blender previews)
    private enum C { BlinkL, BlinkR, GazeX, GazeY, Happy, Wide, Angry, Sad, Open, Smile, Round, Asym, RaiseL, RaiseR, Count }
    private static readonly Dictionary<string, Dictionary<C, float>> Paint = new()
    {
        ["neutral"] = new(),
        ["smile"] = new() { [C.Smile] = 0.85f, [C.Happy] = 0.35f, [C.Open] = 0.08f, [C.RaiseL] = 0.15f, [C.RaiseR] = 0.15f },
        ["cheer"] = new() { [C.Smile] = 1f, [C.Happy] = 1f, [C.Open] = 0.75f, [C.RaiseL] = 0.5f, [C.RaiseR] = 0.5f },
        ["shock"] = new() { [C.Wide] = 1f, [C.Open] = 0.85f, [C.Round] = 0.85f, [C.Smile] = -0.2f, [C.RaiseL] = 0.9f, [C.RaiseR] = 0.9f },
        ["anger"] = new() { [C.Angry] = 1f, [C.Smile] = -0.7f, [C.Open] = 0.22f },
        ["sad"] = new() { [C.Sad] = 1f, [C.Smile] = -0.85f, [C.BlinkL] = 0.15f, [C.BlinkR] = 0.15f, [C.GazeY] = -0.12f },
        ["kiss"] = new() { [C.Round] = 1f, [C.Open] = 0.3f, [C.BlinkL] = 1f, [C.BlinkR] = 1f },
        ["smug"] = new() { [C.Smile] = 0.5f, [C.Asym] = 0.35f, [C.BlinkL] = 0.3f, [C.BlinkR] = 0.3f, [C.RaiseL] = 0.15f, [C.RaiseR] = 0.35f },
    };

    private readonly List<(MeshInstance3D Mesh, Dictionary<string, int> Index)> _meshes = new();
    private readonly List<ShaderMaterial> _paint = new();
    private readonly Dictionary<string, float> _current = new();
    private Dictionary<string, float> _target = new();
    private string _expression = "neutral";
    private bool _talking;
    private double _blinkIn = 2, _blink, _time;
    private readonly Random _rng = new();

    private Node3D? _model;
    private Skeleton3D? _skeleton;
    private int _headBone = -1;
    private readonly float[] _cur = new float[(int)C.Count];
    private readonly float[] _goal = new float[(int)C.Count];
    private double _blinkT = -1, _gazeHold, _syllable, _phrase, _pause, _browFlash;
    private Vector2 _gaze, _talkMouth;

    /// <summary>Where the character looks (a world position), or null to glance about.</summary>
    public Vector3? Target { get; set; }

    public static Face? Find(Node model)
    {
        var face = new Face { _model = model as Node3D };
        foreach (var mi in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
        {
            if (mi.Mesh is null) continue;
            if (Surfaces.FacePaint(mi) is not null || Surfaces.MeshyFace(mi) is not null)
            {
                // this character's own copy of each painted skin material (or a Meshy model's face), so it blinks on its own
                for (var i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
                    if (mi.GetSurfaceOverrideMaterial(i) is ShaderMaterial m && m.Shader?.ResourcePath is { } sp
                        && (sp.EndsWith("surface_face.gdshader") || sp.EndsWith("surface_meshyface.gdshader")))
                    {
                        var own = (ShaderMaterial)m.Duplicate();
                        mi.SetSurfaceOverrideMaterial(i, own);
                        face._paint.Add(own);
                    }
                continue;
            }
            var count = mi.GetBlendShapeCount();
            if (count == 0) continue;
            var index = new Dictionary<string, int>();
            if (mi.Mesh is ArrayMesh am)
                for (var i = 0; i < count; i++) index[am.GetBlendShapeName(i)] = i;
            if (index.ContainsKey("eyeBlinkLeft") || index.ContainsKey("mouthSmile")) face._meshes.Add((mi, index));
        }
        if (face._meshes.Count == 0 && face._paint.Count == 0) return null;
        face._skeleton = model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        face._headBone = face._skeleton?.FindBone("Head") ?? -1;
        face._blinkIn = face._rng.NextDouble() * 3;
        return face;
    }

    public void Set(string expression, bool talking = false)
    {
        _expression = Paint.ContainsKey(expression) ? expression : "neutral";
        _target = Expressions.GetValueOrDefault(expression, Expressions["neutral"]);
        if (talking && !_talking) _phrase = 0;
        _talking = talking;
    }

    /// <summary>No blink for this long (a portrait being taken).</summary>
    public void HoldBlink(double seconds) => _blinkIn = Math.Max(_blinkIn, seconds);

    public void Update(float dt)
    {
        _time += dt;
        if (_paint.Count > 0) UpdatePaint(dt);
        if (_meshes.Count > 0) UpdateShapes(dt);
    }

    private float R(double a, double b) => (float)(a + (b - a) * _rng.NextDouble());

    private void UpdatePaint(float dt)
    {
        Array.Clear(_goal);
        foreach (var (c, v) in Paint[_expression]) _goal[(int)c] = v;

        // blinks every few seconds, sometimes twice: quick to close, a little slower to open
        _blinkIn -= dt;
        if (_blinkIn <= 0) { _blinkT = 0; _blinkIn = _rng.NextDouble() < 0.15 ? 0.3 : R(2.0, 5.5); }
        var blink = 0f;
        if (_blinkT >= 0)
        {
            _blinkT += dt;
            var t = (float)_blinkT;
            blink = t < 0.06f ? t / 0.06f : t < 0.10f ? 1f : 1f - Mathf.SmoothStep(0.10f, 0.24f, t);
            if (_blinkT > 0.24) _blinkT = -1;
        }

        // the eyes: on the target when it is in front, otherwise glancing about in quick saccades
        var gazeGoal = _gaze;
        if (Target is { } at && LookDirection(at) is { } look) gazeGoal = look;
        else
        {
            _gazeHold -= dt;
            if (_gazeHold <= 0)
            {
                _gazeHold = R(0.6, 2.8);
                gazeGoal = _rng.NextDouble() < 0.45 ? Vector2.Zero : new Vector2(R(-0.25, 0.25), R(-0.10, 0.10));
            }
        }
        _gaze = gazeGoal;

        // talking: syllables of mouth shapes in phrases, a brow lift as a phrase starts
        if (_talking)
        {
            _syllable -= dt;
            _phrase -= dt;
            if (_phrase <= 0 && _pause <= 0) _pause = R(0.25, 0.7);
            if (_pause > 0)
            {
                _pause -= dt;
                _talkMouth = Vector2.Zero;
                if (_pause <= 0) { _phrase = R(1.2, 3.2); _browFlash = 0.45; }
            }
            else if (_syllable <= 0)
            {
                _syllable = R(0.08, 0.17);
                _talkMouth = _rng.NextDouble() < 0.18 ? Vector2.Zero : new Vector2(R(0.18, 0.62), _rng.NextDouble() < 0.35 ? R(0.3, 0.8) : 0f);
            }
            _goal[(int)C.Open] = Mathf.Max(_goal[(int)C.Open], _talkMouth.X);
            _goal[(int)C.Round] = Mathf.Max(_goal[(int)C.Round], _talkMouth.Y);
        }
        _browFlash -= dt;
        if (_browFlash > 0) { _goal[(int)C.RaiseL] += 0.35f; _goal[(int)C.RaiseR] += 0.35f; }

        _goal[(int)C.BlinkL] = Mathf.Max(_goal[(int)C.BlinkL], blink);
        _goal[(int)C.BlinkR] = Mathf.Max(_goal[(int)C.BlinkR], blink);
        _goal[(int)C.GazeX] += _gaze.X;
        _goal[(int)C.GazeY] += _gaze.Y;
        for (var i = 0; i < (int)C.Count; i++)
        {
            var c = (C)i;
            // blinks and saccades are near instant, the mouth snappy when talking, moods ease in
            var rate = c is C.BlinkL or C.BlinkR ? 60f : c is C.GazeX or C.GazeY ? 30f : (c is C.Open or C.Round) && _talking ? 28f : 12f;
            _cur[i] = Mathf.Lerp(_cur[i], _goal[i], 1 - Mathf.Exp(-rate * dt));
        }
        var eyes = new Vector4(_cur[(int)C.BlinkL], _cur[(int)C.BlinkR], Mathf.Clamp(_cur[(int)C.GazeX], -0.32f, 0.32f), Mathf.Clamp(_cur[(int)C.GazeY], -0.16f, 0.16f));
        var mood = new Vector4(_cur[(int)C.Happy], _cur[(int)C.Wide], _cur[(int)C.Angry], _cur[(int)C.Sad]);
        var mouth = new Vector4(_cur[(int)C.Open], _cur[(int)C.Smile], _cur[(int)C.Round], _cur[(int)C.Asym]);
        var brow = new Vector4(_cur[(int)C.RaiseL], _cur[(int)C.RaiseR], 0, 0);
        foreach (var m in _paint)
        {
            m.SetShaderParameter(global::Flash.App.Names.Of("fd_eyes"), eyes);
            m.SetShaderParameter(global::Flash.App.Names.Of("fd_mood"), mood);
            m.SetShaderParameter(global::Flash.App.Names.Of("fd_mouth"), mouth);
            m.SetShaderParameter(global::Flash.App.Names.Of("fd_brow"), brow);
        }
    }

    /// <summary>The gaze (eye radii, +x the character's right) toward a point, or null when it is behind them.</summary>
    private Vector2? LookDirection(Vector3 at)
    {
        if (_model is null) return null;
        var head = _skeleton is not null && _headBone >= 0
            ? _skeleton.GlobalTransform * _skeleton.GetBoneGlobalPose(_headBone).Origin
            : _model.GlobalPosition + Vector3.Up * 1.5f;
        var d = _model.GlobalBasis.Inverse() * (at - head);      // the model faces -Z
        var yaw = Mathf.Atan2(d.X, -d.Z);
        if (Mathf.Abs(yaw) > 1.7f) return null;
        var pitch = Mathf.Atan2(d.Y, new Vector2(d.X, d.Z).Length());
        return new Vector2(Mathf.Clamp(yaw / 0.9f, -1, 1) * 0.30f, Mathf.Clamp(pitch / 0.6f, -1, 1) * 0.15f);
    }

    private void UpdateShapes(float dt)
    {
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
