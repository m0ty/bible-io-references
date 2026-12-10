using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Text.Json;

namespace BibleIO.References;

/// <summary>How a <see cref="ReferenceParser"/> resolves an alias that matches several books.</summary>
public enum ReferenceAmbiguityPolicy
{
    /// <summary>Select the first candidate according to custom-alias and language priority.</summary>
    PreferLanguagePriority,

    /// <summary>Fail with <see cref="ReferenceParseErrorCode.AmbiguousBook"/> when distinct books match.</summary>
    Reject,
}

/// <summary>A single possible interpretation of a parsed book token.</summary>
public sealed class ReferenceBookCandidate : IEquatable<ReferenceBookCandidate>
{
    /// <summary>Creates a candidate.</summary>
    public ReferenceBookCandidate(BibleBook book, string alias, BibleLanguage? language, bool isCustom)
    {
        Book = book ?? throw new ArgumentNullException(nameof(book));
        Alias = alias ?? throw new ArgumentNullException(nameof(alias));
        Language = language;
        IsCustom = isCustom;
    }

    /// <summary>The book represented by this candidate.</summary>
    public BibleBook Book { get; }

    /// <summary>The registered alias that produced this candidate.</summary>
    public string Alias { get; }

    /// <summary>The alias language, or <see langword="null"/> for a language-neutral custom alias.</summary>
    public BibleLanguage? Language { get; }

    /// <summary>Whether this candidate came from caller-provided aliases.</summary>
    public bool IsCustom { get; }

    /// <inheritdoc/>
    public bool Equals(ReferenceBookCandidate? other) =>
        other is not null
        && Book == other.Book
        && string.Equals(Alias, other.Alias, StringComparison.Ordinal)
        && Language == other.Language
        && IsCustom == other.IsCustom;

    /// <inheritdoc/>
    public override bool Equals(object? obj) => Equals(obj as ReferenceBookCandidate);

    /// <inheritdoc/>
    public override int GetHashCode() =>
        Hashing.Combine(Book.Index, StringComparer.Ordinal.GetHashCode(Alias), Language?.Index ?? -1, IsCustom ? 1 : 0);

    /// <summary>Returns a JSON object describing this candidate.</summary>
    public string ToJson() => Json.Write(WriteJson);

    internal void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("book", Book.Abbreviation);
        writer.WriteString("alias", Alias);
        if (Language is null)
        {
            writer.WriteNull("language");
        }
        else
        {
            writer.WriteString("language", Language.Code);
        }

        writer.WriteBoolean("custom", IsCustom);
        writer.WriteEndObject();
    }
}

/// <summary>Match information for one explicit book token in the source text.</summary>
public sealed class ReferenceBookTokenMatch : IEquatable<ReferenceBookTokenMatch>
{
    /// <summary>Creates a match.</summary>
    public ReferenceBookTokenMatch(
        string input,
        ReferenceBookCandidate selected,
        IEnumerable<ReferenceBookCandidate>? alternatives = null)
    {
        Input = input ?? throw new ArgumentNullException(nameof(input));
        Selected = selected ?? throw new ArgumentNullException(nameof(selected));
        Alternatives = new ReadOnlyCollection<ReferenceBookCandidate>(
            (alternatives ?? Enumerable.Empty<ReferenceBookCandidate>()).ToArray());
    }

    /// <summary>The syntax-normalized book token, trimmed but otherwise unchanged.</summary>
    public string Input { get; }

    /// <summary>The candidate chosen by the parser.</summary>
    public ReferenceBookCandidate Selected { get; }

    /// <summary>Other candidates that matched the same normalized token.</summary>
    public IReadOnlyList<ReferenceBookCandidate> Alternatives { get; }

    /// <summary>The selected language, or <see langword="null"/> for a language-neutral custom alias.</summary>
    public BibleLanguage? DetectedLanguage => Selected.Language;

    /// <summary>Whether the token could have selected a different book.</summary>
    public bool IsAmbiguous => Alternatives.Any(candidate => candidate.Book != Selected.Book);

    /// <inheritdoc/>
    public bool Equals(ReferenceBookTokenMatch? other) =>
        other is not null
        && string.Equals(Input, other.Input, StringComparison.Ordinal)
        && Selected.Equals(other.Selected)
        && Alternatives.SequenceEqual(other.Alternatives);

    /// <inheritdoc/>
    public override bool Equals(object? obj) => Equals(obj as ReferenceBookTokenMatch);

    /// <inheritdoc/>
    public override int GetHashCode() =>
        Hashing.Combine(StringComparer.Ordinal.GetHashCode(Input), Selected.GetHashCode(), Alternatives.Count);

    /// <summary>Returns a JSON object describing this match.</summary>
    public string ToJson() => Json.Write(WriteJson);

    internal void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("input", Input);
        writer.WritePropertyName("selected");
        Selected.WriteJson(writer);
        writer.WriteStartArray("alternatives");
        foreach (ReferenceBookCandidate candidate in Alternatives)
        {
            candidate.WriteJson(writer);
        }

        writer.WriteEndArray();
        writer.WriteEndObject();
    }
}

