using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>Options for a <see cref="ReferenceParser"/>.</summary>
/// <example>
/// <code>
/// var parser = new ReferenceParser(new ReferenceParserOptions
/// {
///     Aliases = { ["favorite"] = BibleBook.John },
///     PreferredLanguages = { BibleLanguage.Portuguese },
/// });
/// </code>
/// </example>
public sealed class ReferenceParserOptions
{
    /// <summary>Language-neutral aliases. They outrank the bundled aliases.</summary>
    public IDictionary<string, BibleBook> Aliases { get; } =
        new Dictionary<string, BibleBook>(StringComparer.Ordinal);

    /// <summary>
    /// Aliases scoped to one language. They are considered only in auto mode
    /// or when that language is selected.
    /// </summary>
    public IDictionary<BibleLanguage, IDictionary<string, BibleBook>> AliasesByLanguage { get; } =
        new Dictionary<BibleLanguage, IDictionary<string, BibleBook>>();

    /// <summary>Languages tried first in auto mode.</summary>
    public IList<BibleLanguage> PreferredLanguages { get; } = new List<BibleLanguage>();

    /// <summary>
    /// What happens when an alias names several books. Defaults to
    /// <see cref="ReferenceAmbiguityPolicy.PreferLanguagePriority"/>.
    /// </summary>
    public ReferenceAmbiguityPolicy AmbiguityPolicy { get; set; } = ReferenceAmbiguityPolicy.PreferLanguagePriority;
}

/// <summary>A configurable, reusable Bible-reference parser.</summary>
/// <remarks>
/// <para>
/// Custom aliases are language-neutral and intentionally outrank bundled
/// aliases. Aliases by language add localized aliases that are considered
/// only in auto mode or when that language is explicitly selected.
/// </para>
/// <para>A parser is immutable after construction and safe to share between threads.</para>
/// </remarks>
/// <example>
/// <code>
/// var parser = new ReferenceParser(new ReferenceParserOptions
/// {
///     Aliases = { ["favorite"] = BibleBook.John },
/// });
/// parser.Parse("favorite 3:16").DisplayString; // "John 3:16"
/// </code>
/// </example>
public sealed class ReferenceParser
{
    private const string S = Text.SpaceClass;
    private const string Any = Text.AnyClass;
    private const string Dash = @"[-\u2013\u2014\u2015]";
    private const string VerseToken = "[0-9]+[a-zA-Z]?";

    private static readonly Regex VersePattern = new Regex(
        $@"^{S}*({Any}+?){S}*([0-9]+){S}*[:.]{S}*({VerseToken}){S}*\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex FlexibleRangePattern = new Regex(
        $@"^{S}*({Any}+?){S}*([0-9]+){S}*[:.]{S}*({VerseToken}){S}*{Dash}{S}*({Any}+?){S}*\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex SameChapterRangeEnd = new Regex(
        $@"^({VerseToken})\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex CrossChapterRangeEnd = new Regex(
        $@"^([0-9]+){S}*[:.]{S}*({VerseToken})\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex CrossBookRangeEnd = new Regex(
        $@"^({Any}+?){S}*([0-9]+){S}*[:.]{S}*({VerseToken})\z",
        RegexOptions.CultureInvariant);

    private static readonly Lazy<ReferenceParser> StandardParser =
        new Lazy<ReferenceParser>(() => new ReferenceParser());

    private readonly List<BibleLanguage> _languagePriority;
    private readonly BookIndex _bookIndex;

