using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Xunit;

namespace BibleIO.References.Tests;

public class BookAndLanguageTests
{
    [Fact]
    public void Books_are_ordered_singletons_with_identifiers()
    {
        Assert.Equal(83, BibleBook.Values.Count);
        Assert.Same(BibleBook.Genesis, BibleBook.Values[0]);
        Assert.Same(BibleBook.FourthMaccabees, BibleBook.Values[82]);
        Assert.Equal(Enumerable.Range(0, 83), BibleBook.Values.Select(book => book.Index));
        Assert.Equal("John", BibleBook.John.Name);
        Assert.Equal("jo", BibleBook.John.Abbreviation);
        Assert.Equal("1 Samuel", BibleBook.FirstSamuel.FullName);
        Assert.Equal("1Sam", BibleBook.FirstSamuel.OsisIdentifier);
        Assert.Equal("1SA", BibleBook.FirstSamuel.UsfmIdentifier);
        Assert.Equal("1 Samuel", BibleBook.FirstSamuel.ToString());
        Assert.True(BibleBook.Genesis.CompareTo(BibleBook.Exodus) < 0);
    }

    [Fact]
    public void Books_resolve_from_codes_and_machine_identifiers()
    {
        Assert.Same(BibleBook.Matthew, BibleBook.FromAbbreviation("MT"));
        Assert.Same(BibleBook.John, BibleBook.FromAbbreviation("jo"));
        Assert.Same(BibleBook.Jonah, BibleBook.FromAbbreviation("jon"));
        Assert.Same(BibleBook.Jonah, BibleBook.FromAbbreviation("jn"));
        Assert.Same(BibleBook.Jonah, BibleBook.LegacyAbbreviations["jn"]);
        Assert.False(BibleBook.TryFromAbbreviation("John", out _));
        Assert.False(BibleBook.TryFromAbbreviation(null, out _));
        Assert.Throws<ArgumentException>(() => BibleBook.FromAbbreviation("nope"));
        Assert.Same(BibleBook.FirstCorinthians, BibleBook.FromOsisIdentifier("1Cor"));
        Assert.Same(BibleBook.FirstCorinthians, BibleBook.FromUsfmIdentifier("1CO"));
        Assert.Throws<ArgumentException>(() => BibleBook.FromOsisIdentifier("1cor"));
        Assert.False(BibleBook.TryFromUsfmIdentifier("1co", out _));
        foreach (BibleBook book in BibleBook.Values)
        {
            Assert.Same(book, BibleBook.FromAbbreviation(book.Abbreviation));
            Assert.Same(book, BibleBook.FromOsisIdentifier(book.OsisIdentifier));
            Assert.Same(book, BibleBook.FromUsfmIdentifier(book.UsfmIdentifier));
            Assert.Same(book, typeof(BibleBook).GetField(book.Name)!.GetValue(null));
        }
    }

    [Fact]
    public void Languages_parse_names_codes_and_locale_tags()
    {
        Assert.Equal(19, BibleLanguage.Values.Count);
        Assert.Same(BibleLanguage.Auto, BibleLanguage.Values[0]);
        Assert.Same(BibleLanguage.French, BibleLanguage.Parse("fr"));
        Assert.Same(BibleLanguage.French, BibleLanguage.Parse(" French "));
        Assert.Same(BibleLanguage.French, BibleLanguage.Parse("FRA"));
        Assert.Same(BibleLanguage.Portuguese, BibleLanguage.Parse("pt-BR"));
        Assert.Same(BibleLanguage.Tagalog, BibleLanguage.Parse("fil"));
        Assert.Same(BibleLanguage.Auto, BibleLanguage.Parse("global"));
        Assert.False(BibleLanguage.TryParse("klingon", out _));
        Assert.False(BibleLanguage.TryParse("  ", out _));
        Assert.Throws<ArgumentException>(() => BibleLanguage.Parse(""));
        Assert.Throws<ArgumentException>(() => BibleLanguage.Parse("klingon"));
        Assert.True(BibleLanguage.Spanish.IsParsingSupported);
        Assert.False(BibleLanguage.Finnish.IsParsingSupported);
        Assert.Equal(new[] { "tagalog", "tagalog", "tl", "tgl", "fil" }, BibleLanguage.Tagalog.AllAliases);
        Assert.Equal("Spanish", BibleLanguage.Spanish.ToString());
        Assert.Equal(14, BookTerms.SupportedParsingLanguages.Count);
        Assert.Equal(12, BookTerms.AutoLanguagePrecedence.Count);
    }

