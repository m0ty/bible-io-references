using System;
using System.Text.RegularExpressions;

namespace BibleIO.References;

/// <summary>Parsing of OSIS and USFM reference identifiers.</summary>
internal static class MachineIdentifiers
{
    private static readonly Regex OsisReference = new Regex(
        @"^([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?"
        + @"(?:-([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?)?\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex UsfmSameBookReference = new Regex(
        @"^([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?(?:-(?:([0-9]+):)?([0-9]+)([a-z])?)?\z",
        RegexOptions.CultureInvariant);

    private static readonly Regex UsfmCrossBookReference = new Regex(
        @"^([A-Z1-4]{3})-([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?-([0-9]+):([0-9]+)([a-z])?\z",
        RegexOptions.CultureInvariant);

    internal static Reference FromOsis(string identifier)
    {
        Match match = OsisReference.Match(identifier ?? throw new ArgumentNullException(nameof(identifier)));
        if (!match.Success)
        {
            throw new ReferenceFormatException(
                "Invalid OSIS reference identifier; expected BOOK.CHAPTER.VERSE or "
                + "BOOK.CHAPTER.VERSE-BOOK.CHAPTER.VERSE",
                identifier);
        }

        GroupCollection g = match.Groups;
        VerseRef start = Endpoint(identifier, "OSIS", g[1].Value, g[2].Value, g[3].Value, g[4]);
        if (!g[5].Success)
        {
            return start;
        }

        VerseRef end = Endpoint(identifier, "OSIS", g[5].Value, g[6].Value, g[7].Value, g[8]);
        return CheckedRange(start, end, identifier, "OSIS");
    }

    internal static Reference FromUsfm(string identifier)
    {
        Match cross = UsfmCrossBookReference.Match(identifier ?? throw new ArgumentNullException(nameof(identifier)));
        GroupCollection g = cross.Groups;
        if (cross.Success)
        {
            VerseRef crossStart = Endpoint(identifier, "USFM", g[1].Value, g[3].Value, g[4].Value, g[5]);
            VerseRef crossEnd = Endpoint(identifier, "USFM", g[2].Value, g[6].Value, g[7].Value, g[8]);
            return CheckedRange(crossStart, crossEnd, identifier, "USFM");
        }

        Match match = UsfmSameBookReference.Match(identifier);
        if (!match.Success)
        {
            throw new ReferenceFormatException(
                "Invalid USFM reference identifier; expected BOOK CHAPTER:VERSE, "
                + "BOOK CHAPTER:VERSE-VERSE, BOOK CHAPTER:VERSE-CHAPTER:VERSE, or "
                + "BOOK-BOOK CHAPTER:VERSE-CHAPTER:VERSE",
                identifier);
        }

        g = match.Groups;
        string book = g[1].Value;
        VerseRef start = Endpoint(identifier, "USFM", book, g[2].Value, g[3].Value, g[4]);
        if (!g[6].Success)
        {
            return start;
        }

        VerseRef end = Endpoint(identifier, "USFM", book, g[5].Success ? g[5].Value : g[2].Value, g[6].Value, g[7]);
        return CheckedRange(start, end, identifier, "USFM");
    }

    private static VerseRef Endpoint(
        string source,
        string format,
        string bookIdentifier,
        string chapterToken,
        string verseToken,
        Group subdivision)
    {
        BibleBook? book;
        bool known = format == "OSIS"
            ? BibleBook.TryFromOsisIdentifier(bookIdentifier, out book)
            : BibleBook.TryFromUsfmIdentifier(bookIdentifier, out book);
        if (!known)
        {
            throw new ReferenceFormatException(
                $"Invalid {format} reference identifier: unknown or non-canonical {format} book identifier: {bookIdentifier}",
                source);
        }

        int chapter = Coordinate(chapterToken, Reference.MaxChapterNumber);
        int verse = Coordinate(verseToken, Reference.MaxVerseNumber);
        if (chapter < 0 || verse < 0)
        {
            throw new ReferenceFormatException(
                $"Invalid {format} reference identifier: chapter and verse must be between 1 and "
                + $"{VerseRef.Number(Reference.MaxChapterNumber)}",
                source);
        }

        return new VerseRef(book!, chapter, verse, subdivision.Success ? subdivision.Value[0] : (char?)null);
    }

    // Returns -1 for a number outside 1..maximum, however many digits it has.
    private static int Coordinate(string token, int maximum)
    {
        int value = 0;
        foreach (char digit in token)
        {
            value = (value * 10) + (digit - '0');
            if (value > maximum)
            {
                return -1;
            }
        }

        return value == 0 ? -1 : value;
    }

    private static VerseRangeRef CheckedRange(VerseRef start, VerseRef end, string source, string format)
    {
        if (start.CompareTo(end) >= 0)
        {
            throw new ReferenceFormatException(
                $"Invalid {format} reference identifier: end must come after start",
                source);
        }

        return new VerseRangeRef(start, end);
    }
}
