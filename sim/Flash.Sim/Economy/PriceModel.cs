using Flash.Sim.Content;
using Flash.Sim.Core;
using Flash.Sim.Photo;

namespace Flash.Sim.Economy;

/// <summary>What an outlet would pay for a photo right now.</summary>
public static class PriceModel
{
    /// <summary>Dollars for a fame-1.0 celebrity, perfect everything, at a price-level-1 outlet.</summary>
    public const double TopDollar = 500;

    public static double Freshness(PhotoScore photo, MomentDef moment, GameTime now, double weight = 1)
    {
        var hours = Math.Max(0, now.HoursSince(photo.TakenAt));
        var halfLife = Math.Max(0.1, moment.DecayHalfLifeHours / Math.Max(0.1, weight));
        return Math.Pow(0.5, hours / halfLife);
    }

    public static int Estimate(PhotoScore photo, OutletDef outlet, ContentDb content, GameTime now)
    {
        if (!photo.HasSubject) return 0;
        var celeb = content.Celebs[photo.SubjectId!];
        var moment = content.Moments[photo.MomentId!];
        var taste = outlet.Taste.TryGetValue(moment.Category, out var t) ? t : 1.0;
        var flash = photo.Flash ? outlet.FlashFactor : 1.0;
        var value = TopDollar * outlet.PriceLevel * celeb.Fame
            * (0.15 + 0.85 * photo.Moment)
            * (0.2 + 0.8 * photo.Quality)
            * photo.Exclusivity
            * Freshness(photo, moment, now, outlet.FreshnessWeight)
            * (0.5 + 0.5 * photo.Story)
            * taste * flash;
        return (int)Math.Round(Math.Max(0, value));
    }

    /// <summary>
    /// Every outlet's offer, best first. <paramref name="here"/>: whether Lou is at a place role, for
    /// the outlets that buy only over their own counter (none of those without it).
    /// </summary>
    public static IReadOnlyList<(OutletDef Outlet, int Dollars)> EstimateAll(PhotoScore photo, ContentDb content, GameTime now, Func<string, bool>? here = null) =>
        content.Outlets.Values.Where(o => o.At is null || here?.Invoke(o.At) == true)
            .Select(o => (o, Estimate(photo, o, content, now))).OrderByDescending(p => p.Item2).ToList();
}
