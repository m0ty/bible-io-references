using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace BibleIO.References;

/// <summary>
/// A complete passage expression: a whole book (<see cref="BookPassage"/>),
/// one or more chapters (<see cref="ChapterPassage"/>), a selection of verses
/// (<see cref="VersePassage"/>), or a sequence of those
/// (<see cref="PassageSequence"/>).
/// </summary>
/// <remarks>Passages are immutable values with structural equality.</remarks>
/// <example>
/// <code>
/// Passage passage = Passage.Parse("John 3:16,18-20; Acts 2");
/// if (passage is PassageSequence sequence)
/// {
///     Console.WriteLine(sequence.Passages.Count); // 2
/// }
/// </code>
/// </example>
[JsonConverter(typeof(PassageJsonConverter<Passage>))]
public abstract class Passage : IEquatable<Passage>
{
    private protected Passage()
    {
    }

    /// <summary>A compact, canonical English form of this passage.</summary>
    public abstract string DisplayString { get; }

    /// <summary>
    /// The OSIS form, such as <c>John</c>, <c>John.3</c>, <c>John.3-John.4</c>
    /// or the space-separated identifiers of every verse selection.
    /// </summary>
    public abstract string OsisIdentifier { get; }

    /// <summary>
    /// The USFM form, such as <c>JHN</c>, <c>JHN 3-4</c> or
    /// <c>JHN 3:16,18-20</c>. Sequences are separated by <c>; </c>.
    /// </summary>
    public abstract string UsfmIdentifier { get; }

    /// <summary>Parses a passage expression.</summary>
    /// <param name="text">Text such as <c>John 3</c> or <c>John 3:16,18-20; Acts 2</c>.</param>
    /// <param name="language">
    /// The language of the book names, or <see langword="null"/> to detect it.
    /// </param>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public static Passage Parse(string text, BibleLanguage? language = null) =>
        PassageParser.Standard.Parse(text, language);

    /// <summary>Parses a passage, returning <see langword="false"/> for invalid input.</summary>
    public static bool TryParse(string? text, [NotNullWhen(true)] out Passage? passage) =>
        PassageParser.Standard.TryParse(text, out passage);

    /// <summary>
    /// Parses a passage in a given language, returning <see langword="false"/>
    /// for invalid input.
    /// </summary>
    public static bool TryParse(string? text, BibleLanguage? language, [NotNullWhen(true)] out Passage? passage) =>
        PassageParser.Standard.TryParse(text, out passage, language);

    /// <summary>Parses a passage into an explicit success or failure value.</summary>
    public static ParseResult<Passage> ParseDetailed(string text, BibleLanguage? language = null) =>
        PassageParser.Standard.ParseDetailed(text, language);

    /// <summary>Restores a passage from JSON text written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static Passage FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a passage from a JSON object written by <see cref="ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static Passage FromJson(JsonElement json)
    {
        Json.RequireObject(json, "passage");
        string? type = Json.TypeName(json);
        return type switch
        {
            "book" => BookPassage.FromJson(json),
            "chapter" => ChapterPassage.FromJson(json),
            "verses" => VersePassage.FromJson(json),
            "sequence" => PassageSequence.FromJson(json),
            _ => throw new ReferenceFormatException($"unknown passage type: {type ?? "null"}"),
        };
    }

    /// <summary>Whether two passages are equal, or both <see langword="null"/>.</summary>
    public static bool operator ==(Passage? left, Passage? right) =>
        left is null ? right is null : left.Equals(right);

    /// <summary>Whether two passages differ.</summary>
    public static bool operator !=(Passage? left, Passage? right) => !(left == right);

    /// <summary>Formats this passage with localized long or short book names.</summary>
    /// <param name="language">The output language. Defaults to English.</param>
    /// <param name="bookNameStyle">Whether book names are written in long or short form.</param>
    /// <param name="compactRanges">Whether repeated range components are omitted.</param>
    /// <example>
    /// <code>
    /// Passage.Parse("John 3:16,18").Format(BibleLanguage.Spanish); // "Juan 3:16,18"
    /// </code>
    /// </example>
    public string Format(
        BibleLanguage? language = null,
        ReferenceBookNameStyle bookNameStyle = ReferenceBookNameStyle.Long,
        bool compactRanges = true) =>
        new ReferenceFormatter(language, bookNameStyle, compactRanges).Format(this);

    /// <summary>Converts this passage to its stable JSON form.</summary>
    public string ToJson() => Json.Write(WriteJson);

    /// <inheritdoc/>
    public abstract bool Equals(Passage? other);

    /// <inheritdoc/>
    public sealed override bool Equals(object? obj) => Equals(obj as Passage);

