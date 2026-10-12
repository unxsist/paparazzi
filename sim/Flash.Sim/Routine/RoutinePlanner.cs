using Flash.Sim.Content;
using Flash.Sim.Core;

namespace Flash.Sim.Routine;

public enum StepKind { GoTo, Pause, Moment, Ride }

/// <summary>One concrete thing a celebrity does next. The view executes it and asks for the next.</summary>
public sealed record RoutineStep(StepKind Kind, string? At, double Seconds, string? MomentId, string? CompanionId);

/// <summary>
/// Unrolls a celebrity's routine definition into concrete steps, deterministically from a seed.
/// Chance steps are rolled per loop; jitter is added to durations.
/// </summary>
public sealed class RoutinePlanner
{
    private readonly CelebDef _celeb;
    private readonly ContentDb _content;
    private readonly Rng _rng;
    private int _index;

    public RoutinePlanner(CelebDef celeb, ContentDb content, Rng rng)
    {
        _celeb = celeb; _content = content; _rng = rng;
    }

    public RoutineStep Next()
    {
        var steps = _celeb.Routine;
        if (steps.Count == 0) return new RoutineStep(StepKind.Pause, null, 5, null, null);
        for (var guard = 0; guard < steps.Count * 4; guard++)
        {
            var def = steps[_index];
            _index = (_index + 1) % steps.Count;
            if (def.Chance < 1 && !_rng.Chance(def.Chance)) continue;
            var jitter = def.Jitter > 0 ? _rng.Range(0, def.Jitter) : 0;
            switch (def.Kind)
            {
                case "goto": return new RoutineStep(StepKind.GoTo, def.At, 0, null, null);
                case "ride": return new RoutineStep(StepKind.Ride, def.At, (def.Seconds ?? 30) + jitter, null, null);
                case "moment":
                    var m = _content.Moments[def.Moment!];
                    return new RoutineStep(StepKind.Moment, null, (def.Seconds ?? m.Duration) + jitter, m.Id, def.Companion);
                default: return new RoutineStep(StepKind.Pause, null, (def.Seconds ?? 5) + jitter, null, null);
            }
        }
        return new RoutineStep(StepKind.Pause, null, 5, null, null);
    }
}
