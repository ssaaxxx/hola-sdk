using System.Diagnostics.CodeAnalysis;
using System.Security.Cryptography;
using System.Text;

namespace Hola.Sdk;

// Each approval has a fresh proof. Until consent, only the state and challenge
// cross the application boundary. Do not expose the verifier in diagnostics.
internal sealed class PlatformLoginProof
{
    private static string Encode(byte[] data) =>
        Convert.ToBase64String(data).TrimEnd('=').Replace('+', '-').Replace('/', '_');

    private PlatformLoginProof()
    {
        State = Encode(RandomNumberGenerator.GetBytes(32));
        Verifier = Encode(RandomNumberGenerator.GetBytes(32));
        Challenge = Encode(SHA256.HashData(Encoding.ASCII.GetBytes(Verifier)));
    }

    internal static PlatformLoginProof Create() => new();
    internal string State { get; }
    internal string Challenge { get; }
    internal string Verifier { get; }
    internal bool Matches(string? state) => state?.Length == State.Length &&
        CryptographicOperations.FixedTimeEquals(Encoding.ASCII.GetBytes(State), Encoding.ASCII.GetBytes(state));

    internal static bool ValidId([NotNullWhen(true)] string? value) => value is { Length: 32 } &&
        value.All(char.IsAsciiHexDigitLower) && !value.All(c => c == '0');

    // Receipt validation and redemption are one operation. The transport
    // supplies the callback and the response type, never a different verifier.
    internal async Task<T> RedeemAsync<T>(PlatformReceipt receipt, Func<string, string, Task<T>> exchange,
        Func<T, string> revision, Func<Exception> invalid, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (!Matches(receipt.State) || !ValidSecret(receipt.Code) || !ValidId(receipt.Revision))
            throw invalid();
        var grant = await exchange(receipt.Code, Verifier).ConfigureAwait(false);
        if (revision(grant) != receipt.Revision) throw invalid();
        return grant;
    }

    internal static bool ValidSecret([NotNullWhen(true)] string? value) =>
        value is { Length: > 0 and <= 2048 } && value.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_');
}

internal readonly struct PlatformReceipt(string? state, string? code, string? revision)
{
    internal string? State { get; } = state;
    internal string? Code { get; } = code;
    internal string? Revision { get; } = revision;
}

internal static class PlatformProfile
{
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
