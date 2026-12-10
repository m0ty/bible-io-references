using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Text.Json.Serialization;

namespace BibleIO.References;

/// <summary>
/// One of the 83 supported Bible books.
/// </summary>
/// <remarks>
/// <para>
/// The inventory covers the Protestant canon, the Catholic deuterocanonical
/// books and additional Eastern Orthodox books. It is not a claim that every
/// edition includes every book.
/// </para>
/// <para>
/// Each book is a single shared instance, such as <see cref="John"/>, so books
/// can be compared with <c>==</c>.
/// </para>
/// </remarks>
/// <example>
/// <code>
/// BibleBook.John.FullName;            // "John"
/// BibleBook.John.Abbreviation;        // "jo"
/// BibleBook.FromAbbreviation("mt");   // BibleBook.Matthew
/// </code>
/// </example>
[JsonConverter(typeof(BibleBookJsonConverter))]
public sealed partial class BibleBook : IComparable<BibleBook>
{
    private BibleBook(int index, string name, string abbreviation, string fullName, string osis, string usfm)
    {
        Index = index;
        Name = name;
        Abbreviation = abbreviation;
        FullName = fullName;
        OsisIdentifier = osis;
        UsfmIdentifier = usfm;
    }

    /// <summary>Every book in canonical order.</summary>
    public static IReadOnlyList<BibleBook> Values => Lookup.Values;

    /// <summary>
    /// Compact codes written by earlier versions that now read differently.
    /// </summary>
    /// <remarks>
    /// Jonah's code was <c>jn</c> before it became <c>jon</c>. As a stored code,
    /// such as a JSON <c>book</c> value or a <see cref="FromAbbreviation"/>
    /// argument, <c>jn</c> still means Jonah so that existing data keeps
    /// loading. Typed text is different: the reference parsers read
    /// <c>Jn 3:16</c> as John.
    /// </remarks>
    public static IReadOnlyDictionary<string, BibleBook> LegacyAbbreviations => Lookup.Legacy;

    /// <summary>Position in canonical order, starting at 0.</summary>
    public int Index { get; }

    /// <summary>The member name, such as <c>John</c> or <c>FirstSamuel</c>.</summary>
    public string Name { get; }

    /// <summary>The compact code, such as <c>gn</c>, <c>mt</c> or <c>jo</c>.</summary>
    public string Abbreviation { get; }

    /// <summary>The English name, such as <c>Genesis</c> or <c>1 Samuel</c>.</summary>
    public string FullName { get; }

    /// <summary>The case-sensitive OSIS book identifier, such as <c>John</c> or <c>1Cor</c>.</summary>
    public string OsisIdentifier { get; }

    /// <summary>The case-sensitive USFM book identifier, such as <c>JHN</c> or <c>1CO</c>.</summary>
    public string UsfmIdentifier { get; }

    /// <summary>Returns the book for a compact code, ignoring case.</summary>
    /// <remarks>
    /// Only compact codes are accepted: <c>gn</c>, <c>mt</c>, <c>jo</c>,
    /// <c>jon</c> (Jonah; the earlier code <c>jn</c> is still accepted). Use
    /// <see cref="ReferenceParser.TryParseBook(string, out BibleBook, BibleLanguage)"/>
    /// for names and abbreviations as people type them.
    /// </remarks>
    /// <exception cref="ArgumentException">The code is not recognized.</exception>
    public static BibleBook FromAbbreviation(string abbreviation)
    {
        if (abbreviation is null)
        {
            throw new ArgumentNullException(nameof(abbreviation));
        }

        if (!TryFromAbbreviation(abbreviation, out BibleBook? book))
        {
            throw new ArgumentException($"Unknown Bible book abbreviation: {abbreviation}", nameof(abbreviation));
        }

        return book;
    }

    /// <summary>
    /// Looks up a compact code like <see cref="FromAbbreviation"/>, returning
    /// <see langword="false"/> for an unknown code.
    /// </summary>
    public static bool TryFromAbbreviation(string? abbreviation, [NotNullWhen(true)] out BibleBook? book)
    {
        book = null;
        return abbreviation is not null && Lookup.ByAbbreviation.TryGetValue(Text.ToLower(abbreviation), out book);
    }

