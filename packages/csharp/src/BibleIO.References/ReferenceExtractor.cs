using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>A successfully parsed passage and its exact location in a source string.</summary>
public sealed class PassageMatch : IEquatable<PassageMatch>
{
    /// <summary>Creates a match. <see cref="ReferenceExtractor"/> builds these; tests may too.</summary>
    public PassageMatch(Passage passage, int start, int end, string sourceText, ReferenceParseMetadata metadata)
    {
        Passage = passage ?? throw new ArgumentNullException(nameof(passage));
        Start = start;
        End = end;
        SourceText = sourceText ?? throw new ArgumentNullException(nameof(sourceText));
        Metadata = metadata ?? throw new ArgumentNullException(nameof(metadata));
    }

    /// <summary>The parsed passage.</summary>
    public Passage Passage { get; }

    /// <summary>Inclusive UTF-16 offset in the original source string.</summary>
    public int Start { get; }

    /// <summary>Exclusive UTF-16 offset in the original source string.</summary>
    public int End { get; }

    /// <summary>Number of UTF-16 code units covered by the match.</summary>
    public int Length => End - Start;

    /// <summary>The exact substring at <c>[Start, End)</c> in the original source.</summary>
    public string SourceText { get; }

    /// <summary>Metadata produced by the passage parser.</summary>
    public ReferenceParseMetadata Metadata { get; }

    /// <inheritdoc/>
    public bool Equals(PassageMatch? other) =>
        other is not null
        && Passage.Equals(other.Passage)
        && Start == other.Start
        && End == other.End
        && string.Equals(SourceText, other.SourceText, StringComparison.Ordinal)
        && Metadata.Equals(other.Metadata);

    /// <inheritdoc/>
    public override bool Equals(object? obj) => Equals(obj as PassageMatch);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Combine(Passage.GetHashCode(), Start, End);

    /// <summary>Returns <see cref="SourceText"/> with its offsets.</summary>
    public override string ToString() => $"{SourceText} [{Start}, {End})";
}

/// <summary>Finds parseable Bible passages embedded in arbitrary prose.</summary>
/// <remarks>
/// <para>
/// Extraction is parser-driven rather than tied to one language's book-name
/// regular expression. Matches are returned from left to right, never
/// overlap, and prefer the longest parse that begins at a given source offset.
/// </para>
/// <para>An extractor is immutable after construction and safe to share between threads.</para>
/// </remarks>
/// <example>
/// <code>
/// var matches = new ReferenceExtractor().Extract("Study John 3:16 and Acts 2:1-4 today.");
/// // matches[0].SourceText == "John 3:16", matches[1].SourceText == "Acts 2:1-4"
/// </code>
/// </example>
public sealed class ReferenceExtractor
{
    /// <summary>The largest accepted look-behind or look-ahead bound.</summary>
    public const int MaxLookAround = 4096;

    private static readonly Regex CrossBookContinuation = new Regex(
        $@"^{Text.SpaceClass}*-{Text.SpaceClass}*({Text.AnyClass}+?){Text.SpaceClass}*[0-9]+{Text.SpaceClass}*[:.]{Text.SpaceClass}*[0-9]",
        RegexOptions.CultureInvariant);

    private static readonly HashSet<string> CommonAutoLanguageWords =
        new HashSet<string>(StringComparer.Ordinal) { "am", "at", "is", "so" };

