using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>Lookup of book names and abbreviations as people type them.</summary>
internal sealed class BookIndex
{
    /// <summary>A spelled-out, ordinal, or Roman book number in front of a book name.</summary>
    private static readonly Regex LeadingOrdinal = new Regex(
        @"^(first|second|third|fourth|1st|2nd|3rd|4th|iii|ii|iv|i)\.? +(?=[^ ])",
        RegexOptions.CultureInvariant);

    private static readonly Dictionary<string, int> LeadingOrdinalNumbers =
        new Dictionary<string, int>(StringComparer.Ordinal)
        {
            ["first"] = 1,
            ["1st"] = 1,
            ["i"] = 1,
            ["second"] = 2,
            ["2nd"] = 2,
            ["ii"] = 2,
            ["third"] = 3,
            ["3rd"] = 3,
            ["iii"] = 3,
            ["fourth"] = 4,
            ["4th"] = 4,
            ["iv"] = 4,
        };

    private static readonly List<ReferenceBookCandidate> NoCandidates = new List<ReferenceBookCandidate>();

    private readonly Dictionary<string, List<ReferenceBookCandidate>> _candidatesByKey =
        new Dictionary<string, List<ReferenceBookCandidate>>(StringComparer.Ordinal);

    private int _longestAlias;

    internal BookIndex(
        IEnumerable<KeyValuePair<string, BibleBook>> aliases,
        IEnumerable<KeyValuePair<BibleLanguage, IReadOnlyDictionary<string, BibleBook>>> aliasesByLanguage)
    {
        foreach (BibleBook book in BibleBook.Values)
        {
            Register(book.FullName, book, BibleLanguage.English, false);
            Register(book.Abbreviation, book, BibleLanguage.English, false);
        }

        foreach (BibleBook book in BibleBook.Values)
        {
            foreach (string alias in BookTerms.EnglishAliases(book))
            {
                Register(alias, book, BibleLanguage.English, false);
            }
        }

        foreach (BibleLanguage language in BibleLanguage.Values)
        {
            if (language == BibleLanguage.Auto || language == BibleLanguage.English)
            {
                continue;
            }

            foreach (BibleBook book in BibleBook.Values)
            {
                foreach (string alias in BookTerms.Names(language, book))
                {
                    Register(alias, book, language, false);
                }
            }

            foreach (BibleBook book in BibleBook.Values)
            {
                foreach (string alias in BookTerms.Abbreviations(language, book))
                {
                    Register(alias, book, language, false);
                }
            }
        }

        foreach (KeyValuePair<string, BibleBook> entry in aliases)
        {
            Register(entry.Key, entry.Value, null, true);
        }

        foreach (KeyValuePair<BibleLanguage, IReadOnlyDictionary<string, BibleBook>> table in aliasesByLanguage)
        {
            foreach (KeyValuePair<string, BibleBook> entry in table.Value)
            {
                Register(entry.Key, entry.Value, table.Key, true);
            }
        }
    }

    /// <summary>
    /// A generous bound on the letters and digits a book token can contain.
    /// Doubling covers characters that grow when lowercased, and the constant
    /// covers spelled-out book numbers such as <c>fourth</c>.
    /// </summary>
    internal int LongestTokenLength => (_longestAlias * 2) + 8;

    /// <summary>Counts the code units of <paramref name="value"/> other than spaces and periods.</summary>
    internal static int SignificantLength(string value, int start, int end)
    {
        int count = 0;
        for (int index = start; index < end; index++)
        {
            char unit = value[index];
            if (unit > ' ' && unit != '.')
            {
                count++;
            }
        }

        return count;
    }

    /// <summary>
    /// Returns the candidates for a book token that <paramref name="explicitLanguage"/>
    /// allows (every candidate when it is null).
    /// </summary>
    /// <remarks>
    /// The spellings of the token are tried from the most to the least exact
    /// (as typed, without periods, without spaces); the first one with an
    /// accepted candidate wins, so a language's compact alias (<c>2Esd</c>)
    /// is still found when another language spells the token exactly
    /// (<c>2 Esd</c>).
    /// </remarks>
    internal List<ReferenceBookCandidate> Lookup(string input, BibleLanguage? explicitLanguage)
    {
        string normalized = NormalizeAlias(input);
        if (normalized.Length == 0)
        {
            return NoCandidates;
        }

        List<ReferenceBookCandidate> direct = LookupNormalized(normalized, explicitLanguage);
        if (direct.Count > 0)
        {
            return direct;
        }

        // `II Cor`, `2nd Cor`, and `Second Corinthians` all name `2 Cor`.
        Match ordinal = LeadingOrdinal.Match(normalized);
        if (!ordinal.Success)
        {
            return NoCandidates;
        }

        int number = LeadingOrdinalNumbers[ordinal.Groups[1].Value];
        return LookupNormalized(
            VerseRef.Number(number) + " " + normalized.Substring(ordinal.Length),
            explicitLanguage);
    }

