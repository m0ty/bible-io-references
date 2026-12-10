using System;
using System.Collections.Generic;
using System.Text;

namespace BibleIO.References;

/// <summary>A half-open UTF-16 source span <c>[Start, End)</c>.</summary>
public readonly struct ReferenceInputSpan : IEquatable<ReferenceInputSpan>
{
    /// <summary>Creates a span.</summary>
    public ReferenceInputSpan(int start, int end)
    {
        Start = start;
        End = end;
    }

    /// <summary>Inclusive UTF-16 start offset.</summary>
    public int Start { get; }

    /// <summary>Exclusive UTF-16 end offset.</summary>
    public int End { get; }

    /// <summary>Number of UTF-16 code units covered.</summary>
    public int Length => End - Start;

    /// <summary>Whether two spans cover the same offsets.</summary>
    public static bool operator ==(ReferenceInputSpan left, ReferenceInputSpan right) => left.Equals(right);

    /// <summary>Whether two spans cover different offsets.</summary>
    public static bool operator !=(ReferenceInputSpan left, ReferenceInputSpan right) => !left.Equals(right);

    /// <inheritdoc/>
    public bool Equals(ReferenceInputSpan other) => Start == other.Start && End == other.End;

    /// <inheritdoc/>
    public override bool Equals(object? obj) => obj is ReferenceInputSpan other && Equals(other);

    /// <inheritdoc/>
    public override int GetHashCode() => Hashing.Combine(Start, End);

    /// <inheritdoc/>
    public override string ToString() => $"[{Start}, {End})";
}

/// <summary>The normalized input and its UTF-16 mapping back to the original text.</summary>
public sealed class ReferenceInputNormalization
{
    private readonly int[] _starts;
    private readonly int[] _ends;

    internal ReferenceInputNormalization(string originalText, string normalizedText, int[] starts, int[] ends)
    {
        OriginalText = originalText;
        NormalizedText = normalizedText;
        _starts = starts;
        _ends = ends;
    }

    /// <summary>The text as it was given.</summary>
    public string OriginalText { get; }

    /// <summary>Syntax-normalized text. Letter case and whitespace runs are preserved.</summary>
    public string NormalizedText { get; }

    /// <summary>Whether normalization changed the input text.</summary>
    public bool Changed => !string.Equals(NormalizedText, OriginalText, StringComparison.Ordinal);

    /// <summary>
    /// One original source span per UTF-16 code unit in <see cref="NormalizedText"/>.
    /// </summary>
    /// <remarks>
    /// Both halves of a surrogate pair point to the complete original scalar.
    /// Removed marks are attached to the nearest preceding emitted scalar, or
    /// to the first scalar when they occur at the beginning of the input.
    /// </remarks>
    public IReadOnlyList<ReferenceInputSpan> SourceSpans
    {
        get
        {
            var spans = new ReferenceInputSpan[_starts.Length];
            for (int index = 0; index < spans.Length; index++)
            {
                spans[index] = new ReferenceInputSpan(_starts[index], _ends[index]);
            }

            return spans;
        }
    }

    /// <summary>
    /// Maps normalized UTF-16 <c>[start, end)</c> to its exact original source span.
    /// </summary>
    /// <remarks>
    /// A non-empty span that includes a normalized surrogate code unit maps to
    /// the complete source scalar. Removed controls and marks between selected
    /// output characters are included in the returned span.
    /// </remarks>
    /// <exception cref="ArgumentOutOfRangeException">
    /// The offsets are outside the normalized text, or <paramref name="end"/>
    /// is less than <paramref name="start"/>.
    /// </exception>
    public ReferenceInputSpan MapNormalizedSpan(int start, int end)
    {
        int length = NormalizedText.Length;
        if (start < 0 || start > length)
        {
            throw new ArgumentOutOfRangeException(nameof(start), start, $"start must be between 0 and {length}");
        }

        if (end < start || end > length)
        {
            throw new ArgumentOutOfRangeException(nameof(end), end, $"end must be between {start} and {length}");
        }

        if (start < end)
        {
            return new ReferenceInputSpan(_starts[start], _ends[end - 1]);
        }

        if (_starts.Length == 0)
        {
            // The only normalized span is empty. When normalization removed the
            // complete input, preserving that source extent is more useful than
            // silently losing it (and makes full-input mapping lossless).
            return new ReferenceInputSpan(0, OriginalText.Length);
        }

        int offset = start == _starts.Length ? _ends[_ends.Length - 1] : _starts[start];
        return new ReferenceInputSpan(offset, offset);
    }

