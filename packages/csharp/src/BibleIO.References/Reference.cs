using System;
using System.Diagnostics.CodeAnalysis;
using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace BibleIO.References;

/// <summary>
/// A single verse (<see cref="VerseRef"/>) or a verse range
/// (<see cref="VerseRangeRef"/>).
/// </summary>
/// <remarks>
/// References are immutable values with structural equality. They describe a
/// location; they do not check that the verse exists in a particular edition.
/// </remarks>
/// <example>
/// <code>
/// Reference reference = Reference.Parse("John 3:16-17");
/// if (reference is VerseRangeRef range)
/// {
///     Console.WriteLine(range.End.Verse); // 17
/// }
/// </code>
/// </example>
[JsonConverter(typeof(ReferenceJsonConverter<Reference>))]
public abstract class Reference : IEquatable<Reference>
{
    /// <summary>Largest chapter number accepted; a broad sanity limit, not an edition's count.</summary>
    public const int MaxChapterNumber = 999;

    /// <summary>Largest verse number accepted; see <see cref="MaxChapterNumber"/>.</summary>
    public const int MaxVerseNumber = 999;

    private protected Reference()
    {
    }

    /// <summary>A human-readable English form of this reference.</summary>
    public abstract string DisplayString { get; }

    /// <summary>
    /// The OSIS identifier, such as <c>John.3.16</c>, <c>John.1.5!a</c> or
    /// <c>2Cor.6.14-2Cor.7.1</c>. Ranges repeat both full endpoints.
    /// </summary>
    public abstract string OsisIdentifier { get; }

    /// <summary>
    /// The USFM reference, such as <c>JHN 3:16</c>, <c>JHN 3:16-17</c> or
    /// <c>JHN 3:16-4:1</c>.
    /// </summary>
    /// <remarks>
    /// For a range spanning books this package writes <c>JHN-ACT 21:25-1:2</c>.
    /// USFM defines the <c>BOOK-BOOK</c> prefix for book ranges but no
    /// coordinate-pair form for a cross-book verse range, so the two
    /// coordinate groups are a documented, reversible extension.
    /// </remarks>
    public abstract string UsfmIdentifier { get; }

    /// <summary>The verse itself, or the first verse of a range.</summary>
    public abstract VerseRef Start { get; }

    /// <summary>Parses a verse or a range, deciding which from the text.</summary>
    /// <param name="text">Text such as <c>John 3:16</c> or <c>Jn 3:16-18</c>.</param>
    /// <param name="language">
    /// The language of the book names, or <see langword="null"/> to detect it.
    /// </param>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public static Reference Parse(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.Parse(text, language);

    /// <summary>Parses a verse or range, returning <see langword="false"/> for invalid input.</summary>
    public static bool TryParse(string? text, [NotNullWhen(true)] out Reference? reference) =>
        ReferenceParser.Standard.TryParse(text, out reference);

    /// <summary>
    /// Parses a verse or range in a given language, returning
    /// <see langword="false"/> for invalid input.
    /// </summary>
    public static bool TryParse(string? text, BibleLanguage? language, [NotNullWhen(true)] out Reference? reference) =>
        ReferenceParser.Standard.TryParse(text, out reference, language);

