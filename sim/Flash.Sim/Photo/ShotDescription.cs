using Flash.Sim.Core;

namespace Flash.Sim.Photo;

/// <summary>
/// One subject as it appeared in the viewfinder at the moment of the shutter. The view measures
/// these from the 3D scene; the sim never sees geometry.
/// </summary>
public sealed record SubjectInShot(
    string CelebId,
    string MomentId,
    /// <summary>0..1 how close to the peak of the moment the shutter fell (1 = the peak frame).</summary>
    double MomentPhase,
    /// <summary>Subject height as a fraction of the frame height, 0..1+.</summary>
    double Coverage,
    /// <summary>0 = dead centre, 1 = at the frame edge (normalised distance of the subject's centre).</summary>
    double OffCentre,
    /// <summary>Dot product of the face direction and the direction to the camera: 1 toward, -1 away.</summary>
    double Facing,
    /// <summary>Fraction of the subject's key points that were not occluded, 0..1.</summary>
    double Visible,
    /// <summary>Metres between the focus plane and the subject.</summary>
    double FocusErrorM,
    /// <summary>Half depth of the sharp zone in metres at the subject's distance.</summary>
    double DepthOfFieldM,
    /// <summary>Motion blur at the subject in frame-height thousandths (pixels at 1000 px tall).</summary>
    double BlurPx,
    /// <summary>Exposure at the subject: 1 well lit, 0 black. Flash raises it.</summary>
    double Light,
    /// <summary>How many rival paparazzi also shot this moment.</summary>
    int RivalsWhoShot,
    /// <summary>The moment was in a hidden place (behind a hedge, inside a car).</summary>
    bool Hidden = false,
    string? CompanionId = null,
    /// <summary>How many bystanders shot the same moment on their phones (cheap pictures that still leak).</summary>
    int PhoneShots = 0);

public sealed record ShotDescription(
    GameTime Time,
    double FocalMm,
    /// <summary>Exposure time in seconds (1/250 = 0.004).</summary>
    double ShutterSeconds,
    bool Flash,
    IReadOnlyList<SubjectInShot> Subjects);
