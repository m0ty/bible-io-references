using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using Xunit;

namespace BibleIO.References.Tests;

public class ParserTests
{
    [Theory]
    [InlineData("John 3:16", "John 3:16")]
    [InlineData("  john3.16  ", "John 3:16")]
    [InlineData("1 Jn. 4:8", "1 John 4:8")]
    [InlineData("II Cor 5:17", "2 Corinthians 5:17")]
    [InlineData("Second Corinthians 5:17", "2 Corinthians 5:17")]
    [InlineData("Jn 3:16A", "John 3:16a")]
    [InlineData("Jon 1:1", "Jonah 1:1")]
    [InlineData("John 3:16\u201317", "John 3:16-17")]
    [InlineData("John 3:16-4:1", "John 3:16-4:1")]
    [InlineData("John 21:25 - Acts 1:2", "John 21:25-Acts 1:2")]
    [InlineData("Juan \u0663\uff1a\u0661\u0666", "John 3:16")]
    [InlineData("Ps 23:1", "Psalms 23:1")]
    public void Parses_references(string text, string display)
    {
        Assert.Equal(display, Reference.Parse(text).DisplayString);
        Assert.True(Reference.TryParse(text, out Reference? reference));
        Assert.Equal(display, reference.ToString());
    }

    [Theory]
    [InlineData("", ReferenceParseErrorCode.EmptyReference)]
    [InlineData("   ", ReferenceParseErrorCode.EmptyReference)]
    [InlineData("John", ReferenceParseErrorCode.PatternMismatch)]
    [InlineData("Nobody 3:16", ReferenceParseErrorCode.UnknownBook)]
    [InlineData("John 0:1", ReferenceParseErrorCode.NonPositiveNumericToken)]
    [InlineData("John 1000:1", ReferenceParseErrorCode.NumericTokenOutOfRange)]
    [InlineData("John 3:99999999999999999999", ReferenceParseErrorCode.NumericTokenOutOfRange)]
    [InlineData("John 3:16-15", ReferenceParseErrorCode.SameBookRangeNotAscending)]
    [InlineData("Acts 1:1-John 1:1", ReferenceParseErrorCode.CrossBookRangeNotAscending)]
    public void Reports_stable_error_codes(string text, ReferenceParseErrorCode code)
    {
        ReferenceParseException error = Assert.Throws<ReferenceParseException>(() => Reference.Parse(text));
        Assert.Equal(code, error.Code);
        Assert.Equal(ReferenceParseException.NameOf(code), error.CodeName);
        Assert.StartsWith(error.CodeName, error.Message);
        Assert.IsAssignableFrom<FormatException>(error);
        Assert.False(Reference.TryParse(text, out _));
        ParseResult<Reference> result = Reference.ParseDetailed(text);
        Assert.False(result.IsSuccess);
        Assert.Null(result.Value);
        Assert.Null(result.Metadata);
        Assert.Equal(code, result.Error.Code);
        Assert.Throws<ReferenceParseException>(() => result.GetValueOrThrow());
    }

    [Fact]
    public void Every_error_code_has_a_snake_case_name()
    {
        string[] names = Enum.GetValues<ReferenceParseErrorCode>().Select(ReferenceParseException.NameOf).ToArray();
        Assert.Equal(12, names.Distinct().Count());
        Assert.All(names, name => Assert.Matches("^[a-z_]+$", name));
        Assert.Equal("unknown_book", ReferenceParseException.NameOf(ReferenceParseErrorCode.UnknownBook));
    }