    /// <summary>Creates a parser.</summary>
    /// <param name="options">Custom aliases and language preferences, or <see langword="null"/> for the defaults.</param>
    /// <exception cref="ArgumentException">
    /// <see cref="BibleLanguage.Auto"/> is used as an alias language or a
    /// preferred language, or an alias is empty.
    /// </exception>
    public ReferenceParser(ReferenceParserOptions? options = null)
    {
        options ??= new ReferenceParserOptions();
        var aliasEntries = new List<KeyValuePair<string, BibleBook>>();
        var aliases = new Dictionary<string, BibleBook>(StringComparer.Ordinal);
        foreach (KeyValuePair<string, BibleBook> entry in options.Aliases)
        {
            CheckAlias(entry);
            aliasEntries.Add(entry);
            aliases[entry.Key] = entry.Value;
        }

        var localizedEntries = new List<KeyValuePair<BibleLanguage, IReadOnlyDictionary<string, BibleBook>>>();
        var localized = new Dictionary<BibleLanguage, IReadOnlyDictionary<string, BibleBook>>();
        foreach (KeyValuePair<BibleLanguage, IDictionary<string, BibleBook>> table in options.AliasesByLanguage)
        {
            BibleLanguage language = Concrete(table.Key, nameof(options.AliasesByLanguage));
            if (table.Value is null)
            {
                throw new ArgumentException($"The aliases of {language.Code} must not be null.", nameof(options));
            }

            var copy = new Dictionary<string, BibleBook>(StringComparer.Ordinal);
            foreach (KeyValuePair<string, BibleBook> entry in table.Value)
            {
                CheckAlias(entry);
                copy[entry.Key] = entry.Value;
            }

            var frozen = new ReadOnlyDictionary<string, BibleBook>(copy);
            localized[language] = frozen;
            localizedEntries.Add(
                new KeyValuePair<BibleLanguage, IReadOnlyDictionary<string, BibleBook>>(language, frozen));
        }

        var preferred = new List<BibleLanguage>();
        foreach (BibleLanguage input in options.PreferredLanguages)
        {
            BibleLanguage language = Concrete(input, nameof(options.PreferredLanguages));
            if (!preferred.Contains(language))
            {
                preferred.Add(language);
            }
        }

        if (options.AmbiguityPolicy != ReferenceAmbiguityPolicy.PreferLanguagePriority
            && options.AmbiguityPolicy != ReferenceAmbiguityPolicy.Reject)
        {
            throw new ArgumentException($"Unknown ambiguity policy: {options.AmbiguityPolicy}", nameof(options));
        }

        Aliases = new ReadOnlyDictionary<string, BibleBook>(aliases);
        AliasesByLanguage = new ReadOnlyDictionary<BibleLanguage, IReadOnlyDictionary<string, BibleBook>>(localized);
        PreferredLanguages = new ReadOnlyCollection<BibleLanguage>(preferred);
        AmbiguityPolicy = options.AmbiguityPolicy;
        _languagePriority = BuildLanguagePriority(preferred);
        _bookIndex = new BookIndex(aliasEntries, localizedEntries);
    }

    /// <summary>The shared parser used by the static parsing entry points.</summary>
    public static ReferenceParser Standard => StandardParser.Value;

    /// <summary>Language-neutral aliases that override bundled aliases.</summary>
    public IReadOnlyDictionary<string, BibleBook> Aliases { get; }

    /// <summary>Caller-provided aliases scoped to a concrete language.</summary>
    public IReadOnlyDictionary<BibleLanguage, IReadOnlyDictionary<string, BibleBook>> AliasesByLanguage { get; }

    /// <summary>Languages moved ahead of the default auto-detection order.</summary>
    public IReadOnlyList<BibleLanguage> PreferredLanguages { get; }

    /// <summary>The configured collision policy.</summary>
    public ReferenceAmbiguityPolicy AmbiguityPolicy { get; }

    internal int LongestTokenLength => _bookIndex.LongestTokenLength;

    /// <summary>Parses a verse or range.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public Reference Parse(string text, BibleLanguage? language = null) =>
        ParseDetailed(text, language).GetValueOrThrow();

    /// <summary>Parses a verse or range, returning <see langword="false"/> on failure.</summary>
    public bool TryParse(string? text, [NotNullWhen(true)] out Reference? reference, BibleLanguage? language = null)
    {
        reference = text is null ? null : ReferenceCore(text, language).Value;
        return reference is not null;
    }

    /// <summary>Parses a verse or range without throwing.</summary>
    public ParseResult<Reference> ParseDetailed(string text, BibleLanguage? language = null) =>
        ReferenceCore(text ?? throw new ArgumentNullException(nameof(text)), language);

    /// <summary>Parses a single verse.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public VerseRef ParseVerse(string text, BibleLanguage? language = null) =>
        ParseVerseDetailed(text, language).GetValueOrThrow();

    /// <summary>Parses a single verse, returning <see langword="false"/> on failure.</summary>
    public bool TryParseVerse(string? text, [NotNullWhen(true)] out VerseRef? verse, BibleLanguage? language = null)
    {
        verse = text is null ? null : VerseCore(text, language, null).Value;
        return verse is not null;
    }

