using Flash.App;
using Flash.Npc;
using Flash.Sim.Story;
using Flash.Sim.World;
using Flash.Ui;
using Flash.World;
using Godot;

namespace Flash.Story;

/// <summary>
/// The story in the world. The sim's MissionBook is the authority (Game.Story); this puts the
/// contacts at their places, shows the objective (the line under the status chip, a marker over it,
/// a pin on the map), plays the conversations, messages and choices, stages the stars a step needs,
/// and tells the book what happened: arrivals, talks, photos, sales, the clock. Places are the
/// county's roles, resolved once per county to a spot by the street: a landmark's door side, or for
/// the hand-built street's own (the Grand) the nearest of its waypoints.
/// </summary>
public partial class MissionDirector : Node3D
{
    public static MissionDirector? Instance { get; private set; }
    public Boulevard Street { get; set; } = null!;
    public StoryUi Ui { get; set; } = null!;
    public Flash.Cameras.Viewfinder Viewfinder { get; set; } = null!;

    /// <summary>Where the objective is, in the world (the map pin), or null.</summary>
    public Vector3? Target { get; private set; }
    /// <summary>Where the GPS leads (the route, the marker, the edge arrow): the job picked on the mission screen, else the objective.</summary>
    public Vector3? Guide { get; private set; }
    /// <summary>The side job picked on the mission screen (its id), or null for the story's objective.</summary>
    public string? Tracked { get; set; }
    /// <summary>The GPS: the way there along the roads, in county metres (the minimap and the map draw it), or null.</summary>
    public List<Vector2>? Route { get; private set; }
    private Vector3? _routeTarget;
    private Vector2 _routeFrom;
    private double _routeIn;

    /// <summary>How close counts as at a contact (Space talks).</summary>
    public const float TalkRange = 3.6f;
    /// <summary>How close to a place counts as at its counter (Benny's buys only there).</summary>
    public const float CounterRange = 25f;

    private readonly Dictionary<string, (Vector3 At, float Yaw)> _spots = new();
    private readonly Dictionary<string, Contact> _contacts = new();
    private Marker _marker = null!;
    private double _tick;
    private double _messageIn = 1.2;
    private string? _lastStepKey;
    private Action? _interact;
    private bool _harnessPlaced;
    private List<Job> _open = new();
    private readonly HashSet<string> _announced = new();
    private readonly Queue<Job> _toAnnounce = new();

    /// <summary>The day's jobs open now (the HUD lists them, the maps pin the sightings).</summary>
    public IReadOnlyList<Job> OpenJobs => _open;

    private static Game G => Game.Instance;
    private static MissionLibrary Lib => G.Missions;
    private static MissionBook Book => G.Story;

    public override void _Ready()
    {
        Instance = this;
        _marker = new Marker { Name = "Marker", Visible = false };
        AddChild(_marker);
        G.PhotoTaken += OnPhoto;
        G.PhotoSold += OnSold;
        if (County.Instance is { } c) c.Rebuilt += OnCounty;
        var args = OS.GetCmdlineUserArgs();
        // harness: --mission id[:step] starts the story there (the step counts from 1)
        if (Array.IndexOf(args, "--mission") is var mi && mi >= 0 && mi + 1 < args.Length)
        {
            var parts = args[mi + 1].Split(':');
            if (Lib.Find(parts[0]) is not null) Book.JumpTo(Lib, parts[0], parts.Length > 1 ? int.Parse(parts[1]) - 1 : 0);
            else GD.PushWarning($"--mission: no mission '{parts[0]}'");
        }
    }

    public override void _ExitTree()
    {
        G.PhotoTaken -= OnPhoto;
        G.PhotoSold -= OnSold;
        if (County.Instance is { } c) c.Rebuilt -= OnCounty;
        if (Instance == this) Instance = null;
    }

    /// <summary>A new county (a new game's seed): the spots and the contacts move with it.</summary>
    private void OnCounty()
    {
        _spots.Clear();
        foreach (var c in _contacts.Values) c.QueueFree();
        _contacts.Clear();
    }

    /// <summary>
    /// The game begins (the title's flash): a loaded game puts Lou where he was, a new one at home,
    /// in front of Mum's door.
    /// </summary>
    public void BeginPlay()
    {
        var county = County.Instance;
        var lou = Flash.Player.Player.Instance;
        if (county?.Layout is null || lou is null) return;
        if (G.SavedLou is { } saved) Put(lou, saved + Vector3.Up * 0.3f, lou.Rotation.Y);
        else if (Spot("home") is { } home)
        {
            var facing = new Vector3(-Mathf.Sin(home.Yaw), 0, -Mathf.Cos(home.Yaw));
            Put(lou, home.At + facing * 3.2f + Vector3.Up * 0.3f, home.Yaw + Mathf.Pi);
        }
        _messageIn = 1.5;
        // a new game opens on the city, then Mum
        if (G.SavedLou is null) PlayCut("new_game", () => _openingTalk = true);
    }

    private bool _openingTalk;
    private string? _greeted;

