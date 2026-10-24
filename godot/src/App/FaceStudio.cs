using Flash.Npc;
using Flash.World;
using Godot;

namespace Flash.App;

/// <summary>
/// Harness: `--faces lou,celeb_aria [--exprs smile,shock] [--hold 1.6]` lines the characters' heads up
/// on the sidewalk, head to head at one height, in front of a portrait camera, and runs their faces
/// through the expressions (blinking and glancing as in the game; in each expression's second half
/// they look into the lens), then quits. With Godot's movie maker it records the faces:
/// `godot-shot -- --path godot --write-movie build/faces/f.png --fixed-fps 24 -- --faces lou --nocrowd`.
/// Every expression's last frame is also saved as build/faces/&lt;i&gt;_&lt;expression&gt;.png when --sheet dir is given.
/// `--body` frames them head to toe standing on the ground (clothes, hands, the crowd's outfits);
/// `--clip run` plays that animation (in place) instead of idle.
/// </summary>
public partial class FaceStudio : Node3D
{
    public static readonly string[] All = { "neutral", "smile", "talk", "shock", "anger", "sad", "cheer", "smug", "kiss" };

    public string[] Models { get; set; } = { "lou" };
    public string[] Expressions { get; set; } = All;
    public float Hold { get; set; } = 1.6f;
    public string? SheetDir { get; set; }
    public bool Body { get; set; }
    public string Clip { get; set; } = "idle";

    private readonly List<(Node3D Model, Face? Face)> _cast = new();
    private Camera3D _camera = null!;
    private double _t;
    private int _shown = -1;

    public override void _Ready()
    {
        var spacing = Body ? 0.95f : 0.64f;
        var headY = Body ? 0.95f : 1.75f;
        var n = Models.Length;
        for (var i = 0; i < n; i++)
        {
            var model = Kit.Instance(Models[i], Vector3.One, character: true);
            AddChild(model);
            model.Position = new Vector3((i - (n - 1) * 0.5f) * spacing, 0, 0);
            model.RotationDegrees = new Vector3(0, 180, 0);     // the models face -Z: turn them to the camera
            var anim = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
            if (anim is not null && Anim.Resolve(anim, Clip) is { } clip) anim.Play(clip);
            // head to head: lift each so its head sits at one height
            var sk = model.FindChildren("*", "Skeleton3D", true, false).OfType<Skeleton3D>().FirstOrDefault();
            var bone = sk?.FindBone("Head") ?? -1;
            if (sk is not null && bone >= 0 && !Body)
            {
                var head = sk.GlobalTransform * sk.GetBoneGlobalRest(bone).Origin;
                model.Position += Vector3.Up * (headY - (head.Y - GlobalPosition.Y));
            }
            _cast.Add((model, Face.Find(model)));
        }
        var width = n * spacing + 0.2f;
        _camera = new Camera3D { Name = "StudioCamera", Fov = 20, Near = 0.5f, Far = 200 };
        AddChild(_camera);
        var aspect = GetViewport().GetVisibleRect().Size.Aspect();
        var vfov = Mathf.DegToRad(_camera.Fov);
        var dist = Mathf.Max(width / aspect, Body ? 2.05f : 0.62f) * 0.5f / Mathf.Tan(vfov * 0.5f);
        _camera.Position = new Vector3(0, headY + 0.02f, dist);     // looking down -Z at the heads
        _camera.Current = true;
        // a soft key and fill from the camera side, so the faces read whatever the sun does
        AddChild(new OmniLight3D { Position = new Vector3(-1.2f, headY + 0.9f, 2.2f), LightEnergy = 1.2f, OmniRange = 8, LightColor = new Color(1, 0.9f, 0.8f), ShadowEnabled = true });
        AddChild(new OmniLight3D { Position = new Vector3(1.6f, headY + 0.2f, 2.5f), LightEnergy = 0.5f, OmniRange = 8, LightColor = new Color(0.8f, 0.88f, 1f) });
    }

    public override void _Process(double delta)
    {
        _t += delta;
        var i = (int)(_t / Hold);
        if (i >= Expressions.Length) { GetTree().Quit(); return; }
        var expr = Expressions[i];
        var phase = (_t - i * Hold) / Hold;
        foreach (var (_, face) in _cast)
        {
            if (face is null) continue;
            face.Set(expr == "talk" ? "neutral" : expr, talking: expr == "talk");
            face.Target = phase > 0.5 ? _camera.GlobalPosition : null;
            face.Update((float)delta);
        }
        if (SheetDir is not null && i != _shown && _shown >= 0) Save(_shown);
        _shown = i;
        if (SheetDir is not null && i == Expressions.Length - 1 && _t + delta >= (i + 1) * Hold) Save(i);
    }

    private void Save(int i)
    {
        DirAccess.MakeDirRecursiveAbsolute(SheetDir!);
        var img = GetViewport().GetTexture().GetImage();
        img.SavePng($"{SheetDir}/{i}_{Expressions[i]}.png");
    }
}
