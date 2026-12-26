using System.Globalization;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Runtime.Versioning;
using System.Text.Json.Serialization;

if (args is ["--self-test"]) return SelfTest.Run();
if (args.Length != 2)
{
    Console.Error.WriteLine("Usage: dotnet Hola.Sdk.Compatibility.dll <baseline.dll> <candidate.dll> | --self-test");
    return 2;
}

try
{
    // Resolve each SDK in isolation, even when they have the same assembly identity.
    var baseline = Load(args[0]);
    var candidate = Load(args[1]);
    var errors = new List<string>();
    // Only the 1.x -> 2.x sign-in change is breaking. Personal-token APIs remain checked.
    bool platformUpgrade = baseline.FullName == "Hola.Sdk, Version=1.0.0.0, Culture=neutral, PublicKeyToken=null" &&
        candidate.FullName == "Hola.Sdk, Version=2.0.0.0, Culture=neutral, PublicKeyToken=null";
    if (!platformUpgrade && baseline.FullName != candidate.FullName)
        errors.Add($"Assembly identity: expected {baseline.FullName}, found {candidate.FullName}");
    if (Framework(baseline) != Framework(candidate))
        errors.Add($"Target framework: expected {Framework(baseline)}, found {Framework(candidate)}");
    if (ApiVersion(candidate) < ApiVersion(baseline)) errors.Add("HolaClient.ApiVersion moved backwards.");

    var current = candidate.GetExportedTypes().ToDictionary(t => t.FullName!);
    var published = baseline.GetExportedTypes();
    int additions = 0;
    foreach (var type in published.OrderBy(t => t.FullName, StringComparer.Ordinal))
    {
        var name = type.FullName!;
        if (!current.Remove(name, out var next))
        {
            if (platformUpgrade && name is "Hola.Sdk.HolaOAuth" or "Hola.Sdk.HolaOAuthException") continue;
            errors.Add($"{name}: public type removed.");
            continue;
        }

        additions += Contract.Compare(type, next, errors, platformUpgrade);
    }
    if (errors.Count != 0)
    {
        foreach (var error in errors) Console.Error.WriteLine(error);
        return 1;
    }
    Console.WriteLine($"PASS C# SDK compatibility: {published.Length} published types.");
    Console.WriteLine($"PUBLIC_ADDITIONS={additions + current.Count}");
    return 0;
}
catch (Exception e) when (e is IOException or UnauthorizedAccessException or BadImageFormatException
    or ReflectionTypeLoadException or TypeLoadException or ArgumentException or InvalidOperationException)
{
    Console.Error.WriteLine($"Cannot compare SDK assemblies: {e.Message}");
    return 2;
}

static Assembly Load(string file) =>
    new AssemblyLoadContext(name: null).LoadFromAssemblyPath(Path.GetFullPath(file));

static string? Framework(Assembly assembly) => assembly.GetCustomAttribute<TargetFrameworkAttribute>()?.FrameworkName;

static DateOnly ApiVersion(Assembly assembly)
{
    var field = assembly.GetType("Hola.Sdk.HolaClient")?.GetField("ApiVersion", BindingFlags.Static | BindingFlags.Public);
    return field is { IsLiteral: true } && field.GetRawConstantValue() is string text &&
        DateOnly.TryParseExact(text, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date)
        ? date : throw new InvalidOperationException("Expected a public HolaClient.ApiVersion contract date.");
}

internal static class Contract
{
    private record Member(string Owner, string Signature, bool Mandatory, string? OptionalCall);
    private static readonly NullabilityInfoContext Nullability = new();
    private const BindingFlags Public = BindingFlags.DeclaredOnly | BindingFlags.Public |
        BindingFlags.Instance | BindingFlags.Static;

    internal static bool RetiredLogin(string? owner, string key) =>
        owner is "Hola.Sdk.HolaPlatform" or "Hola.Sdk.HolaApp" && key == "RevokeAsync(System.Threading.CancellationToken)" ||
        owner == "Hola.Sdk.HolaPlatform" && key == "ConnectAsync(System.String, System.String, " +
            "System.Collections.Generic.IEnumerable`1[System.String], System.Nullable`1[System.TimeSpan], " +
            "System.Int32, System.Threading.CancellationToken)";