    /// <summary>Resolves an exact, case-sensitive OSIS book identifier such as <c>1Cor</c>.</summary>
    /// <exception cref="ArgumentException">The identifier is not a canonical OSIS book.</exception>
    public static BibleBook FromOsisIdentifier(string identifier)
    {
        if (!TryFromOsisIdentifier(identifier, out BibleBook? book))
        {
            throw new ArgumentException(
                $"Unknown or non-canonical OSIS book identifier: {identifier}",
                nameof(identifier));
        }

        return book;
    }

    /// <summary>Resolves an exact OSIS book identifier, returning <see langword="false"/> when it is unknown.</summary>
    public static bool TryFromOsisIdentifier(string? identifier, [NotNullWhen(true)] out BibleBook? book)
    {
        book = null;
        return identifier is not null && Lookup.ByOsis.TryGetValue(identifier, out book);
    }

    /// <summary>Resolves an exact, case-sensitive USFM book identifier such as <c>1CO</c>.</summary>
    /// <exception cref="ArgumentException">The identifier is not a canonical USFM book.</exception>
    public static BibleBook FromUsfmIdentifier(string identifier)
    {
        if (!TryFromUsfmIdentifier(identifier, out BibleBook? book))
        {
            throw new ArgumentException(
                $"Unknown or non-canonical USFM book identifier: {identifier}",
                nameof(identifier));
        }

        return book;
    }

    /// <summary>Resolves an exact USFM book identifier, returning <see langword="false"/> when it is unknown.</summary>
    public static bool TryFromUsfmIdentifier(string? identifier, [NotNullWhen(true)] out BibleBook? book)
    {
        book = null;
        return identifier is not null && Lookup.ByUsfm.TryGetValue(identifier, out book);
    }

    /// <summary>Orders books by their canonical position.</summary>
    public int CompareTo(BibleBook? other) => other is null ? 1 : Index.CompareTo(other.Index);

    /// <summary>Returns the English name, such as <c>John</c>.</summary>
    public override string ToString() => FullName;

    /// <summary>Reads a stored <c>book</c> value: a compact code, member name or English name.</summary>
    internal static BibleBook? FromStoredName(string value) =>
        Lookup.ByStoredName.TryGetValue(Text.ToLower(Text.Trim(value)), out BibleBook? book) ? book : null;

    // A nested class, so that the tables are built after every book exists.
    private static class Lookup
    {
        internal static readonly IReadOnlyList<BibleBook> Values = new ReadOnlyCollection<BibleBook>(AllBooks);

        internal static readonly IReadOnlyDictionary<string, BibleBook> Legacy =
            new ReadOnlyDictionary<string, BibleBook>(
                new Dictionary<string, BibleBook>(StringComparer.Ordinal) { ["jn"] = Jonah });

        internal static readonly Dictionary<string, BibleBook> ByAbbreviation = BuildAbbreviations();
        internal static readonly Dictionary<string, BibleBook> ByOsis = Build(book => book.OsisIdentifier);
        internal static readonly Dictionary<string, BibleBook> ByUsfm = Build(book => book.UsfmIdentifier);
        internal static readonly Dictionary<string, BibleBook> ByStoredName = BuildStoredNames();

        private static Dictionary<string, BibleBook> Build(Func<BibleBook, string> key)
        {
            var result = new Dictionary<string, BibleBook>(StringComparer.Ordinal);
            foreach (BibleBook book in AllBooks)
            {
                result[key(book)] = book;
            }

            return result;
        }

        private static Dictionary<string, BibleBook> BuildAbbreviations()
        {
            Dictionary<string, BibleBook> result = Build(book => book.Abbreviation);
            foreach (KeyValuePair<string, BibleBook> entry in Legacy)
            {
                result[entry.Key] = entry.Value;
            }

            return result;
        }

        // The first book in canonical order keeps a shared spelling.
        private static Dictionary<string, BibleBook> BuildStoredNames()
        {
            var result = new Dictionary<string, BibleBook>(StringComparer.Ordinal);
            foreach (BibleBook book in AllBooks)
            {
                foreach (string name in new[] { book.Abbreviation, book.Name, book.FullName })
                {
                    string key = Text.ToLower(name);
                    if (!result.ContainsKey(key))
                    {
                        result[key] = book;
                    }
                }
            }

            // Data stored by earlier versions keeps its meaning.
            foreach (KeyValuePair<string, BibleBook> entry in Legacy)
            {
                if (!result.ContainsKey(entry.Key))
                {
                    result[entry.Key] = entry.Value;
                }
            }

            return result;
        }
    }
}