    /// <summary>Parses a single verse without throwing.</summary>
    public ParseResult<VerseRef> ParseVerseDetailed(string text, BibleLanguage? language = null) =>
        VerseCore(text ?? throw new ArgumentNullException(nameof(text)), language, null);

    /// <summary>Parses a verse range.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public VerseRangeRef ParseRange(string text, BibleLanguage? language = null) =>
        ParseRangeDetailed(text, language).GetValueOrThrow();

    /// <summary>Parses a verse range, returning <see langword="false"/> on failure.</summary>
    public bool TryParseRange(string? text, [NotNullWhen(true)] out VerseRangeRef? range, BibleLanguage? language = null)
    {
        range = text is null ? null : RangeCore(text, language, null, null).Value;
        return range is not null;
    }

    /// <summary>Parses a verse range without throwing.</summary>
    public ParseResult<VerseRangeRef> ParseRangeDetailed(string text, BibleLanguage? language = null) =>
        RangeCore(text ?? throw new ArgumentNullException(nameof(text)), language, null, null);

    /// <summary>
    /// Resolves a book name or abbreviation on its own, such as <c>1 Cor</c>.
    /// </summary>
    /// <returns>
    /// <see langword="false"/> when <paramref name="name"/> matches no book
    /// for the language, is ambiguous under
    /// <see cref="ReferenceAmbiguityPolicy.Reject"/>, or the language is
    /// unsupported.
    /// </returns>
    public bool TryParseBook(string? name, [NotNullWhen(true)] out BibleBook? book, BibleLanguage? language = null)
    {
        book = null;
        if (name is null || ValidateLanguage(language) is not null)
        {
            return false;
        }

        if (ResolveBookToken(name, language, out ReferenceBookTokenMatch? match) is not null)
        {
            return false;
        }

        book = match!.Selected.Book;
        return true;
    }

    internal static ReferenceParseMetadata MetadataFor(string input, IEnumerable<ReferenceBookTokenMatch> matches) =>
        new ReferenceParseMetadata(Text.CollapseWhitespace(Text.Trim(input)), matches);

    internal ReferenceParseException? ValidateLanguage(BibleLanguage? language)
    {
        if (language is null || language == BibleLanguage.Auto)
        {
            return null;
        }

        return language.IsParsingSupported || AliasesByLanguage.ContainsKey(language)
            ? null
            : ParseSupport.Error(
                ReferenceParseErrorCode.UnsupportedLanguage,
                $"unsupported language code: {language.Code}");
    }

    internal ParseResult<Reference> ReferenceCore(string text, BibleLanguage? language)
    {
        string normalized = ReferenceInputNormalizer.Normalize(text);
        ReferenceParseException? empty = ParseSupport.EnsureNotEmpty(normalized);
        if (empty is not null)
        {
            return new ParseResult<Reference>(empty);
        }

        // Hand the normalized text and range match on, so neither is redone.
        Match rangeMatch = FlexibleRangePattern.Match(normalized);
        return rangeMatch.Success
            ? RangeCore(text, language, normalized, rangeMatch).Cast<Reference>()
            : VerseCore(text, language, normalized).Cast<Reference>();
    }

    internal ReferenceParseException? ResolveBookToken(
        string input,
        BibleLanguage? language,
        out ReferenceBookTokenMatch? match)
    {
        match = null;
        List<ReferenceBookCandidate> candidates = _bookIndex.Lookup(input);
        BibleLanguage? explicitLanguage = language is not null && language != BibleLanguage.Auto ? language : null;
        var filtered = new List<ReferenceBookCandidate>(candidates.Count);
        foreach (ReferenceBookCandidate candidate in candidates)
        {
            if (explicitLanguage is null
                || candidate.Language == explicitLanguage
                || (candidate.IsCustom && candidate.Language is null))
            {
                filtered.Add(candidate);
            }
        }

        if (filtered.Count == 0)
        {
            string scope = explicitLanguage is null ? "known books" : $"language {explicitLanguage.Code}";
            return ParseSupport.Error(
                ReferenceParseErrorCode.UnknownBook,
                $"book token \"{input}\" did not match {scope}");
        }

        if (filtered.Count > 1)
        {
            SortByPriority(filtered);
        }

        if (AmbiguityPolicy == ReferenceAmbiguityPolicy.Reject && filtered.Count > 1)
        {
            List<ReferenceBookCandidate> pool = filtered.FindAll(candidate => candidate.IsCustom);
            if (pool.Count == 0)
            {
                pool = filtered;
            }

            bool distinctBooks = pool.Exists(candidate => candidate.Book != pool[0].Book);
            if (distinctBooks)
            {
                var descriptions = new List<string>();
                foreach (ReferenceBookCandidate candidate in pool)
                {
                    string description = $"{candidate.Book.FullName} ({candidate.Language?.Code ?? "custom"})";
                    if (!descriptions.Contains(description))
                    {
                        descriptions.Add(description);
                    }
                }

                return ParseSupport.Error(
                    ReferenceParseErrorCode.AmbiguousBook,
                    $"book token \"{input}\" is ambiguous: {string.Join(", ", descriptions)}");
            }
        }

        ReferenceBookCandidate selected = filtered[0];
        filtered.RemoveAll(candidate => candidate.Equals(selected));
        match = new ReferenceBookTokenMatch(Text.Trim(input), selected, filtered);
        return null;
    }