    /// <summary>Returns the original source text represented by normalized <c>[start, end)</c>.</summary>
    /// <exception cref="ArgumentOutOfRangeException">The offsets are invalid.</exception>
    public string OriginalTextFor(int start, int end)
    {
        ReferenceInputSpan span = MapNormalizedSpan(start, end);
        return OriginalText.Substring(span.Start, span.Length);
    }
}

/// <summary>
/// Dependency-free Unicode normalization for Bible-reference input.
/// </summary>
/// <remarks>
/// This is deliberately a small, reference-syntax-oriented normalization
/// rather than general Unicode NFKD normalization. It keeps letter case and
/// whitespace runs unchanged.
/// </remarks>
public static class ReferenceInputNormalizer
{
    /// <summary>
    /// Returns <paramref name="input"/> with common compatibility characters normalized.
    /// </summary>
    /// <remarks>
    /// Fullwidth forms and Arabic-Indic digits become ASCII; dash, colon,
    /// comma, semicolon and space variants become their ASCII forms; and
    /// combining marks, vocalization marks and invisible direction controls
    /// are removed.
    /// </remarks>
    /// <example>
    /// <code>
    /// ReferenceInputNormalizer.Normalize("John ٣：١٦"); // "John 3:16"
    /// </code>
    /// </example>
    public static string Normalize(string input)
    {
        if (input is null)
        {
            throw new ArgumentNullException(nameof(input));
        }

        return IsAlreadyNormalized(input) ? input : NormalizeDetailed(input).NormalizedText;
    }

    /// <summary>
    /// Normalizes <paramref name="input"/> for parsing: surrounding whitespace
    /// is removed and every other whitespace character becomes a plain space,
    /// so the grammar only ever sees U+0020.
    /// </summary>
    internal static string NormalizeForParsing(string input) => Text.Trim(LineWhitespaceToSpace(Normalize(input)));

    /// <summary>Replaces tabs, line breaks and the other whitespace that normalization keeps.</summary>
    internal static string LineWhitespaceToSpace(string value)
    {
        int first = -1;
        for (int index = 0; index < value.Length; index++)
        {
            if (IsLineWhitespace(value[index]))
            {
                first = index;
                break;
            }
        }

        if (first < 0)
        {
            return value;
        }

        char[] buffer = value.ToCharArray();
        for (int index = first; index < buffer.Length; index++)
        {
            if (IsLineWhitespace(buffer[index]))
            {
                buffer[index] = ' ';
            }
        }

        return new string(buffer);
    }

    private static bool IsLineWhitespace(char value) =>
        (value >= '\t' && value <= '\r') || value == '\u0085' || value == '\u2028' || value == '\u2029';

    /// <summary>
    /// Normalizes <paramref name="input"/> and keeps the UTF-16 source span of
    /// every output code unit, so that a position in the normalized text can
    /// be mapped back.
    /// </summary>
    public static ReferenceInputNormalization NormalizeDetailed(string input)
    {
        if (input is null)
        {
            throw new ArgumentNullException(nameof(input));
        }

        var output = new StringBuilder(input.Length);
        var starts = new List<int>(input.Length);
        var ends = new List<int>(input.Length);
        int pendingRemovedStart = -1;
        int lastEmissionStart = 0;
        int offset = 0;

        while (offset < input.Length)
        {
            int value = CodePointAt(input, offset);
            int sourceEnd = offset + (value > 0xffff ? 2 : 1);

            if (IsRemoved(value))
            {
                if (starts.Count == 0)
                {
                    if (pendingRemovedStart < 0)
                    {
                        pendingRemovedStart = offset;
                    }
                }
                else
                {
                    for (int index = lastEmissionStart; index < ends.Count; index++)
                    {
                        ends[index] = sourceEnd;
                    }
                }

                offset = sourceEnd;
                continue;
            }

            int normalized = NormalizeCodePoint(value);
            int sourceStart = pendingRemovedStart >= 0 ? pendingRemovedStart : offset;
            pendingRemovedStart = -1;
            lastEmissionStart = starts.Count;
            if (normalized > 0xffff)
            {
                output.Append(char.ConvertFromUtf32(normalized));
                starts.Add(sourceStart);
                starts.Add(sourceStart);
                ends.Add(sourceEnd);
                ends.Add(sourceEnd);
            }
            else
            {
                output.Append((char)normalized);
                starts.Add(sourceStart);
                ends.Add(sourceEnd);
            }

            offset = sourceEnd;
        }

        return new ReferenceInputNormalization(input, output.ToString(), starts.ToArray(), ends.ToArray());
    }

    internal static bool IsBidiControl(int value) =>
        value == 0x061c
        || value == 0x200e
        || value == 0x200f
        || (value >= 0x202a && value <= 0x202e)
        || (value >= 0x2066 && value <= 0x206f);

