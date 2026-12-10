using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using BibleIO.References.Cli;
using Xunit;

namespace BibleIO.References.Tests;

public class ExtractorTests
{
    private static readonly ReferenceExtractor Extractor = new ReferenceExtractor();

    [Fact]
    public void Finds_passages_in_prose_with_exact_offsets()
    {
        const string Source = "Study John 3:16 and Acts 2:1-4 today; see also Jude 5.";
        IReadOnlyList<PassageMatch> matches = Extractor.Extract(Source);
        Assert.Equal(new[] { "John 3:16", "Acts 2:1-4", "Jude 5" }, matches.Select(match => match.SourceText));
        foreach (PassageMatch match in matches)
        {
            Assert.Equal(match.SourceText, Source.Substring(match.Start, match.Length));
            Assert.Equal(match.End - match.Start, match.Length);
        }

        Assert.Equal(6, matches[0].Start);
        Assert.Equal("Jude 1:5", matches[2].Passage.ToString());
        Assert.Equal("Jude 5", matches[2].Metadata.NormalizedInput);
        Assert.Empty(Extractor.Extract(string.Empty));
        Assert.Empty(Extractor.Extract("Nothing to see at 10:30 today."));
        Assert.Throws<ArgumentNullException>(() => Extractor.Extract(null!));
    }

    [Fact]
    public void Offsets_are_utf16_code_units_of_the_original_text()
    {
        // An emoji is two code units; the Arabic digits and the wide colon are normalized for parsing only.
        const string Source = "\U0001F600 Juan \u0663\uff1a\u0661\u0666\u200f!";
        PassageMatch match = Assert.Single(Extractor.Extract(Source));
        Assert.Equal(3, match.Start);
        Assert.Equal("Juan \u0663\uff1a\u0661\u0666", match.SourceText);
        Assert.Equal(match.SourceText, Source.Substring(match.Start, match.Length));
        Assert.Equal("John 3:16", match.Passage.ToString());
        Assert.Same(BibleLanguage.Spanish, match.Metadata.DetectedLanguage);
    }

    [Fact]
    public void Prefers_the_longest_match_and_skips_common_words()
    {
        Assert.Equal(
            new[] { "John 3:16,18-20; Acts 2" },
            Extractor.Extract("Read John 3:16,18-20; Acts 2 now").Select(match => match.SourceText));
        Assert.Empty(Extractor.Extract("I am 5 and it is 3:16 so far; mark 1:1 this job 2:3"));
        Assert.Equal(
            new[] { "Mark 1:1", "Job 2:3" },
            Extractor.Extract("Mark 1:1 and Job 2:3").Select(match => match.SourceText));
        Assert.Empty(Extractor.Extract("John 1:5abc"));
        Assert.Empty(Extractor.Extract("xJohn 3:16"));
    }

    [Fact]
    public void Language_and_bare_book_options()
    {
        Assert.Single(Extractor.Extract("Lee Juan 3:16", BibleLanguage.Spanish));
        Assert.Empty(Extractor.Extract("Lee Juan 3:16", BibleLanguage.English));
        Assert.Empty(Extractor.Extract("Read John 3:16", BibleLanguage.Finnish));
        Assert.Empty(Extractor.Extract("Read Genesis and Exodus."));
        var bare = new ReferenceExtractor(includeBareBooks: true);
        Assert.Equal(
            new[] { "Genesis", "Exodus 3" },
            bare.Extract("Read Genesis and Exodus 3.").Select(match => match.SourceText));
        Assert.True(bare.IncludeBareBooks);
        Assert.Same(PassageParser.Standard, Extractor.Parser);
    }