    /// <summary>Parses a verse or range into an explicit success or failure value.</summary>
    public static ParseResult<Reference> ParseDetailed(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.ParseDetailed(text, language);

    /// <summary>Restores a reference from JSON text written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static Reference FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a reference from a JSON object written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static Reference FromJson(JsonElement json)
    {
        Json.RequireObject(json, "reference");
        string? type = Json.TypeName(json);
        return type switch
        {
            "verse" => VerseRef.FromJson(json),
            "range" => VerseRangeRef.FromJson(json),
            _ => throw new ReferenceFormatException($"unknown reference type: {type ?? "null"}"),
        };
    }

    /// <summary>Parses a verse or full-endpoint range OSIS identifier.</summary>
    /// <remarks>
    /// Supported shapes are <c>John.3.16</c> and <c>2Cor.6.14-2Cor.7.1</c>. A
    /// verse may have a single lowercase subdivision after <c>!</c>, as in
    /// <c>John.1.5!a</c>. The syntax and book identifiers are case-sensitive,
    /// and surrounding whitespace is not accepted.
    /// </remarks>
    /// <exception cref="ReferenceFormatException">
    /// The input is malformed, names an unknown book, has invalid coordinates,
    /// or is a non-ascending range.
    /// </exception>
    public static Reference FromOsisIdentifier(string identifier) => MachineIdentifiers.FromOsis(identifier);

    /// <summary>Parses a USFM verse or range reference.</summary>
    /// <remarks>
    /// Supported standard shapes are <c>JHN 3:16</c>, <c>JHN 3:16-17</c>, and
    /// <c>JHN 3:16-4:1</c>, plus this package's reversible cross-book
    /// extension <c>JHN-ACT 21:25-1:2</c>. A verse may have a single lowercase
    /// subdivision, as in <c>JHN 1:5a</c>. Syntax and book identifiers are
    /// case-sensitive.
    /// </remarks>
    /// <exception cref="ReferenceFormatException">
    /// The input is malformed, names an unknown book, has invalid coordinates,
    /// or is a non-ascending range.
    /// </exception>
    public static Reference FromUsfmIdentifier(string identifier) => MachineIdentifiers.FromUsfm(identifier);

    /// <summary>Whether two references are equal, or both <see langword="null"/>.</summary>
    public static bool operator ==(Reference? left, Reference? right) =>
        left is null ? right is null : left.Equals(right);

    /// <summary>Whether two references differ.</summary>
    public static bool operator !=(Reference? left, Reference? right) => !(left == right);

    /// <summary>Formats this reference with localized long or short book names.</summary>
    /// <param name="language">The output language. Defaults to English.</param>
    /// <param name="bookNameStyle">Whether book names are written in long or short form.</param>
    /// <param name="compactRanges">Whether repeated range components are omitted.</param>
    /// <example>
    /// <code>
    /// Reference.Parse("John 3:16").Format(BibleLanguage.Spanish); // "Juan 3:16"
    /// </code>
    /// </example>
    public string Format(
        BibleLanguage? language = null,
        ReferenceBookNameStyle bookNameStyle = ReferenceBookNameStyle.Long,
        bool compactRanges = true) =>
        new ReferenceFormatter(language, bookNameStyle, compactRanges).Format(this);

    /// <summary>Converts this reference to its stable JSON form.</summary>
    public string ToJson() => Json.Write(WriteJson);

    /// <inheritdoc/>
    public abstract bool Equals(Reference? other);

    /// <inheritdoc/>
    public sealed override bool Equals(object? obj) => Equals(obj as Reference);

    /// <inheritdoc/>
    public abstract override int GetHashCode();

    /// <summary>Returns <see cref="DisplayString"/>.</summary>
    public sealed override string ToString() => DisplayString;

    internal abstract void WriteJson(Utf8JsonWriter writer);
}

/// <summary>A reference to a single Bible verse.</summary>
/// <example>
/// <code>
/// VerseRef verse = VerseRef.Parse("John 3:16");
/// verse.Book.FullName; // "John"
/// verse.Chapter;       // 3
/// verse.Verse;         // 16
/// </code>
/// </example>
[JsonConverter(typeof(ReferenceJsonConverter<VerseRef>))]
public sealed class VerseRef : Reference, IEquatable<VerseRef>, IComparable<VerseRef>
{
    /// <summary>Creates a verse reference.</summary>
    /// <param name="book">The book.</param>
    /// <param name="chapter">The chapter, from 1 to <see cref="Reference.MaxChapterNumber"/>.</param>
    /// <param name="verse">The verse, from 1 to <see cref="Reference.MaxVerseNumber"/>.</param>
    /// <param name="subdivision">An optional lowercase letter <c>a</c>-<c>z</c>.</param>
    /// <exception cref="ArgumentOutOfRangeException">
    /// A coordinate is out of range, or the subdivision is not a lowercase letter.
    /// </exception>
    public VerseRef(BibleBook book, int chapter, int verse, char? subdivision = null)
    {
        Book = book ?? throw new ArgumentNullException(nameof(book));
        if (chapter < 1 || chapter > MaxChapterNumber)
        {
            throw new ArgumentOutOfRangeException(
                nameof(chapter),
                chapter,
                $"chapter must be between 1 and {MaxChapterNumber}");
        }

        if (verse < 1 || verse > MaxVerseNumber)
        {
            throw new ArgumentOutOfRangeException(
                nameof(verse),
                verse,
                $"verse must be between 1 and {MaxVerseNumber}");
        }

        if (subdivision is char letter && (letter < 'a' || letter > 'z'))
        {
            throw new ArgumentOutOfRangeException(
                nameof(subdivision),
                subdivision,
                "subdivision must be one lowercase letter a-z");
        }

        Chapter = chapter;
        Verse = verse;
        Subdivision = subdivision;
    }