    /// <summary>The cutscene for a trigger (once a game); <paramref name="then"/> after it (or now, when there is none).</summary>
    private void PlayCut(string trigger, Action? then = null)
    {
        var def = Cinema.Instance?.Defs.FirstOrDefault(d => d.Trigger == trigger && !Book.Flags.Contains(d.Flag));
        if (def is null || Settings.Harness && !OS.GetCmdlineUserArgs().Contains("--cutscenes")) { then?.Invoke(); return; }
        Cinema.Instance!.Play(def, then);
    }

    /// <summary>A mission's cutscene when its step is on, its window open and Lou near its place.</summary>
    private void MissionCuts(StepDef? step, Flash.Player.Player lou)
    {
        if (step is null || Book.Active is null || Cinema.Instance is not { Rolling: false } cinema || Ui.Busy) return;
        var trigger = $"mission:{Book.Active}:{Book.Step + 1}";
        var def = cinema.Defs.FirstOrDefault(d => d.Trigger == trigger && !Book.Flags.Contains(d.Flag));
        if (def is null || !step.InWindow(G.Clock.Now)) return;
        if (def.Near is not null && (Spot(def.Near) is not { } spot || Flat(spot.At - lou.GlobalPosition).Length() > 70)) return;
        PlayCut(trigger);
    }

    private static void Put(Flash.Player.Player lou, Vector3 at, float yaw)
    {
        County.Instance?.RefreshCollision(at);
        lou.GlobalPosition = at;
        lou.Rotation = new Vector3(0, yaw, 0);
        lou.Velocity = Vector3.Zero;
        lou.ResetPhysicsInterpolation();
        if (lou.Rig is { } rig) { rig.GlobalPosition = at; rig.SetYaw(yaw); }
    }

    /// <summary>Where the story's people stand now (the minimap shows them).</summary>
    public IEnumerable<Vector3> ContactPositions() => _contacts.Values.Where(c => IsInstanceValid(c)).Select(c => c.GlobalPosition);

    /// <summary>The story's people about, by who they are (the minimap's badges).</summary>
    public IEnumerable<(string Who, Vector3 At)> Contacts() => _contacts.Where(c => IsInstanceValid(c.Value)).Select(c => (c.Key, c.Value.GlobalPosition));

    /// <summary>Lou is at a place's counter (Benny's buys only there).</summary>
    public static bool Here(string role) =>
        Instance?.Spot(role) is { } s && Flash.Player.Player.Instance is { } lou && Flat(lou.GlobalPosition - s.At).Length() < CounterRange;

    private static Vector3 Flat(Vector3 v) => v with { Y = 0 };

    // ---------------------------------------------------------------- places

    /// <summary>Where a place role is: a spot by its door, facing the street; null when the county has no such place.</summary>
    public (Vector3 At, float Yaw)? Spot(string role)
    {
        if (_spots.TryGetValue(role, out var cached)) return cached;
        var county = County.Instance;
        if (county?.Layout is not { } layout || !layout.Places.TryGetValue(role, out var place)) return null;
        var landmark = place.Landmark is null ? null : layout.Landmarks.FirstOrDefault(l => l.Id == place.Landmark);
        (Vector3, float) spot;
        if (landmark is not null && layout.Def.Landmarks.FirstOrDefault(d => d.Id == landmark.Id)?.Built == false)
        {
            // the hand-built street has it: the nearest of its waypoints, facing the street
            var w = county.ToWorld(place.At);
            var best = Street.Waypoints.Values.OrderBy(p => Flat(p - w).Length()).First();
            spot = (best, best.Z < 0 ? Mathf.Pi : 0);
        }
        else
        {
            var (road, _) = county.NearestRoad(place.At);
            var door = place.At;
            if (landmark is not null) door = Door(landmark.At, landmark.Along, landmark.W, landmark.D, road);
            else if (layout.Buildings.FirstOrDefault(b => b.Centre == place.At) is { } b) door = Door(b.Centre, b.Along, b.W, b.D, road);
            var toRoad = (road - door).Normalized();
            var y = (float)layout.Terrain.Height(door) + (county.InDetail(door) ? 0.15f : 0);
            spot = (county.ToWorld(door, y), Mathf.Atan2(-(float)toRoad.X, -(float)toRoad.Z));
        }
        return _spots[role] = spot;
    }

    /// <summary>Where the line from a footprint's centre to the road leaves it, and a couple of metres on.</summary>
    private static Vec2 Door(Vec2 centre, Vec2 along, double w, double d, Vec2 road)
    {
        var to = road - centre;
        var u = along.Normalized(); var v = u.Perp;
        var k = Math.Max(Math.Abs(to.Dot(u)) / (w / 2), Math.Abs(to.Dot(v)) / (d / 2));
        return centre + to * Math.Min(1, 1 / Math.Max(k, 1e-6)) + to.Normalized() * 2.2;
    }

