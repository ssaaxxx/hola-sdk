using System.Diagnostics.CodeAnalysis;

namespace Hola.Sdk;

internal static class PlatformProfile
{
    internal static bool ValidId([NotNullWhen(true)] string? value) => value is { Length: 32 } &&
        value.All(char.IsAsciiHexDigitLower) && !value.All(c => c == '0');

    internal static bool Matches([NotNullWhen(true)] string? id, [NotNullWhen(true)] string? name, string expectedId) =>
        !string.IsNullOrWhiteSpace(id) && !string.IsNullOrWhiteSpace(name) && id == expectedId;
}

// A session counts only the active intervals reported by its host. The host
// supplies a monotonic clock and checkpoints periodically while visible.
internal sealed class PlatformPlayClock
{
    internal const long MaximumMs = 100L * 366 * 24 * 3600 * 1000;
    internal const long IntervalMs = 60_000;
    private long elapsedMs;
    internal long StartedAt { get; private set; }

    // Do not count hours after a suspended host misses a power notification.
    internal static long Since(long startedAt, long now) => startedAt == 0 ? 0 :
        Math.Clamp(now - startedAt, 0, IntervalMs * 2);

    internal long Elapsed(long now) => Math.Min(MaximumMs, elapsedMs + Since(StartedAt, now));

    internal bool Record(bool active, long now, bool force = false)
    {
        if (active == (StartedAt != 0) && (!active || !force && Since(StartedAt, now) < IntervalMs))
            return false;
        elapsedMs = Elapsed(now);
        StartedAt = active ? Math.Max(1, now) : 0;
        return true;
    }
}
