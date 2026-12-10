using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;

namespace BibleIO.References;

/// <summary>
/// The bundled book names and abbreviations of every language pack.
/// </summary>
/// <example>
/// <code>
/// BookTerms.Names(BibleLanguage.Spanish, BibleBook.John);         // ["Juan"]
/// BookTerms.Abbreviations(BibleLanguage.Spanish, BibleBook.John); // ["Jn", ...]
/// </code>
/// </example>
public static class BookTerms
{
    private static readonly IReadOnlyList<string> Empty = new ReadOnlyCollection<string>(new string[0]);

    private static readonly Dictionary<BibleLanguage, ReadOnlyCollection<string>[]> NameTables =
        new Dictionary<BibleLanguage, ReadOnlyCollection<string>[]>
        {
            [BibleLanguage.Arabic] = Wrap(GeneratedBookTerms.ArabicNames),
            [BibleLanguage.Chinese] = Wrap(GeneratedBookTerms.ChineseNames),
            [BibleLanguage.Hebrew] = Wrap(GeneratedBookTerms.HebrewNames),
            [BibleLanguage.Hindi] = Wrap(GeneratedBookTerms.HindiNames),
            [BibleLanguage.Indonesian] = Wrap(GeneratedBookTerms.IndonesianNames),
            [BibleLanguage.Korean] = Wrap(GeneratedBookTerms.KoreanNames),
            [BibleLanguage.Tagalog] = Wrap(GeneratedBookTerms.TagalogNames),
            [BibleLanguage.Spanish] = Wrap(GeneratedBookTerms.SpanishNames),
            [BibleLanguage.French] = Wrap(GeneratedBookTerms.FrenchNames),
            [BibleLanguage.German] = Wrap(GeneratedBookTerms.GermanNames),
            [BibleLanguage.Russian] = Wrap(GeneratedBookTerms.RussianNames),
            [BibleLanguage.Portuguese] = Wrap(GeneratedBookTerms.PortugueseNames),
        };

    private static readonly Dictionary<BibleLanguage, ReadOnlyCollection<string>[]> AbbreviationTables =
        new Dictionary<BibleLanguage, ReadOnlyCollection<string>[]>
        {
            [BibleLanguage.Arabic] = Wrap(GeneratedBookTerms.ArabicAbbreviations),
            [BibleLanguage.Chinese] = Wrap(GeneratedBookTerms.ChineseAbbreviations),
            [BibleLanguage.Hebrew] = Wrap(GeneratedBookTerms.HebrewAbbreviations),
            [BibleLanguage.Hindi] = Wrap(GeneratedBookTerms.HindiAbbreviations),
            [BibleLanguage.Indonesian] = Wrap(GeneratedBookTerms.IndonesianAbbreviations),
            [BibleLanguage.Korean] = Wrap(GeneratedBookTerms.KoreanAbbreviations),
            [BibleLanguage.Tagalog] = Wrap(GeneratedBookTerms.TagalogAbbreviations),
            [BibleLanguage.Spanish] = Wrap(GeneratedBookTerms.SpanishAbbreviations),
            [BibleLanguage.French] = Wrap(GeneratedBookTerms.FrenchAbbreviations),
            [BibleLanguage.German] = Wrap(GeneratedBookTerms.GermanAbbreviations),
            [BibleLanguage.Russian] = Wrap(GeneratedBookTerms.RussianAbbreviations),
            [BibleLanguage.Portuguese] = Wrap(GeneratedBookTerms.PortugueseAbbreviations),
        };

    private static readonly ReadOnlyCollection<string>[] EnglishAliasTable =
        Wrap(GeneratedBookTerms.EnglishAliases);

    /// <summary>
    /// Languages accepted by the reference parser, in
    /// <see cref="BibleLanguage.Values"/> order: <see cref="BibleLanguage.Auto"/>,
    /// English and every language with bundled book names.
    /// </summary>
    public static IReadOnlyList<BibleLanguage> SupportedParsingLanguages { get; } = BuildSupported();

    /// <summary>
    /// The order in which bundled languages are tried in auto mode, after
    /// English and any preferred languages.
    /// </summary>
    public static IReadOnlyList<BibleLanguage> AutoLanguagePrecedence { get; } =
        new ReadOnlyCollection<BibleLanguage>(new[]
        {
            BibleLanguage.Arabic,
            BibleLanguage.Chinese,
            BibleLanguage.French,
            BibleLanguage.German,
            BibleLanguage.Hebrew,
            BibleLanguage.Hindi,
            BibleLanguage.Indonesian,
            BibleLanguage.Korean,
            BibleLanguage.Portuguese,
            BibleLanguage.Russian,
            BibleLanguage.Spanish,
            BibleLanguage.Tagalog,
        });

    /// <summary>
    /// The names of <paramref name="book"/> in <paramref name="language"/>,
    /// preferred spelling first.
    /// </summary>
    /// <returns>
    /// An empty list for <see cref="BibleLanguage.Auto"/>, for English (whose
    /// name is <see cref="BibleBook.FullName"/>) and for languages without
    /// bundled data.
    /// </returns>
    public static IReadOnlyList<string> Names(BibleLanguage language, BibleBook book) =>
        Terms(NameTables, language, book);

    /// <summary>
    /// The abbreviations of <paramref name="book"/> in
    /// <paramref name="language"/>, in registration order.
    /// </summary>
    /// <returns>An empty list when <see cref="Names"/> would return one.</returns>
    public static IReadOnlyList<string> Abbreviations(BibleLanguage language, BibleBook book) =>
        Terms(AbbreviationTables, language, book);

    /// <summary>
    /// English names and abbreviations accepted in addition to the book's
    /// full name and compact code. They are used for parsing only.
    /// </summary>
    public static IReadOnlyList<string> EnglishAliases(BibleBook book)
    {
        if (book is null)
        {
            throw new ArgumentNullException(nameof(book));
        }

        return EnglishAliasTable[book.Index];
    }

    private static IReadOnlyList<string> Terms(
        Dictionary<BibleLanguage, ReadOnlyCollection<string>[]> tables,
        BibleLanguage language,
        BibleBook book)
    {
        if (language is null)
        {
            throw new ArgumentNullException(nameof(language));
        }

        if (book is null)
        {
            throw new ArgumentNullException(nameof(book));
        }

        return tables.TryGetValue(language, out ReadOnlyCollection<string>[]? table) ? table[book.Index] : Empty;
    }

    private static ReadOnlyCollection<string>[] Wrap(string[][] table)
    {
        if (table.Length != BibleBook.Values.Count)
        {
            throw new InvalidOperationException("Generated book terms do not match the book inventory.");
        }

        var result = new ReadOnlyCollection<string>[table.Length];
        for (int index = 0; index < table.Length; index++)
        {
            result[index] = new ReadOnlyCollection<string>(table[index]);
        }

        return result;
    }

    private static IReadOnlyList<BibleLanguage> BuildSupported()
    {
        var result = new List<BibleLanguage>();
        foreach (BibleLanguage language in BibleLanguage.Values)
        {
            if (language.IsParsingSupported)
            {
                result.Add(language);
            }
        }

        return new ReadOnlyCollection<BibleLanguage>(result);
    }
}
