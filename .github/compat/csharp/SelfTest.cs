using System.Text.Json.Serialization;

internal static class SelfTest
{
    public static int Run()
    {
        const string revoke = "RevokeAsync(System.Threading.CancellationToken)";
        if (!Contract.RetiredLogin("Hola.Sdk.HolaApp", revoke) ||
            Contract.RetiredLogin("Hola.Sdk.HolaClient", revoke) ||
            Contract.RetiredLogin("Hola.Sdk.HolaPlatform", "ConnectAsync()") ||
            Contract.RetiredLogin("Hola.Sdk.HolaPlatform", "get_Store()"))
            throw new InvalidOperationException("The 1.x -> 2.x exception must only cover the retired login API.");
        var errors = new List<string>();
        if (Contract.Compare(typeof(Original), typeof(Original), errors) != 0 ||
            Contract.Compare(typeof(Parts), typeof(Parts), errors) != 0 ||
            Contract.Compare(typeof(Empty), typeof(Extended), errors) != 2 || errors.Count != 0)
        {
            Console.Error.WriteLine("An unchanged API or optional addition failed the compatibility check.");
            return 1;
        }

        Contract.Compare(typeof(Original), typeof(Broken), errors);
        string[] breaks = [".ctor(", ".Read(", ".List(", ".Unpack(", ".Send(", ".Removed(", ".Status:", ".Key:",
            ".Text.get:", ".Name.set:", ".NewRequired:", ".Count:", "ambiguous overload for Read()"];
        foreach (var key in breaks)
        {
            if (errors.Any(error => error.Contains(key, StringComparison.Ordinal))) continue;
            Console.Error.WriteLine($"Undetected public contract change: {key}");
            return 1;
        }
        Console.WriteLine($"PASS C# SDK compatibility self-test: unchanged, additive, {breaks.Length} breaking changes.");
        return 0;
    }

    private sealed class Empty;
    private sealed record Parts(IReadOnlyList<string> Items);
    private sealed class Extended
    {
        public string? Optional { get; init; }
        public void NewMethod() { }
    }

    private sealed class Original
    {
        public Original(string token) { }
        public void Read(int page = 1) { }
        public Task<string?[]> List() => throw new NotSupportedException();
        public void Unpack(out IReadOnlyList<string?> items) => throw new NotSupportedException();
        public void Send(string operationId) { }
        public void Removed() { }
        public const int Status = 1;
        [JsonPropertyName("id")] public string? Key { get; init; }
        public string? Text { get; init; }
        public string? Name { get; init; }
        public required long Count { get; init; }
    }

    private sealed class Broken
    {
        public Broken(string token, bool trace = false) { }
        public void Read(int page = 2) { }
        public void Read(bool includeDetails = false) { }
        public Task<string[]> List() => throw new NotSupportedException();
        public void Unpack(out IReadOnlyList<string> items) => throw new NotSupportedException();
        public void Send(string requestId) { }
        public const int Status = 2;
        [JsonPropertyName("newId")] public string? Key { get; init; }
        public string Text { get; init; } = "";
        public string? Name { get; set; }
        public required long NewRequired { get; init; }
        public long Count { get; init; }
    }
}
