using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Xunit;

namespace BibleIO.References.Tests;

/// <summary>Keeps the results shown in README.md true.</summary>
public class ReadmeTests
{
    [Fact]
    public void Quick_start_and_references()
    {
        Reference reference = Reference.Parse("Jn 3:16-18");
        Assert.Equal("John 3:16-18", reference.ToString());
        Assert.Equal("Juan 3:16-18", reference.Format(BibleLanguage.Spanish));
        Assert.Equal("John.3.16-John.3.18", reference.OsisIdentifier);
        Assert.Equal("John 21:25-Acts 1:2", VerseRangeRef.Parse("John 21:25 \u2013 Acts 1:2").DisplayString);
        var built = new VerseRef(BibleBook.Psalms, 23, 1);
        Assert.True(built == VerseRef.Parse("Ps 23:1"));
        Assert.Equal("Psalms 23:4b", built.With(verse: 4).WithSubdivision('b').ToString());
    }

    [Fact]
    public void Passages_and_languages()
    {
        Passage passage = Passage.Parse("John 3:16,18-20; Acts 2; Jude 5");
        var sequence = Assert.IsType<PassageSequence>(passage);
        Assert.IsType<VersePassage>(sequence.Passages[0]);
        Assert.IsType<ChapterPassage>(sequence.Passages[1]);
        Assert.Equal("Jude 1:5", sequence.Passages[2].ToString());
        Assert.Equal("JHN 3:16,18-20; ACT 2; JUD 1:5", passage.UsfmIdentifier);
        Assert.Equal("John 3:16", Reference.Parse("\u05d9\u05d5\u05d7\u05e0\u05df 3:16").ToString());
        Assert.Equal("Juan", BookTerms.Names(BibleLanguage.Spanish, BibleBook.John)[0]);
    }

    [Fact]
    public void Formatting_json_and_extraction()
    {
        Reference reference = Reference.Parse("John 3:16-17");
        Assert.Equal("Jean 3:16-17", reference.Format(BibleLanguage.French));
        Assert.Equal("Jn 3:16-17", reference.Format(BibleLanguage.Spanish, ReferenceBookNameStyle.Short));
        Assert.Equal("John 3:16-John 3:17", reference.Format(compactRanges: false));
        Assert.Equal(
            "Johannes 3; Apostelgeschichte 2",
            new ReferenceFormatter(BibleLanguage.German).Format(Passage.Parse("John 3; Acts 2")));
        Assert.StartsWith(
            "{\"type\":\"range\",\"start\":{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":16},\"end\":{",
            reference.ToJson());

        var bookmark = new Bookmark("Favorite", reference, BibleBook.John);
        Assert.Equal(bookmark, JsonSerializer.Deserialize<Bookmark>(JsonSerializer.Serialize(bookmark)));

        IReadOnlyList<PassageMatch> matches =
            new ReferenceExtractor().Extract("Study John 3:16 and Acts 2:1-4 today.");
        Assert.Equal(
            new[] { "6-15: John 3:16 = John 3:16", "20-30: Acts 2:1-4 = Acts 2:1-4" },
            matches.Select(match => $"{match.Start}-{match.End}: {match.SourceText} = {match.Passage}"));
        Assert.Equal("John 3:16", ReferenceInputNormalizer.Normalize("John \u0663\uff1a\u0661\u0666"));
    }

    private sealed record Bookmark(string Title, Reference Reference, BibleBook Book);
}
