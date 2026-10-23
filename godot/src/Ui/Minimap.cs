using Flash.App;
using Flash.Npc;
using Flash.Sim.World;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The minimap in the corner: the county round Lou, turned with the camera (what is ahead is up),
/// zooming out as he speeds up; the GPS route to the objective along the roads, the objective's pin
/// (on the rim when it is further), the people the story sends him to, the stars nearby, north on the
/// rim; under it the neighbourhood he is in and, riding, his speed.
/// </summary>
public partial class Minimap : Control
{
    public const float Radius = 122;
    private Control _mask = null!, _map = null!, _rim = null!;
    private Label _place = null!, _speed = null!;
    private float _scale = 1.1f;   // pixels per metre
    private float _turn;
    private double _placeIn;
    private string _hood = "";

    /// <summary>The neighbourhood Lou entered (for the HUD's big title), or empty.</summary>
    public event Action<string>? Entered;

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        CustomMinimumSize = new Vector2(Radius * 2, Radius * 2 + 54);
        // a soft shadow under the disc
        var shadow = new Control { Size = new Vector2(Radius * 2, Radius * 2), MouseFilter = MouseFilterEnum.Ignore };
        shadow.Draw += () => { for (var i = 0; i < 8; i++) shadow.DrawCircle(new Vector2(Radius + 3, Radius + 8), Radius + 10 - i * 1.5f, new Color(0, 0, 0, 0.045f)); };
        AddChild(shadow);
        // the circle: a parent that draws the disc and clips the map to it
        _mask = new Control { Position = Vector2.Zero, Size = new Vector2(Radius * 2, Radius * 2), ClipChildren = ClipChildrenMode.Only, MouseFilter = MouseFilterEnum.Ignore };
        _mask.Draw += () => _mask.DrawCircle(new Vector2(Radius, Radius), Radius, MapMeshes.Sea);
        AddChild(_mask);
        _map = new Control { Size = _mask.Size, MouseFilter = MouseFilterEnum.Ignore };
        _map.Draw += DrawMap;
        _mask.AddChild(_map);
        _rim = new Control { Size = _mask.Size, MouseFilter = MouseFilterEnum.Ignore };
        _rim.Draw += DrawRim;
        AddChild(_rim);
        _place = new Label
        {
            Position = new Vector2(0, Radius * 2 + 6), Size = new Vector2(Radius * 2, 24), HorizontalAlignment = HorizontalAlignment.Center,
            LabelSettings = UiStyle.Text(UiStyle.Anton, 20, UiStyle.Cream, 6, new Color(UiStyle.Ink, 0.85f)),
        };
        AddChild(_place);
        _speed = new Label
        {
            Position = new Vector2(-6, Radius * 2 - 40), Size = new Vector2(90, 40), HorizontalAlignment = HorizontalAlignment.Right,
            LabelSettings = UiStyle.Text(UiStyle.Anton, 30, UiStyle.Gold, 7, new Color(UiStyle.Ink, 0.9f)),
        };
        AddChild(_speed);
    }

    private static Vector2 V(Vec2 p) => new((float)p.X, (float)p.Z);

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("minimap");
        var county = County.Instance;
        var lou = Flash.Player.Player.Instance;
        if (county?.Layout is null || lou is null) return;
        var dt = (float)delta;
        // turned with the camera: its forward is up
        var fwd = lou.Rig?.GroundForward ?? Vector3.Forward;
        var want = Mathf.Atan2(-fwd.X, -fwd.Z);
        _turn = Mathf.LerpAngle(_turn, want, 1 - Mathf.Exp(-10 * dt));
        var speed = lou.GroundSpeed;
        _scale = Mathf.Lerp(_scale, Mathf.Lerp(1.15f, 0.42f, Mathf.Clamp((speed - 4) / 26, 0, 1)), 1 - Mathf.Exp(-2.5f * dt));
        _speed.Visible = lou.Mounted && speed > 1;
        _speed.Text = $"{speed * 3.6f:0}";
        var here = V(county.ToCounty(lou.GlobalPosition));
        // the neighbourhood
        _placeIn -= delta;
        if (_placeIn <= 0)
        {
            _placeIn = 0.5;
            var p = new Vec2(here.X, here.Y);
            var hood = county.Layout.Hoods.FirstOrDefault(h => Geo.Inside(p, h.Polygon));
            var name = hood?.Name.Get(Game.Instance.Locale).ToUpperInvariant() ?? Wild(county.Layout, p);
            if (name != _hood)
            {
                var first = _hood.Length == 0;
                _hood = name;
                _place.Text = name;
                if (!first && name.Length > 0) Entered?.Invoke(name);
            }
        }
        _map.QueueRedraw();
        _rim.QueueRedraw();
    }

    /// <summary>Out of town: the kind of country (the hills, the mountains, the desert...), from the area underfoot.</summary>
    private static string Wild(CountyLayout layout, Vec2 p)
    {
        var area = layout.Areas.FirstOrDefault(a => a.Kind is "hills" or "mountains" or "desert" or "island" or "peninsula" or "beach" or "park" && Geo.Inside(p, a.Polygon));
        return area is null ? "" : TranslationServer.Translate($"ui.area.{area.Kind}").ToString().ToUpperInvariant();
    }

    /// <summary>A county point on the minimap (unclamped).</summary>
    private Vector2 ToMap(Vector2 county, Vector2 here) => new Vector2(Radius, Radius) + (county - here).Rotated(_turn) * _scale;

    private void DrawMap()
    {
        var county = County.Instance;
        var lou = Flash.Player.Player.Instance;
        if (county?.Layout is not { } layout || lou is null) return;
        var here = V(county.ToCounty(lou.GlobalPosition));
        var xf = new Transform2D(_turn, new Vector2(_scale, _scale), 0, Vector2.Zero);
        xf.Origin = new Vector2(Radius, Radius) - xf.BasisXform(here);
        _map.DrawSetTransformMatrix(xf);
        _map.DrawMesh(MapMeshes.Ground(layout), null);
        _map.DrawMesh(MapMeshes.Roads(layout), null);
        if (_scale > 0.55f) _map.DrawMesh(MapMeshes.Buildings(layout), null);
        _map.DrawSetTransformMatrix(Transform2D.Identity);
        // the route: a bold line along the roads
        if (Flash.Story.MissionDirector.Instance?.Route is { Count: > 1 } route)
        {
            var pts = route.Select(p => ToMap(p, here)).ToArray();
            _map.DrawPolyline(pts, new Color("#ff4f6d", 0.25f), 14, true);
            _map.DrawPolyline(pts, UiStyle.Ink, 8, true);
            _map.DrawPolyline(pts, new Color("#ff5a76"), 5, true);
        }
        // the landmarks, small
        foreach (var l in layout.Landmarks)
        {
            var p = ToMap(V(l.At), here);
            if (p.DistanceTo(new Vector2(Radius, Radius)) > Radius - 4) continue;
            _map.DrawCircle(p, 3.5f, UiStyle.Ink);
            _map.DrawCircle(p, 2, UiStyle.Cream);
        }
        // Lou: an arrow, pointing where he faces
        var c = new Vector2(Radius, Radius);
        var f3 = lou.Facing;
        var f = new Vector2(f3.X, f3.Z).Normalized().Rotated(_turn);
        var s = new Vector2(-f.Y, f.X);
        _map.DrawColoredPolygon(new[] { c + f * 12, c - f * 8 + s * 8, c - f * 4, c - f * 8 - s * 8 }, UiStyle.Ink);
        _map.DrawColoredPolygon(new[] { c + f * 9, c - f * 6 + s * 6, c - f * 3, c - f * 6 - s * 6 }, UiStyle.Gold);
    }

    private void DrawRim()
    {
        var county = County.Instance;
        var lou = Flash.Player.Player.Instance;
        if (county?.Layout is null || lou is null) return;
        var c = new Vector2(Radius, Radius);
        // the glass: a light sweep over the top, the rim, ticks every eighth of the compass
        _rim.DrawArc(c, Radius - 14, Mathf.Pi * 1.1f, Mathf.Pi * 1.9f, 48, new Color(1, 1, 1, 0.10f), 16, true);
        _rim.DrawArc(c, Radius - 1, 0, Mathf.Tau, 96, UiStyle.Ink, 6, true);
        _rim.DrawArc(c, Radius - 4, 0, Mathf.Tau, 96, new Color(UiStyle.Gold, 0.9f), 2, true);
        for (var i = 0; i < 8; i++)
        {
            var d = new Vector2(0, -1).Rotated(_turn + i * Mathf.Pi / 4);
            _rim.DrawLine(c + d * (Radius - 5), c + d * (Radius - (i % 2 == 0 ? 13 : 9)), new Color(UiStyle.Cream, 0.85f), 2, true);
        }
        var here = V(county.ToCounty(lou.GlobalPosition));
        // north
        var north = c + new Vector2(0, -1).Rotated(_turn) * (Radius - 2);
        _rim.DrawCircle(north, 11, UiStyle.Ink);
        _rim.DrawString(UiStyle.Anton, north + new Vector2(-5, 7), "N", HorizontalAlignment.Left, -1, 17, UiStyle.Cream);
        // the stars about (gold) and the people the story sends Lou to (teal); further ones on the rim
        foreach (var celeb in Celeb.All)
        {
            if (celeb.InCar || !celeb.Visible) continue;
            var at = V(county.ToCounty(celeb.GlobalPosition));
            if ((at - here).Length() > 450) continue;
            Icon(Clamp(ToMap(at, here), c, out var onRim), UiStyle.Gold, true, onRim);
        }
        if (Flash.Story.MissionDirector.Instance is { } story)
            foreach (var contact in story.ContactPositions())
            {
                var at = V(county.ToCounty(contact));
                if ((at - here).Length() > 600) continue;
                Icon(Clamp(ToMap(at, here), c, out var onRim), UiStyle.Teal, false, onRim);
            }
        // the day's sightings, wherever they are: a star on the rim
        if (Flash.Story.MissionDirector.Instance is { } director)
            foreach (var (at3, _) in director.SightingSpots())
            {
                var p = Clamp(ToMap(V(county.ToCounty(at3)), here), c, out var onRim);
                var pulse = 1 + 0.18f * Mathf.Sin((float)Time.GetTicksMsec() / 180f);
                _rim.DrawCircle(p, 10 * pulse, new Color(UiStyle.Gold, 0.35f));
                Icon(p, UiStyle.Gold, true, onRim);
            }
        // the objective
        if (Flash.Story.MissionDirector.Instance?.Target is { } target)
        {
            var p = Clamp(ToMap(V(county.ToCounty(target)), here), c, out var onRim);
            _rim.DrawCircle(p + new Vector2(0, -10), 11, UiStyle.Ink);
            _rim.DrawColoredPolygon(new[] { p, p + new Vector2(-8, -14), p + new Vector2(8, -14) }, UiStyle.Ink);
            _rim.DrawCircle(p + new Vector2(0, -10), 8.5f, new Color("#ff4f6d"));
            _rim.DrawCircle(p + new Vector2(0, -10), 3.2f, UiStyle.Cream);
            if (onRim)
            {
                var metres = (V(county.ToCounty(target)) - here).Length();
                var text = metres >= 1000 ? $"{metres / 1000:0.0} km" : $"{metres:0} m";
                _rim.DrawStringOutline(UiStyle.Mono, p + new Vector2(-30, 14), text, HorizontalAlignment.Center, 60, 13, 5, UiStyle.Ink);
                _rim.DrawString(UiStyle.Mono, p + new Vector2(-30, 14), text, HorizontalAlignment.Center, 60, 13, UiStyle.Cream);
            }
        }
    }

    private static Vector2 Clamp(Vector2 p, Vector2 c, out bool onRim)
    {
        var d = p - c;
        onRim = d.Length() > Radius - 10;
        return onRim ? c + d.Normalized() * (Radius - 10) : p;
    }

    private void Icon(Vector2 p, Color colour, bool star, bool onRim)
    {
        _rim.DrawCircle(p, onRim ? 8 : 7, UiStyle.Ink);
        if (star)
        {
            var pts = new Vector2[10];
            for (var i = 0; i < 10; i++) pts[i] = p + new Vector2(0, -(i % 2 == 0 ? 6.5f : 2.8f)).Rotated(i * Mathf.Pi / 5);
            _rim.DrawColoredPolygon(pts, colour);
        }
        else _rim.DrawCircle(p, 4.5f, colour);
    }
}