    /// <summary>The Bible book containing this verse.</summary>
    public BibleBook Book { get; }

    /// <summary>The chapter number, starting at 1.</summary>
    public int Chapter { get; }

    /// <summary>The verse number within the chapter, starting at 1.</summary>
    public int Verse { get; }

    /// <summary>
    /// An optional verse subdivision: one lowercase letter <c>a</c>-<c>z</c>,
    /// or <see langword="null"/>. For <c>John 1:5a</c>, <see cref="Verse"/> is
    /// <c>5</c> and the subdivision is <c>'a'</c>.
    /// </summary>
    public char? Subdivision { get; }

    /// <summary>The verse number with its subdivision, such as <c>5</c> or <c>5a</c>.</summary>
    public string Label =>
        Subdivision is char letter
            ? Verse.ToString(CultureInfo.InvariantCulture) + letter
            : Verse.ToString(CultureInfo.InvariantCulture);

    /// <inheritdoc/>
    public override string DisplayString => $"{Book.FullName} {Number(Chapter)}:{Label}";

    /// <inheritdoc/>
    public override string OsisIdentifier =>
        $"{Book.OsisIdentifier}.{Number(Chapter)}.{Number(Verse)}"
        + (Subdivision is char letter ? "!" + letter : string.Empty);

    /// <inheritdoc/>
    public override string UsfmIdentifier => $"{Book.UsfmIdentifier} {Number(Chapter)}:{Label}";

    /// <inheritdoc/>
    public override VerseRef Start => this;

    /// <summary>Parses a single verse such as <c>John 3:16</c> or <c>John 3.16</c>.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public static new VerseRef Parse(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.ParseVerse(text, language);

    /// <summary>Parses a single verse, returning <see langword="false"/> for invalid input.</summary>
    public static bool TryParse(string? text, [NotNullWhen(true)] out VerseRef? verse) =>
        ReferenceParser.Standard.TryParseVerse(text, out verse);

    /// <summary>
    /// Parses a single verse in a given language, returning
    /// <see langword="false"/> for invalid input.
    /// </summary>
    public static bool TryParse(string? text, BibleLanguage? language, [NotNullWhen(true)] out VerseRef? verse) =>
        ReferenceParser.Standard.TryParseVerse(text, out verse, language);

