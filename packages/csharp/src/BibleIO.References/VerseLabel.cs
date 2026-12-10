using System;
using System.Diagnostics.CodeAnalysis;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>The verse label of one text entry in a Bible translation.</summary>
/// <remarks>
/// <para>
/// A source may store combined verses under a label such as <c>3-4</c>, or
/// divide a verse into entries such as <c>5a</c> and <c>5b</c>. This model
/// preserves that exact <see cref="Source"/> while exposing normalized verse
/// numbers and subdivision letters. It describes one source entry; an ordinary
/// <see cref="VerseRangeRef"/> describes only the range and does not imply
/// that its verses share a text entry.
/// </para>
/// <para>
/// Labels contain a verse number, optionally followed by one letter
/// <c>a</c>-<c>z</c>, and an optional ascending endpoint in the same chapter.
/// Uppercase letters and the Unicode syntax accepted by
/// <see cref="ReferenceInputNormalizer.Normalize"/> are accepted.
/// </para>
/// </remarks>
/// <example>
/// <code>
/// VerseLabel label = VerseLabel.Parse("3–4");
/// label.Source;                            // "3–4"
/// label.DisplayString;                     // "3-4"
/// label.ToReference(BibleBook.John, 1);    // John 1:3-4
/// </code>
/// </example>
[JsonConverter(typeof(VerseLabelJsonConverter))]
public sealed class VerseLabel : IEquatable<VerseLabel>
{
    private static readonly Regex LabelPattern = new Regex(
        $@"^([0-9]+[a-zA-Z]?)(?:{Text.SpaceClass}*-{Text.SpaceClass}*([0-9]+[a-zA-Z]?))?\z",
        RegexOptions.CultureInvariant);

    private VerseLabel(string source, int startVerse, char? startSubdivision, int? endVerse, char? endSubdivision)
    {
        Source = source;
        StartVerse = startVerse;
        StartSubdivision = startSubdivision;
        EndVerse = endVerse;
        EndSubdivision = endSubdivision;
    }

    /// <summary>The exact source label, including whitespace, case, digits, and dashes.</summary>
    public string Source { get; }

    /// <summary>The verse number at the start of this entry, starting at 1.</summary>
    public int StartVerse { get; }

    /// <summary>The lowercase starting subdivision letter, or <see langword="null"/> for a whole verse.</summary>
    public char? StartSubdivision { get; }

    /// <summary>The ending verse number for a combined entry, or <see langword="null"/> for one verse.</summary>
    public int? EndVerse { get; }

    /// <summary>The lowercase ending subdivision letter, or <see langword="null"/> for a whole verse.</summary>
    public char? EndSubdivision { get; }

    /// <summary>Whether this source entry combines a range of verses or subdivisions.</summary>
    public bool IsCombined => EndVerse is not null;

    /// <summary>The label with ASCII numbers, lowercase subdivisions, and a hyphen.</summary>
    public string DisplayString
    {
        get
        {
            string start = StartVerse.ToString(CultureInfo.InvariantCulture) + StartSubdivision;
            return EndVerse is int end
                ? $"{start}-{end.ToString(CultureInfo.InvariantCulture)}{EndSubdivision}"
                : start;
        }
    }

    /// <summary>Parses one source label, retaining its exact original spelling.</summary>
    /// <exception cref="ReferenceParseException">The syntax, a number, or the range order is invalid.</exception>
    public static VerseLabel Parse(string label) => ParseDetailed(label).GetValueOrThrow();

    /// <summary>Parses a label, returning <see langword="false"/> for invalid input.</summary>
    public static bool TryParse(string? label, [NotNullWhen(true)] out VerseLabel? result)
    {
        result = label is null ? null : ParseDetailed(label).Value;
        return result is not null;
    }