    /// <summary>Where a staged star stands: beside the door, so a contact there keeps their spot.</summary>
    private (Vector3 At, float Yaw)? StageSpot(string role)
    {
        if (Spot(role) is not { } s) return null;
        var right = new Vector3(Mathf.Cos(s.Yaw), 0, -Mathf.Sin(s.Yaw));
        return (s.At + right * 2.6f, s.Yaw);
    }

    private string PlaceName(string? role)
    {
        if (role is null) return "";
        var layout = County.Instance?.Layout;
        var landmark = layout?.Places.TryGetValue(role, out var p) == true && p.Landmark is not null ? layout.Landmarks.FirstOrDefault(l => l.Id == p.Landmark) : null;
        return landmark?.Name.Get(G.Locale) ?? Tr($"place.{role}");
    }

    /// <summary>A place's name by its role (a landmark's, else the string table's).</summary>
    public string PlaceNameOf(string? role) => PlaceName(role);

    public string Who(string id) => Tr(id == "lou" ? "contact.lou" : $"contact.{id}");

    // ---------------------------------------------------------------- the loop

    public override void _Process(double delta)
    {
        using var perfTimer = global::Flash.App.Perf.Time("missions");
        var county = County.Instance;
        if (county?.Layout is null || Flash.Player.Player.Instance is not { } lou) return;
        HarnessPlace(lou);
        if (!G.InPlay) { Ui.SetObjective(null, null, null); _marker.Show(null); return; }
        // (with the camera up, Space is the shutter)
        if (_interact is not null && G.HasControl && !Ui.Busy && !Viewfinder.Active && Engine.GetProcessFrames() != Ui.ClosedFrame && Input.IsActionJustPressed(global::Flash.App.Names.Of("interact")))
        {
            var act = _interact; _interact = null; act();
        }
        _tick -= delta;
        if (_tick > 0) { Follow(lou, false); return; }
        _tick = 0.2;
        if (Book.Active is null && Book.Done.Count < Lib.Missions.Count && Book.StartNext(Lib) is { } started) Announce(started);
        EnsureContacts(lou);
        var step = Book.CurrentStep(Lib);
        var key = $"{Book.Active}:{Book.Step}";
        if (key != _lastStepKey) { _lastStepKey = key; _messageIn = Math.Max(_messageIn, 1.2); }
        Jobs(step);
        Visit(county, lou);
        Stage(step);
        MissionCuts(step, lou);
        if (Cinema.Instance?.Rolling == true) { Ui.SetPrompt(null); _marker.Show(null); return; }
        // after the opening, Mum's conversation starts by itself
        if (_openingTalk && step is { Kind: "talk", Who: { } who } && _contacts.TryGetValue(who, out var mum)) { _openingTalk = false; Talk(step, mum); return; }
        Run(step, lou, delta);
        Follow(lou, true);
        if (Flash.Audio.Music.Instance is { } music) music.Tense = Tense(step, lou);
    }

    // the objective's words, made on the tick (five times a second), not every frame: translating and
    // formatting them sixty times a second was a stream of garbage
    private string? _title, _objective, _tip, _act;
    private bool _textBusy;

    /// <summary>The marker, the objective's distance and the prompt, every frame; its words when <paramref name="words"/> (the tick, or the HUD just freed).</summary>
    private void Follow(Flash.Player.Player lou, bool words)
    {
        var step = Book.CurrentStep(Lib);
        var mission = Book.Current(Lib);
        Target = step is null ? null : TargetOf(step);
        var job = Tracked is null ? null : _open.FirstOrDefault(j => j.Id == Tracked);
        if (Tracked is not null && job is null) Tracked = null;   // done, or gone
        Guide = job is not null ? JobSpot(job) ?? Target : Target;
        UpdateRoute(lou);
        var aiming = Viewfinder.Active;
        var overHead = job is not null ? 2.9f : step?.Kind is "talk" ? 3.1f : step?.Kind == "photo" ? 2.9f : 3.6f;
        _marker.Show(Ui.Busy ? null : Guide, overHead, aiming);
        Ui.SetTarget(Guide);
        if (words || _textBusy != Ui.Busy)
        {
            _textBusy = Ui.Busy;
            _title = mission is null ? null : Tr(mission.TitleKey);
            _objective = step is null || Ui.Busy ? null : Objective(step);
            _tip = step?.Tip is { } tip ? Tr(tip) : null;
            _act = mission is null ? null : $"{Tr($"story.act.{mission.Act}")}  ·  {Lib.Missions.Where(m => m.Act == mission.Act).ToList().FindIndex(m => m.Id == mission.Id) + 1}/{Lib.Missions.Count(m => m.Act == mission.Act)}";
        }
        Ui.SetObjective(_title, _objective, Target is { } t ? Flat(t - lou.GlobalPosition).Length() : null, _tip, _act);
    }

    /// <summary>The landmark Lou stands by, ticked off for the collectibles ("seen:" flags in the book).</summary>
    private void Visit(County county, Flash.Player.Player lou)
    {
        if (county.Layout is not { } layout) return;
        var here = county.ToCounty(lou.GlobalPosition);
        foreach (var l in layout.Landmarks)
        {
            var reach = Math.Max(30, Math.Max(l.W, l.D) * 0.5 + 18);
            if (Vec2.Distance(here, l.At) < reach) Book.Flags.Add($"seen:{l.Id}");
        }
    }