    public static int Compare(Type before, Type after, List<string> errors, bool platformUpgrade = false)
    {
        // Generic JSON converters embed the fully qualified assembly identity in their type attribute.
        var header = TypeHeader(before);
        if (platformUpgrade)
            header = header.Replace(", " + before.Assembly.FullName + "]", ", " + after.Assembly.FullName + "]");
        if (header != TypeHeader(after))
            errors.Add($"{before.FullName}: expected {TypeHeader(before)}, found {TypeHeader(after)}");
        var members = Members(after);
        var published = Members(before);
        foreach (var (key, original) in published)
        {
            if (platformUpgrade && RetiredLogin(before.FullName, key)) continue;
            if (!members.Remove(key, out var replacement))
                errors.Add($"{before.FullName}.{key}: public member removed.");
            else if (original.Signature != replacement.Signature)
                errors.Add($"{before.FullName}.{key}: expected {original.Signature}, found {replacement.Signature}");
        }

        foreach (var (key, added) in members)
        {
            // New required properties break existing object initializers.
            if (added.Mandatory) errors.Add($"{before.FullName}.{key}: new required or abstract member.");
            // GetAsync(CancellationToken = default) and GetAsync(bool = false) both match GetAsync().
            if (added.OptionalCall is { } call && !published.ContainsKey(call) &&
                published.Values.Any(original => original.OptionalCall == call))
                errors.Add($"{before.FullName}.{key}: ambiguous overload for {call}.");
        }
        return members.Values.Select(m => m.Owner).Distinct().Count();
    }

    private static string TypeHeader(Type type) =>
        $"{type.Attributes & (TypeAttributes.ClassSemanticsMask | TypeAttributes.Abstract | TypeAttributes.Sealed)} " +
        $"{Generics(type.GetGenericArguments())} : {type.BaseType} {Names(type.GetInterfaces())} {Attributes(type.CustomAttributes)}";

    private static Dictionary<string, Member> Members(Type type)
    {
        var result = new Dictionary<string, Member>(StringComparer.Ordinal);
        foreach (var field in type.GetFields(Public))
        {
            // The contract date advances independently of the binary assembly version.
            var version = type.FullName == "Hola.Sdk.HolaClient" && field.Name == "ApiVersion";
            string value = field.IsLiteral && !version ? " = " + Literal(field.GetRawConstantValue()) : "";
            var flags = field.Attributes & (FieldAttributes.Static | FieldAttributes.Literal | FieldAttributes.InitOnly);
            Add(field.Name, field, $"{flags} {Annotated(Nullability.Create(field))}{value}");
        }
        foreach (var property in type.GetProperties(Public))
        {
            var indices = property.GetIndexParameters();
            string key = property.Name + (indices.Length == 0 ? "" : Parameters(indices));
            Add(key, property, property.PropertyType.ToString());
            Accessor(key, "get", property.GetMethod);
            Accessor(key, "set", property.SetMethod);
        }
        foreach (var evt in type.GetEvents(Public))
        {
            Add(evt.Name, evt, $"event {evt.EventHandlerType}");
            Accessor(evt.Name, "add", evt.AddMethod);
            Accessor(evt.Name, "remove", evt.RemoveMethod);
        }
        foreach (var method in type.GetConstructors(Public).Cast<MethodBase>().Concat(type.GetMethods(Public)))
        {
            if (method is MethodInfo { IsSpecialName: true } && !method.Name.StartsWith("op_", StringComparison.Ordinal))
                continue;
            string name = method.Name + (method.IsGenericMethod ? "`" + method.GetGenericArguments().Length : "");
            var parameters = method.GetParameters();
            var call = parameters is [.., { IsOptional: true }]
                ? name + Parameters(parameters.TakeWhile(p => !p.IsOptional).ToArray()) : null;
            Add(name + Parameters(parameters), method, Signature(method), optionalCall: call);
        }
        return result;

        void Add(string key, MemberInfo member, string signature, string? owner = null, string? optionalCall = null)
        {
            var mandatory = member.IsDefined(typeof(RequiredMemberAttribute)) ||
                member.IsDefined(typeof(JsonRequiredAttribute)) || member is MethodBase { IsAbstract: true };
            var value = (signature + " " + Attributes(member.CustomAttributes)).Trim();
            result.Add(key, new Member(owner ?? key, value, mandatory, optionalCall));
        }

        void Accessor(string owner, string kind, MethodInfo? method)
        {
            if (method is { IsPublic: true }) Add(owner + "." + kind, method, Signature(method), owner);
        }
    }