    /// <inheritdoc/>
    public abstract override int GetHashCode();

    /// <summary>Returns <see cref="DisplayString"/>.</summary>
    public sealed override string ToString() => DisplayString;

    internal abstract void WriteJson(Utf8JsonWriter writer);
}

/// <summary>A passage covering an entire Bible book.</summary>
[JsonConverter(typeof(PassageJsonConverter<BookPassage>))]
public sealed class BookPassage : Passage, IEquatable<BookPassage>
{
    /// <summary>Creates a passage covering all of <paramref name="book"/>.</summary>
    public BookPassage(BibleBook book)
    {
        Book = book ?? throw new ArgumentNullException(nameof(book));
    }

    /// <summary>The book.</summary>
    public BibleBook Book { get; }

    /// <inheritdoc/>
    public override string DisplayString => Book.FullName;

    /// <inheritdoc/>
    public override string OsisIdentifier => Book.OsisIdentifier;

    /// <inheritdoc/>
    public override string UsfmIdentifier => Book.UsfmIdentifier;

    /// <summary>Restores a book passage from JSON text written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new BookPassage FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a book passage from a JSON object written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new BookPassage FromJson(JsonElement json)
    {
        Json.RequireObject(json, "passage");
        return new BookPassage(Json.Book(json));
    }

    /// <inheritdoc/>
    public bool Equals(BookPassage? other) => other is not null && Book == other.Book;

    /// <inheritdoc/>
    public override bool Equals(Passage? other) => Equals(other as BookPassage);

    /// <inheritdoc/>
    public override int GetHashCode() => Book.Index;

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "book");
        writer.WriteString("book", Book.Abbreviation);
        writer.WriteEndObject();
    }
}

/// <summary>A passage covering one chapter or an inclusive range of chapters.</summary>
[JsonConverter(typeof(PassageJsonConverter<ChapterPassage>))]
public sealed class ChapterPassage : Passage, IEquatable<ChapterPassage>
{
    /// <summary>Creates a chapter passage.</summary>
    /// <param name="book">The book.</param>
    /// <param name="startChapter">The first chapter.</param>
    /// <param name="endChapter">The last chapter, or <see langword="null"/> for a single chapter.</param>
    /// <exception cref="ArgumentOutOfRangeException">
    /// A chapter is out of range, or <paramref name="endChapter"/> does not
    /// come after <paramref name="startChapter"/>.
    /// </exception>
    public ChapterPassage(BibleBook book, int startChapter, int? endChapter = null)
    {
        Book = book ?? throw new ArgumentNullException(nameof(book));
        if (startChapter < 1 || startChapter > Reference.MaxChapterNumber)
        {
            throw new ArgumentOutOfRangeException(
                nameof(startChapter),
                startChapter,
                $"startChapter must be between 1 and {Reference.MaxChapterNumber}");
        }

        if (endChapter is int end)
        {
            if (end < 1 || end > Reference.MaxChapterNumber)
            {
                throw new ArgumentOutOfRangeException(
                    nameof(endChapter),
                    endChapter,
                    $"endChapter must be between 1 and {Reference.MaxChapterNumber}");
            }

            if (end <= startChapter)
            {
                throw new ArgumentOutOfRangeException(
                    nameof(endChapter),
                    endChapter,
                    "endChapter must come after startChapter");
            }
        }

        StartChapter = startChapter;
        EndChapter = endChapter;
    }

    /// <summary>The book.</summary>
    public BibleBook Book { get; }

    /// <summary>The first chapter.</summary>
    public int StartChapter { get; }

    /// <summary>The last chapter, inclusive, or <see langword="null"/> for a single chapter.</summary>
    public int? EndChapter { get; }

    /// <inheritdoc/>
    public override string DisplayString
    {
        get
        {
            string start = $"{Book.FullName} {VerseRef.Number(StartChapter)}";
            return EndChapter is int end ? $"{start}-{VerseRef.Number(end)}" : start;
        }
    }

    /// <inheritdoc/>
    public override string OsisIdentifier
    {
        get
        {
            string start = $"{Book.OsisIdentifier}.{VerseRef.Number(StartChapter)}";
            return EndChapter is int end ? $"{start}-{Book.OsisIdentifier}.{VerseRef.Number(end)}" : start;
        }
    }

    /// <inheritdoc/>
    public override string UsfmIdentifier
    {
        get
        {
            string start = $"{Book.UsfmIdentifier} {VerseRef.Number(StartChapter)}";
            return EndChapter is int end ? $"{start}-{VerseRef.Number(end)}" : start;
        }
    }