    /// <summary>Creates an extractor.</summary>
    /// <param name="parser">Validates every candidate span. Defaults to a standard <see cref="PassageParser"/>.</param>
    /// <param name="includeBareBooks">Whether whole-book passages without a chapter or verse are included.</param>
    /// <param name="maxLookBehind">How far, in UTF-16 code units, a passage may extend before its first number.</param>
    /// <param name="maxLookAhead">How far, in UTF-16 code units, a passage may extend after its first number.</param>
    /// <exception cref="ArgumentOutOfRangeException">
    /// A look-around bound is not between 1 and <see cref="MaxLookAround"/>.
    /// </exception>
    public ReferenceExtractor(
        PassageParser? parser = null,
        bool includeBareBooks = false,
        int maxLookBehind = 96,
        int maxLookAhead = 256)
    {
        if (maxLookBehind < 1 || maxLookBehind > MaxLookAround)
        {
            throw new ArgumentOutOfRangeException(
                nameof(maxLookBehind),
                maxLookBehind,
                $"maxLookBehind must be between 1 and {MaxLookAround}");
        }

        if (maxLookAhead < 1 || maxLookAhead > MaxLookAround)
        {
            throw new ArgumentOutOfRangeException(
                nameof(maxLookAhead),
                maxLookAhead,
                $"maxLookAhead must be between 1 and {MaxLookAround}");
        }

        Parser = parser ?? PassageParser.Standard;
        IncludeBareBooks = includeBareBooks;
        MaxLookBehind = maxLookBehind;
        MaxLookAhead = maxLookAhead;
    }

    /// <summary>Parser used to validate every candidate span.</summary>
    public PassageParser Parser { get; }

    /// <summary>Whether whole-book passages without chapter or verse syntax are included.</summary>
    public bool IncludeBareBooks { get; }

    /// <summary>Maximum number of UTF-16 code units searched before a numeric anchor.</summary>
    public int MaxLookBehind { get; }

    /// <summary>Maximum number of UTF-16 code units searched after a numeric anchor.</summary>
    public int MaxLookAhead { get; }

    /// <summary>Finds deterministic, non-overlapping passages in <paramref name="source"/>.</summary>
    /// <param name="source">The text to search.</param>
    /// <param name="language">
    /// The language of the book names, or <see langword="null"/> to detect it.
    /// </param>
    public IReadOnlyList<PassageMatch> Extract(string source, BibleLanguage? language = null)
    {
        if (source is null)
        {
            throw new ArgumentNullException(nameof(source));
        }

        if (source.Length == 0)
        {
            return Array.Empty<PassageMatch>();
        }

        ReferenceInputNormalization normalization = ReferenceInputNormalizer.NormalizeDetailed(source);
        // Line breaks and tabs act as plain spaces, as they do in the parsers.
        string searchText = ReferenceInputNormalizer.LineWhitespaceToSpace(normalization.NormalizedText);
        var candidates = new Dictionary<long, PassageMatch>();
        var search = new Search(Parser, language);
        List<Anchor> anchors = NumericAnchors(searchText);
        HashSet<int> candidateStarts = NumericCandidateStarts(searchText, anchors, search);
        foreach (Anchor anchor in anchors)
        {
            SearchWindow(
                searchText,
                normalization,
                Math.Max(anchor.Start - MaxLookBehind, 0),
                anchor.Start,
                anchor.End,
                Math.Min(anchor.End + MaxLookAhead, searchText.Length),
                search,
                candidateStarts,
                candidates);
        }

        if (IncludeBareBooks)
        {
            var starts = new HashSet<int>(candidateStarts);
            starts.UnionWith(BareCandidateStarts(searchText, search));
            SearchBarePassages(searchText, normalization, search, starts, candidates);
        }

        var ordered = new List<PassageMatch>(candidates.Values);
        ordered.Sort((left, right) =>
            left.Start != right.Start ? left.Start.CompareTo(right.Start) : right.End.CompareTo(left.End));
        var selected = new List<PassageMatch>();
        int consumedThrough = 0;
        foreach (PassageMatch candidate in ordered)
        {
            if (candidate.Start < consumedThrough)
            {
                continue;
            }

            selected.Add(candidate);
            consumedThrough = candidate.End;
        }

        return selected.AsReadOnly();
    }