    /// <summary>Where a job is: a sighting's place, or the star a brief wants (wherever they are now).</summary>
    public Vector3? JobSpot(Job job) => job.Kind == "sighting" && job.Place is not null
        ? Spot(job.Place)?.At
        : Celeb.All.FirstOrDefault(c => c.Def.Id == job.Celeb)?.GlobalPosition;

    /// <summary>The story so far for the mission screen: the mission's title, the objective's words, the tip, the act.</summary>
    public (string? Title, string? Objective, string? Tip, string? Act) Words => (_title, _objective ?? (Book.CurrentStep(Lib) is { } st ? Objective(st) : null), _tip, _act);

    /// <summary>Whose face the mission card shows: the step's person, star or sender, else the mission's first one.</summary>
    public static string Face(MissionDef mission, StepDef? step)
    {
        static string? Of(StepDef s) => s.Who ?? (s.Celeb is { } c && c != "any" ? c : null) ?? (s.Kind is "message" or "choose" ? s.Lines.FirstOrDefault()?[0] : null);
        if (step is not null && Of(step) is { } who && who != "lou") return who;
        return mission.Steps.Select(Of).FirstOrDefault(w => w is not null && w != "lou") ?? "lou";
    }

    /// <summary>A route to the objective, again when it moves or Lou strays from it.</summary>
    private void UpdateRoute(Flash.Player.Player lou)
    {
        _routeIn -= GetProcessDeltaTime();
        if (Guide is not { } target || County.Instance is not { Graph: { } graph } county) { Route = null; return; }
        var here3 = county.ToCounty(lou.GlobalPosition);
        var here = new Vector2((float)here3.X, (float)here3.Z);
        if (_routeIn > 0 && Route is not null && _routeTarget == target && !OffRoute(here) && (here - _routeFrom).Length() < 60) return;
        _routeIn = 1.0;
        _routeTarget = target;
        _routeFrom = here;
        var to = county.ToCounty(target);
        // round the corner needs no route
        if (Vec2.Distance(here3, to) < 70) { Route = null; return; }
        Route = graph.Route(here3, to)?.Select(p => new Vector2((float)p.X, (float)p.Z)).ToList();
        Route?.Add(new Vector2((float)to.X, (float)to.Z));
    }

    private bool OffRoute(Vector2 here)
    {
        if (Route is null || Route.Count < 2) return true;
        var best = float.MaxValue;
        for (var i = 0; i < Route.Count - 1; i++)
            best = Mathf.Min(best, Geometry2D.GetClosestPointToSegment(here, Route[i], Route[i + 1]).DistanceTo(here));
        return best > 35;
    }

    private Vector3? TargetOf(StepDef step)
    {
        switch (step.Kind)
        {
            case "talk" when step.Who is not null && _contacts.TryGetValue(step.Who, out var c): return c.GlobalPosition;
            case "goto" or "pay" when step.At is not null: return Spot(step.At)?.At;
            case "photo":
                if (step.Stage is { } st && step.InWindow(G.Clock.Now) && Celeb.All.FirstOrDefault(x => x.Def.Id == st.Celeb) is { Staged: true } staged)
                    return staged.GlobalPosition;
                return step.At is not null ? Spot(step.At)?.At : null;
            case "sell" when step.Outlet is not null && G.Content.Outlets[step.Outlet].At is { } counter: return Spot(counter)?.At;
            case "money" or "message" or "choose" or "sell" or "wait": return null;
        }
        return null;
    }

