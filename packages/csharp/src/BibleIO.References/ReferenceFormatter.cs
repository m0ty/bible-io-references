using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;

namespace BibleIO.References;

/// <summary>How book names are written.</summary>
public enum ReferenceBookNameStyle
{
    /// <summary>A localized full name, such as <c>Juan</c>.</summary>
    Long,

    /// <summary>A localized abbreviation, such as <c>Jn</c>.</summary>
    Short,
}

/// <summary>Formats parsed references with localized book names.</summary>
/// <remarks>
/// Full names use the first registered name. Abbreviations use the shortest
/// registered term, with registration order breaking ties. Formatting falls
/// back to English when the language is <see cref="BibleLanguage.Auto"/> or
/// has no registered data.
/// </remarks>
public sealed class ReferenceFormatter
{
    /// <summary>Creates a formatter with deterministic English defaults.</summary>
    /// <param name="language">The output language. Defaults to English.</param>
    /// <param name="bookNameStyle">Whether book names are written in long or short form.</param>
    /// <param name="compactRanges">
    /// Whether repeated range components are omitted: a same-chapter range is
    /// <c>John 3:16-17</c> when compact and <c>John 3:16-John 3:17</c> otherwise.
    /// </param>
    public ReferenceFormatter(
        BibleLanguage? language = null,
        ReferenceBookNameStyle bookNameStyle = ReferenceBookNameStyle.Long,
        bool compactRanges = true)
    {
        Language = language ?? BibleLanguage.English;
        BookNameStyle = bookNameStyle;
        CompactRanges = compactRanges;
    }

    /// <summary>The requested output language.</summary>
    public BibleLanguage Language { get; }

    /// <summary>Whether book names are written in long or short form.</summary>
    public ReferenceBookNameStyle BookNameStyle { get; }

    /// <summary>Whether repeated range components are omitted.</summary>
    public bool CompactRanges { get; }

    /// <summary>Formats a verse or range according to this formatter's options.</summary>
    public string Format(Reference reference)
    {
        if (reference is null)
        {
            throw new ArgumentNullException(nameof(reference));
        }

        return reference is VerseRangeRef range ? FormatRange(range) : FormatVerse((VerseRef)reference);
    }

    /// <summary>Formats a whole-book, chapter, verse-selection, or sequence passage.</summary>
    public string Format(Passage passage)
    {
        switch (passage ?? throw new ArgumentNullException(nameof(passage)))
        {
            case BookPassage book:
                return FormatBookName(book.Book);
            case ChapterPassage chapter:
                string start = $"{FormatBookName(chapter.Book)} {VerseRef.Number(chapter.StartChapter)}";
                return chapter.EndChapter is int end ? $"{start}-{VerseRef.Number(end)}" : start;
            case VersePassage verses:
                return FormatVersePassage(verses);
            default:
                return string.Join("; ", ((PassageSequence)passage).Passages.Select(Format));
        }
    }

    /// <summary>Returns the localized display name for <paramref name="book"/>.</summary>
    public string FormatBookName(BibleBook book)
    {
        if (book is null)
        {
            throw new ArgumentNullException(nameof(book));
        }

        if (Language != BibleLanguage.Auto && Language.IsParsingSupported)
        {
            IReadOnlyList<string> terms = BookNameStyle == ReferenceBookNameStyle.Long
                ? BookTerms.Names(Language, book)
                : BookTerms.Abbreviations(Language, book);
            string? chosen = null;
            foreach (string term in terms)
            {
                if (Text.IsBlank(term))
                {
                    continue;
                }

                if (BookNameStyle == ReferenceBookNameStyle.Long)
                {
                    return term;
                }

                if (chosen is null || term.Length < chosen.Length)
                {
                    chosen = term;
                }
            }

            if (chosen is not null)
            {
                return chosen;
            }
        }

        return BookNameStyle == ReferenceBookNameStyle.Long ? book.FullName : book.Abbreviation;
    }

    private string FormatVerse(VerseRef reference) =>
        $"{FormatBookName(reference.Book)} {VerseRef.Number(reference.Chapter)}:{reference.Label}";

    private string FormatRange(VerseRangeRef reference)
    {
        VerseRef start = reference.Start;
        VerseRef end = reference.End;
        if (!CompactRanges || start.Book != end.Book)
        {
            return $"{FormatVerse(start)}-{FormatVerse(end)}";
        }

        return start.Chapter == end.Chapter
            ? $"{FormatVerse(start)}-{end.Label}"
            : $"{FormatVerse(start)}-{VerseRef.Number(end.Chapter)}:{end.Label}";
    }

    private string FormatVersePassage(VersePassage passage)
    {
        IReadOnlyList<Reference> selections = passage.Selections;
        if (!CompactRanges || selections.Count == 1)
        {
            return string.Join(",", selections.Select(Format));
        }

        VerseRef anchor = selections[0].Start;
        var output = new StringBuilder(Format(selections[0]));
        for (int index = 1; index < selections.Count; index++)
        {
            output.Append(',');
            output.Append(
                selections[index] is VerseRangeRef range
                    ? RelativeRange(range, anchor)
                    : RelativeVerse((VerseRef)selections[index], anchor));
        }

        return output.ToString();
    }

    private string RelativeVerse(VerseRef verse, VerseRef anchor)
    {
        if (verse.Book != anchor.Book)
        {
            return FormatVerse(verse);
        }

        return verse.Chapter == anchor.Chapter ? verse.Label : $"{VerseRef.Number(verse.Chapter)}:{verse.Label}";
    }

    private string RelativeRange(VerseRangeRef range, VerseRef anchor)
    {
        VerseRef start = range.Start;
        VerseRef end = range.End;
        if (start.Book != anchor.Book || end.Book != anchor.Book)
        {
            return FormatRange(range);
        }

        string startText = start.Chapter == anchor.Chapter
            ? start.Label
            : $"{VerseRef.Number(start.Chapter)}:{start.Label}";
        string endText = start.Chapter == end.Chapter
            ? end.Label
            : $"{VerseRef.Number(end.Chapter)}:{end.Label}";
        return $"{startText}-{endText}";
    }
}