    private static void CheckAlias(KeyValuePair<string, BibleBook> entry)
    {
        if (entry.Key is null || entry.Value is null)
        {
            throw new ArgumentException("An alias and its book must not be null.");
        }
    }

    private static BibleLanguage Concrete(BibleLanguage? language, string parameter)
    {
        if (language is null)
        {
            throw new ArgumentException($"{parameter} must not contain null.");
        }

        if (language == BibleLanguage.Auto)
        {
            throw new ArgumentException($"{parameter}: Auto is not a concrete language.");
        }

        return language;
    }

    private static List<BibleLanguage> BuildLanguagePriority(IEnumerable<BibleLanguage> preferred)
    {
        var result = new List<BibleLanguage>();
        void Add(BibleLanguage language)
        {
            if (language != BibleLanguage.Auto && !result.Contains(language))
            {
                result.Add(language);
            }
        }

        foreach (BibleLanguage language in preferred)
        {
            Add(language);
        }

        Add(BibleLanguage.English);
        foreach (BibleLanguage language in BookTerms.AutoLanguagePrecedence)
        {
            Add(language);
        }

        foreach (BibleLanguage language in BookTerms.SupportedParsingLanguages)
        {
            Add(language);
        }

        return result;
    }

    private static ParseResult<T> Fail<T>(ReferenceParseException error)
        where T : class => new ParseResult<T>(error);

    private int Rank(ReferenceBookCandidate candidate)
    {
        if (candidate.Language is null)
        {
            return -1;
        }

        int index = _languagePriority.IndexOf(candidate.Language);
        return index < 0 ? _languagePriority.Count : index;
    }

    private int ComparePriority(ReferenceBookCandidate left, ReferenceBookCandidate right)
    {
        int custom = (left.IsCustom ? 0 : 1) - (right.IsCustom ? 0 : 1);
        if (custom != 0)
        {
            return custom;
        }

        int rank = Rank(left) - Rank(right);
        return rank != 0 ? rank : left.Book.Index - right.Book.Index;
    }

    // An insertion sort: stable, and the lists are short.
    private void SortByPriority(List<ReferenceBookCandidate> candidates)
    {
        for (int index = 1; index < candidates.Count; index++)
        {
            ReferenceBookCandidate current = candidates[index];
            int position = index - 1;
            while (position >= 0 && ComparePriority(candidates[position], current) > 0)
            {
                candidates[position + 1] = candidates[position];
                position--;
            }

            candidates[position + 1] = current;
        }
    }

    private ParseResult<VerseRef> VerseCore(string text, BibleLanguage? language, string? normalizedText)
    {
        string normalized = normalizedText ?? ReferenceInputNormalizer.Normalize(text);
        ReferenceParseException? error = ParseSupport.EnsureNotEmpty(normalized) ?? ValidateLanguage(language);
        if (error is not null)
        {
            return Fail<VerseRef>(error);
        }

        Match match = VersePattern.Match(normalized);
        if (!match.Success)
        {
            return Fail<VerseRef>(ParseSupport.Error(
                ReferenceParseErrorCode.PatternMismatch,
                $"reference \"{text}\" does not match expected format"));
        }

        error = ParseSupport.Number(match.Groups[2].Value, "chapter", Reference.MaxChapterNumber, out int chapter);
        if (error is not null)
        {
            return Fail<VerseRef>(error);
        }

        error = ParseSupport.VerseToken(match.Groups[3].Value, "verse", out int verse, out char? subdivision);
        if (error is not null)
        {
            return Fail<VerseRef>(error);
        }

        error = ResolveBookToken(match.Groups[1].Value, language, out ReferenceBookTokenMatch? bookMatch);
        if (error is not null)
        {
            return Fail<VerseRef>(error);
        }

        var value = new VerseRef(bookMatch!.Selected.Book, chapter, verse, subdivision);
        return new ParseResult<VerseRef>(value, MetadataFor(normalized, new[] { bookMatch }));
    }