    private void Run(StepDef? step, Flash.Player.Player lou, double delta)
    {
        _interact = null;
        string? prompt = null;
        if (step is null || Ui.Busy) { Ui.SetPrompt(null); return; }
        var now = G.Clock.Now;
        switch (step.Kind)
        {
            case "message":
                _messageIn -= 0.2;
                if (_messageIn <= 0 && G.HasControl && !Viewfinder.Active)
                    Ui.Say(step.Lines.Select(l => new StoryUi.SayLine(Who(l[0]), Tr(l[1]), l[1], l[0])), phone: true, () => Handle(new Read()));
                break;
            case "choose":
                _messageIn -= 0.2;
                if (_messageIn <= 0 && G.HasControl && !Viewfinder.Active)
                {
                    var ask = step.Lines.FirstOrDefault();
                    Ui.Choose(ask is null ? "" : Who(ask[0]), ask is null ? Tr("ui.choose.title") : Tr(ask[1]),
                        step.Choices.Select(c => new StoryUi.Option(Tr(c.Key),
                            c.Sleaze > 0 ? $"+{c.Sleaze} {Tr("ui.stat.sleaze").ToUpperInvariant()}" : c.Respected > 0 ? $"+{c.Respected} {Tr("ui.stat.respect").ToUpperInvariant()}" : null,
                            c.Sleaze > 0 ? new Color("#ff4f6d") : UiStyle.Teal)).ToList(),
                        i => Handle(new Chose(i)), ask?[0]);
                }
                break;
            case "talk" when step.Who is not null && _contacts.TryGetValue(step.Who, out var contact):
                // they call him over as he comes up the street
                var greet = $"{Book.Active}:{Book.Step}";
                if (_greeted != greet && Flat(contact.GlobalPosition - lou.GlobalPosition).Length() < 11)
                {
                    _greeted = greet;
                    Flash.Audio.Barks.Say($"{step.Who}.hello", contact, Contact.Height + 0.1f, 5);
                }
                if (Flat(contact.GlobalPosition - lou.GlobalPosition).Length() < TalkRange)
                {
                    prompt = Tr("ui.prompt.talk").Replace("{0}", Who(step.Who));
                    _interact = () => Talk(step, contact);
                }
                break;
            case "goto" or "pay" when step.At is not null && Spot(step.At) is { } spot:
                if (Flat(spot.At - lou.GlobalPosition).Length() < step.Radius) Handle(new Arrived(step.At));
                break;
            case "money" or "wait":
                Handle(new Tick());
                break;
        }
        // far from it, at a bus stop: Space takes the bus there
        if (prompt is null && Guide is { } far && Flat(far - lou.GlobalPosition).Length() > BusFrom && !Viewfinder.Active && NearBusStop(lou.GlobalPosition) is { })
        {
            var minutes = Mathf.Max(3, Mathf.RoundToInt(Flat(far - lou.GlobalPosition).Length() / 6f / 60f) + 2);
            prompt = Tr("ui.prompt.bus").Replace("{0}", minutes.ToString());
            _interact = () => RideBus(lou, far, minutes);
        }
        // early for a window: Space waits for it
        if (prompt is null && step.HasWindow && !step.InWindow(now) && step.Kind is not ("message" or "choose"))
        {
            var opens = step.Opens(now);
            prompt = Tr("ui.prompt.wait").Replace("{0}", opens.Clock);
            _interact = () => { G.Clock.Skip(opens.TotalSeconds - G.Clock.Now.TotalSeconds + 30); _tick = 0; };
        }
        Ui.SetPrompt(prompt);
    }

    /// <summary>Further than this from the objective, a bus stop offers a ride there.</summary>
    private const float BusFrom = 450;
    private bool _riding;

    /// <summary>The county's stops and the hand-built street's shelter by the cinema (north sidewalk, the road to the south).</summary>
    private IEnumerable<(Vector3 At, Vector3 ToRoad)> BusStops()
    {
        foreach (var stop in CountyDetail.BusStops) yield return stop;
        if (Street is not null) yield return (Street.ToGlobal(new Vector3(36, 0.15f, -16.9f)), Vector3.Back);
    }

    private (Vector3 At, Vector3 ToRoad)? NearBusStop(Vector3 at, float within = 4.5f)
    {
        foreach (var stop in BusStops()) if (Flat(stop.At - at).Length() < within) return stop;
        return null;
    }

    /// <summary>
    /// The bus: the screen goes dark, the clock moves on by the trip, and Lou steps off at the stop
    /// nearest the objective (or the street nearest it, when no stop is near), the district there
    /// already loaded, the bus pulling away behind him.
    /// </summary>
    private void RideBus(Flash.Player.Player lou, Vector3 target, int minutes)
    {
        if (_riding || CutsceneUi.Instance is not { } fade || County.Instance is not { } county) return;
        _riding = true;
        Flash.Audio.Sounds.Play("bus");
        fade.Fade(1, 0.45f).Finished += () =>
        {
            var best = (At: target, ToRoad: Vector3.Zero, D: float.MaxValue);
            foreach (var stop in BusStops())
            {
                var d = Flat(stop.At - target).Length();
                if (d < best.D) best = (stop.At, stop.ToRoad, d);
            }
            Vector3 at; float yaw;
            if (best.D < 320)
            {
                // off the bus by the kerb, facing along the sidewalk toward the objective
                at = best.At + best.ToRoad * 0.9f + Vector3.Up * 0.3f;
                var to = target - at; to.Y = 0;
                yaw = Mathf.Atan2(-to.X, -to.Z);
            }
            else
            {
                var (road, h) = county.NearestRoad(county.ToCounty(target), streetsOnly: true);
                at = county.ToWorld(road, (float)h + 0.4f);
                var to = target - at; to.Y = 0;
                yaw = Mathf.Atan2(-to.X, -to.Z);
            }
            if (lou.Mounted) lou.SetMounted(false);
            CountyDetail.Instance?.LoadAllNear(at);
            GD.Print($"bus: to {at} ({minutes} min)");
            Put(lou, at, yaw);
            G.Clock.Skip(minutes * 60);
            _tick = 0;
            GetTree().CreateTimer(0.35).Timeout += () =>
            {
                fade.Fade(0, 0.6f);
                _riding = false;
            };
        };
    }