    /// <summary>Parses a single verse into an explicit success or failure value.</summary>
    public static new ParseResult<VerseRef> ParseDetailed(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.ParseVerseDetailed(text, language);

    /// <summary>Restores a verse from JSON text written by <see cref="Reference.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VerseRef FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a verse from a JSON object written by <see cref="Reference.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VerseRef FromJson(JsonElement json)
    {
        Json.RequireObject(json, "reference");
        BibleBook book = Json.Book(json);
        int chapter = Json.Int(json, "chapter");
        int verse = Json.Int(json, "verse");
        char? subdivision = null;
        JsonElement? value = Json.Property(json, "subdivision");
        if (value is JsonElement element && element.ValueKind != JsonValueKind.Null)
        {
            if (element.ValueKind != JsonValueKind.String)
            {
                throw new ReferenceFormatException("\"subdivision\" must be a string or null");
            }

            string text = element.GetString()!;
            if (text.Length != 1)
            {
                throw new ReferenceFormatException("subdivision must be one lowercase letter a-z");
            }

            subdivision = text[0];
        }

        return Json.Checked(() => new VerseRef(book, chapter, verse, subdivision));
    }

    /// <summary>Whether <paramref name="left"/> sorts before <paramref name="right"/>.</summary>
    public static bool operator <(VerseRef left, VerseRef right) => Compare(left, right) < 0;

    /// <summary>Whether <paramref name="left"/> sorts after <paramref name="right"/>.</summary>
    public static bool operator >(VerseRef left, VerseRef right) => Compare(left, right) > 0;

    /// <summary>Whether <paramref name="left"/> sorts before or equals <paramref name="right"/>.</summary>
    public static bool operator <=(VerseRef left, VerseRef right) => Compare(left, right) <= 0;

    /// <summary>Whether <paramref name="left"/> sorts after or equals <paramref name="right"/>.</summary>
    public static bool operator >=(VerseRef left, VerseRef right) => Compare(left, right) >= 0;

    /// <summary>Copies this verse with a different book, chapter or verse number.</summary>
    /// <exception cref="ArgumentOutOfRangeException">A coordinate is out of range.</exception>
    public VerseRef With(BibleBook? book = null, int? chapter = null, int? verse = null) =>
        new VerseRef(book ?? Book, chapter ?? Chapter, verse ?? Verse, Subdivision);

    /// <summary>
    /// Copies this verse with a different subdivision; <see langword="null"/>
    /// removes it.
    /// </summary>
    /// <exception cref="ArgumentOutOfRangeException">The subdivision is not a lowercase letter.</exception>
    public VerseRef WithSubdivision(char? subdivision) => new VerseRef(Book, Chapter, Verse, subdivision);

    /// <summary>
    /// Orders by book, chapter, verse, then subdivision (<c>5 &lt; 5a &lt; 5b &lt; 6</c>).
    /// This orders identifiers; it is not a test of text containment.
    /// </summary>
    public int CompareTo(VerseRef? other)
    {
        if (other is null)
        {
            return 1;
        }

        if (Book != other.Book)
        {
            return Book.Index.CompareTo(other.Book.Index);
        }

        if (Chapter != other.Chapter)
        {
            return Chapter.CompareTo(other.Chapter);
        }

        if (Verse != other.Verse)
        {
            return Verse.CompareTo(other.Verse);
        }

        // A whole verse sorts before its subdivisions.
        return (Subdivision ?? '\0').CompareTo(other.Subdivision ?? '\0');
    }

    /// <inheritdoc/>
    public bool Equals(VerseRef? other) =>
        other is not null
        && Book == other.Book
        && Chapter == other.Chapter
        && Verse == other.Verse
        && Subdivision == other.Subdivision;

    /// <inheritdoc/>
    public override bool Equals(Reference? other) => Equals(other as VerseRef);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Combine(Book.Index, Chapter, Verse, Subdivision ?? '\0');

    internal static string Number(int value) => value.ToString(CultureInfo.InvariantCulture);

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "verse");
        writer.WriteString("book", Book.Abbreviation);
        writer.WriteNumber("chapter", Chapter);
        writer.WriteNumber("verse", Verse);
        if (Subdivision is char letter)
        {
            writer.WriteString("subdivision", letter.ToString());
        }

        writer.WriteEndObject();
    }

    private static int Compare(VerseRef left, VerseRef right)
    {
        if (left is null)
        {
            throw new ArgumentNullException(nameof(left));
        }

        return left.CompareTo(right ?? throw new ArgumentNullException(nameof(right)));
    }
}

/// <summary>
/// A reference to a range of verses, from a start verse to a later end verse.
/// The range can span chapters, and even books.
/// </summary>
/// <example>
/// <code>
/// VerseRangeRef range = VerseRangeRef.Parse("John 3:16-17");
/// range.Start.DisplayString; // "John 3:16"
/// range.End.DisplayString;   // "John 3:17"
/// </code>
/// </example>
[JsonConverter(typeof(ReferenceJsonConverter<VerseRangeRef>))]
public sealed class VerseRangeRef : Reference, IEquatable<VerseRangeRef>
{
    /// <summary>Creates an ascending range.</summary>
    /// <exception cref="ArgumentException"><paramref name="end"/> does not come after <paramref name="start"/>.</exception>
    public VerseRangeRef(VerseRef start, VerseRef end)
    {
        Start = start ?? throw new ArgumentNullException(nameof(start));
        End = end ?? throw new ArgumentNullException(nameof(end));
        if (start.CompareTo(end) >= 0)
        {
            throw new ArgumentException("end must come after start", nameof(end));
        }
    }

