using Godot;

namespace Flash.Look;

/// <summary>
/// Rendering quality. Ultra (default on Forward+): SSR, reflection probes, volumetric light, SDFGI
/// bounce light. High: no SDFGI (the default on macOS, where SDFGI is slow on Apple GPUs; ask for
/// Ultra with --quality ultra). Low (Compatibility renderer or --quality low): none of those.
/// </summary>
public static class Quality
{
    public enum Level { Low, High, Ultra }

    private static Level? _level;
    public static Level Current => _level ??= Detect();

    private static Level Detect()
    {
        if (RenderingServer.GetCurrentRenderingMethod() == "gl_compatibility") return Level.Low;
        var args = OS.GetCmdlineUserArgs();
        var i = Array.IndexOf(args, "--quality");
        if (i >= 0 && i + 1 < args.Length)
            return args[i + 1] switch { "low" => Level.Low, "high" => Level.High, _ => Level.Ultra };
        return OS.GetName() == "macOS" ? Level.High : Level.Ultra;
    }

    public static bool Reflections => Current >= Level.High;
    public static bool Volumetrics => Current >= Level.High;
    public static bool BounceLight => Current >= Level.Ultra;
}