    /// <summary>
    /// A conversation, filmed: Lou steps up to them, the bars come in, the camera opens on the two
    /// of them and then cuts over the listener's shoulder to each speaker as they speak.
    /// </summary>
    private void Talk(StepDef step, Contact contact)
    {
        contact.InTalk = true;
        var lou = Flash.Player.Player.Instance!;
        // face to face, a step apart
        var outward = new Vector3(-Mathf.Sin(contact.Yaw), 0, -Mathf.Cos(contact.Yaw));
        var stand = contact.GlobalPosition + outward * 1.7f + Vector3.Up * 0.05f;
        if (Flat(lou.GlobalPosition - contact.GlobalPosition).Length() < TalkRange + 1)
        {
            if (lou.Mounted) lou.SetMounted(false);
            lou.GlobalPosition = stand with { Y = lou.GlobalPosition.Y };
            lou.Velocity = Vector3.Zero;
            var to = contact.GlobalPosition - lou.GlobalPosition;
            lou.Rotation = new Vector3(0, Mathf.Atan2(-to.X, -to.Z), 0);
            lou.ResetPhysicsInterpolation();
        }
        var lines = step.Lines.Select(l =>
        {
            var speaker = l[0];
            Action<bool>? speaking = _contacts.TryGetValue(speaker, out var who) ? on => who.Speaking = on : speaker == "lou" ? on => lou.Speaking = on : null;
            return new StoryUi.SayLine(Who(speaker), Tr(l[1]), l[1], speaker, speaking);
        }).ToList();
        var cinema = Cinema.Instance;
        cinema?.Begin();
        // home is the warm piano
        if (step.Who == "rosa" && Flash.Audio.Music.Instance is { } music) music.Override = "warm";
        var louHead = lou.GlobalPosition + Vector3.Up * 1.42f;
        var theirHead = contact.GlobalPosition + Vector3.Up * (Contact.Height - 0.12f);
        cinema?.FrameTwoShot(louHead, theirHead);
        var first = true;
        string? last = null;
        Ui.Say(lines, phone: false, () =>
        {
            contact.InTalk = false;
            cinema?.End();
            if (step.Who == "rosa" && Flash.Audio.Music.Instance is { } music) music.Override = null;
            Handle(new Talked(step.Who!));
        }, cinematic: cinema is not null, onLine: line =>
        {
            if (cinema is null) return;
            // the opening two-shot holds for the first line; after that over the shoulder, one side for Lou, the other for them
            if (first) { first = false; last = line.Who; return; }
            if (line.Who == last) return;
            last = line.Who;
            var louSpeaks = line.Who == "lou";
            cinema.FrameTalk(louSpeaks ? louHead : theirHead, louSpeaks ? theirHead : louHead, left: louSpeaks);
        });
    }

    /// <summary>The objective as words: the step's own, or one made from its kind, with the window.</summary>
    private string Objective(StepDef s)
    {
        var place = s.Place(Lib);
        var key = s.Objective ?? (s.Kind == "photo" && place is not null ? "story.obj.photo_at" : $"story.obj.{s.Kind}");
        var celeb = s.Celeb is not null && G.Content.Celebs.TryGetValue(s.Celeb, out var cd) ? cd.Name.Get(G.Locale) : "";
        var outlet = s.Outlet is not null && G.Content.Outlets.TryGetValue(s.Outlet, out var od) ? od.Name.Get(G.Locale) : "";
        var who = s.Who ?? s.Lines.FirstOrDefault()?[0];
        var text = Tr(key).Replace("{who}", who is null ? "" : Who(who)).Replace("{place}", PlaceName(place)).Replace("{celeb}", celeb)
            .Replace("{outlet}", outlet).Replace("{dollars}", s.Dollars.ToString()).Replace("{money}", G.Money.ToString()).Replace("{from}", s.From ?? "");
        if (s.HasWindow && s.Kind != "wait")
        {
            var window = s.InWindow(G.Clock.Now)
                ? Tr("ui.objective.window").Replace("{0}", s.From ?? "00:00").Replace("{1}", s.Until ?? "24:00")
                : Tr("ui.objective.opens").Replace("{0}", s.From ?? "00:00");
            text += $"  ·  {window}";
        }
        return text;
    }

    // ---------------------------------------------------------------- the book

