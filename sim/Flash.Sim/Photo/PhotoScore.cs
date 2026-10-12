using Flash.Sim.Core;

namespace Flash.Sim.Photo;

/// <summary>The four components of a photo's worth, each 0..1, plus the detail behind them.</summary>
public sealed record PhotoScore(
    string? SubjectId,
    string? MomentId,
    string? CompanionId,
    string Category,
    double Moment,
    double Quality,
    double Exclusivity,
    double Story,
    bool Flash,
    GameTime TakenAt,
    IReadOnlyDictionary<string, double> Detail)
{
    public static PhotoScore Empty(GameTime at, bool flash) =>
        new(null, null, null, "everyday", 0, 0, 1, 0, flash, at, new Dictionary<string, double>());

    public bool HasSubject => SubjectId is not null;
}
