using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>
/// A reusable parser for whole books, chapters, verse lists and
/// semicolon-separated sequences of those.
/// </summary>
/// <remarks>A parser is immutable after construction and safe to share between threads.</remarks>
/// <example>
/// <code>
/// new PassageParser().Parse("John 3:16,18-20; Acts 2").DisplayString;
/// // "John 3:16,18-20; Acts 2"
/// </code>
/// </example>
public sealed class PassageParser
{
    private const string S = Text.SpaceClass;
    private const string Any = Text.AnyClass;
    private const string Dash = @"[-\u2013\u2014\u2015]";
    private const string VerseToken = "[0-9]+[a-zA-Z]?";

    private static readonly Regex ChapterPattern = new Regex(@"^([0-9]+)\z", RegexOptions.CultureInvariant);

    private static readonly Regex ChapterRangePattern = new Regex(
        $@"^([0-9]+){S}*{Dash}{S}*([0-9]+)\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex VerseListPattern = new Regex(
        $@"^([0-9]+){S}*[:.]{S}*({Any}+)\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex VerseSelectionPattern = new Regex(
        $@"^(?:([0-9]+){S}*[:.]{S}*)?({VerseToken})(?:{S}*{Dash}{S}*(?:([0-9]+){S}*[:.]{S}*)?({VerseToken}))?\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex BareVersePattern = new Regex(
        $@"^{VerseToken}(?:{S}*{Dash}{S}*{VerseToken})?\z",
        RegexOptions.CultureInvariant);

    private static readonly Lazy<PassageParser> StandardParser = new Lazy<PassageParser>(() => new PassageParser());

    private readonly HashSet<BibleBook> _singleChapterBooks;

    /// <summary>Creates a passage parser.</summary>
    /// <param name="referenceParser">
    /// Resolves book names. Defaults to <see cref="ReferenceParser.Standard"/>.
    /// </param>
    /// <param name="singleChapterBooks">
    /// Books in which a lone number is a verse of chapter 1. Defaults to
    /// <see cref="DefaultSingleChapterBooks"/>.
    /// </param>
    public PassageParser(ReferenceParser? referenceParser = null, IEnumerable<BibleBook>? singleChapterBooks = null)
    {
        ReferenceParser = referenceParser ?? ReferenceParser.Standard;
        _singleChapterBooks = new HashSet<BibleBook>(singleChapterBooks ?? DefaultSingleChapterBooks);
        if (_singleChapterBooks.Contains(null!))
        {
            throw new ArgumentException("Books must not be null.", nameof(singleChapterBooks));
        }

        SingleChapterBooks = new ReadOnlyCollection<BibleBook>(
            _singleChapterBooks.OrderBy(book => book.Index).ToArray());
    }

    /// <summary>The shared parser used by the static parsing entry points.</summary>
    public static PassageParser Standard => StandardParser.Value;

    /// <summary>
    /// The books whose bare numbers are verses unless configured otherwise:
    /// Obadiah, Philemon, 2 John, 3 John and Jude.
    /// </summary>
    public static IReadOnlyList<BibleBook> DefaultSingleChapterBooks { get; } =
        new ReadOnlyCollection<BibleBook>(new[]
        {
            BibleBook.Obadiah,
            BibleBook.Philemon,
            BibleBook.SecondJohn,
            BibleBook.ThirdJohn,
            BibleBook.Jude,
        });

    /// <summary>The parser used for localized and caller-supplied book aliases.</summary>
    public ReferenceParser ReferenceParser { get; }

    /// <summary>
    /// Books for which a bare number is interpreted as a verse in chapter one,
    /// in canonical order.
    /// </summary>
    public IReadOnlyList<BibleBook> SingleChapterBooks { get; }

    /// <summary>Parses a passage expression.</summary>
    /// <exception cref="ReferenceParseException">Parsing failed.</exception>
    public Passage Parse(string text, BibleLanguage? language = null) =>
        ParseDetailed(text, language).GetValueOrThrow();