    [Fact]
    public void Look_around_bounds_are_validated_and_applied()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => new ReferenceExtractor(maxLookBehind: 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => new ReferenceExtractor(maxLookAhead: 4097));
        Assert.Equal(96, Extractor.MaxLookBehind);
        Assert.Equal(256, Extractor.MaxLookAhead);
        var narrow = new ReferenceExtractor(maxLookBehind: 4, maxLookAhead: 4);
        Assert.Equal(new[] { "Jn 3:16" }, narrow.Extract("Jn 3:16").Select(match => match.SourceText));
        Assert.Empty(narrow.Extract("Deuteronomy 3:16"));
    }

    [Fact]
    public void Replaces_and_links_matches()
    {
        const string Source = "See John 3:16 (and Acts [2]).";
        Assert.Equal(
            "See <John.3.16> (and Acts [2]).",
            Extractor.ReplaceMatches(Source, match => $"<{match.Passage.OsisIdentifier}>"));
        Assert.Same(Source, new ReferenceExtractor().ReplaceMatches(Source, _ => "x", BibleLanguage.Finnish));
        Assert.Equal(
            "See [John 3:16](https://example.org/John.3.16) (and Acts [2]).",
            Extractor.LinkifyMarkdown(Source, match => $"https://example.org/{match.Passage.OsisIdentifier}"));
        Assert.Equal(
            "[\\[Jn\\] \\\\](https://example.org/%28x%29)",
            Extractor.LinkifyMarkdown("John 3:16", _ => "https://example.org/(x)", _ => "[Jn] \\"));
    }

    [Fact]
    public void Matches_have_value_equality()
    {
        PassageMatch first = Extractor.Extract("John 3:16")[0];
        PassageMatch second = Extractor.Extract("John 3:16")[0];
        Assert.Equal(first, second);
        Assert.Equal(first.GetHashCode(), second.GetHashCode());
        Assert.NotEqual(first, Extractor.Extract(" John 3:16")[0]);
        Assert.Equal("John 3:16 [0, 9)", first.ToString());
    }

    [Fact]
    public void Dense_text_is_extracted_quickly()
    {
        var source = new StringBuilder();
        for (int index = 0; index < 400; index++)
        {
            source.Append("Compare John ").Append(1 + (index % 20)).Append(':').Append(1 + (index % 30));
            source.Append(" with 12 other notes, then Ps ").Append(1 + (index % 150)).Append(". ");
        }

        var clock = System.Diagnostics.Stopwatch.StartNew();
        IReadOnlyList<PassageMatch> matches = Extractor.Extract(source.ToString());
        Assert.Equal(800, matches.Count);
        Assert.True(clock.Elapsed < TimeSpan.FromSeconds(20), clock.Elapsed.ToString());
    }
}

public class NormalizerAndFormatterTests
{
    [Fact]
    public void Normalizes_compatibility_characters()
    {
        Assert.Equal("John 3:16-17", ReferenceInputNormalizer.Normalize("John\u00a0\uff13\uff1a\u0661\u0666\u2014\u06f1\u06f7"));
        Assert.Equal("Jose", ReferenceInputNormalizer.Normalize("Jose\u0301"));
        const string Plain = "John 3:16";
        Assert.Same(Plain, ReferenceInputNormalizer.Normalize(Plain));
        Assert.Throws<ArgumentNullException>(() => ReferenceInputNormalizer.Normalize(null!));
    }

    [Fact]
    public void Maps_normalized_spans_back_to_the_source()
    {
        // A removed direction mark, a combining accent and an emoji.
        const string Source = "\u200fJose\u0301 \U0001F600 3";
        ReferenceInputNormalization result = ReferenceInputNormalizer.NormalizeDetailed(Source);
        Assert.True(result.Changed);
        Assert.Equal("Jose \U0001F600 3", result.NormalizedText);
        Assert.Equal(result.NormalizedText.Length, result.SourceSpans.Count);
        Assert.Equal(new ReferenceInputSpan(0, 2), result.SourceSpans[0]);
        Assert.Equal(new ReferenceInputSpan(4, 6), result.SourceSpans[3]);
        Assert.Equal(result.SourceSpans[5], result.SourceSpans[6]);
        Assert.Equal(2, result.SourceSpans[5].Length);
        Assert.Equal("\u200fJose\u0301", result.OriginalTextFor(0, 4));
        Assert.Equal(Source, result.OriginalTextFor(0, result.NormalizedText.Length));
        Assert.Equal(new ReferenceInputSpan(Source.Length, Source.Length), result.MapNormalizedSpan(9, 9));
        Assert.Throws<ArgumentOutOfRangeException>(() => result.MapNormalizedSpan(-1, 2));
        Assert.Throws<ArgumentOutOfRangeException>(() => result.MapNormalizedSpan(3, 2));
        Assert.Throws<ArgumentOutOfRangeException>(() => result.MapNormalizedSpan(0, 99));

        ReferenceInputNormalization removed = ReferenceInputNormalizer.NormalizeDetailed("\u200f\u0301");
        Assert.Equal(string.Empty, removed.NormalizedText);
        Assert.Equal(new ReferenceInputSpan(0, 2), removed.MapNormalizedSpan(0, 0));
        Assert.False(ReferenceInputNormalizer.NormalizeDetailed("John").Changed);
        Assert.True(new ReferenceInputSpan(1, 2) == new ReferenceInputSpan(1, 2));
        Assert.Equal("[1, 2)", new ReferenceInputSpan(1, 2).ToString());
    }

