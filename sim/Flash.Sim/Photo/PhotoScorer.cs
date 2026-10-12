using Flash.Sim.Content;

namespace Flash.Sim.Photo;

/// <summary>
/// Turns what the viewfinder saw into a score. Pure: same shot, same score.
/// The best subject (highest moment x quality) is the photo's subject; the rest are extras.
/// </summary>
public static class PhotoScorer
{
    public static PhotoScore Score(ShotDescription shot, ContentDb content)
    {
        PhotoScore? best = null;
        foreach (var s in shot.Subjects)
        {
            if (s.Visible < 0.3 || s.Coverage < 0.04) continue;
            if (!content.Moments.TryGetValue(s.MomentId, out var moment)) continue;
            var score = ScoreSubject(shot, s, moment);
            if (best is null || score.Moment * score.Quality > best.Moment * best.Quality) best = score;
        }
        return best ?? PhotoScore.Empty(shot.Time, shot.Flash);
    }

    public static PhotoScore ScoreSubject(ShotDescription shot, SubjectInShot s, MomentDef moment)
    {
        var d = new Dictionary<string, double>();

        // Moment: the scandal value of what they were doing, best at the peak, better when hidden.
        var peak = 0.6 + 0.4 * Math.Clamp(s.MomentPhase, 0, 1);
        var momentScore = Math.Clamp(moment.Value * peak * (s.Hidden ? 1.25 : 1.0), 0, 1);
        d["moment.base"] = moment.Value; d["moment.peak"] = peak;

        // Quality: the craft.
        var coverage = CoverageScore(s.Coverage); d["q.coverage"] = coverage;
        var centre = 1.0 - 0.5 * Math.Clamp((s.OffCentre - 0.35) / 0.65, 0, 1); d["q.centre"] = centre;
        var facing = FacingScore(s.Facing); d["q.facing"] = facing;
        var focus = Math.Exp(-Math.Pow(s.FocusErrorM / Math.Max(0.05, s.DepthOfFieldM), 2)); d["q.focus"] = focus;
        var blur = 1.0 / (1.0 + Math.Pow(Math.Max(0, s.BlurPx) / 8.0, 2)); d["q.blur"] = blur;
        var exposure = ExposureScore(s.Light); d["q.exposure"] = exposure;
        var visible = Math.Clamp((s.Visible - 0.3) / 0.7, 0, 1); d["q.visible"] = visible;
        var quality = Math.Sqrt(coverage * focus * blur * exposure) * (0.6 + 0.4 * facing) * (0.7 + 0.3 * centre) * (0.5 + 0.5 * visible);
        quality = Math.Clamp(quality, 0, 1);

        // Exclusivity: nobody else got it. Freshness is applied at sale time (see PriceModel).
        var exclusivity = 1.0 / (1.0 + 0.7 * Math.Max(0, s.RivalsWhoShot)) / (1.0 + 0.06 * Math.Clamp(s.PhoneShots, 0, 10));
        d["x.rivals"] = s.RivalsWhoShot; d["x.phones"] = s.PhoneShots;

        // Story: what this proves. Companion moments carry more story.
        var story = Math.Clamp(moment.Story * (s.CompanionId is null ? 1.0 : 1.2), 0, 1);

        return new PhotoScore(s.CelebId, moment.Id, s.CompanionId, moment.Category, momentScore, quality, exclusivity, story, shot.Flash, shot.Time, d);
    }

    /// <summary>Ideal subject height is 35% to 80% of the frame. Tiny subjects are worthless, cropped ones lose a little.</summary>
    public static double CoverageScore(double coverage)
    {
        if (coverage <= 0.04) return 0;
        if (coverage < 0.35) return Math.Pow((coverage - 0.04) / 0.31, 1.3);
        if (coverage <= 0.8) return 1;
        if (coverage <= 1.0) return 1 - 0.25 * (coverage - 0.8) / 0.2;
        return Math.Max(0.35, 0.75 - 0.4 * (coverage - 1.0));
    }

    /// <summary>A face toward the camera is best, a profile fine, a back still worth something.</summary>
    public static double FacingScore(double facing) =>
        facing >= 0.5 ? 1.0 : facing >= 0 ? 0.6 + 0.8 * facing : 0.25 + 0.35 * (facing + 1);

    /// <summary>Correct exposure is a plateau (0.6 to 1.3); dark falls off fast; blown out costs up to 60%.</summary>
    public static double ExposureScore(double light)
    {
        light = Math.Clamp(light, 0, 2);
        if (light < 0.6) return Math.Pow(light / 0.6, 1.5);
        if (light <= 1.3) return 1;
        return 1 - 0.6 * (light - 1.3) / 0.7;
    }
}