    [Fact]
    public void Book_terms_expose_every_language_pack()
    {
        Assert.Equal("Juan", BookTerms.Names(BibleLanguage.Spanish, BibleBook.John)[0]);
        Assert.Contains("Jn", BookTerms.Abbreviations(BibleLanguage.Spanish, BibleBook.John));
        Assert.Contains("Gen", BookTerms.EnglishAliases(BibleBook.Genesis));
        Assert.Empty(BookTerms.Names(BibleLanguage.English, BibleBook.John));
        Assert.Empty(BookTerms.Names(BibleLanguage.Finnish, BibleBook.John));
        foreach (BibleLanguage language in BookTerms.AutoLanguagePrecedence)
        {
            Assert.All(BibleBook.Values, book => Assert.NotEmpty(BookTerms.Names(language, book)));
        }

        Assert.Throws<NotSupportedException>(
            () => ((IList<string>)BookTerms.Names(BibleLanguage.Spanish, BibleBook.John)).Add("x"));
    }
}

public class ReferenceModelTests
{
    private static readonly VerseRef John316 = new VerseRef(BibleBook.John, 3, 16);

    [Fact]
    public void Verse_constructor_validates_coordinates()
    {
        Assert.Throws<ArgumentNullException>(() => new VerseRef(null!, 1, 1));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 0, 1));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 1000, 1));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 1, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 1, 1000));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 1, 1, 'A'));
        Assert.Throws<ArgumentOutOfRangeException>(() => new VerseRef(BibleBook.John, 1, 1, '1'));
        Assert.Equal('z', new VerseRef(BibleBook.John, 999, 999, 'z').Subdivision);
    }

    [Fact]
    public void Verses_have_value_equality_and_ordering()
    {
        Assert.Equal(John316, new VerseRef(BibleBook.John, 3, 16));
        Assert.True(John316 == new VerseRef(BibleBook.John, 3, 16));
        Assert.True(John316 != John316.WithSubdivision('a'));
        Assert.Equal(John316.GetHashCode(), new VerseRef(BibleBook.John, 3, 16).GetHashCode());
        Assert.False(John316.Equals((object?)null));
        Reference asReference = John316;
        Assert.True(asReference == new VerseRef(BibleBook.John, 3, 16));

        var sorted = new List<VerseRef>
        {
            new VerseRef(BibleBook.John, 3, 6),
            new VerseRef(BibleBook.John, 3, 5, 'b'),
            new VerseRef(BibleBook.Genesis, 50, 1),
            new VerseRef(BibleBook.John, 3, 5),
            new VerseRef(BibleBook.John, 3, 5, 'a'),
            new VerseRef(BibleBook.John, 2, 99),
        };
        sorted.Sort();
        Assert.Equal(
            new[] { "Genesis 50:1", "John 2:99", "John 3:5", "John 3:5a", "John 3:5b", "John 3:6" },
            sorted.Select(verse => verse.DisplayString));
        Assert.True(sorted[2] < sorted[3]);
        Assert.True(sorted[3] >= sorted[3]);
        Assert.Equal(1, John316.CompareTo(null));
    }

    [Fact]
    public void Verse_copies_and_identifiers()
    {
        VerseRef verse = John316.WithSubdivision('a');
        Assert.Equal("16a", verse.Label);
        Assert.Equal("John 3:16a", verse.ToString());
        Assert.Equal("John.3.16!a", verse.OsisIdentifier);
        Assert.Equal("JHN 3:16a", verse.UsfmIdentifier);
        Assert.Equal(new VerseRef(BibleBook.Acts, 3, 17, 'a'), verse.With(book: BibleBook.Acts, verse: 17));
        Assert.Null(verse.WithSubdivision(null).Subdivision);
        Assert.Same(verse, verse.Start);
        Assert.Throws<ArgumentOutOfRangeException>(() => verse.With(chapter: 0));
    }

    [Fact]
    public void Ranges_must_ascend()
    {
        var range = new VerseRangeRef(John316, new VerseRef(BibleBook.Acts, 1, 2));
        Assert.Equal("John 3:16-Acts 1:2", range.DisplayString);
        Assert.Equal("John.3.16-Acts.1.2", range.OsisIdentifier);
        Assert.Equal("JHN-ACT 3:16-1:2", range.UsfmIdentifier);
        Assert.Same(John316, range.Start);
        Assert.Throws<ArgumentException>(() => new VerseRangeRef(John316, John316));
        Assert.Throws<ArgumentException>(() => new VerseRangeRef(John316, new VerseRef(BibleBook.John, 3, 15)));
        Assert.Equal(range, range.With());
        Assert.Equal("John 3:16-17", range.With(end: new VerseRef(BibleBook.John, 3, 17)).ToString());
        Assert.Equal("John 3:16a-16b", VerseRangeRef.Parse("John 3:16a-16b").ToString());
        Assert.NotEqual<Reference>(range, John316);
    }

    [Fact]
    public void Passages_validate_and_compare()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new ChapterPassage(BibleBook.John, 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => new ChapterPassage(BibleBook.John, 3, 3));
        Assert.Throws<ArgumentException>(() => new VersePassage());
        Assert.Throws<ArgumentException>(() => new PassageSequence(Array.Empty<Passage>()));
        Assert.Throws<ArgumentException>(() => new VersePassage(new Reference[] { null! }));

        var sequence = new PassageSequence(
            new BookPassage(BibleBook.Jude),
            new ChapterPassage(BibleBook.John, 3, 4),
            new VersePassage(John316, new VerseRef(BibleBook.John, 4, 1)));
        Assert.Equal("Jude; John 3-4; John 3:16,4:1", sequence.ToString());
        Assert.Equal("Jude John.3-John.4 John.3.16 John.4.1", sequence.OsisIdentifier);
        Assert.Equal("JUD; JHN 3-4; JHN 3:16,JHN 4:1", sequence.UsfmIdentifier);
        Assert.Equal(sequence, Passage.Parse("Jude; John 3-4; John 3:16,4:1"));
        Assert.Equal(sequence.GetHashCode(), Passage.Parse("Jude; John 3-4; John 3:16,4:1").GetHashCode());
        Assert.NotEqual<Passage>(sequence, new BookPassage(BibleBook.Jude));
        Assert.Throws<NotSupportedException>(() => ((IList<Passage>)sequence.Passages).Clear());
    }

    [Fact]
    public void Json_uses_the_stable_wire_shapes()
    {
        Assert.Equal(
            "{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":16}",
            John316.ToJson());
        Assert.Equal(
            "{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":16,\"subdivision\":\"a\"}",
            John316.WithSubdivision('a').ToJson());
        Assert.Equal(
            "{\"type\":\"chapter\",\"book\":\"jo\",\"startChapter\":3,\"endChapter\":null}",
            new ChapterPassage(BibleBook.John, 3).ToJson());
        Assert.Equal("{\"type\":\"book\",\"book\":\"jon\"}", new BookPassage(BibleBook.Jonah).ToJson());
    }

    [Fact]
    public void Json_reads_older_and_looser_shapes()
    {
        // No type, a book name instead of a code, and an explicit null subdivision.
        Assert.Equal(John316, VerseRef.FromJson("{\"book\":\"John\",\"chapter\":3,\"verse\":16,\"subdivision\":null}"));
        Assert.Equal(John316, VerseRef.FromJson("{\"book\":\" JO \",\"chapter\":3,\"verse\":16}"));
        Assert.Same(
            BibleBook.FirstSamuel,
            VerseRef.FromJson("{\"book\":\"firstSamuel\",\"chapter\":1,\"verse\":1}").Book);

        // Jonah's earlier stored code still loads, and is written as the new one.
        VerseRef jonah = VerseRef.FromJson("{\"book\":\"jn\",\"chapter\":1,\"verse\":1}");
        Assert.Same(BibleBook.Jonah, jonah.Book);
        Assert.Contains("\"jon\"", jonah.ToJson());
    }

    [Theory]
    [InlineData("[]")]
    [InlineData("{\"type\":\"nope\"}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":\"3\",\"verse\":16}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3.5,\"verse\":16}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":0}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":1,\"subdivision\":\"ab\"}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":1,\"subdivision\":\"A\"}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":1,\"subdivision\":5}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"zz\",\"chapter\":3,\"verse\":1}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"\",\"chapter\":3,\"verse\":1}")]
    [InlineData("{\"type\":\"range\",\"start\":{\"book\":\"jo\",\"chapter\":3,\"verse\":2},\"end\":{\"book\":\"jo\",\"chapter\":3,\"verse\":1}}")]
    [InlineData("{\"type\":\"range\",\"start\":5}")]
    [InlineData("not json")]
    public void Invalid_reference_json_is_a_format_error(string json)
    {
        Assert.Throws<ReferenceFormatException>(() => Reference.FromJson(json));
    }

    [Theory]
    [InlineData("{\"type\":\"chapter\",\"book\":\"jo\",\"startChapter\":3,\"endChapter\":\"4\"}")]
    [InlineData("{\"type\":\"chapter\",\"book\":\"jo\",\"startChapter\":3,\"endChapter\":2}")]
    [InlineData("{\"type\":\"verses\",\"selections\":[]}")]
    [InlineData("{\"type\":\"verses\",\"selections\":{}}")]
    [InlineData("{\"type\":\"sequence\",\"passages\":[1]}")]
    [InlineData("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":1}")]
    public void Invalid_passage_json_is_a_format_error(string json)
    {
        Assert.Throws<ReferenceFormatException>(() => Passage.FromJson(json));
    }

    [Fact]
    public void System_text_json_serializes_every_model()
    {
        var document = new Document(
            BibleBook.Jonah,
            BibleLanguage.Spanish,
            John316,
            VerseRangeRef.Parse("John 3:16-4:1"),
            Reference.Parse("Jude 1:5b"),
            Passage.Parse("John 3; Acts 2:1,3-4"),
            new ChapterPassage(BibleBook.John, 3),
            VerseLabel.Parse("5A"));
        string json = JsonSerializer.Serialize(document);
        Assert.StartsWith("{\"Book\":\"jon\",\"Language\":\"es\",\"Verse\":{\"type\":\"verse\"", json);
        Assert.Equal(document, JsonSerializer.Deserialize<Document>(json));
        Assert.Equal(
            new[] { John316 },
            JsonSerializer.Deserialize<VerseRef[]>("[" + John316.ToJson() + "]"));
        Assert.Throws<ReferenceFormatException>(
            () => JsonSerializer.Deserialize<ChapterPassage>(new BookPassage(BibleBook.John).ToJson()));
    }

    [Fact]
    public void Verse_labels_keep_their_source()
    {
        VerseLabel label = VerseLabel.Parse(" 5A\u20136b ");
        Assert.Equal(" 5A\u20136b ", label.Source);
        Assert.Equal("5a-6b", label.DisplayString);
        Assert.Equal("5a-6b", label.ToString());
        Assert.True(label.IsCombined);
        Assert.Equal((5, 'a', 6, 'b'), (label.StartVerse, label.StartSubdivision, label.EndVerse, label.EndSubdivision));
        Assert.Equal("John 1:5a-6b", label.ToReference(BibleBook.John, 1).ToString());
        Assert.IsType<VerseRef>(VerseLabel.Parse("7").ToReference(BibleBook.John, 1));
        Assert.NotEqual(VerseLabel.Parse("5a"), VerseLabel.Parse("5A"));
        Assert.True(VerseLabel.Parse("5a") == VerseLabel.Parse("5a"));
        Assert.Equal("{\"label\":\"5A\"}", VerseLabel.Parse("5A").ToJson());
        Assert.False(VerseLabel.TryParse("5-4", out _));
        Assert.False(VerseLabel.TryParse(null, out _));
        Assert.Equal(
            ReferenceParseErrorCode.SameBookRangeNotAscending,
            VerseLabel.ParseDetailed("5b-5a").Error!.Code);
        Assert.Equal(ReferenceParseErrorCode.EmptyReference, VerseLabel.ParseDetailed(" ").Error!.Code);
        Assert.Equal("5 - 6", VerseLabel.ParseDetailed("5  -  6").Metadata!.NormalizedInput);
        Assert.Throws<ReferenceFormatException>(() => VerseLabel.FromJson("{\"label\":5}"));
        Assert.Throws<ReferenceParseException>(() => VerseLabel.FromJson("{\"label\":\"x\"}"));
    }

    private sealed record Document(
        BibleBook Book,
        BibleLanguage Language,
        VerseRef Verse,
        VerseRangeRef Range,
        Reference Reference,
        Passage Passage,
        ChapterPassage Chapter,
        VerseLabel Label);
}
