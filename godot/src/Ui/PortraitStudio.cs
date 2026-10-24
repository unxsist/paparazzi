using Flash.Npc;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// A head-and-shoulders portrait of a character, rendered by the game itself into a texture (the
/// title screen's polaroids): the model in a world of its own, turned a little toward a
/// short-tele camera, warm key, fill and coloured rim light, the painted face set to an expression
/// and looking into the lens. It renders for a few frames while the pose and face settle, then
/// stops (the texture keeps the picture).
/// </summary>
public partial class PortraitStudio : SubViewport
{
    public string Model { get; set; } = "celeb_aria";
    public string Expression { get; set; } = "smile";
    /// <summary>Degrees the character turns away from facing the lens (three-quarter views).</summary>
    public float Turn { get; set; } = 18f;
    public Color Rim { get; set; } = new(1f, 0.45f, 0.8f);
    /// <summary>Keeps rendering (a dialogue's portrait: they blink, look about and talk) instead of one picture.</summary>
    public bool Live { get; set; }
    /// <summary>Live: their mouth moves.</summary>
    public bool Talking { get; set; }
    public int Pixels { get; set; } = 448;

    private Face? _face;
    private int _frames;

    public override void _Ready()
    {
        OwnWorld3D = true;
        TransparentBg = true;
        Size = new Vector2I(Pixels, Pixels);
        Msaa3D = Msaa.Msaa4X;
        RenderTargetUpdateMode = UpdateMode.Always;
        var env = new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.ClearColor, AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color(1f, 0.86f, 0.78f), AmbientLightEnergy = 0.55f, TonemapMode = Godot.Environment.ToneMapper.Agx,
            TonemapExposure = 1.05f, AdjustmentEnabled = true, AdjustmentSaturation = 1.12f, AdjustmentContrast = 1.04f,
        };
        AddChild(new WorldEnvironment { Environment = env });

        var model = Kit.Instance(Model, Vector3.One, character: true);
        AddChild(model);
        model.RotationDegrees = new Vector3(0, 180 + Turn, 0);   // the models face -Z; the lens is at +Z
        var anim = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        if (anim is not null && Anim.Resolve(anim, "idle") is { } idle) anim.Play(idle);
        var head = new Vector3(0, 1.55f, 0);
        var sk = model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
        var bone = sk?.FindBone("Head") ?? -1;
        if (sk is not null && bone >= 0) head = sk.GlobalTransform * sk.GetBoneGlobalRest(bone).Origin;
        // the head from the neck (the Head bone) to the crown (the top of the model): the Meshy
        // characters' heads are bigger than the old ones, so the framing follows its size
        var top = head.Y + 0.3f;
        foreach (var mi in model.FindChildren("*", "MeshInstance3D", true, false).OfType<MeshInstance3D>())
            if (mi.Mesh is not null) top = Mathf.Max(top, (mi.GlobalTransform * mi.GetAabb()).End.Y);
        var hh = Mathf.Clamp(top - head.Y, 0.22f, 0.6f);
        // frame the face a little high, the shoulders at the bottom edge
        var aim = head + new Vector3(0, hh * 0.38f, 0);
        var camera = new Camera3D { Fov = 24, Near = 0.05f, Far = 20, Current = true };
        AddChild(camera);
        camera.Position = aim + new Vector3(0, hh * 0.1f, hh * 4.6f);
        camera.LookAt(aim - new Vector3(0, hh * 0.12f, 0), Vector3.Up);

        AddChild(new DirectionalLight3D { RotationDegrees = new Vector3(-28, 32, 0), LightEnergy = 1.6f, LightColor = new Color(1f, 0.82f, 0.62f), ShadowEnabled = true });
        AddChild(new OmniLight3D { Position = aim + new Vector3(-1.4f, 0.2f, 1.2f), LightEnergy = 0.7f, OmniRange = 6, LightColor = new Color(0.8f, 0.86f, 1f) });
        AddChild(new OmniLight3D { Position = aim + new Vector3(0.9f, 0.5f, -1.0f), LightEnergy = 2.4f, OmniRange = 4, LightColor = Rim });

        _face = Face.Find(model);
        if (_face is not null) { _face.Set(Expression); _face.Target = camera.GlobalPosition; _face.HoldBlink(5); }
    }

    public override void _Process(double delta)
    {
        _frames++;
        if (Live)
        {
            _face?.Set(Expression, Talking);
            _face?.Update((float)delta);
            return;
        }
        _face?.Update(0.03f);
        if (_frames == 12) RenderTargetUpdateMode = UpdateMode.Disabled;   // the picture is taken
    }
}