    [Fact]
    public void Verse_and_range_entry_points_are_strict()
    {
        Assert.Equal(16, VerseRef.Parse("John 3:16").Verse);
        Assert.False(VerseRef.TryParse("John 3:16-17", out _));
        Assert.True(VerseRangeRef.TryParse("John 3:16-17", out VerseRangeRef? range));
        Assert.Equal(17, range.End.Verse);
        Assert.False(VerseRangeRef.TryParse("John 3:16", out _));
        Assert.True(VerseRef.ParseDetailed("Jn 3:16").IsSuccess);
        Assert.False(VerseRangeRef.ParseDetailed("Jn 3:16").IsSuccess);
        Assert.Throws<ArgumentNullException>(() => Reference.Parse(null!));
        Assert.False(Reference.TryParse(null, out _));
        Assert.False(Passage.TryParse(null, out _));
    }

    [Fact]
    public void Languages_can_be_selected_or_detected()
    {
        Assert.Same(BibleBook.John, VerseRef.Parse("Juan 3:16").Book);
        Assert.Same(BibleBook.John, VerseRef.Parse("Juan 3:16", BibleLanguage.Spanish).Book);
        Assert.False(VerseRef.TryParse("Juan 3:16", BibleLanguage.English, out _));
        Assert.Same(BibleBook.Jonah, VerseRef.Parse("Jn 1:1", BibleLanguage.Portuguese).Book);
        Assert.Same(BibleBook.John, VerseRef.Parse("Jn 1:1", BibleLanguage.Auto).Book);
        Assert.Equal(
            ReferenceParseErrorCode.UnsupportedLanguage,
            Reference.ParseDetailed("John 3:16", BibleLanguage.Finnish).Error!.Code);

        ParseResult<Reference> result = Reference.ParseDetailed("  \u05d9\u05d5\u05d7\u05e0\u05df   3:16 ");
        Assert.True(result.IsSuccess);
        Assert.Same(BibleLanguage.Hebrew, result.Metadata.DetectedLanguage);
        Assert.Equal("\u05d9\u05d5\u05d7\u05e0\u05df 3:16", result.Metadata.NormalizedInput);
        Assert.Equal("\u05d9\u05d5\u05d7\u05e0\u05df", result.Metadata.BookMatches[0].Input);
    }

    [Fact]
    public void Metadata_reports_alternatives_and_serializes()
    {
        ParseResult<Reference> result = Reference.ParseDetailed("Jn 3:16");
        Assert.True(result.IsSuccess);
        ReferenceBookTokenMatch match = Assert.Single(result.Metadata.BookMatches);
        Assert.Same(BibleBook.John, match.Selected.Book);
        Assert.Same(BibleLanguage.English, match.DetectedLanguage);
        Assert.True(match.IsAmbiguous);
        Assert.True(result.Metadata.HasAmbiguity);
        Assert.Contains(result.Metadata.AlternateMatches, candidate => candidate.Book == BibleBook.Jonah);
        Assert.StartsWith("{\"normalizedInput\":\"Jn 3:16\",\"detectedLanguage\":\"en\"", result.Metadata.ToJson());
        Assert.Equal(result.Metadata, Reference.ParseDetailed("Jn  3:16").Metadata);
        Assert.NotEqual(result.Metadata, ReferenceParseMetadata.Empty);
        Assert.Equal(
            new[] { BibleLanguage.English, BibleLanguage.Spanish },
            Reference.ParseDetailed("John 1:1-Hechos 1:1").Metadata!.DetectedLanguages);
        Assert.Null(Reference.ParseDetailed("John 1:1-Hechos 1:1").Metadata!.DetectedLanguage);
    }

