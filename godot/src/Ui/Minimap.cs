using Flash.App;
using Flash.Npc;
using Flash.Sim.World;
using Flash.World;
using Godot;

namespace Flash.Ui;

/// <summary>
/// The minimap in the corner: the county round Lou, turned with the camera (what is ahead is up),
/// zooming out as he speeds up; the GPS route to the objective along the roads, the objective's pin
/// (on the rim when it is further), badges for the stars nearby (gold, a camera), the day's
/// sightings (dark, a camera) and the people the story sends him to (teal), north on the rim; over
/// its foot, on a pill, the neighbourhood he is in (it pops when he rides into another).
/// </summary>
public partial class Minimap : Control
{
    public const float Radius = 122;
    /// <summary>The disc and the name's pill over its foot.</summary>
    public const float Height = Radius * 2 + 24;
    private Control _mask = null!, _map = null!, _rim = null!;
    private PanelContainer _pill = null!;
    private Label _place = null!;
    private float _scale = 1.1f;   // pixels per metre
    private float _turn;
    private double _placeIn;
    private string _hood = "";

    public override void _Ready()
    {
        MouseFilter = MouseFilterEnum.Ignore;
        CustomMinimumSize = new Vector2(Radius * 2, Height);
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
        // the neighbourhood's name: a red pin and the name in caps on a dark pill over the disc's foot
        _pill = new PanelContainer { MouseFilter = MouseFilterEnum.Ignore, Visible = false };
        _pill.AddThemeStyleboxOverride("panel", HudKit.Pill(radius: 14, padX: 12, padY: 6, edge: 0.75f));
        var row = new HBoxContainer { MouseFilter = MouseFilterEnum.Ignore }; row.AddThemeConstantOverride("separation", 8);
        row.AddChild(new Icon { Glyph = "pin", Colour = new Color("#f0403f"), Inner = HudKit.Panel, CustomMinimumSize = new Vector2(20, 24), SizeFlagsVertical = SizeFlags.ShrinkCenter });
        _place = new Label { LabelSettings = UiStyle.Text(UiStyle.Nunito(900), 18, UiStyle.Cream), VerticalAlignment = VerticalAlignment.Center, MouseFilter = MouseFilterEnum.Ignore };
        row.AddChild(_place);
        _pill.AddChild(row);
        _pill.Resized += Place;
        AddChild(_pill);
    }

    /// <summary>The pill centred under the disc, half over its rim.</summary>
    private void Place()
    {
        _pill.Size = _pill.GetCombinedMinimumSize();
        _pill.Position = new Vector2(Radius - _pill.Size.X / 2, Radius * 2 - _pill.Size.Y * 0.55f);
        _pill.PivotOffset = _pill.Size / 2;
    }

    /// <summary>A new neighbourhood: the pill pops and glows gold for a moment.</summary>
    private void Pop()
    {
        _pill.Scale = new Vector2(1.18f, 1.18f);
        _pill.Modulate = new Color(1.5f, 1.3f, 0.9f, 1);
        var tw = CreateTween();
        tw.TweenProperty(_pill, "scale", Vector2.One, 0.45f).SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        tw.Parallel().TweenProperty(_pill, "modulate", Colors.White, 0.9f);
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
                _pill.Visible = name.Length > 0;
                Callable.From(Place).CallDeferred();
                if (!first && name.Length > 0) Pop();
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
    }