    /// <summary>Parses a passage expression, returning <see langword="false"/> on failure.</summary>
    public bool TryParse(string? text, [NotNullWhen(true)] out Passage? passage, BibleLanguage? language = null)
    {
        passage = text is null ? null : Core(text, language).Value;
        return passage is not null;
    }

    /// <summary>Parses a passage expression without throwing and keeps the failure or metadata.</summary>
    public ParseResult<Passage> ParseDetailed(string text, BibleLanguage? language = null) =>
        Core(text ?? throw new ArgumentNullException(nameof(text)), language);

    private static ReferenceParseException Mismatch(string details) =>
        ParseSupport.Error(ReferenceParseErrorCode.PatternMismatch, details);

    private static ReferenceParseException? ParseVerseList(
        BibleBook book,
        string body,
        out Passage? value)
    {
        value = null;
        Match bodyMatch = VerseListPattern.Match(body);
        if (!bodyMatch.Success)
        {
            return Mismatch($"verse list \"{body}\" does not match expected format");
        }

        ReferenceParseException? error = ParseSupport.Number(
            bodyMatch.Groups[1].Value,
            "chapter",
            Reference.MaxChapterNumber,
            out int chapter);
        if (error is not null)
        {
            return error;
        }

        string[] tokens = bodyMatch.Groups[2].Value.Split(',');
        for (int index = 0; index < tokens.Length; index++)
        {
            tokens[index] = Text.Trim(tokens[index]);
            if (tokens[index].Length == 0)
            {
                return Mismatch("verse list contains an empty selection");
            }
        }

        var selections = new List<Reference>(tokens.Length);
        foreach (string token in tokens)
        {
            error = ParseVerseSelection(token, book, chapter, out Reference? selection);
            if (error is not null)
            {
                return error;
            }

            selections.Add(selection!);
        }

        value = new VersePassage(selections);
        return null;
    }

    private static ReferenceParseException? ParseVerseSelection(
        string input,
        BibleBook book,
        int defaultChapter,
        out Reference? value)
    {
        value = null;
        Match match = VerseSelectionPattern.Match(input);
        if (!match.Success)
        {
            return Mismatch($"verse selection \"{input}\" does not match expected format");
        }

        ReferenceParseException? error;
        int startChapter = defaultChapter;
        if (match.Groups[1].Success)
        {
            error = ParseSupport.Number(
                match.Groups[1].Value,
                "start chapter",
                Reference.MaxChapterNumber,
                out startChapter);
            if (error is not null)
            {
                return error;
            }
        }

        error = ParseSupport.VerseToken(match.Groups[2].Value, "start verse", out int startVerse, out char? startLetter);
        if (error is not null)
        {
            return error;
        }

        var start = new VerseRef(book, startChapter, startVerse, startLetter);
        if (!match.Groups[4].Success)
        {
            value = start;
            return null;
        }

        int endChapter = startChapter;
        if (match.Groups[3].Success)
        {
            error = ParseSupport.Number(
                match.Groups[3].Value,
                "end chapter",
                Reference.MaxChapterNumber,
                out endChapter);
            if (error is not null)
            {
                return error;
            }
        }

        error = ParseSupport.VerseToken(match.Groups[4].Value, "end verse", out int endVerse, out char? endLetter);
        if (error is not null)
        {
            return error;
        }

        var end = new VerseRef(book, endChapter, endVerse, endLetter);
        if (start.CompareTo(end) >= 0)
        {
            return ParseSupport.Error(
                ReferenceParseErrorCode.SameBookRangeNotAscending,
                "end reference must come after start reference");
        }

        value = new VerseRangeRef(start, end);
        return null;
    }

