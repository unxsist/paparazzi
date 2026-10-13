using Flash.App;
using Flash.Cameras;
using Flash.Npc;
using Flash.Sim.Photo;
using Godot;

namespace Flash.Photo;

/// <summary>
/// Measures the frame at the moment of the shutter: for every celebrity, how big, how centred,
/// how visible, how sharp, how blurred and how lit they were. The sim scores the result.
/// </summary>
public static class ShotBuilder
{
    private static readonly Dictionary<string, (Vector2 Pos, double Time)> LastScreen = new();

    /// <summary>After a shot with nobody usable in it: who stood in the way of an on-screen celebrity.</summary>
    public static string? BlockedBy { get; private set; }

    /// <summary>Call every frame while aiming so motion blur can use screen-space speed.</summary>
    public static void Track(Camera3D cam, IEnumerable<Celeb> celebs)
    {
        var now = Time.GetTicksMsec() / 1000.0;
        foreach (var c in celebs)
        {
            var p = c.GlobalPosition + Vector3.Up * c.Height * 0.5f;
            if (cam.IsPositionBehind(p)) { LastScreen.Remove(c.Def.Id); continue; }
            LastScreen[c.Def.Id] = (cam.UnprojectPosition(p), now);
        }
    }

    public static ShotDescription Build(Viewfinder vf, IEnumerable<Celeb> celebs)
    {
        var cam = vf.Camera;
        var size = cam.GetViewport().GetVisibleRect().Size;
        var now = Time.GetTicksMsec() / 1000.0;
        var subjects = new List<SubjectInShot>();
        var player = vf.Player;
        var pxPerDeg = size.Y / cam.Fov;
        BlockedBy = null;
        string? blocker = null;
        foreach (var c in celebs)
        {
            if (c.InCar) continue;
            var h = c.Height;
            var basePos = c.GlobalPosition;
            var points = new[] { 1.0f, 0.9f, 0.7f, 0.5f, 0.25f, 0.05f }.Select(f => basePos + Vector3.Up * h * f).ToArray();
            if (points.All(cam.IsPositionBehind)) continue;
            var screen = points.Select(p => cam.IsPositionBehind(p) ? (Vector2?)null : cam.UnprojectPosition(p)).ToArray();
            var inFrame = screen.Where(s => s.HasValue).Select(s => s!.Value).ToList();
            if (inFrame.Count == 0) continue;
            var minY = inFrame.Min(s => s.Y); var maxY = inFrame.Max(s => s.Y);
            var coverage = (maxY - minY) / size.Y * (6f / inFrame.Count); // extrapolate when partly behind
            var centre = new Vector2(inFrame.Average(s => s.X), inFrame.Average(s => s.Y));
            var offCentre = Mathf.Max(Mathf.Abs(centre.X - size.X / 2) / (size.X / 2), Mathf.Abs(centre.Y - size.Y / 2) / (size.Y / 2));
            var visibleCount = 0;
            for (var i = 0; i < points.Length; i++)
            {
                var s = screen[i];
                if (s is null || s.Value.X < 0 || s.Value.Y < 0 || s.Value.X > size.X || s.Value.Y > size.Y) continue;
                var q = PhysicsRayQueryParameters3D.Create(cam.GlobalPosition, points[i], 1 | 2 | Walker.Bystanders);
                q.Exclude = new Godot.Collections.Array<Rid> { player.GetRid(), c.GetRid() };
                var hit = vf.GetWorld3D().DirectSpaceState.IntersectRay(q);
                if (hit.Count == 0) visibleCount++;
                else if (hit["collider"].AsGodotObject() is Node n)
                    blocker = n is Bodyguard g ? $"{g.Principal.Def.Name.Get(App.Game.Instance.Locale)}'s bodyguard" : n is Pedestrian ? "a tourist" : n is RivalPap ? "Vic" : null;
            }
            var visible = visibleCount / (double)points.Length;
            if (visible < 0.3 && blocker is not null) BlockedBy = blocker;
            if (OS.GetCmdlineUserArgs().Contains("--trace"))
                GD.Print($"shot: {c.Def.Id} inFrame={inFrame.Count} coverage={coverage:0.00} offCentre={offCentre:0.00} visible={visible:0.00} moment={c.Current?.MomentId}");
            if (visible <= 0) continue;
            var toCam = cam.GlobalPosition - basePos; toCam.Y = 0;
            var facing = toCam.LengthSquared() > 0.0001f ? c.Facing.Dot(toCam.Normalized()) : 0;
            if (c.FaceCovered) facing = Mathf.Min(facing, -0.3f);
            var dist = cam.GlobalPosition.DistanceTo(basePos + Vector3.Up * h * 0.6f);
            var focusError = Mathf.Abs(dist - vf.FocusDistance);
            var dof = Viewfinder.DofHalf(dist, vf.FocalMm, (float)Game.Instance.Lens.Brightness);
            var subjectPxPerSec = 0f;
            if (LastScreen.TryGetValue(c.Def.Id, out var last) && now - last.Time < 0.2)
            {
                var cur = cam.UnprojectPosition(basePos + Vector3.Up * h * 0.5f);
                subjectPxPerSec = (cur - last.Pos).Length() / (float)Mathf.Max(now - last.Time, 0.004);
            }
            var blurPx = (subjectPxPerSec + vf.ShakeDegPerSec * pxPerDeg) * (float)vf.ShutterSeconds * (1000f / size.Y);
            var light = vf.LightAt(basePos + Vector3.Up * h * 0.8f) * (float)vf.ShutterSeconds * 300f * (0.5f + (float)Game.Instance.Lens.Brightness);
            var moment = c.Current;
            var rivals = moment is not null && RivalPap.ShotMoments.Contains((c.Def.Id, moment.Serial)) ? 1 : 0;
            var phones = moment is not null ? Pedestrian.PhoneShots.GetValueOrDefault((c.Def.Id, moment.Serial)) : 0;
            subjects.Add(new SubjectInShot(
                c.Def.Id, moment?.MomentId ?? "walking", moment?.Phase ?? 0.5, coverage, offCentre, facing, visible,
                focusError, dof, blurPx, light, rivals, false, moment?.CompanionId, phones));
        }
        return new ShotDescription(Game.Instance.Clock.Now, vf.FocalMm, vf.ShutterSeconds, vf.Flash, subjects);
    }
}
