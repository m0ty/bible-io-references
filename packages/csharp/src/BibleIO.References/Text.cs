using System.Text;

namespace BibleIO.References;

/// <summary>
/// Whitespace and case helpers that match the reference implementation
/// exactly, independent of the current culture and of .NET's own definition
/// of whitespace.
/// </summary>
internal static class Text
{
    /// <summary>A regular-expression class for the whitespace the grammar skips.</summary>
    internal const string SpaceClass =
        @"[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]";

    /// <summary>A regular-expression class for any character except a line terminator.</summary>
    internal const string AnyClass = @"[^\n\r\u2028\u2029]";

    internal static bool IsSpace(char value)
    {
        if (value <= ' ')
        {
            return value == ' ' || (value >= '\t' && value <= '\r');
        }

        if (value < '\u00a0')
        {
            return false;
        }

        return value == '\u00a0'
            || value == '\u1680'
            || (value >= '\u2000' && value <= '\u200a')
            || value == '\u2028'
            || value == '\u2029'
            || value == '\u202f'
            || value == '\u205f'
            || value == '\u3000'
            || value == '\ufeff';
    }

    private static bool IsTrimmed(char value) => IsSpace(value) || value == '\u0085';

    /// <summary>Removes leading and trailing whitespace, including U+0085.</summary>
    internal static string Trim(string value)
    {
        int start = 0;
        int end = value.Length;
        while (start < end && IsTrimmed(value[start]))
        {
            start++;
        }

        while (end > start && IsTrimmed(value[end - 1]))
        {
            end--;
        }

        return start == 0 && end == value.Length ? value : value.Substring(start, end - start);
    }

    /// <summary>Removes leading whitespace, including U+0085.</summary>
    internal static string TrimStart(string value)
    {
        int start = 0;
        while (start < value.Length && IsTrimmed(value[start]))
        {
            start++;
        }

        return start == 0 ? value : value.Substring(start);
    }

    /// <summary>Replaces every run of whitespace with one space.</summary>
    internal static string CollapseWhitespace(string value)
    {
        bool needed = false;
        for (int index = 0; index < value.Length; index++)
        {
            char current = value[index];
            if (IsSpace(current) && (current != ' ' || (index + 1 < value.Length && IsSpace(value[index + 1]))))
            {
                needed = true;
                break;
            }
        }

        if (!needed)
        {
            return value;
        }

        var builder = new StringBuilder(value.Length);
        bool inRun = false;
        foreach (char current in value)
        {
            if (IsSpace(current))
            {
                if (!inRun)
                {
                    builder.Append(' ');
                }

                inRun = true;
            }
            else
            {
                builder.Append(current);
                inRun = false;
            }
        }

        return builder.ToString();
    }

    /// <summary>Whether <paramref name="value"/> is empty or only whitespace.</summary>
    internal static bool IsBlank(string value)
    {
        foreach (char current in value)
        {
            if (!IsTrimmed(current))
            {
                return false;
            }
        }

        return true;
    }

    /// <summary>Lowercases without regard to the current culture.</summary>
    internal static string ToLower(string value) => value.ToLowerInvariant();

    internal static bool IsAsciiDigit(char value) => value >= '0' && value <= '9';

    internal static bool IsAsciiLetter(char value) =>
        (value >= 'A' && value <= 'Z') || (value >= 'a' && value <= 'z');
}