    private ParseResult<Passage> Core(string text, BibleLanguage? language)
    {
        ReferenceParser parser = ReferenceParser;
        string normalized = ReferenceInputNormalizer.NormalizeForParsing(text);
        ReferenceParseException? error = ParseSupport.EnsureNotEmpty(normalized) ?? parser.ValidateLanguage(language);
        if (error is not null)
        {
            return new ParseResult<Passage>(error);
        }

        string[] segments = normalized.Split(';');
        for (int index = 0; index < segments.Length; index++)
        {
            segments[index] = Text.Trim(segments[index]);
            if (segments[index].Length == 0)
            {
                return new ParseResult<Passage>(Mismatch("passage sequence contains an empty expression"));
            }
        }

        var passages = new List<Passage>(segments.Length);
        var matches = new List<ReferenceBookTokenMatch>(segments.Length);
        foreach (string segment in segments)
        {
            error = ParseSegment(segment, language, matches, out Passage? passage);
            if (error is not null)
            {
                return new ParseResult<Passage>(error);
            }

            passages.Add(passage!);
        }

        return new ParseResult<Passage>(
            passages.Count == 1 ? passages[0] : new PassageSequence(passages),
            ReferenceParser.MetadataFor(normalized, matches));
    }

    private ReferenceParseException? ParseSegment(
        string input,
        BibleLanguage? language,
        List<ReferenceBookTokenMatch> matches,
        out Passage? value)
    {
        value = null;
        ReferenceParser parser = ReferenceParser;
        ReferenceParseException? error = parser.ResolveBookToken(input, language, out ReferenceBookTokenMatch? wholeBook);
        if (error is null)
        {
            value = new BookPassage(wholeBook!.Selected.Book);
            matches.Add(wholeBook);
            return null;
        }

        if (error.Code != ReferenceParseErrorCode.UnknownBook)
        {
            return error;
        }

        error = SplitBookAndBody(input, language, out string? bookToken, out string? body, out ReferenceBookTokenMatch? match);
        if (error is not null)
        {
            return error;
        }

        BibleBook book = match!.Selected.Book;
        bool isSingleChapterBook = _singleChapterBooks.Contains(book);
        int maximum = isSingleChapterBook ? Reference.MaxVerseNumber : Reference.MaxChapterNumber;
        string component = isSingleChapterBook ? "verse" : "chapter";

        Match chapter = ChapterPattern.Match(body!);
        if (chapter.Success)
        {
            error = ParseSupport.Number(chapter.Groups[1].Value, component, maximum, out int number);
            if (error is not null)
            {
                return error;
            }

            value = isSingleChapterBook
                ? new VersePassage(new VerseRef(book, 1, number))
                : new ChapterPassage(book, number);
            matches.Add(match);
            return null;
        }

        Match chapterRange = ChapterRangePattern.Match(body!);
        if (chapterRange.Success)
        {
            error = ParseSupport.Number(chapterRange.Groups[1].Value, $"start {component}", maximum, out int start);
            if (error is not null)
            {
                return error;
            }

            error = ParseSupport.Number(chapterRange.Groups[2].Value, $"end {component}", maximum, out int end);
            if (error is not null)
            {
                return error;
            }

            if (end <= start)
            {
                return ParseSupport.Error(
                    ReferenceParseErrorCode.SameBookRangeNotAscending,
                    $"end {component} must come after start {component}");
            }

            value = isSingleChapterBook
                ? new VersePassage(new VerseRangeRef(new VerseRef(book, 1, start), new VerseRef(book, 1, end)))
                : new ChapterPassage(book, start, end);
            matches.Add(match);
            return null;
        }

        if (isSingleChapterBook && BareVersePattern.IsMatch(body!))
        {
            error = ParseVerseSelection(body!, book, 1, out Reference? selection);
            if (error is not null)
            {
                return error;
            }

            value = new VersePassage(selection!);
            matches.Add(match);
            return null;
        }

        if (body!.IndexOf(',') >= 0)
        {
            error = ParseVerseList(book, body, out value);
            if (error is null)
            {
                matches.Add(match);
            }

            return error;
        }

        ParseResult<Reference> parsed = parser.ReferenceCore($"{bookToken} {body}", language);
        if (!parsed.IsSuccess)
        {
            return parsed.Error;
        }

        value = new VersePassage(parsed.Value);
        matches.AddRange(parsed.Metadata.BookMatches);
        return null;
    }