    [Fact]
    public void Custom_aliases_and_priorities_are_configurable()
    {
        var parser = new ReferenceParser(new ReferenceParserOptions
        {
            Aliases = { ["favorite"] = BibleBook.John, ["Jn"] = BibleBook.Jonah },
            AliasesByLanguage =
            {
                [BibleLanguage.Finnish] = new Dictionary<string, BibleBook> { ["Johannes"] = BibleBook.John },
            },
        });
        Assert.Equal("John 3:16", parser.Parse("Favorite 3:16").ToString());
        Assert.Equal("Jonah 1:1", parser.Parse("jn 1:1").ToString());
        Assert.Equal("John 1:1", parser.Parse("Johannes 1:1", BibleLanguage.Finnish).ToString());
        Assert.Equal("John 3:16", parser.Parse("favorite 3:16", BibleLanguage.Finnish).ToString());
        ParseResult<Reference> custom = parser.ParseDetailed("favorite 3:16");
        Assert.True(custom.Metadata!.BookMatches[0].Selected.IsCustom);
        Assert.Null(custom.Metadata.DetectedLanguage);
        Assert.Same(BibleBook.John, parser.Aliases["favorite"]);
        Assert.Same(BibleBook.John, parser.AliasesByLanguage[BibleLanguage.Finnish]["Johannes"]);

        var portuguese = new ReferenceParser(new ReferenceParserOptions
        {
            PreferredLanguages = { BibleLanguage.Portuguese, BibleLanguage.Portuguese },
        });
        Assert.Equal("Jonah 1:1", portuguese.Parse("Jn 1:1").ToString());
        Assert.Equal(new[] { BibleLanguage.Portuguese }, portuguese.PreferredLanguages);

        var strict = new ReferenceParser(new ReferenceParserOptions { AmbiguityPolicy = ReferenceAmbiguityPolicy.Reject });
        ReferenceParseException error = Assert.Throws<ReferenceParseException>(() => strict.Parse("Jn 1:1"));
        Assert.Equal(ReferenceParseErrorCode.AmbiguousBook, error.Code);
        Assert.Equal("John 1:1", strict.Parse("John 1:1").ToString());
        Assert.False(strict.TryParseBook("Jn", out _));
    }

    [Fact]
    public void Invalid_parser_options_are_rejected()
    {
        Assert.Throws<ArgumentException>(() => new ReferenceParser(new ReferenceParserOptions
        {
            PreferredLanguages = { BibleLanguage.Auto },
        }));
        Assert.Throws<ArgumentException>(() => new ReferenceParser(new ReferenceParserOptions
        {
            AliasesByLanguage = { [BibleLanguage.Auto] = new Dictionary<string, BibleBook>() },
        }));
        Assert.Throws<ArgumentException>(() => new ReferenceParser(new ReferenceParserOptions
        {
            Aliases = { ["  "] = BibleBook.John },
        }));
    }

    [Fact]
    public void Options_are_copied_when_the_parser_is_created()
    {
        var options = new ReferenceParserOptions { Aliases = { ["favorite"] = BibleBook.John } };
        var parser = new ReferenceParser(options);
        options.Aliases["favorite"] = BibleBook.Acts;
        options.Aliases["other"] = BibleBook.Acts;
        Assert.Equal("John 1:1", parser.Parse("favorite 1:1").ToString());
        Assert.False(parser.TryParse("other 1:1", out _));
    }

    [Theory]
    [InlineData("1 Cor", "1co")]
    [InlineData("  song of songs ", "so")]
    [InlineData("3rd John", "3jo")]
    [InlineData("Psalm 151", "ps151")]
    public void Resolves_book_names(string name, string code)
    {
        Assert.True(ReferenceParser.Standard.TryParseBook(name, out BibleBook? book));
        Assert.Equal(code, book.Abbreviation);
    }

    [Fact]
    public void Unknown_book_names_do_not_resolve()
    {
        Assert.False(ReferenceParser.Standard.TryParseBook("Ps 2", out _));
        Assert.False(ReferenceParser.Standard.TryParseBook("", out _));
        Assert.False(ReferenceParser.Standard.TryParseBook(null, out _));
        Assert.False(ReferenceParser.Standard.TryParseBook("John", out _, BibleLanguage.Finnish));
    }