    /// <summary>Replaces matches in one pass without scanning replacement text again.</summary>
    /// <param name="source">The text to search.</param>
    /// <param name="replacement">Returns the text that replaces a match.</param>
    /// <param name="language">
    /// The language of the book names, or <see langword="null"/> to detect it.
    /// </param>
    public string ReplaceMatches(string source, Func<PassageMatch, string> replacement, BibleLanguage? language = null)
    {
        if (replacement is null)
        {
            throw new ArgumentNullException(nameof(replacement));
        }

        IReadOnlyList<PassageMatch> matches = Extract(source, language);
        if (matches.Count == 0)
        {
            return source;
        }

        var output = new StringBuilder(source.Length + (matches.Count * 16));
        int copiedThrough = 0;
        foreach (PassageMatch match in matches)
        {
            output.Append(source, copiedThrough, match.Start - copiedThrough);
            output.Append(replacement(match));
            copiedThrough = match.End;
        }

        return output.Append(source, copiedThrough, source.Length - copiedThrough).ToString();
    }

    /// <summary>Replaces matches with Markdown links.</summary>
    /// <param name="source">The text to search.</param>
    /// <param name="uriBuilder">Returns the link destination for a match.</param>
    /// <param name="labelBuilder">Returns the link text for a match. Defaults to the matched source text.</param>
    /// <param name="language">
    /// The language of the book names, or <see langword="null"/> to detect it.
    /// </param>
    /// <example>
    /// <code>
    /// extractor.LinkifyMarkdown(
    ///     "See John 3:16.",
    ///     match => $"https://example.org/{match.Passage.OsisIdentifier}");
    /// // "See [John 3:16](https://example.org/John.3.16)."
    /// </code>
    /// </example>
    public string LinkifyMarkdown(
        string source,
        Func<PassageMatch, string> uriBuilder,
        Func<PassageMatch, string>? labelBuilder = null,
        BibleLanguage? language = null)
    {
        if (uriBuilder is null)
        {
            throw new ArgumentNullException(nameof(uriBuilder));
        }

        return ReplaceMatches(
            source,
            match =>
            {
                string label = (labelBuilder?.Invoke(match) ?? match.SourceText)
                    .Replace("\\", "\\\\")
                    .Replace("[", "\\[")
                    .Replace("]", "\\]");
                string destination = uriBuilder(match).Replace("(", "%28").Replace(")", "%29");
                return $"[{label}]({destination})";
            },
            language);
    }

    private static List<Anchor> NumericAnchors(string source)
    {
        var anchors = new List<Anchor>();
        int index = 0;
        while (index < source.Length)
        {
            if (!IsReferenceDigit(source[index]))
            {
                index++;
                continue;
            }

            int start = index;
            do
            {
                index++;
            }
            while (index < source.Length && IsReferenceDigit(source[index]));
            anchors.Add(new Anchor(start, index));
        }

        return anchors;
    }

    private static bool ContainsReferenceNumber(string value)
    {
        foreach (char unit in value)
        {
            if (IsReferenceDigit(unit))
            {
                return true;
            }
        }

        return false;
    }

    private static bool ContainsBareBook(Passage passage)
    {
        if (passage is BookPassage)
        {
            return true;
        }

        if (passage is PassageSequence sequence)
        {
            foreach (Passage item in sequence.Passages)
            {
                if (ContainsBareBook(item))
                {
                    return true;
                }
            }
        }

        return false;
    }

    private static bool IsReferenceDigit(char unit) =>
        (unit >= '0' && unit <= '9')
        || (unit >= 0x0660 && unit <= 0x0669)
        || (unit >= 0x06f0 && unit <= 0x06f9)
        || (unit >= 0xff10 && unit <= 0xff19);

    private static bool CanStartAt(string source, int index)
    {
        if (index < 0 || index >= source.Length)
        {
            return false;
        }

        char current = source[index];
        if (SplitsSurrogatePair(source, index) || IsEdgeDelimiter(current))
        {
            return false;
        }

        return index == 0 || !FormsWordContinuation(source, index);
    }

    private static bool CanEndAt(string source, int index)
    {
        if (index <= 0 || index > source.Length)
        {
            return false;
        }

        if (index < source.Length && SplitsSurrogatePair(source, index))
        {
            return false;
        }

        return !IsEdgeDelimiter(source[index - 1]);
    }

