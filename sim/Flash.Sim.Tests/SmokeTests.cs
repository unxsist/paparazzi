using Flash.Sim;
using Xunit;

namespace Flash.Tests;

public class SmokeTests
{
    [Fact]
    public void SimHasAName() => Assert.Equal("Flash!", SimInfo.Name);
}