    [Theory]
    [InlineData("John 3:16", "es", false, true, "Juan 3:16")]
    [InlineData("John 3:16-17", "es", true, true, "Jn 3:16-17")]
    [InlineData("John 3:16-17", "en", false, false, "John 3:16-John 3:17")]
    [InlineData("John 3:16-4:1", "fr", false, true, "Jean 3:16-4:1")]
    [InlineData("John 21:25-Acts 1:2", "de", false, true, "Johannes 21:25-Apostelgeschichte 1:2")]
    [InlineData("John 3:16", "en", true, true, "jo 3:16")]
    [InlineData("John 3:16", "fi", false, true, "John 3:16")]
    [InlineData("John 3:16", "auto", false, true, "John 3:16")]
    public void Formats_references(string text, string language, bool shortNames, bool compact, string expected)
    {
        ReferenceBookNameStyle style = shortNames ? ReferenceBookNameStyle.Short : ReferenceBookNameStyle.Long;
        Assert.Equal(expected, Reference.Parse(text).Format(BibleLanguage.Parse(language), style, compact));
    }

    [Fact]
    public void Formats_passages_and_book_names()
    {
        Passage passage = Passage.Parse("John 3:16,18-20,4:1; Acts 2-3; Jude");
        Assert.Equal("John 3:16,18-20,4:1; Acts 2-3; Jude", passage.Format());
        Assert.Equal("Juan 3:16,18-20,4:1; Hechos 2-3; Judas", passage.Format(BibleLanguage.Spanish));
        Assert.Equal(
            "John 3:16,John 3:18-John 3:20,John 4:1; Acts 2-3; Jude",
            passage.Format(compactRanges: false));
        var formatter = new ReferenceFormatter(BibleLanguage.Spanish, ReferenceBookNameStyle.Short);
        Assert.Equal("Jn", formatter.FormatBookName(BibleBook.John));
        Assert.Same(BibleLanguage.English, new ReferenceFormatter().Language);
        Assert.True(formatter.CompactRanges);
        Assert.Throws<ArgumentNullException>(() => formatter.Format((Reference)null!));
    }

    [Theory]
    [InlineData("John.3.16", "John 3:16")]
    [InlineData("John.1.5!a", "John 1:5a")]
    [InlineData("2Cor.6.14-2Cor.7.1", "2 Corinthians 6:14-7:1")]
    public void Reads_osis_identifiers(string identifier, string display)
    {
        Reference reference = Reference.FromOsisIdentifier(identifier);
        Assert.Equal(display, reference.ToString());
        Assert.Equal(identifier, reference.OsisIdentifier);
    }

    [Theory]
    [InlineData("JHN 3:16", "John 3:16")]
    [InlineData("JHN 1:5a-5b", "John 1:5a-5b")]
    [InlineData("JHN 3:16-4:1", "John 3:16-4:1")]
    [InlineData("JHN-ACT 21:25-1:2", "John 21:25-Acts 1:2")]
    public void Reads_usfm_identifiers(string identifier, string display)
    {
        Reference reference = Reference.FromUsfmIdentifier(identifier);
        Assert.Equal(display, reference.ToString());
        Assert.Equal(identifier, reference.UsfmIdentifier);
    }

    [Theory]
    [InlineData("john.3.16")]
    [InlineData("John.3.16 ")]
    [InlineData("John.3.16\n")]
    [InlineData("John.0.16")]
    [InlineData("John.3.1000")]
    [InlineData("John.3.99999999999999999999")]
    [InlineData("John.3.16-John.3.16")]
    [InlineData("John.3.16!A")]
    [InlineData("Xyz.3.16")]
    public void Rejects_invalid_osis_identifiers(string identifier)
    {
        ReferenceFormatException error = Assert.Throws<ReferenceFormatException>(
            () => Reference.FromOsisIdentifier(identifier));
        Assert.Equal(identifier, error.Identifier);
        Assert.Throws<ReferenceFormatException>(() => Reference.FromUsfmIdentifier(identifier));
    }
}

public class CommandLineTests
{
    private static (int Code, string Output, string Error) Run(string[] args, string? input = null)
    {
        var output = new StringWriter { NewLine = "\n" };
        var error = new StringWriter { NewLine = "\n" };
        int code = CommandLine.Run(
            args,
            output,
            error,
            path => path switch
            {
                null => Encoding.UTF8.GetBytes(input ?? string.Empty),
                "invalid" => new byte[] { 0xff, 0xfe, 0x41 },
                "missing" => throw new FileNotFoundException("No such file"),
                _ => Encoding.UTF8.GetBytes(input ?? string.Empty),
            });
        return (code, output.ToString(), error.ToString());
    }