    /// <summary>Restores a chapter passage from JSON text written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new ChapterPassage FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a chapter passage from a JSON object written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new ChapterPassage FromJson(JsonElement json)
    {
        Json.RequireObject(json, "passage");
        int? end = null;
        JsonElement? value = Json.Property(json, "endChapter");
        if (value is JsonElement element && element.ValueKind != JsonValueKind.Null)
        {
            if (element.ValueKind != JsonValueKind.Number || !element.TryGetInt32(out int number))
            {
                throw new ReferenceFormatException("\"endChapter\" must be an integer or null");
            }

            end = number;
        }

        BibleBook book = Json.Book(json);
        int start = Json.Int(json, "startChapter");
        return Json.Checked(() => new ChapterPassage(book, start, end));
    }

    /// <inheritdoc/>
    public bool Equals(ChapterPassage? other) =>
        other is not null && Book == other.Book && StartChapter == other.StartChapter && EndChapter == other.EndChapter;

    /// <inheritdoc/>
    public override bool Equals(Passage? other) => Equals(other as ChapterPassage);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Combine(Book.Index, StartChapter, EndChapter ?? 0);

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "chapter");
        writer.WriteString("book", Book.Abbreviation);
        writer.WriteNumber("startChapter", StartChapter);
        if (EndChapter is int end)
        {
            writer.WriteNumber("endChapter", end);
        }
        else
        {
            writer.WriteNull("endChapter");
        }

        writer.WriteEndObject();
    }
}

/// <summary>One or more verse references belonging to one passage expression.</summary>
[JsonConverter(typeof(PassageJsonConverter<VersePassage>))]
public sealed class VersePassage : Passage, IEquatable<VersePassage>
{
    /// <summary>Creates a verse passage.</summary>
    /// <exception cref="ArgumentException"><paramref name="selections"/> is empty.</exception>
    public VersePassage(IEnumerable<Reference> selections)
    {
        if (selections is null)
        {
            throw new ArgumentNullException(nameof(selections));
        }

        Reference[] copy = selections.ToArray();
        if (copy.Length == 0)
        {
            throw new ArgumentException("selections must contain at least one reference", nameof(selections));
        }

        if (Array.IndexOf(copy, null) >= 0)
        {
            throw new ArgumentException("selections must not contain null", nameof(selections));
        }

        Selections = new ReadOnlyCollection<Reference>(copy);
    }

    /// <summary>Creates a verse passage.</summary>
    /// <exception cref="ArgumentException"><paramref name="selections"/> is empty.</exception>
    public VersePassage(params Reference[] selections)
        : this((IEnumerable<Reference>)selections)
    {
    }

    /// <summary>The verses and ranges, in source order.</summary>
    public IReadOnlyList<Reference> Selections { get; }

    /// <inheritdoc/>
    public override string DisplayString
    {
        get
        {
            Reference first = Selections[0];
            VerseRef anchor = first.Start;
            var output = new StringBuilder(first.DisplayString);
            for (int index = 1; index < Selections.Count; index++)
            {
                output.Append(',').Append(CompactSelection(Selections[index], anchor));
            }

            return output.ToString();
        }
    }

    /// <inheritdoc/>
    public override string OsisIdentifier => string.Join(" ", Selections.Select(selection => selection.OsisIdentifier));

    /// <summary>
    /// The USFM form. Selections in the first selection's book and chapter use
    /// compact comma notation, such as <c>JHN 3:16,18-20</c>; others are
    /// written in full.
    /// </summary>
    public override string UsfmIdentifier
    {
        get
        {
            Reference first = Selections[0];
            VerseRef anchor = first.Start;
            var output = new StringBuilder(first.UsfmIdentifier);
            for (int index = 1; index < Selections.Count; index++)
            {
                output.Append(',').Append(CompactUsfmSelection(Selections[index], anchor));
            }

            return output.ToString();
        }
    }

    /// <summary>Restores a verse passage from JSON text written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VersePassage FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a verse passage from a JSON object written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new VersePassage FromJson(JsonElement json)
    {
        Json.RequireObject(json, "passage");
        JsonElement? values = Json.Property(json, "selections");
        if (values is null || values.Value.ValueKind != JsonValueKind.Array)
        {
            throw new ReferenceFormatException("\"selections\" must be an array");
        }

        var selections = new List<Reference>();
        foreach (JsonElement value in values.Value.EnumerateArray())
        {
            Json.RequireObject(value, "selection");
            selections.Add(Reference.FromJson(value));
        }

        return Json.Checked(() => new VersePassage(selections));
    }

    /// <inheritdoc/>
    public bool Equals(VersePassage? other) => other is not null && Selections.SequenceEqual(other.Selections);