/// <summary>Metadata captured while a reference is parsed successfully.</summary>
public sealed class ReferenceParseMetadata : IEquatable<ReferenceParseMetadata>
{
    /// <summary>Creates metadata.</summary>
    public ReferenceParseMetadata(string normalizedInput, IEnumerable<ReferenceBookTokenMatch>? bookMatches = null)
    {
        NormalizedInput = normalizedInput ?? throw new ArgumentNullException(nameof(normalizedInput));
        BookMatches = new ReadOnlyCollection<ReferenceBookTokenMatch>(
            (bookMatches ?? Enumerable.Empty<ReferenceBookTokenMatch>()).ToArray());
    }

    /// <summary>Empty metadata, for results that were not produced by a parser.</summary>
    public static ReferenceParseMetadata Empty { get; } = new ReferenceParseMetadata(string.Empty);

    /// <summary>The Unicode-syntax-normalized, trimmed, whitespace-normalized source.</summary>
    public string NormalizedInput { get; }

    /// <summary>Matches for each explicit book token in source order.</summary>
    public IReadOnlyList<ReferenceBookTokenMatch> BookMatches { get; }

    /// <summary>Every distinct language selected for explicit book tokens, in source order.</summary>
    public IReadOnlyList<BibleLanguage> DetectedLanguages
    {
        get
        {
            var languages = new List<BibleLanguage>();
            foreach (ReferenceBookTokenMatch match in BookMatches)
            {
                BibleLanguage? language = match.DetectedLanguage;
                if (language is not null && !languages.Contains(language))
                {
                    languages.Add(language);
                }
            }

            return languages;
        }
    }

    /// <summary>The one detected language, or <see langword="null"/> for mixed or language-neutral matches.</summary>
    public BibleLanguage? DetectedLanguage
    {
        get
        {
            IReadOnlyList<BibleLanguage> languages = DetectedLanguages;
            return languages.Count == 1 ? languages[0] : null;
        }
    }

    /// <summary>All non-selected book candidates in source order.</summary>
    public IReadOnlyList<ReferenceBookCandidate> AlternateMatches =>
        BookMatches.SelectMany(match => match.Alternatives).ToArray();

    /// <summary>Whether any explicit token matched more than one distinct book.</summary>
    public bool HasAmbiguity => BookMatches.Any(match => match.IsAmbiguous);

    /// <inheritdoc/>
    public bool Equals(ReferenceParseMetadata? other) =>
        other is not null
        && string.Equals(NormalizedInput, other.NormalizedInput, StringComparison.Ordinal)
        && BookMatches.SequenceEqual(other.BookMatches);

    /// <inheritdoc/>
    public override bool Equals(object? obj) => Equals(obj as ReferenceParseMetadata);

    /// <inheritdoc/>
    public override int GetHashCode() =>
        Hashing.Combine(StringComparer.Ordinal.GetHashCode(NormalizedInput), BookMatches.Count);

    /// <summary>Returns a JSON object describing this metadata.</summary>
    public string ToJson() => Json.Write(WriteJson);

    internal void WriteJson(Utf8JsonWriter writer)
    {
        writer.WriteStartObject();
        writer.WriteString("normalizedInput", NormalizedInput);
        BibleLanguage? detected = DetectedLanguage;
        if (detected is null)
        {
            writer.WriteNull("detectedLanguage");
        }
        else
        {
            writer.WriteString("detectedLanguage", detected.Code);
        }

        writer.WriteStartArray("detectedLanguages");
        foreach (BibleLanguage language in DetectedLanguages)
        {
            writer.WriteStringValue(language.Code);
        }

        writer.WriteEndArray();
        writer.WriteStartArray("bookMatches");
        foreach (ReferenceBookTokenMatch match in BookMatches)
        {
            match.WriteJson(writer);
        }

        writer.WriteEndArray();
        writer.WriteEndObject();
    }
}

/// <summary>
/// The result of a non-throwing parse: either a value with its metadata, or
/// the error that explains the failure.
/// </summary>
/// <example>
/// <code>
/// ParseResult&lt;Reference&gt; result = Reference.ParseDetailed(input);
/// if (result.IsSuccess)
/// {
///     Show(result.Value);
/// }
/// else
/// {
///     Report(result.Error.CodeName);
/// }
/// </code>
/// </example>
/// <typeparam name="T">The kind of value parsed.</typeparam>
public sealed class ParseResult<T>
    where T : class
{
    internal ParseResult(T value, ReferenceParseMetadata metadata)
    {
        Value = value;
        Metadata = metadata;
    }

    internal ParseResult(ReferenceParseException error)
    {
        Error = error;
    }

    /// <summary>Whether parsing succeeded.</summary>
    [MemberNotNullWhen(true, nameof(Value), nameof(Metadata))]
    [MemberNotNullWhen(false, nameof(Error))]
    public bool IsSuccess => Value is not null;

    /// <summary>The parsed value, or <see langword="null"/> after a failure.</summary>
    public T? Value { get; }

    /// <summary>
    /// Information about normalization, language detection, and book matching,
    /// or <see langword="null"/> after a failure.
    /// </summary>
    public ReferenceParseMetadata? Metadata { get; }

    /// <summary>Why parsing failed, or <see langword="null"/> after a success.</summary>
    public ReferenceParseException? Error { get; }

    /// <summary>Returns the value, or throws the parse error.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public T GetValueOrThrow() => Value ?? throw Error!;

    internal ParseResult<TBase> Cast<TBase>()
        where TBase : class =>
        IsSuccess ? new ParseResult<TBase>((TBase)(object)Value, Metadata) : new ParseResult<TBase>(Error);
}