    private void OnPhoto(int id)
    {
        if (G.Album.Photos.FirstOrDefault(p => p.Id == id) is not { } entry) return;
        Handle(new Shot(entry.Score));
        // Lou's verdict on it
        if (Flash.Player.Player.Instance is { } shooter && entry.Score.HasSubject)
        {
            var best = Flash.Sim.Economy.PriceModel.EstimateAll(entry.Score, G.Content, G.Clock.Now, Here).FirstOrDefault().Dollars;
            if (best >= 90) Flash.Audio.Barks.Say("lou.great", shooter, 1.7f, 8);
            else if (entry.Score.Quality < 0.3) Flash.Audio.Barks.Say("lou.blurry", shooter, 1.7f, 10);
            // and the star's, now and then
            if (Celeb.All.FirstOrDefault(c => c.Def.Id == entry.Score.SubjectId) is { } star && star.GlobalPosition.DistanceTo(shooter.GlobalPosition) < 16)
                Flash.Audio.Barks.Say($"{star.Def.Id}.flashed", star, star.Height + 0.15f, 18);
        }
        // a sighting caught: the star, there, while it lasts
        if (Flash.Player.Player.Instance is not { } lou || !entry.Score.HasSubject) return;
        foreach (var job in _open.Where(j => j.Kind == "sighting" && j.Celeb == entry.Score.SubjectId).ToList())
        {
            if (job.Place is null || Spot(job.Place) is not { } spot || Flat(spot.At - lou.GlobalPosition).Length() > 90) continue;
            Book.JobsDone.Add(job.Id);
            Ui.Banner(Tr("ui.job.scoop"), CelebName(job.Celeb));
            _open.Remove(job);
        }
    }

    private void OnSold(Flash.Sim.Photo.PhotoEntry entry, string outlet, int dollars)
    {
        Handle(new Sold(outlet, dollars, entry.Score));
        if (dollars >= 60 && Flash.Player.Player.Instance is { } seller) Flash.Audio.Barks.Say("lou.sold", seller, 1.7f, 20);
        // a brief answered: its bonus on top
        foreach (var job in _open.Where(j => j.Answers(outlet, entry.Score, G.Clock.Now)).ToList())
        {
            Book.JobsDone.Add(job.Id);
            G.AddMoney(job.Bonus);
            Ui.Banner(Tr("ui.job.bonus"), G.Content.Outlets[outlet].Name.Get(G.Locale), $"+${job.Bonus}");
            _open.Remove(job);
        }
    }

    private string CelebName(string id) => G.Content.Celebs.TryGetValue(id, out var c) ? c.Name.Get(G.Locale) : id;

    // ---------------------------------------------------------------- the day's jobs

    /// <summary>The jobs open now; a message for each new one (Benny hears of the sightings, the outlets send their briefs).</summary>
    private void Jobs(StepDef? step)
    {
        var now = G.Clock.Now;
        _open = JobBoard.Open(G.Jobs, G.Content, G.CountySeed, now, Book.JobsDone);
        foreach (var job in _open)
        {
            if (!_announced.Add(job.Id)) continue;
            if (now.TotalSeconds - job.Start.TotalSeconds < 50 * 60) _toAnnounce.Enqueue(job);   // a fresh one, not one that began while away
        }
        // between the story's own messages, when nothing else is on screen (harness captures only with --jobs)
        if (Settings.Harness && !OS.GetCmdlineUserArgs().Contains("--jobs")) _toAnnounce.Clear();
        if (_toAnnounce.Count == 0 || Ui.Busy || !G.HasControl || Viewfinder.Active || step?.Kind is "message" or "choose") return;
        var next = _toAnnounce.Dequeue();
        if (!next.Open(now)) return;
        var from = next.Kind == "sighting" ? Who("benny") : G.Content.Outlets[next.Outlet!].Name.Get(G.Locale);
        Ui.Say(new[] { new StoryUi.SayLine(from, JobText(next)) }, phone: true, () => { });
    }

    public string JobText(Job job) => Tr(job.TextKey)
        .Replace("{celeb}", CelebName(job.Celeb)).Replace("{place}", PlaceName(job.Place))
        .Replace("{outlet}", job.Outlet is not null && G.Content.Outlets.TryGetValue(job.Outlet, out var o) ? o.Name.Get(G.Locale) : "")
        .Replace("{bonus}", job.Bonus.ToString()).Replace("{until}", job.End.Clock);

    /// <summary>One line for the HUD's list of jobs.</summary>
    public string JobLine(Job job) => job.Kind == "sighting"
        ? Tr("ui.job.sighting").Replace("{celeb}", CelebName(job.Celeb)).Replace("{place}", PlaceName(job.Place))
        : Tr("ui.job.brief").Replace("{outlet}", G.Content.Outlets[job.Outlet!].Name.Get(G.Locale)).Replace("{celeb}", CelebName(job.Celeb))
            .Replace("{category}", Tr($"ui.category.{job.Category}"));

    /// <summary>Where the open sightings are (the maps pin them).</summary>
    public IEnumerable<(Vector3 At, Job Job)> SightingSpots() =>
        _open.Where(j => j.Kind == "sighting" && j.Place is not null).Select(j => (Spot(j.Place!), j)).Where(x => x.Item1 is not null).Select(x => (x.Item1!.Value.At, x.j));