    private static bool CanNumericEndAt(string source, int index)
    {
        if (!CanEndAt(source, index))
        {
            return false;
        }

        char last = source[index - 1];
        return IsReferenceDigit(last)
            || (index >= 2 && Text.IsAsciiLetter(last) && IsReferenceDigit(source[index - 2]));
    }

    // Keep a malformed verse or range endpoint from being extracted as a shorter
    // chapter or verse reference, for example "John 1" from "John 1:5abc".
    private static bool HasNumericContinuation(string source, int index, bool allowSpacedPeriod)
    {
        int next = index;
        while (next < source.Length && source[next] <= ' ')
        {
            next++;
        }

        if (next == source.Length)
        {
            return false;
        }

        char separator = source[next];
        if (separator != ':' && separator != '.' && separator != '-')
        {
            return false;
        }

        next++;

        // A period followed by whitespace can end a sentence before another number.
        if (separator == '.' && !allowSpacedPeriod && next < source.Length && source[next] <= ' ')
        {
            return false;
        }

        while (next < source.Length && source[next] <= ' ')
        {
            next++;
        }

        return next < source.Length && IsReferenceDigit(source[next]);
    }

    private static ReferenceInputSpan TrimBidiControls(string source, ReferenceInputSpan span)
    {
        int start = span.Start;
        int end = span.End;
        while (start < end && ReferenceInputNormalizer.IsBidiControl(source[start]))
        {
            start++;
        }

        while (end > start && ReferenceInputNormalizer.IsBidiControl(source[end - 1]))
        {
            end--;
        }

        return new ReferenceInputSpan(start, end);
    }

    private static bool HasSafeOuterBoundaries(string source, int start, int end)
    {
        if (start > 0 && FormsWordContinuation(source, start))
        {
            return false;
        }

        return !(end < source.Length && FormsWordContinuation(source, end));
    }

    private static bool LooksLikeCommonWord(ReferenceParseMetadata metadata, BibleLanguage? language)
    {
        bool isAuto = language is null || language == BibleLanguage.Auto;
        foreach (ReferenceBookTokenMatch match in metadata.BookMatches)
        {
            BibleBook book = match.Selected.Book;
            string token = Text.TrimStart(match.Input);
            if (isAuto)
            {
                string compactToken = Text.ToLower(token).Replace(" ", string.Empty).Replace(".", string.Empty);
                if (CommonAutoLanguageWords.Contains(compactToken))
                {
                    return true;
                }
            }

            bool firstAsciiLetterIsLowercase = false;
            int asciiLetterCount = 0;
            bool isSimpleAsciiAlias = true;
            foreach (char unit in token)
            {
                if (unit >= 'A' && unit <= 'Z')
                {
                    asciiLetterCount++;
                }
                else if (unit >= 'a' && unit <= 'z')
                {
                    if (asciiLetterCount == 0)
                    {
                        firstAsciiLetterIsLowercase = true;
                    }

                    asciiLetterCount++;
                }
                else if (unit != ' ' && unit != '.' && !IsReferenceDigit(unit))
                {
                    isSimpleAsciiAlias = false;
                }
            }

            if (!firstAsciiLetterIsLowercase)
            {
                continue;
            }

            if (book == BibleBook.Mark || book == BibleBook.Job)
            {
                return true;
            }

            if (isAuto && isSimpleAsciiAlias && asciiLetterCount <= 3)
            {
                return true;
            }
        }

        return false;
    }