    [Fact]
    public void Parses_one_reference_in_every_format()
    {
        Assert.Equal((0, "John 3:16\n", string.Empty), Run(new[] { "Jn", "3:16" }));
        Assert.Equal((0, "Juan 3:16-18\n", string.Empty), Run(new[] { "-l", "es", "Juan 3:16-18" }));
        Assert.Equal((0, "John.3.16\n", string.Empty), Run(new[] { "--format=osis", "John 3:16" }));
        Assert.Equal((0, "JHN 3\n", string.Empty), Run(new[] { "-f", "usfm", "John 3" }));
        Assert.Equal(
            (0, "{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":1,\"verse\":5,\"subdivision\":\"a\"}\n", string.Empty),
            Run(new[] { "--format", "json", "John 1:5a" }));
    }

    [Fact]
    public void Reports_parse_failures()
    {
        (int code, string output, string error) = Run(new[] { "Nobody 3:16" });
        Assert.Equal(65, code);
        Assert.Equal(string.Empty, output);
        Assert.StartsWith("Unable to parse \"Nobody 3:16\" (unknown_book).\n", error);

        (code, output, error) = Run(new[] { "-f", "json", "Nobody 3:16" });
        Assert.Equal(65, code);
        Assert.StartsWith("{\"ok\":false,\"input\":\"Nobody 3:16\",\"error\":{\"code\":\"unknown_book\"", output);
        Assert.Equal(string.Empty, error);
    }

    [Fact]
    public void Parses_batches_from_standard_input_and_files()
    {
        (int code, string output, string error) = Run(
            new[] { "--batch", "--format", "json" },
            "\ufeffJn 3:16\r\n\r\n  Nobody 1\rActs 2\n");
        Assert.Equal(65, code);
        string[] lines = output.TrimEnd('\n').Split('\n');
        Assert.Equal(3, lines.Length);
        Assert.StartsWith("{\"line\":1,\"input\":\"Jn 3:16\",\"ok\":true,\"reference\":{\"type\":\"verse\"", lines[0]);
        Assert.StartsWith("{\"line\":3,\"input\":\"Nobody 1\",\"ok\":false,\"error\":{\"code\":\"unknown_book\"", lines[1]);
        Assert.StartsWith("{\"line\":4,\"input\":\"Acts 2\",\"ok\":true,\"passage\":{\"type\":\"chapter\"", lines[2]);
        Assert.Equal(string.Empty, error);

        (code, output, error) = Run(new[] { "-i", "file.txt" }, "John 3\nNobody 1\n");
        Assert.Equal(65, code);
        Assert.Equal("John 3\n", output);
        Assert.StartsWith("Line 2: Unable to parse \"Nobody 1\" (unknown_book).\n", error);
        Assert.Equal((0, "John 3\n", string.Empty), Run(new[] { "--input=file.txt" }, "John 3\n"));
    }

    [Fact]
    public void Reports_unreadable_input()
    {
        Assert.Equal(
            (66, string.Empty, "Unable to read \"invalid\": input is not valid UTF-8.\n"),
            Run(new[] { "-i", "invalid" }));
        Assert.Equal(
            (66, string.Empty, "Unable to read \"missing\": No such file.\n"),
            Run(new[] { "-i", "missing" }));
    }

    [Theory]
    [InlineData("A Bible reference is required.")]
    [InlineData("Unknown option: --nope", "--nope")]
    [InlineData("Missing value for --language.", "--language")]
    [InlineData("Unknown language: klingon", "-l", "klingon", "John 3:16")]
    [InlineData("Language \"fi\" has no registered parser data.", "-l", "fi", "John 3:16")]
    [InlineData("Unsupported format \"xml\". Use text, json, osis, or usfm.", "-f", "xml", "John 3:16")]
    [InlineData("--batch and --input cannot be used together.", "-b", "-i", "x")]
    [InlineData("A positional reference cannot be combined with batch input.", "-b", "John 3:16")]
    [InlineData("Missing value for --input.", "--input=")]
    public void Reports_usage_errors(string message, params string[] args)
    {
        (int code, string output, string error) = Run(args);
        Assert.Equal(64, code);
        Assert.Equal(string.Empty, output);
        Assert.StartsWith(message + "\nUsage:\n", error);
    }

    [Fact]
    public void Prints_help()
    {
        (int code, string output, string error) = Run(new[] { "John 3:16", "--help" });
        Assert.Equal(0, code);
        Assert.StartsWith("Usage:\n  bible-io-references ", output);
        Assert.Equal(string.Empty, error);
    }
}