    private void Handle(MissionEvent e)
    {
        var title = Book.Current(Lib) is { } m ? Tr(m.TitleKey) : "";
        var act = Book.Current(Lib)?.Act ?? 1;
        var o = Book.Handle(e, Lib, G.Clock.Now, G.Money);
        if (!o.Advanced && o.Started is null) return;
        _interact = null;
        G.AddMoney(o.MoneyDelta);
        if (o.Completed is not null)
        {
            Ui.Banner(Tr("ui.mission.done"), title, o.MoneyDelta > 0 ? $"+${o.MoneyDelta}" : o.MoneyDelta < 0 ? $"-${-o.MoneyDelta}" : "");
            Flash.Audio.Music.Instance?.Sting("success", 6);
            if (o.MoneyDelta > 0) Flash.Audio.Sounds.Play("till");
            var done = o.Completed;
            // a mission's closing cutscene (the act's end)
            PlayCut($"done:{done}");
            G.Save();
        }
        else if (o.MoneyDelta != 0) Ui.Banner("", o.MoneyDelta > 0 ? $"+${o.MoneyDelta}" : $"-${-o.MoneyDelta}");
        if (o.Started is { } started) Announce(started);
        _tick = 0;
        _messageIn = 1.6;
        GD.Print($"story: {e.GetType().Name} -> {(o.Completed is { } c ? $"{c} done, " : "")}{Book.Active ?? "-"} step {Book.Step + 1}{(o.MoneyDelta != 0 ? $" ${o.MoneyDelta:+0;-0}" : "")}");
    }

    private void Announce(string mission)
    {
        var def = Lib.Find(mission)!;
        Ui.TitleCard(Tr($"story.act.{def.Act}"), Tr(def.TitleKey), Lib.Missions.Where(m => m.Act == def.Act).ToList().FindIndex(m => m.Id == mission) + 1);
        Flash.Audio.Music.Instance?.Sting("mission");
    }

    /// <summary>The music's tension: a staged star the step wants, its window open, Lou within a block of them.</summary>
    private bool Tense(StepDef? step, Flash.Player.Player lou) =>
        step is { Kind: "photo", Stage: not null } && step.InWindow(G.Clock.Now) && Target is { } t && Flat(t - lou.GlobalPosition).Length() < 140;

    // ---------------------------------------------------------------- the people

    /// <summary>The contacts at their places: always, or (on call) while a step needs them.</summary>
    private void EnsureContacts(Flash.Player.Player lou)
    {
        var step = Book.CurrentStep(Lib);
        foreach (var def in Lib.Contacts.Values)
        {
            var wanted = !def.OnCall || step?.Who == def.Id;
            if (_contacts.TryGetValue(def.Id, out var have))
            {
                if (!wanted && !have.InTalk && Flat(have.GlobalPosition - lou.GlobalPosition).Length() > 60) { have.QueueFree(); _contacts.Remove(def.Id); }
                continue;
            }
            if (!wanted || Spot(def.At) is not { } spot) continue;
            var c = new Contact { Def = def, Yaw = spot.Yaw, Position = spot.At };
            AddChild(c);
            _contacts[def.Id] = c;
        }
    }

    /// <summary>The star a step stages (in its window), the day's sightings, everyone else back to their routine.</summary>
    private void Stage(StepDef? step)
    {
        var scene = step?.Stage is { } st && step.InWindow(G.Clock.Now) ? st : null;
        foreach (var celeb in Celeb.All)
        {
            if (scene is not null && celeb.Def.Id == scene.Celeb && StageSpot(scene.At) is { } spot)
                celeb.Stage(spot.At, spot.Yaw, scene.Moments, scene.Companion);
            else if (_open.FirstOrDefault(j => j.Kind == "sighting" && j.Celeb == celeb.Def.Id) is { Place: { } place } job && StageSpot(place) is { } seen)
                celeb.Stage(seen.At, seen.Yaw, job.Moments!, null);
            else if (celeb.Staged) celeb.Unstage();
        }
    }

    /// <summary>Harness: --atplace role puts Lou in front of a place once the county is there.</summary>
    private void HarnessPlace(Flash.Player.Player lou)
    {
        if (_harnessPlaced) return;
        _harnessPlaced = true;
        var args = OS.GetCmdlineUserArgs();
        if (Array.IndexOf(args, "--atplace") is not (var i and >= 0) || i + 1 >= args.Length) return;
        var role = args[i + 1];
        var stage = role.StartsWith("stage:");
        if ((stage ? StageSpot(role[6..]) : Spot(role)) is not { } s) { GD.PushWarning($"--atplace: no place '{role}'"); return; }
        var facing = new Vector3(-Mathf.Sin(s.Yaw), 0, -Mathf.Cos(s.Yaw));
        Put(lou, s.At + facing * (stage ? 7f : 3.2f) + Vector3.Up * 0.3f, s.Yaw + Mathf.Pi);
        GD.Print($"atplace: {role} at {s.At} yaw {Mathf.RadToDeg(s.Yaw):0}");
        // harness: --atbusstop, then on to the bus stop nearest there
        if (args.Contains("--atbusstop") && BusStops().OrderBy(b => Flat(b.At - lou.GlobalPosition).Length()).FirstOrDefault() is { At: var stopAt } stop && stop.ToRoad != Vector3.Zero)
        {
            Put(lou, stopAt + stop.ToRoad * 0.9f + Vector3.Up * 0.3f, lou.Rotation.Y);
            GD.Print($"atbusstop: {stopAt}");
        }
    }
}