    /// <summary>
    /// Whether the characters before and at <paramref name="index"/> belong to
    /// one word, so that a match may neither start nor end between them.
    /// </summary>
    /// <remarks>
    /// Letters, marks and numbers of every script count, so <c>sus</c> is not found
    /// inside <c>Jésus</c>. Chinese, Japanese and Korean text is written
    /// without spaces, so a character of those scripts never continues a word.
    /// </remarks>
    private static bool FormsWordContinuation(string source, int index)
    {
        int leftStart = index >= 2 && char.IsLowSurrogate(source[index - 1]) && char.IsHighSurrogate(source[index - 2])
            ? index - 2
            : index - 1;
        int left = CodePointAt(source, leftStart);
        int right = CodePointAt(source, index);
        if (IsEastAsian(left) || IsEastAsian(right))
        {
            return false;
        }

        return IsWordCodePoint(source, leftStart, left) && IsWordCodePoint(source, index, right);
    }

    private static int CodePointAt(string source, int index) =>
        char.IsHighSurrogate(source[index]) && index + 1 < source.Length && char.IsLowSurrogate(source[index + 1])
            ? char.ConvertToUtf32(source[index], source[index + 1])
            : source[index];

    private static bool IsWordCodePoint(string source, int index, int codePoint)
    {
        if (codePoint < 0x80)
        {
            char unit = (char)codePoint;
            return Text.IsAsciiDigit(unit) || Text.IsAsciiLetter(unit) || unit == '_';
        }

        // An unpaired surrogate is not a character of any script.
        if (codePoint >= 0xd800 && codePoint <= 0xdfff)
        {
            return false;
        }

        if (char.IsLetter(source, index) || char.IsNumber(source, index))
        {
            return true;
        }

        UnicodeCategory category = CharUnicodeInfo.GetUnicodeCategory(source, index);
        return category == UnicodeCategory.NonSpacingMark
            || category == UnicodeCategory.SpacingCombiningMark
            || category == UnicodeCategory.EnclosingMark;
    }

    private static bool IsEastAsian(int codePoint) =>
        (codePoint >= 0x1100 && codePoint <= 0x11ff)
        || (codePoint >= 0x2e80 && codePoint <= 0x2fff)
        || (codePoint >= 0x3040 && codePoint <= 0x30ff)
        || (codePoint >= 0x3130 && codePoint <= 0x318f)
        || (codePoint >= 0x3400 && codePoint <= 0x4dbf)
        || (codePoint >= 0x4e00 && codePoint <= 0x9fff)
        || (codePoint >= 0xac00 && codePoint <= 0xd7af)
        || (codePoint >= 0xf900 && codePoint <= 0xfaff)
        || (codePoint >= 0x20000 && codePoint <= 0x2fa1f);

    /// <summary>
    /// Whether <paramref name="index"/> lies between the two code units of one
    /// character. An unpaired surrogate is a character of its own.
    /// </summary>
    private static bool SplitsSurrogatePair(string source, int index) =>
        index > 0 && char.IsLowSurrogate(source[index]) && char.IsHighSurrogate(source[index - 1]);

    private static bool IsEdgeDelimiter(char unit)
    {
        if (unit <= ' ' || unit == 0x7f)
        {
            return true;
        }

        if (unit < 0x80)
        {
            return ".,!?;:()[]{}<>\"'".IndexOf(unit) >= 0;
        }

        return unit == 0x200e
            || unit == 0x200f
            || (unit >= 0x202a && unit <= 0x202e)
            || (unit >= 0x2066 && unit <= 0x2069);
    }

    private static long Key(int start, int end) => ((long)start << 32) | (uint)end;

