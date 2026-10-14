using Godot;

namespace Flash.Look;

/// <summary>
/// What this renderer can do, and the graphics preset a fresh install starts on (the player picks
/// in the settings, src/App/Settings.cs). Forward+: everything. The Compatibility renderer: no
/// SSAO, SSR, GI, street mirror, FSR or TAA, so it starts on Low. macOS starts on High (GI is slow
/// on Apple GPUs), other desktops on Ultra. Harness: --quality low|medium|high|ultra.
/// </summary>
public static class Quality
{
    public static bool ForwardPlus { get; } = RenderingServer.GetCurrentRenderingMethod() != "gl_compatibility";
    /// <summary>Metal (macOS): MetalFX upscaling is on offer.</summary>
    public static bool Metal { get; } = RenderingServer.GetCurrentRenderingDriverName() == "metal";

    /// <summary>0 Low, 1 Medium, 2 High, 3 Ultra.</summary>
    public static int DefaultPreset
    {
        get
        {
            if (!ForwardPlus) return 0;
            var args = OS.GetCmdlineUserArgs();
            var i = Array.IndexOf(args, "--quality");
            if (i >= 0 && i + 1 < args.Length)
                return args[i + 1] switch { "low" => 0, "medium" => 1, "high" => 2, _ => 3 };
            return OS.GetName() == "macOS" ? 2 : 3;
        }
    }

    public static string Name(int preset) => preset switch { 0 => "Low", 1 => "Medium", 2 => "High", 3 => "Ultra", _ => "Custom" };
}
