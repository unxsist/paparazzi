using Flash.Npc;
using Flash.Sim.Story;
using Flash.World;
using Godot;

namespace Flash.Story;

/// <summary>
/// Someone the story sends Lou to (Mum at the laundromat, Benny at his counter): stands at their
/// place, turns to Lou when he comes near, talks with their face. Their place is out in the county,
/// where the ground gets collision only near Lou, so they find their floor by a ray once it is there.
/// </summary>
public partial class Contact : StaticBody3D
{
    public ContactDef Def { get; set; } = null!;
    public float Yaw { get; set; }
    /// <summary>Their line is on screen.</summary>
    public bool Speaking { get; set; }
    /// <summary>In a conversation: they look at Lou.</summary>
    public bool InTalk { get; set; }
    public const float Height = 1.75f;

    private AnimationPlayer? _anim;
    private string _playing = "";
    private Face? _face;
    private bool _grounded;
    private double _groundIn;

    public override void _Ready()
    {
        Name = $"Contact_{Def.Id}";
        CollisionLayer = 2; CollisionMask = 0;
        AddChild(new CollisionShape3D { Shape = new CapsuleShape3D { Radius = 0.32f, Height = Height - 0.2f }, Position = new Vector3(0, (Height - 0.2f) / 2, 0) });
        var model = Kit.Exists(Def.Model) ? Kit.Instance(Def.Model, Vector3.One, character: true) : StandIn.Character(Height, "lilac", "skin_tan");
        model.Name = "Model";
        AddChild(model);
        _anim = model.FindChildren("*", "AnimationPlayer", true, false).OfType<AnimationPlayer>().FirstOrDefault();
        _face = Face.Find(model);
        AddChild(DevLabels.Make(Tr(Def.NameKey), Height + 0.4f, new Color("#ffd166")));
        Rotation = new Vector3(0, Yaw, 0);
    }

    public override void _PhysicsProcess(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("Contact.tick");
        var dt = (float)delta;
        var lou = Flash.Player.Player.Instance;
        if (lou is null) return;
        var near = lou.GlobalPosition.DistanceTo(GlobalPosition);
        if (near > 150) return;
        _groundIn -= delta;
        if (!_grounded && _groundIn <= 0)
        {
            _groundIn = 0.3;
            var at = GlobalPosition;
            var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(at + Vector3.Up * 2.5f, at + Vector3.Down * 6, 1));
            if (hit.Count > 0) { _grounded = true; GlobalPosition = at with { Y = hit["position"].AsVector3().Y }; }
        }
        // turned to Lou when he is close, back to the street when he goes
        var look = InTalk || near < 7;
        var to = lou.GlobalPosition - GlobalPosition; to.Y = 0;
        var wanted = look && to.LengthSquared() > 0.01f ? Mathf.Atan2(-to.X, -to.Z) : Yaw;
        Rotation = new Vector3(0, Mathf.LerpAngle(Rotation.Y, wanted, 1 - Mathf.Exp(-5 * dt)), 0);
        if (_face is not null)
        {
            _face.Set(InTalk ? "smile" : "neutral", Speaking);
            _face.Target = look ? lou.Head.GlobalPosition : null;
            _face.Update(dt);
        }
        _playing = Anim.Play(_anim, "idle", _playing);
    }
}
