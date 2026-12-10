using System;
using System.Globalization;

namespace BibleIO.References;

/// <summary>
/// Shared helpers for the parsers. They return an error instead of throwing
/// it, because the extractor rejects very many candidates.
/// </summary>
internal static class ParseSupport
{
    private const string Int64Max = "9223372036854775807";

    internal static ReferenceParseException Error(ReferenceParseErrorCode code, string details) =>
        new ReferenceParseException(code, details);

    internal static ReferenceParseException? EnsureNotEmpty(string reference) =>
        Text.IsBlank(reference)
            ? Error(ReferenceParseErrorCode.EmptyReference, "reference must not be empty")
            : null;

    /// <summary>Parses and broadly validates a chapter or verse number.</summary>
    internal static ReferenceParseException? Number(string value, string component, int maximum, out int result)
    {
        result = 0;
        long? parsed = TryParseInteger(value);
        if (parsed is null)
        {
            return Error(
                ReferenceParseErrorCode.InvalidNumericToken,
                $"{component} token \"{value}\" is not an integer");
        }

        if (parsed <= 0)
        {
            return Error(
                ReferenceParseErrorCode.NonPositiveNumericToken,
                $"{component} token \"{value}\" must be greater than zero");
        }

        if (parsed > maximum)
        {
            return Error(
                ReferenceParseErrorCode.NumericTokenOutOfRange,
                $"{component} token \"{value}\" exceeds the sanity limit {maximum.ToString(CultureInfo.InvariantCulture)}");
        }

        result = (int)parsed.Value;
        return null;
    }

    /// <summary>Parses a verse number with an optional subdivision letter, such as <c>16</c> or <c>16A</c>.</summary>
    internal static ReferenceParseException? VerseToken(
        string token,
        string component,
        out int verse,
        out char? subdivision)
    {
        verse = 0;
        subdivision = null;
        int digits = 0;
        while (digits < token.Length && Text.IsAsciiDigit(token[digits]))
        {
            digits++;
        }

        bool hasLetter = digits == token.Length - 1 && Text.IsAsciiLetter(token[digits]);
        if (digits == 0 || (digits != token.Length && !hasLetter))
        {
            return Error(
                ReferenceParseErrorCode.PatternMismatch,
                $"{component} token \"{token}\" must be a number with an optional letter a-z");
        }

        ReferenceParseException? error = Number(
            token.Substring(0, digits),
            component,
            Reference.MaxVerseNumber,
            out verse);
        if (error is not null)
        {
            return error;
        }

        if (hasLetter)
        {
            subdivision = char.ToLowerInvariant(token[digits]);
        }

        return null;
    }

    /// <summary>
    /// Reads a run of ASCII digits, or returns <see langword="null"/> when the
    /// text is not one. A run too long for 64 bits is still a number, only
    /// too large, and reads as <see cref="long.MaxValue"/>.
    /// </summary>
    private static long? TryParseInteger(string value)
    {
        if (value.Length == 0)
        {
            return null;
        }

        int first = 0;
        for (int index = 0; index < value.Length; index++)
        {
            if (!Text.IsAsciiDigit(value[index]))
            {
                return null;
            }
        }

        while (first < value.Length - 1 && value[first] == '0')
        {
            first++;
        }

        int length = value.Length - first;
        if (length > Int64Max.Length
            || (length == Int64Max.Length && string.CompareOrdinal(value, first, Int64Max, 0, length) > 0))
        {
            return long.MaxValue;
        }

        long result = 0;
        for (int index = first; index < value.Length; index++)
        {
            result = (result * 10) + (value[index] - '0');
        }

        return result;
    }
}
