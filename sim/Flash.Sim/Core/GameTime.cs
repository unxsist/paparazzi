namespace Flash.Sim.Core;

/// <summary>A moment on the game calendar: whole days plus seconds since midnight.</summary>
public readonly record struct GameTime(int Day, double SecondsOfDay) : IComparable<GameTime>
{
    public const double DaySeconds = 24 * 3600;

    public static GameTime At(int day, int hour, int minute = 0) => new(day, hour * 3600 + minute * 60);

    public double TotalSeconds => Day * DaySeconds + SecondsOfDay;
    public double TotalHours => TotalSeconds / 3600.0;
    public int Hour => (int)(SecondsOfDay / 3600) % 24;
    public int Minute => (int)(SecondsOfDay / 60) % 60;

    public GameTime AddSeconds(double seconds)
    {
        var total = TotalSeconds + seconds;
        if (total < 0) total = 0;
        var day = (int)(total / DaySeconds);
        return new GameTime(day, total - day * DaySeconds);
    }

    /// <summary>Hours from <paramref name="earlier"/> to this time (negative if this is earlier).</summary>
    public double HoursSince(GameTime earlier) => (TotalSeconds - earlier.TotalSeconds) / 3600.0;

    public int CompareTo(GameTime other) => TotalSeconds.CompareTo(other.TotalSeconds);
    public static bool operator <(GameTime a, GameTime b) => a.CompareTo(b) < 0;
    public static bool operator >(GameTime a, GameTime b) => a.CompareTo(b) > 0;
    public static bool operator <=(GameTime a, GameTime b) => a.CompareTo(b) <= 0;
    public static bool operator >=(GameTime a, GameTime b) => a.CompareTo(b) >= 0;

    public string Clock => $"{Hour:00}:{Minute:00}";
    public override string ToString() => $"day {Day + 1} {Clock}";
}

/// <summary>The running game clock. Real seconds times <see cref="Speed"/> become game seconds.</summary>
public sealed class Clock
{
    /// <summary>Game seconds per real second at normal speed: one game day in 24 real minutes.</summary>
    public const double DefaultSpeed = 60.0;

    public GameTime Now { get; private set; }
    public double Speed { get; set; } = DefaultSpeed;
    public bool Paused { get; set; }

    public Clock(GameTime start) => Now = start;

    public void Advance(double realSeconds)
    {
        if (Paused || realSeconds <= 0) return;
        Now = Now.AddSeconds(realSeconds * Speed);
    }

    public void Skip(double gameSeconds) => Now = Now.AddSeconds(gameSeconds);

    /// <summary>Daylight 0 (night) to 1 (noon), a smooth bump between 6:00 and 20:00.</summary>
    public double Daylight
    {
        get
        {
            var h = Now.SecondsOfDay / 3600.0;
            if (h < 6 || h > 20) return 0;
            var t = (h - 6) / 14.0;
            return Math.Sin(t * Math.PI);
        }
    }
}
