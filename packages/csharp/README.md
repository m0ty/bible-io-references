# BibleIO.References

Parse, format, serialize and extract multilingual Bible references and rich
passage expressions in .NET. This is the C# member of the
[BibleIO References](https://github.com/m0ty/bible-io-references) family, with
the same behavior as the Dart, Python and Rust 2.0.0 packages.

- Verses, ranges and subdivisions: `John 3:16`, `John 3:16-4:1`, `John 1:5a`
- Whole books, chapters, verse lists and sequences: `John 3:16,18-20; Acts 2`
- English plus 12 language packs, with automatic language detection
- Unicode-aware input: fullwidth forms, Arabic-Indic digits, right-to-left marks
- Localized formatting with long or short book names
- OSIS and USFM identifiers, and stable JSON
- Extraction of references from prose, with exact source offsets
- Immutable values with structural equality, nullable annotations throughout
- Targets .NET Standard 2.0 and .NET 8; safe for trimming and native AOT

## Installation

```sh
dotnet add package BibleIO.References
```

The library runs on .NET 8 and later, .NET Framework 4.6.2 and later, and any
other .NET Standard 2.0 platform such as Unity or Xamarin. On .NET 8 and later
it has no dependencies; elsewhere it depends on `System.Text.Json`.

## Quick start

```csharp
using BibleIO.References;

Reference reference = Reference.Parse("Jn 3:16-18");
Console.WriteLine(reference);                                 // John 3:16-18
Console.WriteLine(reference.Format(BibleLanguage.Spanish));   // Juan 3:16-18
Console.WriteLine(reference.OsisIdentifier);                  // John.3.16-John.3.18

if (reference is VerseRangeRef range)
{
    Console.WriteLine(range.Start.Book.FullName);             // John
    Console.WriteLine(range.End.Verse);                       // 18
}

// User input: no exceptions.
if (Reference.TryParse(userInput, out Reference? parsed))
{
    Show(parsed);
}
```

## References

`Reference` is either a `VerseRef` or a `VerseRangeRef`. All three have
`Parse`, `TryParse` and `ParseDetailed`.

```csharp
VerseRef verse = VerseRef.Parse("John 1:5a");
verse.Book;          // BibleBook.John
verse.Chapter;       // 1
verse.Verse;         // 5
verse.Subdivision;   // 'a'

VerseRangeRef range = VerseRangeRef.Parse("John 21:25 – Acts 1:2");
range.DisplayString; // "John 21:25-Acts 1:2"

var built = new VerseRef(BibleBook.Psalms, 23, 1);
built == VerseRef.Parse("Ps 23:1");                 // true
built < new VerseRef(BibleBook.Psalms, 23, 2);      // true
built.With(verse: 4).WithSubdivision('b');          // Psalms 23:4b
```

Constructors validate: chapters and verses must be 1 to 999, a subdivision one
letter `a` to `z`, and a range must end after it starts. The limits are broad
sanity checks. The library describes locations and does not check them against
a particular edition.

`ParseDetailed` returns a `ParseResult<T>` with the value and what the parser
learned, or the error:

```csharp
ParseResult<Reference> result = Reference.ParseDetailed("Jn 3:16");
if (result.IsSuccess)
{
    result.Value;                          // John 3:16
    result.Metadata.DetectedLanguage;      // BibleLanguage.English
    result.Metadata.HasAmbiguity;          // true: Jn is Jonah in Portuguese
}
else
{
    result.Error.Code;                     // ReferenceParseErrorCode.UnknownBook
    result.Error.CodeName;                 // "unknown_book"
}
```

`Parse` throws `ReferenceParseException`, a `FormatException`, with the same
`Code`. `CodeName` is the snake_case name shared by every BibleIO References
package.

## Passages

`Passage` covers what a reader may cite: a `BookPassage`, a `ChapterPassage`,
a `VersePassage` or a `PassageSequence`.

```csharp
Passage passage = Passage.Parse("John 3:16,18-20; Acts 2; Jude 5");
if (passage is PassageSequence sequence)
{
    sequence.Passages[0];   // VersePassage  John 3:16,18-20
    sequence.Passages[1];   // ChapterPassage  Acts 2
    sequence.Passages[2];   // VersePassage  Jude 1:5
}

passage.UsfmIdentifier;     // "JHN 3:16,18-20; ACT 2; JUD 1:5"
```

In Obadiah, Philemon, 2 John, 3 John and Jude a lone number is a verse. Pass
your own set to `new PassageParser(singleChapterBooks: ...)` to change that.

## Languages

Book names are recognized in English, Arabic, Chinese, French, German, Hebrew,
Hindi, Indonesian, Korean, Portuguese, Russian, Spanish and Tagalog. The
language is detected unless you name one.

```csharp
Reference.Parse("Juan 3:16");                                // detected
Reference.Parse("Jn 1:1", BibleLanguage.Portuguese);         // Jonah 1:1
Reference.Parse("יוחנן 3:16");                             // Hebrew: John 3:16
BibleLanguage.Parse("pt-BR");                                // BibleLanguage.Portuguese
BookTerms.Names(BibleLanguage.Spanish, BibleBook.John);      // ["Juan"]
```

When a term names different books in different languages, English wins, then
the languages in `BookTerms.AutoLanguagePrecedence`. A `ReferenceParser`
changes that, and adds your own aliases:

```csharp
var parser = new ReferenceParser(new ReferenceParserOptions
{
    Aliases = { ["favorite"] = BibleBook.John },
    PreferredLanguages = { BibleLanguage.Portuguese },
    AmbiguityPolicy = ReferenceAmbiguityPolicy.PreferLanguagePriority,
});

parser.Parse("favorite 3:16");   // John 3:16
parser.Parse("Jn 1:1");          // Jonah 1:1
parser.TryParseBook("1 Cor", out BibleBook? book);

var passages = new PassageParser(parser);
```

Parsers and extractors are immutable and safe to share between threads.
Results never depend on the current culture.

## Formatting

```csharp
Reference reference = Reference.Parse("John 3:16-17");
reference.Format(BibleLanguage.French);                                // "Jean 3:16-17"
reference.Format(BibleLanguage.Spanish, ReferenceBookNameStyle.Short); // "Jn 3:16-17"
reference.Format(compactRanges: false);                                // "John 3:16-John 3:17"

var formatter = new ReferenceFormatter(BibleLanguage.German);
formatter.Format(Passage.Parse("John 3; Acts 2"));                     // "Johannes 3; Apostelgeschichte 2"
```

## JSON, OSIS and USFM

```csharp
string json = reference.ToJson();
// {"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},"end":{...}}
Reference same = Reference.FromJson(json);

Reference.FromOsisIdentifier("2Cor.6.14-2Cor.7.1");
Reference.FromUsfmIdentifier("JHN 3:16-17");
```

The JSON shape is the same in every BibleIO References package, so values can
be exchanged with Dart, Python, Rust and TypeScript code. The models also
work with `System.Text.Json` directly:

```csharp
public record Bookmark(string Title, Reference Reference, BibleBook Book);

string text = JsonSerializer.Serialize(new Bookmark("Favorite", reference, BibleBook.John));
Bookmark? bookmark = JsonSerializer.Deserialize<Bookmark>(text);
```

A `BibleBook` is written as its compact code, such as `jo`. Jonah's code is
`jon`; data stored with its earlier code `jn` is still read as Jonah.
`FromJson` and the identifier parsers throw `ReferenceFormatException`.

## Finding references in text

```csharp
var extractor = new ReferenceExtractor();
foreach (PassageMatch match in extractor.Extract("Study John 3:16 and Acts 2:1-4 today."))
{
    Console.WriteLine($"{match.Start}-{match.End}: {match.SourceText} = {match.Passage}");
}
// 6-15: John 3:16 = John 3:16
// 20-30: Acts 2:1-4 = Acts 2:1-4

string linked = extractor.LinkifyMarkdown(
    "See John 3:16.",
    match => $"https://example.org/{match.Passage.OsisIdentifier}");
// "See [John 3:16](https://example.org/John.3.16)."

string html = extractor.ReplaceMatches(
    text,
    match => $"<a href=\"/read/{match.Passage.OsisIdentifier}\">{WebUtility.HtmlEncode(match.SourceText)}</a>");
```

`Start` and `End` are offsets into the original string, in UTF-16 code units
like every .NET string index, so `source.Substring(match.Start, match.Length)`
is `match.SourceText`. Whole-book mentions are left out unless you pass
`includeBareBooks: true`.

## Verse labels and input normalization

```csharp
VerseLabel label = VerseLabel.Parse("3–4");   // a combined verse in a translation
label.Source;                                 // "3–4", exactly as stored
label.DisplayString;                          // "3-4"
label.ToReference(BibleBook.John, 1);         // John 1:3-4

ReferenceInputNormalizer.Normalize("John ٣：١٦");   // "John 3:16"
```

## Command line

The command-line tool is a separate package:

```sh
dotnet tool install --global BibleIO.References.Cli

bible-io-references "Jn 3:16,18-20; Acts 2"       # John 3:16,18-20; Acts 2
bible-io-references --language es "Juan 3:16"     # Juan 3:16
bible-io-references --format json "John 3:16"     # {"type":"verse","book":"jo","chapter":3,"verse":16}
bible-io-references --format osis "John 3:16-17"  # John.3.16-John.3.17
bible-io-references --format json --input references.txt
```

Batch input is UTF-8 with one passage per nonblank line, from `--input FILE`
or from standard input with `--batch`. JSON batch output is JSON Lines. Exit
codes are 0 success, 64 usage, 65 parse failure and 66 input error.

## Names in the other packages

| Dart | C# |
| --- | --- |
| `BibleBookEnum.john` | `BibleBook.John` |
| `BibleLanguageEnum.spanish` | `BibleLanguage.Spanish` |
| `parse` / `tryParse` / `parseResult` | `Parse` / `TryParse` / `ParseDetailed` |
| `ParseVerseRefError` | `ReferenceParseException` |
| `verseLabel` | `VerseRef.Label` |
| `copyWith` | `With`, `WithSubdivision` |
| `toJson` / `fromJson` | `ToJson` / `FromJson`, or `System.Text.Json` |
| `referenceFromOsisIdentifier` | `Reference.FromOsisIdentifier` |
| `ReferenceInputNormalizer.normalize` | `ReferenceInputNormalizer.Normalize` |
| `bookNamesByLanguage` | `BookTerms.Names` |

The names that the other packages keep only for older callers are not part of
this package: the deprecated aliases (`fromStr`, `findAll`, `linkify`,
`markdownLinkify`, `startOffset`, `endOffset`) and Dart's legacy
`verseRefFromStr` helpers.

## Development

From `packages/csharp` in the monorepo, with the .NET 8 and .NET 10 SDKs:

```sh
dotnet format --verify-no-changes
dotnet build -c Release
dotnet test -c Release
dotnet test -c Release -p:TestNetStandard=true   # the .NET Standard 2.0 build
dotnet pack -c Release -o artifacts
```

The tests run every shared fixture under `tests/fixtures`. The book tables
under `src/BibleIO.References/Generated` are written by
`python tools/generate_data.py` from `data/`; do not edit them by hand. See
[tools/parity/README.md](https://github.com/m0ty/bible-io-references/blob/main/tools/parity/README.md)
for the cross-package parity check, which compares this package's answers with
every other package's; `tools/parity/Runner` is its runner here.

## License

[AGPL-3.0-only](LICENSE).
