using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace BibleIO.References;

internal static class Hashing
{
    internal static int Combine(int first, int second) => unchecked((first * 397) ^ second);

    internal static int Combine(int first, int second, int third) => Combine(Combine(first, second), third);

    internal static int Combine(int first, int second, int third, int fourth) =>
        Combine(Combine(first, second, third), fourth);

    internal static int Sequence<T>(IReadOnlyList<T> values)
    {
        int hash = values.Count;
        foreach (T value in values)
        {
            hash = Combine(hash, value?.GetHashCode() ?? 0);
        }

        return hash;
    }
}

/// <summary>Reading and writing of the stable JSON forms.</summary>
internal static class Json
{
    private static readonly JsonWriterOptions WriterOptions = new JsonWriterOptions
    {
        // Book names in many scripts stay readable; the output is still valid JSON.
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    internal static string Write(Action<Utf8JsonWriter> write)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream, WriterOptions))
        {
            write(writer);
        }

        return Encoding.UTF8.GetString(stream.GetBuffer(), 0, (int)stream.Length);
    }

    internal static T Read<T>(string json, Func<JsonElement, T> read)
    {
        if (json is null)
        {
            throw new ArgumentNullException(nameof(json));
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json);
        }
        catch (JsonException error)
        {
            throw new ReferenceFormatException("The text is not valid JSON.", null, error);
        }

        using (document)
        {
            return read(document.RootElement);
        }
    }

    internal static void RequireObject(JsonElement element, string component)
    {
        if (element.ValueKind != JsonValueKind.Object)
        {
            throw new ReferenceFormatException($"\"{component}\" must be an object");
        }
    }

    internal static JsonElement? Property(JsonElement element, string name) =>
        element.TryGetProperty(name, out JsonElement value) ? value : (JsonElement?)null;

    internal static JsonElement ObjectProperty(JsonElement element, string name)
    {
        JsonElement? value = Property(element, name);
        if (value is null || value.Value.ValueKind != JsonValueKind.Object)
        {
            throw new ReferenceFormatException($"\"{name}\" must be an object");
        }

        return value.Value;
    }

    internal static int Int(JsonElement element, string name)
    {
        JsonElement? value = Property(element, name);
        if (value is null || value.Value.ValueKind != JsonValueKind.Number || !value.Value.TryGetInt32(out int result))
        {
            throw new ReferenceFormatException($"\"{name}\" must be an integer");
        }

        return result;
    }

    internal static BibleBook Book(JsonElement element)
    {
        JsonElement? value = Property(element, "book");
        string? text = value?.ValueKind == JsonValueKind.String ? value.Value.GetString() : null;
        if (text is null || Text.IsBlank(text))
        {
            throw new ReferenceFormatException("\"book\" must be a non-empty string");
        }

        return BibleBook.FromStoredName(text) ?? throw new ReferenceFormatException($"unknown Bible book: {text}");
    }

    internal static string? TypeName(JsonElement element)
    {
        JsonElement? value = Property(element, "type");
        return value?.ValueKind == JsonValueKind.String ? value.Value.GetString() : value?.ToString();
    }

    /// <summary>Runs a checked constructor, reporting an invalid value as a format error.</summary>
    internal static T Checked<T>(Func<T> create)
    {
        try
        {
            return create();
        }
        catch (ArgumentException error)
        {
            throw new ReferenceFormatException(error.Message, null, error);
        }
    }
}

internal sealed class BibleBookJsonConverter : JsonConverter<BibleBook>
{
    public override BibleBook Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        string? text = reader.TokenType == JsonTokenType.String ? reader.GetString() : null;
        if (text is null || Text.IsBlank(text))
        {
            throw new ReferenceFormatException("A book must be a non-empty string");
        }

        return BibleBook.FromStoredName(text) ?? throw new ReferenceFormatException($"unknown Bible book: {text}");
    }

    public override void Write(Utf8JsonWriter writer, BibleBook value, JsonSerializerOptions options) =>
        writer.WriteStringValue(value.Abbreviation);
}

internal sealed class BibleLanguageJsonConverter : JsonConverter<BibleLanguage>
{
    public override BibleLanguage Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        string? text = reader.TokenType == JsonTokenType.String ? reader.GetString() : null;
        if (!BibleLanguage.TryParse(text, out BibleLanguage? language))
        {
            throw new ReferenceFormatException($"unknown language: {text}");
        }

        return language;
    }

    public override void Write(Utf8JsonWriter writer, BibleLanguage value, JsonSerializerOptions options) =>
        writer.WriteStringValue(value.Code);
}

internal sealed class ReferenceJsonConverter<T> : JsonConverter<T>
    where T : Reference
{
    public override T Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        using JsonDocument document = JsonDocument.ParseValue(ref reader);
        JsonElement element = document.RootElement;
        Reference value =
            typeof(T) == typeof(VerseRef) ? VerseRef.FromJson(element)
            : typeof(T) == typeof(VerseRangeRef) ? VerseRangeRef.FromJson(element)
            : Reference.FromJson(element);
        return (T)value;
    }

    public override void Write(Utf8JsonWriter writer, T value, JsonSerializerOptions options) =>
        value.WriteJson(writer);
}

internal sealed class PassageJsonConverter<T> : JsonConverter<T>
    where T : Passage
{
    public override T Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        using JsonDocument document = JsonDocument.ParseValue(ref reader);
        JsonElement element = document.RootElement;
        Passage value =
            typeof(T) == typeof(BookPassage) ? BookPassage.FromJson(element)
            : typeof(T) == typeof(ChapterPassage) ? ChapterPassage.FromJson(element)
            : typeof(T) == typeof(VersePassage) ? VersePassage.FromJson(element)
            : typeof(T) == typeof(PassageSequence) ? PassageSequence.FromJson(element)
            : Passage.FromJson(element);
        return (T)value;
    }

    public override void Write(Utf8JsonWriter writer, T value, JsonSerializerOptions options) =>
        value.WriteJson(writer);
}

internal sealed class VerseLabelJsonConverter : JsonConverter<VerseLabel>
{
    public override VerseLabel Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        using JsonDocument document = JsonDocument.ParseValue(ref reader);
        return VerseLabel.FromJson(document.RootElement);
    }

    public override void Write(Utf8JsonWriter writer, VerseLabel value, JsonSerializerOptions options) =>
        value.WriteJson(writer);
}