    private ReferenceParseException? SplitBookAndBody(
        string input,
        BibleLanguage? language,
        out string? bookToken,
        out string? body,
        out ReferenceBookTokenMatch? match)
    {
        bookToken = null;
        body = null;
        match = null;
        ReferenceParser parser = ReferenceParser;
        ReferenceParseException? lastUnknownBook = null;

        // A book token ends before a whole number: splitting `Ps 23` into
        // `Ps 2` and `3` would read a chapter digit as part of the book name.
        var digitStarts = new List<int>();
        for (int index = 1; index < input.Length; index++)
        {
            if (Text.IsAsciiDigit(input[index]) && !Text.IsAsciiDigit(input[index - 1]))
            {
                digitStarts.Add(index);
            }
        }

        // A book token never contains reference-list punctuation, so a split to
        // the right of the first colon or comma cannot succeed. Only the leftmost
        // split that is ruled out is still resolved, and only to report the same
        // error as before.
        int firstDelimiter = input.IndexOfAny(new[] { ':', ',' });

        // Nor is it longer than every known alias, which keeps long runs of
        // numbers from resolving one ever-longer prefix per number.
        int longestToken = parser.LongestTokenLength;
        int leftmostRuledOut = -1;

        int viable = digitStarts.Count;
        int significant = 0;
        int scanned = 0;
        for (int index = 0; index < digitStarts.Count; index++)
        {
            int position = digitStarts[index];
            significant += BookIndex.SignificantLength(input, scanned, position);
            scanned = position;
            if ((firstDelimiter >= 0 && position > firstDelimiter) || significant > longestToken)
            {
                viable = index;
                leftmostRuledOut = position;
                break;
            }
        }

        // Returns true when the split succeeded, and a fatal error through `fatal`.
        bool TrySplit(
            int position,
            out string? token,
            out string? rest,
            out ReferenceBookTokenMatch? found,
            out ReferenceParseException? fatal)
        {
            found = null;
            fatal = null;
            token = Text.Trim(input.Substring(0, position));
            rest = Text.Trim(input.Substring(position));
            if (token.Length == 0 || rest.Length == 0 || !Text.IsAsciiDigit(rest[0]))
            {
                return false;
            }

            ReferenceParseException? error = parser.ResolveBookToken(token, language, out found);
            if (error is null)
            {
                return true;
            }

            if (error.Code == ReferenceParseErrorCode.UnknownBook)
            {
                lastUnknownBook = error;
            }
            else
            {
                fatal = error;
            }

            return false;
        }

        ReferenceParseException? failure;
        for (int index = viable - 1; index >= 0; index--)
        {
            if (TrySplit(digitStarts[index], out bookToken, out body, out match, out failure))
            {
                return null;
            }

            if (failure is not null)
            {
                return failure;
            }
        }

        if (lastUnknownBook is null && leftmostRuledOut >= 0)
        {
            if (TrySplit(leftmostRuledOut, out bookToken, out body, out match, out failure))
            {
                return null;
            }

            if (failure is not null)
            {
                return failure;
            }
        }

        if (lastUnknownBook is null && input.Length > 0 && Text.IsAsciiDigit(input[0]))
        {
            // Input that opens with a number has no book token at all. Keep
            // reporting its first digit as the unknown book.
            if (TrySplit(1, out bookToken, out body, out match, out failure))
            {
                return null;
            }

            if (failure is not null)
            {
                return failure;
            }
        }

        return lastUnknownBook ?? Mismatch($"passage \"{input}\" does not match expected format");
    }
}
