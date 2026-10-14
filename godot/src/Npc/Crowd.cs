using Flash.App;
using Flash.Sim.Content;
using Flash.World;
using Godot;

namespace Flash.Npc;

/// <summary>Spawns the Boulevard's moderate crowd: wanderers by weight on both sidewalks, plus the people at their posts.</summary>
public partial class Crowd : Node3D
{
    public Boulevard Street { get; set; } = null!;
    public Signals Signals { get; set; } = null!;
    /// <summary>From the crowd density setting (10, 18 or 28).</summary>
    [Export] public int Wanderers = Settings.Current.Wanderers;

    private readonly RandomNumberGenerator _rng = new() { Seed = 2026 };

    public override void _Ready()
    {
        var defs = Game.Instance.Content.Crowd.Values.ToList();
        var pool = defs.Where(d => d.Weight > 0).ToList();
        var total = pool.Sum(d => d.Weight);
        var lou = Street.PlayerStart.X;
        for (var i = 0; i < Wanderers && pool.Count > 0; i++)
        {
            var r = _rng.RandfRange(0, (float)total);
            var def = pool.First();
            foreach (var d in pool) { r -= (float)d.Weight; if (r <= 0) { def = d; break; } }
            // Two thirds on Lou's (north) side, near him.
            var side = _rng.Randf() < 0.66f ? -1 : 1;
            var x = Mathf.Clamp(lou + _rng.RandfRange(-36, 36), Boulevard.MinX + 3, Boulevard.MaxX - 3);
            var at = new Vector3(x, 0.15f, side * _rng.RandfRange(Boulevard.Kerb + 1.3f, Boulevard.Frontage - 0.8f));
            Add(def, at, side);
        }
        foreach (var def in defs.Where(d => d.Post is not null))
        {
            var post = Street.Waypoint(def.Post!);
            Add(def, post, Mathf.Sign(post.Z) < 0 ? -1 : 1);
        }
    }

    private void Add(CrowdDef def, Vector3 at, int side)
    {
        var rng = new RandomNumberGenerator { Seed = _rng.Randi() };
        var p = new Pedestrian { Def = def, Street = Street, Signals = Signals, Side = side, Rng = rng, Position = at, Name = $"{def.Id}_{GetChildCount()}" };
        AddChild(p);
    }
}
