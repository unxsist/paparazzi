using Godot;

namespace Flash.World;

/// <summary>The world-space puddle mask: a seamless noise the surface shader thresholds into puddles.</summary>
public static class Puddles
{
    private static NoiseTexture2D? _noise;

    public static NoiseTexture2D Noise => _noise ??= new NoiseTexture2D
    {
        Width = 512, Height = 512, Seamless = true, GenerateMipmaps = true, Normalize = true,
        Noise = new FastNoiseLite { NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth, Frequency = 0.012f, FractalOctaves = 3, Seed = 7 },
    };
}