    [Theory]
    [InlineData("John", typeof(BookPassage), "John")]
    [InlineData("John 3", typeof(ChapterPassage), "John 3")]
    [InlineData("John 3-5", typeof(ChapterPassage), "John 3-5")]
    [InlineData("Ps 23", typeof(ChapterPassage), "Psalms 23")]
    [InlineData("John 3:16", typeof(VersePassage), "John 3:16")]
    [InlineData("John 3:16,18-20,4:1", typeof(VersePassage), "John 3:16,18-20,4:1")]
    [InlineData("Jude 5", typeof(VersePassage), "Jude 1:5")]
    [InlineData("Jude 5-7", typeof(VersePassage), "Jude 1:5-7")]
    [InlineData("Jn 3:16; Acts 2; Jude", typeof(PassageSequence), "John 3:16; Acts 2; Jude")]
    public void Parses_passages(string text, Type type, string display)
    {
        Passage passage = Passage.Parse(text);
        Assert.IsType(type, passage);
        Assert.Equal(display, passage.DisplayString);
        Assert.True(Passage.TryParse(text, null, out Passage? same));
        Assert.Equal(passage, same);
    }

    [Fact]
    public void Single_chapter_books_are_configurable()
    {
        Assert.Equal(5, PassageParser.DefaultSingleChapterBooks.Count);
        var parser = new PassageParser(singleChapterBooks: new[] { BibleBook.John });
        Assert.Equal("John 1:5", parser.Parse("John 5").ToString());
        Assert.Equal("Jude 5", parser.Parse("Jude 5").ToString());
        Assert.Equal(new[] { BibleBook.John }, parser.SingleChapterBooks);
        Assert.Same(ReferenceParser.Standard, parser.ReferenceParser);
        Assert.Equal(
            ReferenceParseErrorCode.PatternMismatch,
            Passage.ParseDetailed("John 3; ; Acts 2").Error!.Code);
        Assert.Equal(
            ReferenceParseErrorCode.SameBookRangeNotAscending,
            Passage.ParseDetailed("John 5-3").Error!.Code);
    }

    [Fact]
    public void Parsing_does_not_depend_on_the_current_culture()
    {
        CultureInfo previous = CultureInfo.CurrentCulture;
        try
        {
            // Turkish lowercases I to a dotless i, and Arabic formats numbers with its own digits.
            foreach (string name in new[] { "tr-TR", "ar-SA", "de-DE" })
            {
                CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(name);
                Assert.Equal("Titus 1:1", new ReferenceParser().Parse("TITUS 1:1").ToString());
                Assert.Equal("Isaiah 53:5", Reference.Parse("ISAIAH 53:5").ToString());
                Assert.Equal("{\"type\":\"book\",\"book\":\"is\"}", Passage.Parse("IS").ToJson());
                Assert.Same(BibleLanguage.Indonesian, BibleLanguage.Parse("ID"));
                Assert.Same(BibleBook.Isaiah, BibleBook.FromAbbreviation("IS"));
                Assert.Equal("Titus.1.1", Reference.Parse("TITUS 1:1").OsisIdentifier);
            }
        }
        finally
        {
            CultureInfo.CurrentCulture = previous;
        }
    }

    [Fact]
    public void Parsers_are_safe_to_share_between_threads()
    {
        var parser = new PassageParser();
        var extractor = new ReferenceExtractor(parser);
        Parallel.For(0, 64, index =>
        {
            Assert.Equal($"John 3:{index + 1}", parser.Parse($"Jn 3:{index + 1}").ToString());
            Assert.Single(extractor.Extract($"See Juan {index + 1}:2 today"));
        });
    }

    [Fact]
    public void Long_numeric_input_stays_fast()
    {
        string text = "John " + string.Join(",", Enumerable.Range(1, 5000).Select(_ => "1:1"));
        var clock = System.Diagnostics.Stopwatch.StartNew();
        Assert.False(Passage.TryParse(string.Join(" ", Enumerable.Repeat("12", 20000)), out _));
        Assert.True(Passage.TryParse(text, out _));
        Assert.True(clock.Elapsed < TimeSpan.FromSeconds(10), clock.Elapsed.ToString());
    }
}