    /// <summary>
    /// Whether normalization would return <paramref name="input"/> unchanged.
    /// Most input is plain text, and parsers normalize every candidate, so
    /// this avoids building source spans that the caller would then discard.
    /// </summary>
    private static bool IsAlreadyNormalized(string input)
    {
        int offset = 0;
        while (offset < input.Length)
        {
            // ASCII is never removed or replaced.
            if (input[offset] < 0x80)
            {
                offset++;
                continue;
            }

            int value = CodePointAt(input, offset);
            if (IsRemoved(value) || NormalizeCodePoint(value) != value)
            {
                return false;
            }

            offset += value > 0xffff ? 2 : 1;
        }

        return true;
    }

    // A lone surrogate is returned as its own code unit.
    private static int CodePointAt(string input, int offset)
    {
        char first = input[offset];
        if (first >= 0xd800 && first <= 0xdbff && offset + 1 < input.Length)
        {
            char second = input[offset + 1];
            if (second >= 0xdc00 && second <= 0xdfff)
            {
                return 0x10000 + ((first - 0xd800) << 10) + second - 0xdc00;
            }
        }

        return first;
    }

    private static int NormalizeCodePoint(int value)
    {
        // Fullwidth ASCII forms.
        if (value >= 0xff01 && value <= 0xff5e)
        {
            return value - 0xfee0;
        }

        // Arabic-Indic and Eastern Arabic/Persian digits.
        if (value >= 0x0660 && value <= 0x0669)
        {
            return 0x30 + value - 0x0660;
        }

        if (value >= 0x06f0 && value <= 0x06f9)
        {
            return 0x30 + value - 0x06f0;
        }

        if (IsComma(value))
        {
            return ',';
        }

        if (IsSemicolon(value))
        {
            return ';';
        }

        if (IsColon(value))
        {
            return ':';
        }

        if (IsDash(value))
        {
            return '-';
        }

        return IsSpace(value) ? ' ' : value;
    }

    private static bool IsComma(int value) =>
        value == 0x060c
        || value == 0x3001
        || value == 0xfe10
        || value == 0xfe11
        || value == 0xfe50
        || value == 0xfe51
        || value == 0xff64;

    private static bool IsSemicolon(int value) => value == 0x061b || value == 0xfe14 || value == 0xfe54;

    private static bool IsColon(int value) => value == 0x2236 || value == 0xfe13 || value == 0xfe55;

    private static bool IsDash(int value) =>
        value == 0x05be
        || (value >= 0x2010 && value <= 0x2015)
        || value == 0x2212
        || value == 0x2e3a
        || value == 0x2e3b
        || value == 0xfe58
        || value == 0xfe63;

    private static bool IsSpace(int value) =>
        value == 0x00a0
        || value == 0x1680
        || (value >= 0x2000 && value <= 0x200a)
        || value == 0x202f
        || value == 0x205f
        || value == 0x3000;

    private static bool IsRemoved(int value) =>
        IsBidiControl(value)
        || IsInvisibleFormat(value)
        || IsVariationSelector(value)
        || IsCombiningDiacritic(value)
        || IsHebrewMark(value)
        || IsArabicMark(value);

    private static bool IsInvisibleFormat(int value) =>
        value == 0x00ad
        || value == 0x180e
        || (value >= 0x200b && value <= 0x200d)
        || value == 0x2060
        || value == 0xfeff;

    private static bool IsVariationSelector(int value) =>
        (value >= 0xfe00 && value <= 0xfe0f) || (value >= 0xe0100 && value <= 0xe01ef);

    private static bool IsCombiningDiacritic(int value) =>
        (value >= 0x0300 && value <= 0x036f)
        || (value >= 0x1dc0 && value <= 0x1dff)
        || (value >= 0x20d0 && value <= 0x20ff)
        || (value >= 0xfe20 && value <= 0xfe2f);

    private static bool IsHebrewMark(int value) =>
        (value >= 0x0591 && value <= 0x05bd)
        || value == 0x05bf
        || (value >= 0x05c1 && value <= 0x05c2)
        || (value >= 0x05c4 && value <= 0x05c5)
        || value == 0x05c7;

    private static bool IsArabicMark(int value) =>
        (value >= 0x0610 && value <= 0x061a)
        || (value >= 0x064b && value <= 0x065f)
        || value == 0x0670
        || (value >= 0x06d6 && value <= 0x06dc)
        || (value >= 0x06df && value <= 0x06e4)
        || (value >= 0x06e7 && value <= 0x06e8)
        || (value >= 0x06ea && value <= 0x06ed)
        || (value >= 0x08d3 && value <= 0x08e1)
        || (value >= 0x08e3 && value <= 0x08ff);
}