    /// <summary>Parses a label into an explicit success or failure value.</summary>
    public static ParseResult<VerseLabel> ParseDetailed(string label)
    {
        if (label is null)
        {
            throw new ArgumentNullException(nameof(label));
        }

        string normalized = Text.CollapseWhitespace(Text.Trim(ReferenceInputNormalizer.NormalizeForParsing(label)));
        if (normalized.Length == 0)
        {
            return Fail(ReferenceParseErrorCode.EmptyReference, "verse label is empty");
        }

        Match match = LabelPattern.Match(normalized);
        if (!match.Success)
        {
            return Fail(ReferenceParseErrorCode.PatternMismatch, "expected a verse label such as 3-4, 5a, or 5a-5b");
        }

        ReferenceParseException? error = ParseSupport.VerseToken(
            match.Groups[1].Value,
            "verse",
            out int startVerse,
            out char? startSubdivision);
        if (error is not null)
        {
            return new ParseResult<VerseLabel>(error);
        }

        int? endVerse = null;
        char? endSubdivision = null;
        if (match.Groups[2].Success)
        {
            error = ParseSupport.VerseToken(match.Groups[2].Value, "end verse", out int verse, out endSubdivision);
            if (error is not null)
            {
                return new ParseResult<VerseLabel>(error);
            }

            endVerse = verse;
            if (startVerse > verse
                || (startVerse == verse && (startSubdivision ?? '\0') >= (endSubdivision ?? '\0')))
            {
                return Fail(
                    ReferenceParseErrorCode.SameBookRangeNotAscending,
                    "verse label end must come after its start");
            }
        }

        return new ParseResult<VerseLabel>(
            new VerseLabel(label, startVerse, startSubdivision, endVerse, endSubdivision),
            new ReferenceParseMetadata(normalized));
    }

    /// <summary>Restores a source label from JSON text written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value is not an object with a string <c>label</c>.</exception>
    /// <exception cref="ReferenceParseException">The label is invalid.</exception>
    public static VerseLabel FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a source label from a JSON object written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value is not an object with a string <c>label</c>.</exception>
    /// <exception cref="ReferenceParseException">The label is invalid.</exception>
    public static VerseLabel FromJson(JsonElement json)
    {
        JsonElement? label = json.ValueKind == JsonValueKind.Object ? Json.Property(json, "label") : null;
        if (label is null || label.Value.ValueKind != JsonValueKind.String)
        {
            throw new ReferenceFormatException("label must be a string");
        }

        return Parse(label.Value.GetString()!);
    }

    /// <summary>Whether two labels have the same source spelling, or are both <see langword="null"/>.</summary>
    public static bool operator ==(VerseLabel? left, VerseLabel? right) =>
        left is null ? right is null : left.Equals(right);

    /// <summary>Whether two labels have different source spellings.</summary>
    public static bool operator !=(VerseLabel? left, VerseLabel? right) => !(left == right);

    /// <summary>
    /// Creates the location covered by this entry in a book and chapter: a
    /// <see cref="VerseRangeRef"/> for a combined label and a
    /// <see cref="VerseRef"/> otherwise.
    /// </summary>
    /// <remarks>
    /// The reference uses normalized spelling; keep this label alongside the
    /// text entry to preserve its original source spelling.
    /// </remarks>
    /// <exception cref="ArgumentOutOfRangeException">The chapter is out of range.</exception>
    public Reference ToReference(BibleBook book, int chapter)
    {
        var start = new VerseRef(book, chapter, StartVerse, StartSubdivision);
        return EndVerse is int end
            ? new VerseRangeRef(start, new VerseRef(book, chapter, end, EndSubdivision))
            : start;
    }

    /// <summary>Serializes the exact source label without expanding a combined entry.</summary>
    public string ToJson() => Json.Write(WriteJson);

    /// <summary>
    /// Labels are equal when their exact <see cref="Source"/> spelling is
    /// equal, as the shared specification requires, so <c>5a</c>, <c>5A</c>
    /// and <c> 5a</c> are three different labels. Compare
    /// <see cref="DisplayString"/> to ask whether two labels name the same verses.
    /// </summary>
    public bool Equals(VerseLabel? other) =>
        other is not null && string.Equals(Source, other.Source, StringComparison.Ordinal);

    /// <inheritdoc/>
    public override bool Equals(object? obj) => Equals(obj as VerseLabel);

    /// <inheritdoc/>
    public override int GetHashCode() => StringComparer.Ordinal.GetHashCode(Source);

    /// <summary>Returns <see cref="DisplayString"/>.</summary>
    public override string ToString() => DisplayString;

    internal void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("label", Source);
        writer.WriteEndObject();
    }

    private static ParseResult<VerseLabel> Fail(ReferenceParseErrorCode code, string details) =>
        new ParseResult<VerseLabel>(new ReferenceParseException(code, details));
}