    /// <summary>
    /// Returns the starts whose leading text can name a Bible book.
    /// </summary>
    /// <remarks>
    /// Every numeric passage accepted by the passage parser begins with a book
    /// token followed by a number. Checking that once per source offset keeps
    /// ordinary prose and bare numbers away from the full passage grammar,
    /// which would otherwise run for every start and end around every number.
    /// Starts that qualify are searched exhaustively, so longest-match and
    /// lookaround behavior are unaffected.
    /// </remarks>
    private HashSet<int> NumericCandidateStarts(string searchText, List<Anchor> anchors, Search search)
    {
        var result = new HashSet<int>();
        if (anchors.Count == 0)
        {
            return result;
        }

        int firstAnchor = 0;
        for (int start = 0; start < searchText.Length; start++)
        {
            while (firstAnchor < anchors.Count && anchors[firstAnchor].Start <= start)
            {
                firstAnchor++;
            }

            if (firstAnchor == anchors.Count)
            {
                break;
            }

            if (!CanStartAt(searchText, start))
            {
                continue;
            }

            for (int index = firstAnchor; index < anchors.Count; index++)
            {
                int anchorStart = anchors[index].Start;
                if (anchorStart > start + MaxLookBehind)
                {
                    break;
                }

                string bookPrefix = Text.Trim(searchText.Substring(start, anchorStart - start));
                if (bookPrefix.Length == 0)
                {
                    continue;
                }

                // A bare book may open a sequence (`John; Acts 2`) when bare books
                // are included. Colons and commas never occur inside a book token, so
                // an earlier number was the only possible start of the numeric body.
                int semicolon = bookPrefix.IndexOf(';');
                if (semicolon >= 0)
                {
                    if (!IncludeBareBooks)
                    {
                        break;
                    }

                    bookPrefix = Text.Trim(bookPrefix.Substring(0, semicolon));
                }

                if (bookPrefix.IndexOf(':') >= 0 || bookPrefix.IndexOf(',') >= 0)
                {
                    break;
                }

                if (search.IsBook(bookPrefix))
                {
                    result.Add(start);
                    break;
                }
            }
        }

        return result;
    }

    /// <summary>Returns the starts that have a complete whole-book prefix.</summary>
    private HashSet<int> BareCandidateStarts(string searchText, Search search)
    {
        var result = new HashSet<int>();
        for (int start = 0; start < searchText.Length; start++)
        {
            if (!CanStartAt(searchText, start))
            {
                continue;
            }

            int maximumEnd = Math.Min(start + MaxLookAhead, searchText.Length);
            for (int end = start + 1; end <= maximumEnd; end++)
            {
                char last = searchText[end - 1];
                if (last == ':' || last == ',' || last == ';')
                {
                    break;
                }

                if (!CanEndAt(searchText, end) || !HasSafeOuterBoundaries(searchText, start, end))
                {
                    continue;
                }

                if (search.IsBook(searchText.Substring(start, end - start)))
                {
                    result.Add(start);
                    break;
                }
            }
        }

        return result;
    }

    private void SearchWindow(
        string searchText,
        ReferenceInputNormalization normalization,
        int minimumStart,
        int requiredStartBefore,
        int requiredEndAfter,
        int maximumEnd,
        Search search,
        HashSet<int> candidateStarts,
        Dictionary<long, PassageMatch> output)
    {
        var starts = new List<int>();
        for (int index = minimumStart; index < requiredStartBefore; index++)
        {
            if (candidateStarts.Contains(index))
            {
                starts.Add(index);
            }
        }

        if (starts.Count == 0)
        {
            return;
        }

        var ends = new List<int>();
        for (int index = requiredEndAfter; index <= maximumEnd; index++)
        {
            if (CanNumericEndAt(searchText, index))
            {
                ends.Add(index);
            }
        }

        foreach (int start in starts)
        {
            for (int index = ends.Count - 1; index >= 0; index--)
            {
                int end = ends[index];
                if (end <= start || !HasSafeOuterBoundaries(searchText, start, end))
                {
                    continue;
                }

                if (TryCandidate(searchText, start, end, normalization, search, output))
                {
                    break;
                }
            }
        }
    }

    private void SearchBarePassages(
        string searchText,
        ReferenceInputNormalization normalization,
        Search search,
        HashSet<int> candidateStarts,
        Dictionary<long, PassageMatch> output)
    {
        for (int start = 0; start < searchText.Length; start++)
        {
            if (!candidateStarts.Contains(start))
            {
                continue;
            }

            int maximumEnd = Math.Min(start + MaxLookAhead, searchText.Length);
            for (int end = maximumEnd; end > start; end--)
            {
                if (!CanEndAt(searchText, end) || !HasSafeOuterBoundaries(searchText, start, end))
                {
                    continue;
                }

                TryCandidate(searchText, start, end, normalization, search, output);
            }
        }
    }