    private static string Parameters(ParameterInfo[] parameters) =>
        "(" + string.Join(", ", parameters.Select(p => p.ParameterType.ToString())) + ")";

    private static string Signature(MethodBase method)
    {
        var flags = method.Attributes & (MethodAttributes.Public | MethodAttributes.Static | MethodAttributes.Virtual |
            MethodAttributes.Abstract | MethodAttributes.Final | MethodAttributes.NewSlot);
        var returns = method is MethodInfo info ? Parameter(info.ReturnParameter) : "";
        var generic = method.IsGenericMethod ? Generics(method.GetGenericArguments()) : "";
        return $"{flags} {returns} {method.Name}{generic}({string.Join(", ", method.GetParameters().Select(Parameter))})";
    }

    private static string Parameter(ParameterInfo p)
    {
        var flags = p.Attributes & (ParameterAttributes.In | ParameterAttributes.Out | ParameterAttributes.Optional);
        var defaultValue = p.HasDefaultValue ? " = " + Literal(p.RawDefaultValue) : "";
        // init-only setters encode IsExternalInit as a required modifier on their return type.
        var modifiers = Names(p.GetRequiredCustomModifiers());
        var prefix = (flags == 0 ? "" : flags + " ") + (modifiers.Length == 0 ? "" : $"modreq({modifiers}) ");
        return $"{prefix}{Annotated(Nullability.Create(p))} {p.Name}{defaultValue} {Attributes(p.CustomAttributes)}".Trim();
    }

    private static string Annotated(NullabilityInfo info)
    {
        // For ref/out (including record Deconstruct), nullability describes the
        // element's generic arguments while Type is still the by-ref wrapper.
        var type = info.Type.IsByRef ? info.Type.GetElementType()! : info.Type;
        string nested = info.ElementType != null ? Annotated(info.ElementType) + "[]" :
            info.GenericTypeArguments.Length > 0
                ? type.GetGenericTypeDefinition() + "<" + string.Join(", ", info.GenericTypeArguments.Select(Annotated)) + ">"
                : type.ToString();
        if (info.Type.IsByRef) nested += "&";
        return nested + (info.ReadState switch { NullabilityState.Nullable => "?", NullabilityState.Unknown => "~", _ => "" }) +
            (info.ReadState == info.WriteState ? "" : $"[{info.WriteState}]");
    }

    private static string Generics(Type[] parameters) => string.Join(", ", parameters.Select(t =>
        $"{t.Name} {t.GenericParameterAttributes} {Names(t.GetGenericParameterConstraints())}"));

    private static string Names(Type[] types) =>
        string.Join(", ", types.Select(t => t.ToString()).Order(StringComparer.Ordinal));

    private static string Literal(object? value) => value switch
    {
        null => "null",
        string text => System.Text.Json.JsonSerializer.Serialize(text),
        _ => Convert.ToString(value, CultureInfo.InvariantCulture)!
    };

    private static string Attributes(IEnumerable<CustomAttributeData> attributes) =>
        string.Join(" ", attributes.Where(a => a.AttributeType.Namespace == "System.Text.Json.Serialization" ||
            a.AttributeType == typeof(RequiredMemberAttribute) || a.AttributeType == typeof(ParamArrayAttribute) ||
            a.AttributeType == typeof(ExtensionAttribute) || a.AttributeType == typeof(TupleElementNamesAttribute) ||
            a.AttributeType == typeof(ObsoleteAttribute)).Select(a => a.ToString()).Order(StringComparer.Ordinal));
}