    private ParseResult<VerseRangeRef> RangeCore(
        string text,
        BibleLanguage? language,
        string? normalizedText,
        Match? normalizedMatch)
    {
        string normalized = normalizedText ?? ReferenceInputNormalizer.Normalize(text);
        ReferenceParseException? error = ParseSupport.EnsureNotEmpty(normalized) ?? ValidateLanguage(language);
        if (error is not null)
        {
            return Fail<VerseRangeRef>(error);
        }

        Match match = normalizedMatch ?? FlexibleRangePattern.Match(normalized);
        if (!match.Success)
        {
            return Fail<VerseRangeRef>(ParseSupport.Error(
                ReferenceParseErrorCode.PatternMismatch,
                $"reference \"{text}\" does not match expected range format"));
        }

        error = ParseSupport.Number(
            match.Groups[2].Value,
            "start chapter",
            Reference.MaxChapterNumber,
            out int startChapter);
        if (error is not null)
        {
            return Fail<VerseRangeRef>(error);
        }

        error = ParseSupport.VerseToken(match.Groups[3].Value, "start verse", out int startVerse, out char? startLetter);
        if (error is not null)
        {
            return Fail<VerseRangeRef>(error);
        }

        error = ResolveBookToken(match.Groups[1].Value, language, out ReferenceBookTokenMatch? startMatch);
        if (error is not null)
        {
            return Fail<VerseRangeRef>(error);
        }

        BibleBook startBook = startMatch!.Selected.Book;
        var matches = new List<ReferenceBookTokenMatch> { startMatch };
        string endExpression = Text.Trim(match.Groups[4].Value);
        BibleBook endBook = startBook;
        int endChapter = startChapter;
        string endVerseToken;
        Match end = SameChapterRangeEnd.Match(endExpression);
        if (end.Success)
        {
            endVerseToken = end.Groups[1].Value;
        }
        else if ((end = CrossChapterRangeEnd.Match(endExpression)).Success)
        {
            error = ParseSupport.Number(end.Groups[1].Value, "end chapter", Reference.MaxChapterNumber, out endChapter);
            if (error is not null)
            {
                return Fail<VerseRangeRef>(error);
            }

            endVerseToken = end.Groups[2].Value;
        }
        else if ((end = CrossBookRangeEnd.Match(endExpression)).Success)
        {
            error = ResolveBookToken(end.Groups[1].Value, language, out ReferenceBookTokenMatch? endMatch);
            if (error is not null)
            {
                return Fail<VerseRangeRef>(error);
            }

            endBook = endMatch!.Selected.Book;
            matches.Add(endMatch);
            error = ParseSupport.Number(end.Groups[2].Value, "end chapter", Reference.MaxChapterNumber, out endChapter);
            if (error is not null)
            {
                return Fail<VerseRangeRef>(error);
            }

            endVerseToken = end.Groups[3].Value;
        }
        else
        {
            return Fail<VerseRangeRef>(ParseSupport.Error(
                ReferenceParseErrorCode.PatternMismatch,
                $"range end \"{endExpression}\" does not match expected format"));
        }

        error = ParseSupport.VerseToken(endVerseToken, "end verse", out int endVerse, out char? endLetter);
        if (error is not null)
        {
            return Fail<VerseRangeRef>(error);
        }

        var startRef = new VerseRef(startBook, startChapter, startVerse, startLetter);
        var endRef = new VerseRef(endBook, endChapter, endVerse, endLetter);
        if (startRef.CompareTo(endRef) >= 0)
        {
            return Fail<VerseRangeRef>(ParseSupport.Error(
                startBook == endBook
                    ? ReferenceParseErrorCode.SameBookRangeNotAscending
                    : ReferenceParseErrorCode.CrossBookRangeNotAscending,
                "end reference must come after start reference"));
        }

        return new ParseResult<VerseRangeRef>(new VerseRangeRef(startRef, endRef), MetadataFor(normalized, matches));
    }
}