    private static string NormalizeAlias(string value) =>
        Text.ToLower(Text.CollapseWhitespace(Text.Trim(ReferenceInputNormalizer.NormalizeForParsing(value))));

    private static string Without(string value, char removed) =>
        value.IndexOf(removed) < 0 ? value : value.Replace(removed.ToString(), string.Empty);

    // A token ending in whitespace and a number, such as `Ps 2`, reads as a
    // book followed by a chapter. It therefore matches only aliases spelled
    // with that space (`Psalm 151`), never a compact alias such as `PS2`
    // whose number is part of the name.
    private static bool EndsWithSpacedNumber(string value)
    {
        int index = value.Length;
        while (index > 0 && Text.IsAsciiDigit(value[index - 1]))
        {
            index--;
        }

        return index < value.Length && index > 0 && Text.IsSpace(value[index - 1]);
    }

    private static List<ReferenceBookCandidate> Accepted(
        List<ReferenceBookCandidate> candidates,
        BibleLanguage? explicitLanguage)
    {
        var accepted = new List<ReferenceBookCandidate>(candidates.Count);
        foreach (ReferenceBookCandidate candidate in candidates)
        {
            if (explicitLanguage is null
                || candidate.Language == explicitLanguage
                || (candidate.IsCustom && candidate.Language is null))
            {
                accepted.Add(candidate);
            }
        }

        return accepted;
    }

    private List<ReferenceBookCandidate> LookupNormalized(string normalized, BibleLanguage? explicitLanguage)
    {
        if (_candidatesByKey.TryGetValue(normalized, out List<ReferenceBookCandidate>? candidates))
        {
            List<ReferenceBookCandidate> accepted = Accepted(candidates, explicitLanguage);
            if (accepted.Count > 0)
            {
                return accepted;
            }
        }

        string withoutPeriods = Without(normalized, '.');
        if (_candidatesByKey.TryGetValue(withoutPeriods, out candidates))
        {
            List<ReferenceBookCandidate> accepted = Accepted(candidates, explicitLanguage);
            if (accepted.Count > 0)
            {
                return accepted;
            }
        }

        if (!EndsWithSpacedNumber(withoutPeriods)
            && _candidatesByKey.TryGetValue(Without(withoutPeriods, ' '), out candidates))
        {
            List<ReferenceBookCandidate> accepted = Accepted(candidates, explicitLanguage);
            if (accepted.Count > 0)
            {
                return accepted;
            }
        }

        return NoCandidates;
    }

    private void Register(string alias, BibleBook book, BibleLanguage? language, bool isCustom)
    {
        string normalized = NormalizeAlias(alias);
        if (normalized.Length == 0)
        {
            if (isCustom)
            {
                throw new ArgumentException($"An alias must not be empty: \"{alias}\"");
            }

            return;
        }

        var candidate = new ReferenceBookCandidate(book, alias, language, isCustom);
        int length = SignificantLength(normalized, 0, normalized.Length);
        if (length > _longestAlias)
        {
            _longestAlias = length;
        }

        string withoutPeriods = Without(normalized, '.');
        string compact = Without(withoutPeriods, ' ');
        Add(normalized, candidate);
        if (!ReferenceEquals(withoutPeriods, normalized))
        {
            Add(withoutPeriods, candidate);
        }

        if (!ReferenceEquals(compact, withoutPeriods))
        {
            Add(compact, candidate);
        }
    }

    private void Add(string key, ReferenceBookCandidate candidate)
    {
        if (!_candidatesByKey.TryGetValue(key, out List<ReferenceBookCandidate>? candidates))
        {
            candidates = new List<ReferenceBookCandidate>(1);
            _candidatesByKey[key] = candidates;
        }

        foreach (ReferenceBookCandidate existing in candidates)
        {
            if (existing.Book == candidate.Book
                && existing.Language == candidate.Language
                && existing.IsCustom == candidate.IsCustom)
            {
                return;
            }
        }

        candidates.Add(candidate);
    }
}