    /// <inheritdoc/>
    public override bool Equals(Passage? other) => Equals(other as VersePassage);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Sequence(Selections);

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "verses");
        writer.WriteStartArray("selections");
        foreach (Reference selection in Selections)
        {
            selection.WriteJson(writer);
        }

        writer.WriteEndArray();
        writer.WriteEndObject();
    }

    private static string CompactSelection(Reference reference, VerseRef anchor)
    {
        VerseRef start = reference.Start;
        if (start.Book != anchor.Book)
        {
            return reference.DisplayString;
        }

        string prefix = start.Chapter == anchor.Chapter
            ? start.Label
            : $"{VerseRef.Number(start.Chapter)}:{start.Label}";
        if (reference is not VerseRangeRef range)
        {
            return prefix;
        }

        VerseRef end = range.End;
        if (end.Book != start.Book)
        {
            return $"{prefix}-{end.DisplayString}";
        }

        return end.Chapter == start.Chapter
            ? $"{prefix}-{end.Label}"
            : $"{prefix}-{VerseRef.Number(end.Chapter)}:{end.Label}";
    }

    private static string CompactUsfmSelection(Reference selection, VerseRef anchor)
    {
        if (selection is VerseRef verse)
        {
            if (verse.Book == anchor.Book && verse.Chapter == anchor.Chapter)
            {
                return verse.Label;
            }
        }
        else if (selection is VerseRangeRef range
            && range.Start.Book == anchor.Book
            && range.End.Book == anchor.Book
            && range.Start.Chapter == anchor.Chapter
            && range.End.Chapter == anchor.Chapter)
        {
            return $"{range.Start.Label}-{range.End.Label}";
        }

        return selection.UsfmIdentifier;
    }
}

/// <summary>A source-ordered sequence of passage expressions.</summary>
[JsonConverter(typeof(PassageJsonConverter<PassageSequence>))]
public sealed class PassageSequence : Passage, IEquatable<PassageSequence>
{
    /// <summary>Creates a sequence.</summary>
    /// <exception cref="ArgumentException"><paramref name="passages"/> is empty.</exception>
    public PassageSequence(IEnumerable<Passage> passages)
    {
        if (passages is null)
        {
            throw new ArgumentNullException(nameof(passages));
        }

        Passage[] copy = passages.ToArray();
        if (copy.Length == 0)
        {
            throw new ArgumentException("passages must contain at least one passage", nameof(passages));
        }

        if (Array.IndexOf(copy, null) >= 0)
        {
            throw new ArgumentException("passages must not contain null", nameof(passages));
        }

        Passages = new ReadOnlyCollection<Passage>(copy);
    }

    /// <summary>Creates a sequence.</summary>
    /// <exception cref="ArgumentException"><paramref name="passages"/> is empty.</exception>
    public PassageSequence(params Passage[] passages)
        : this((IEnumerable<Passage>)passages)
    {
    }

    /// <summary>The passages, in source order.</summary>
    public IReadOnlyList<Passage> Passages { get; }

    /// <inheritdoc/>
    public override string DisplayString => string.Join("; ", Passages.Select(passage => passage.DisplayString));

    /// <inheritdoc/>
    public override string OsisIdentifier => string.Join(" ", Passages.Select(passage => passage.OsisIdentifier));

    /// <inheritdoc/>
    public override string UsfmIdentifier => string.Join("; ", Passages.Select(passage => passage.UsfmIdentifier));

    /// <summary>Restores a sequence from JSON text written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new PassageSequence FromJson(string json) => Json.Read(json, FromJson);

    /// <summary>Restores a sequence from a JSON object written by <see cref="Passage.ToJson"/>.</summary>
    /// <exception cref="ReferenceFormatException">The value does not have that shape.</exception>
    public static new PassageSequence FromJson(JsonElement json)
    {
        Json.RequireObject(json, "passage");
        JsonElement? values = Json.Property(json, "passages");
        if (values is null || values.Value.ValueKind != JsonValueKind.Array)
        {
            throw new ReferenceFormatException("\"passages\" must be an array");
        }

        var passages = new List<Passage>();
        foreach (JsonElement value in values.Value.EnumerateArray())
        {
            Json.RequireObject(value, "passage");
            passages.Add(Passage.FromJson(value));
        }

        return Json.Checked(() => new PassageSequence(passages));
    }

    /// <inheritdoc/>
    public bool Equals(PassageSequence? other) => other is not null && Passages.SequenceEqual(other.Passages);

    /// <inheritdoc/>
    public override bool Equals(Passage? other) => Equals(other as PassageSequence);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Sequence(Passages);

    internal override void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("type", "sequence");
        writer.WriteStartArray("passages");
        foreach (Passage passage in Passages)
        {
            passage.WriteJson(writer);
        }

        writer.WriteEndArray();
        writer.WriteEndObject();
    }
}