    /// <summary>The first verse in the range, inclusive.</summary>
    public override VerseRef Start { get; }

    /// <summary>The last verse in the range, inclusive.</summary>
    public VerseRef End { get; }

    /// <inheritdoc/>
    public override string DisplayString
    {
        get
        {
            string head = Start.DisplayString;
            if (Start.Book != End.Book)
            {
                return $"{head}-{End.DisplayString}";
            }

            return Start.Chapter == End.Chapter
                ? $"{head}-{End.Label}"
                : $"{head}-{VerseRef.Number(End.Chapter)}:{End.Label}";
        }
    }

    /// <inheritdoc/>
    public override string OsisIdentifier => $"{Start.OsisIdentifier}-{End.OsisIdentifier}";

    /// <inheritdoc/>
    public override string UsfmIdentifier
    {
        get
        {
            if (Start.Book != End.Book)
            {
                return $"{Start.Book.UsfmIdentifier}-{End.Book.UsfmIdentifier} "
                    + $"{VerseRef.Number(Start.Chapter)}:{Start.Label}-{VerseRef.Number(End.Chapter)}:{End.Label}";
            }

            string head = Start.UsfmIdentifier;
            return Start.Chapter == End.Chapter
                ? $"{head}-{End.Label}"
                : $"{head}-{VerseRef.Number(End.Chapter)}:{End.Label}";
        }
    }

    /// <summary>
    /// Parses a range such as <c>John 3:16-17</c>, <c>John 3:16-4:1</c> or
    /// <c>John 21:25-Acts 1:2</c>. Hyphens, en dashes and em dashes are accepted.
    /// </summary>
    /// <exception cref="ReferenceParseException">Parsing failed or the range is not ascending.</exception>
    public static new VerseRangeRef Parse(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.ParseRange(text, language);

    /// <summary>Parses a range, returning <see langword="false"/> for invalid input.</summary>
    public static bool TryParse(string? text, [NotNullWhen(true)] out VerseRangeRef? range) =>
        ReferenceParser.Standard.TryParseRange(text, out range);

    /// <summary>
    /// Parses a range in a given language, returning <see langword="false"/>
    /// for invalid input.
    /// </summary>
    public static bool TryParse(string? text, BibleLanguage? language, [NotNullWhen(true)] out VerseRangeRef? range) =>
        ReferenceParser.Standard.TryParseRange(text, out range, language);

    /// <summary>Parses a range into an explicit success or failure value.</summary>
    public static new ParseResult<VerseRangeRef> ParseDetailed(string text, BibleLanguage? language = null) =>
        ReferenceParser.Standard.ParseRangeDetailed(text, language);

    /// <summary>Restores a range from JSON text written by <see cref="Reference.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VerseRangeRef FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a range from a JSON object written by <see cref="Reference.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VerseRangeRef FromJson(JsonElement json)
    {
        Json.RequireObject(json, "reference");
        VerseRef start = VerseRef.FromJson(Json.ObjectProperty(json, "start"));
        VerseRef end = VerseRef.FromJson(Json.ObjectProperty(json, "end"));
        return Json.Checked(() => new VerseRangeRef(start, end));
    }

    /// <summary>Returns a checked copy with the given endpoints replaced.</summary>
    /// <exception cref="ArgumentException">The new end does not come after the new start.</exception>
    public VerseRangeRef With(VerseRef? start = null, VerseRef? end = null) =>
        new VerseRangeRef(start ?? Start, end ?? End);

    /// <inheritdoc/>
    public bool Equals(VerseRangeRef? other) =>
        other is not null && Start.Equals(other.Start) && End.Equals(other.End);

    /// <inheritdoc/>
    public override bool Equals(Reference? other) => Equals(other as VerseRangeRef);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Combine(Start.GetHashCode(), End.GetHashCode());

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "range");
        writer.WritePropertyName("start");
        Start.WriteJson(writer);
        writer.WritePropertyName("end");
        End.WriteJson(writer);
        writer.WriteEndObject();
    }
}