    private bool TryCandidate(
        string searchText,
        int start,
        int end,
        ReferenceInputNormalization normalization,
        Search search,
        Dictionary<long, PassageMatch> output)
    {
        string normalizedCandidate = searchText.Substring(start, end - start);
        ParseResult<Passage> normalizedResult = search.Parse(normalizedCandidate);
        if (!normalizedResult.IsSuccess)
        {
            return false;
        }

        Passage normalizedPassage = normalizedResult.Value;
        Passage lastPassage = normalizedPassage is PassageSequence sequence
            ? sequence.Passages[sequence.Passages.Count - 1]
            : normalizedPassage;
        if (CanNumericEndAt(searchText, end)
            && (HasNumericContinuation(searchText, end, lastPassage is ChapterPassage)
                || HasCrossBookContinuation(searchText, end, search)))
        {
            return false;
        }

        if (!IncludeBareBooks
            && (ContainsBareBook(normalizedPassage) || !ContainsReferenceNumber(normalizedCandidate)))
        {
            return false;
        }

        Passage passage = normalizedPassage;
        ReferenceParseMetadata metadata = normalizedResult.Metadata;

        ReferenceInputSpan originalSpan = TrimBidiControls(
            normalization.OriginalText,
            normalization.MapNormalizedSpan(start, end));
        long key = Key(originalSpan.Start, originalSpan.End);
        if (output.ContainsKey(key))
        {
            return true;
        }

        string sourceText = normalization.OriginalText.Substring(originalSpan.Start, originalSpan.Length);
        ParseResult<Passage> originalResult = search.Parse(sourceText);
        if (originalResult.IsSuccess)
        {
            passage = originalResult.Value;
            metadata = originalResult.Metadata;
        }

        if (LooksLikeCommonWord(metadata, search.Language))
        {
            return false;
        }

        output[key] = new PassageMatch(passage, originalSpan.Start, originalSpan.End, sourceText, metadata);
        return true;
    }

    private bool HasCrossBookContinuation(string source, int end, Search search)
    {
        int maximumEnd = Math.Min(end + MaxLookAhead, source.Length);
        Match match = CrossBookContinuation.Match(source.Substring(end, maximumEnd - end));
        return match.Success && search.IsBook(match.Groups[1].Value);
    }

    private readonly struct Anchor
    {
        internal Anchor(int start, int end)
        {
            Start = start;
            End = end;
        }

        internal int Start { get; }

        internal int End { get; }
    }

    /// <summary>
    /// Parse results shared by every candidate span of one <c>Extract</c> call.
    /// Overlapping search windows ask the parser about the same text many times.
    /// </summary>
    private sealed class Search
    {
        private readonly Dictionary<string, ParseResult<Passage>> _results =
            new Dictionary<string, ParseResult<Passage>>(StringComparer.Ordinal);

        private readonly Dictionary<string, bool> _books = new Dictionary<string, bool>(StringComparer.Ordinal);
        private readonly PassageParser _parser;

        internal Search(PassageParser parser, BibleLanguage? language)
        {
            _parser = parser;
            Language = language;
        }

        internal BibleLanguage? Language { get; }

        internal ParseResult<Passage> Parse(string candidate)
        {
            if (!_results.TryGetValue(candidate, out ParseResult<Passage>? result))
            {
                result = _parser.ParseDetailed(candidate, Language);
                _results[candidate] = result;
            }

            return result;
        }

        /// <summary>Whether <paramref name="candidate"/> is exactly one book name or abbreviation.</summary>
        internal bool IsBook(string candidate)
        {
            if (!_books.TryGetValue(candidate, out bool result))
            {
                result = _parser.ReferenceParser.TryParseBook(candidate, out _, Language);
                _books[candidate] = result;
            }

            return result;
        }
    }
}