    private void DrawRim()
    {
        var county = County.Instance;
        var lou = Flash.Player.Player.Instance;
        if (county?.Layout is null || lou is null) return;
        var c = new Vector2(Radius, Radius);
        // the rim: dark outside, a gold ring within
        _rim.DrawArc(c, Radius - 3, 0, Mathf.Tau, 96, UiStyle.Ink, 7, true);
        _rim.DrawArc(c, Radius - 7.5f, 0, Mathf.Tau, 96, UiStyle.Gold, 3, true);
        _rim.DrawArc(c, Radius - 9.5f, 0, Mathf.Tau, 96, new Color(UiStyle.Ink, 0.35f), 1.5f, true);
        var here = V(county.ToCounty(lou.GlobalPosition));
        // north
        var north = c + new Vector2(0, -1).Rotated(_turn) * (Radius - 4);
        _rim.DrawCircle(north, 14, UiStyle.Ink);
        _rim.DrawArc(north, 13, 0, Mathf.Tau, 24, new Color(UiStyle.Gold, 0.6f), 1.5f, true);
        var nw = UiStyle.Nunito(900).GetStringSize("N", HorizontalAlignment.Left, -1, 16).X;
        _rim.DrawString(UiStyle.Nunito(900), north + new Vector2(-nw / 2, 6), "N", HorizontalAlignment.Left, -1, 16, UiStyle.Cream);
        // the stars about (a gold badge with a camera), the people the story sends Lou to (teal); further ones on the rim
        foreach (var celeb in Celeb.All)
        {
            if (celeb.InCar || !celeb.Visible) continue;
            var at = V(county.ToCounty(celeb.GlobalPosition));
            if ((at - here).Length() > 450) continue;
            Badge(Clamp(ToMap(at, here), c, out var onRim), UiStyle.Gold, "camera_fill", UiStyle.Ink, onRim);
        }
        if (Flash.Story.MissionDirector.Instance is { } story)
            foreach (var (who, contact) in story.Contacts())
            {
                var at = V(county.ToCounty(contact));
                if ((at - here).Length() > 600) continue;
                Badge(Clamp(ToMap(at, here), c, out var onRim), UiStyle.Ink, who == "rosa" ? "shirt" : "person", new Color("#3fd6c4"), onRim);
            }
        // the day's sightings, wherever they are: a dark badge with a camera on the rim (the one tracked rings)
        if (Flash.Story.MissionDirector.Instance is { } director)
            foreach (var (at3, job) in director.SightingSpots())
            {
                var p = Clamp(ToMap(V(county.ToCounty(at3)), here), c, out var onRim);
                if (director.Tracked == job.Id)
                {
                    var pulse = 1 + 0.18f * Mathf.Sin((float)Time.GetTicksMsec() / 180f);
                    _rim.DrawCircle(p, 17 * pulse, new Color(UiStyle.Gold, 0.35f));
                }
                Badge(p, UiStyle.Ink, "camera_fill", UiStyle.Cream, onRim, UiStyle.Gold);
            }
        // the objective
        if (Flash.Story.MissionDirector.Instance?.Target is { } target)
        {
            var p = Clamp(ToMap(V(county.ToCounty(target)), here), c, out var onRim);
            Icons.Draw(_rim, "pin", new Rect2(p + new Vector2(-14, -30), new Vector2(28, 32)), UiStyle.Ink, UiStyle.Ink);
            Icons.Draw(_rim, "pin", new Rect2(p + new Vector2(-11, -27), new Vector2(22, 26)), new Color("#f0403f"), UiStyle.Cream);
            if (onRim)
            {
                // how far, on a little dark tag on the inside of the pin
                var metres = (V(county.ToCounty(target)) - here).Length();
                var text = metres >= 1000 ? $"{metres / 1000:0.0} km" : $"{metres:0} m";
                var font = UiStyle.Nunito(900);
                var tw = font.GetStringSize(text, HorizontalAlignment.Left, -1, 13).X;
                var at = p + (c - p).Normalized() * 30 - new Vector2(tw / 2 + 7, 10);
                var tag = new StyleBoxFlat { BgColor = HudKit.Panel, AntiAliasing = true, BorderColor = new Color(UiStyle.Gold, 0.5f) };
                tag.SetCornerRadiusAll(8); tag.SetBorderWidthAll(1);
                _rim.DrawStyleBox(tag, new Rect2(at, new Vector2(tw + 14, 20)));
                _rim.DrawString(font, at + new Vector2(7, 15), text, HorizontalAlignment.Left, -1, 13, UiStyle.Cream);
            }
        }
        // Lou, over everything: a gold kite pointing where he faces, lit on one side
        var f3 = lou.Facing;
        var f = new Vector2(f3.X, f3.Z).Normalized().Rotated(_turn);
        var s = new Vector2(-f.Y, f.X);
        Vector2 K(float ahead, float side) => c + f * ahead + s * side;
        _rim.DrawColoredPolygon(new[] { K(17, 0), K(-1, 12.5f), K(-11, 0), K(-1, -12.5f) }, UiStyle.Ink);
        _rim.DrawColoredPolygon(new[] { K(13.5f, 0), K(0, 9.5f), K(-8, 0) }, new Color("#ffd75e"));
        _rim.DrawColoredPolygon(new[] { K(13.5f, 0), K(-8, 0), K(0, -9.5f) }, new Color("#e9a521"));
    }

    private static Vector2 Clamp(Vector2 p, Vector2 c, out bool onRim)
    {
        var d = p - c;
        onRim = d.Length() > Radius - 10;
        return onRim ? c + d.Normalized() * (Radius - 10) : p;
    }

    /// <summary>A rounded square badge with a glyph (a gold edge for the dark ones).</summary>
    private void Badge(Vector2 p, Color bg, string glyph, Color fg, bool onRim, Color? edge = null)
    {
        var half = onRim ? 12f : 13f;
        var box = new StyleBoxFlat { BgColor = bg, AntiAliasing = true, BorderColor = edge ?? UiStyle.Ink, ShadowColor = new Color(0, 0, 0, 0.35f), ShadowSize = 3, ShadowOffset = new Vector2(0, 1.5f) };
        box.SetCornerRadiusAll(6); box.SetBorderWidthAll(edge is null ? 2 : 2);
        _rim.DrawStyleBox(box, new Rect2(p - new Vector2(half, half), new Vector2(half * 2, half * 2)));
        Icons.Draw(_rim, glyph, new Rect2(p - new Vector2(half - 5, half - 5), new Vector2(half * 2 - 10, half * 2 - 10)), fg, bg);
    }
}
