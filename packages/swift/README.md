# BibleIO References for Swift

Parse, format, serialize and extract multilingual Bible references and rich
passage expressions on Apple platforms, Linux, Windows and anywhere else Swift
runs. This is the Swift member of the
[BibleIO References](https://github.com/m0ty/bible-io-references) family, with
the same behavior as the Dart, Python, Rust, TypeScript, C# and Kotlin 2.0.0
packages.

- Verses, ranges and subdivisions: `John 3:16`, `John 3:16-4:1`, `John 1:5a`
- Whole books, chapters, verse lists and sequences: `John 3:16,18-20; Acts 2`
- English plus 12 language packs, with automatic language detection
- Unicode-aware input: fullwidth forms, Arabic-Indic digits, right-to-left marks
- Localized formatting with long or short book names
- OSIS and USFM identifiers, and stable JSON through `Codable`
- Extraction of references from prose, with exact source ranges
- Value types that are `Hashable` and `Sendable`; parsers are safe to share
  between threads and tasks
- No dependencies, not even Foundation

## Installation

Add the package in Xcode (File > Add Package Dependencies, with the URL
`https://github.com/m0ty/bible-io-references`), or in `Package.swift`:

```swift
dependencies: [
    .package(url: "https://github.com/m0ty/bible-io-references", from: "2.0.0"),
],
targets: [
    .target(
        name: "MyApp",
        dependencies: [.product(name: "BibleIOReferences", package: "bible-io-references")]
    ),
]
```

The package needs Swift 5.9 or later. It uses only the Swift standard library
(no Foundation), so it should build wherever Swift does; CI tests it on Linux
and macOS. All book data is compiled into the library.

The repository holds the packages for every language, so SwiftPM checks out
all of it (about 2 MB) and builds only the Swift sources. Swift versions are
the plain tags `2.0.0`, `2.0.1` and so on; the other packages use prefixed
tags such as `dart-v2.0.0`, which SwiftPM ignores.

## Quick start

```swift
import BibleIOReferences

let reference = try Reference.parse("Jn 3:16-18")
print(reference)                               // John 3:16-18
print(reference.formatted(language: .spanish)) // Juan 3:16-18
print(reference.osisIdentifier)                // John.3.16-John.3.18

if case .range(let range) = reference {
    print(range.start.book.fullName)           // John
    print(range.end.verse)                     // 18
}

// User input: no exceptions.
if let parsed = try? Reference.parse(userInput) {
    show(parsed)
}
```

## References

`Reference` is an enum with the cases `.verse(VerseRef)` and
`.range(VerseRangeRef)`. All three have `parse` and `parseDetailed`.

```swift
let verse = try VerseRef.parse("John 1:5a")
verse.book          // .john
verse.chapter       // 1
verse.verse         // 5
verse.subdivision   // "a"

let range = try VerseRangeRef.parse("John 21:25 – Acts 1:2")
range.displayString // "John 21:25-Acts 1:2"

let built = try VerseRef(book: .psalms, chapter: 23, verse: 1)
built == (try VerseRef.parse("Ps 23:1"))       // true
built < (try VerseRef(book: .psalms, chapter: 23, verse: 2)) // true
try built.with(verse: 4).with(subdivision: "b") // Psalms 23:4b
```

Initializers validate and throw `ReferenceFormatError`: chapters and verses
must be 1 to 999, a subdivision one letter `a` to `z`, and a range must end
after it starts. The limits are broad sanity checks. The library describes
locations and does not check them against a particular edition.

`parseDetailed` returns a `ParseResult`: the value and what the parser
learned, or the error.

```swift
switch Reference.parseDetailed("Jn 3:16") {
case .success(let reference, let metadata):
    reference                   // John 3:16
    metadata.detectedLanguage   // .english
    metadata.hasAmbiguity       // true: Jn is Jonah in Portuguese
case .failure(let error):
    error.code                  // for example .unknownBook
    error.code.rawValue         // "unknown_book"
}
```

`parse` throws `ReferenceParseError` with the same `code`. Its raw value is
the snake_case name shared by every BibleIO References package.

## Passages

`Passage` covers what a reader may cite: `.book`, `.chapter`, `.verses` or a
`.sequence` of those.

```swift
let passage = try Passage.parse("John 3:16,18-20; Acts 2; Jude 5")
if case .sequence(let sequence) = passage {
    sequence.passages[0]   // .verses   John 3:16,18-20
    sequence.passages[1]   // .chapter  Acts 2
    sequence.passages[2]   // .verses   Jude 1:5
}

passage.usfmIdentifier     // "JHN 3:16,18-20; ACT 2; JUD 1:5"
```

In Obadiah, Philemon, 2 John, 3 John and Jude a lone number is a verse. Pass
your own list to `PassageParser(singleChapterBooks:)` to change that.

## Languages

Book names are recognized in English, Arabic, Chinese, French, German, Hebrew,
Hindi, Indonesian, Korean, Portuguese, Russian, Spanish and Tagalog. The
language is detected unless you name one.

```swift
try Reference.parse("Juan 3:16")                       // detected
try Reference.parse("Jn 1:1", language: .portuguese)   // Jonah 1:1
try Reference.parse("יוחנן 3:16")                      // Hebrew: John 3:16
BibleLanguage("pt-BR")                                 // .portuguese
BookTerms.names(.spanish, .john)                       // ["Juan"]
```

When a term names different books in different languages, English wins, then
the languages in `BookTerms.autoLanguagePrecedence`. A `ReferenceParser`
changes that, and adds your own aliases:

```swift
let parser = try ReferenceParser(
    aliases: ["favorite": .john],
    preferredLanguages: [.portuguese]
)

try parser.parse("favorite 3:16")  // John 3:16
try parser.parse("Jn 1:1")         // Jonah 1:1
parser.parseBook("1 Cor")          // .firstCorinthians

let passages = PassageParser(referenceParser: parser)
```

Parsers, extractors and every value are `Sendable`. Results never depend on
the current locale.

## Formatting

```swift
let reference = try Reference.parse("John 3:16-17")
reference.formatted(language: .french)                         // "Jean 3:16-17"
reference.formatted(language: .spanish, bookNameStyle: .short) // "Jn 3:16-17"
reference.formatted(compactRanges: false)                      // "John 3:16-John 3:17"

let formatter = ReferenceFormatter(language: .german)
formatter.format(try Passage.parse("John 3; Acts 2"))          // "Johannes 3; Apostelgeschichte 2"
```

## JSON, OSIS and USFM

References, passages, books and verse labels are `Codable`:

```swift
let data = try JSONEncoder().encode(reference)
// {"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},"end":{...}}
let same = try JSONDecoder().decode(Reference.self, from: data)

try Reference(osisIdentifier: "2Cor.6.14-2Cor.7.1")
try Reference(usfmIdentifier: "JHN 3:16-17")
```

The JSON shape is the same in every BibleIO References package, so values can
be exchanged with Dart, Python, Rust, TypeScript, C# and Kotlin code. A
`BibleBook` is written as its compact code, such as `jo`. Jonah's code is
`jon`; data stored with its earlier code `jn` is still read as Jonah. A value
that breaks a rule, such as chapter 0, fails to decode with
`DecodingError.dataCorrupted`. The identifier initializers throw
`ReferenceFormatError`. Parse metadata is `Encodable` too.

## Finding references in text

```swift
let extractor = ReferenceExtractor()
let text = "Study John 3:16 and Acts 2:1-4 today."
for match in extractor.extract(from: text) {
    print("\(match.utf16Range): \(match.sourceText) = \(match.passage)")
}
// 6..<15: John 3:16 = John 3:16
// 20..<30: Acts 2:1-4 = Acts 2:1-4

let linked = extractor.linkifyMarkdown("See John 3:16.") {
    "https://example.org/\($0.passage.osisIdentifier)"
}
// "See [John 3:16](https://example.org/John.3.16)."

let tagged = extractor.replaceMatches(in: text) { "<ref>\($0.sourceText)</ref>" }
```

`range` is the match's location in the source string. `utf16Range` gives the
same location in UTF-16 code units, as in the Dart, TypeScript, C# and Kotlin
packages, which is also what `NSRange` and `NSAttributedString` count:
`NSRange(location: match.utf16Range.lowerBound, length: match.utf16Range.count)`.
A match can begin or end inside a grapheme cluster, for example just after a
combining mark that the normalizer removes, so slice the source by
`unicodeScalars` with `range`, or use `sourceText`. Whole-book mentions are left
out unless you pass `includeBareBooks: true`.

## Verse labels and input normalization

```swift
let label = try VerseLabel.parse("3–4")         // a combined verse in a translation
label.source                                    // "3–4", exactly as stored
label.displayString                             // "3-4"
try label.reference(in: .john, chapter: 1)      // John 1:3-4

ReferenceInputNormalizer.normalize("John ٣：١٦") // "John 3:16"
```

## Names in the other packages

| Dart | Swift |
| --- | --- |
| `BibleBookEnum.john` | `BibleBook.john` |
| `BibleLanguageEnum.spanish` | `BibleLanguage.spanish` |
| `parse` / `tryParse` / `parseResult` | `parse` / `try? parse` / `parseDetailed` |
| `ParseVerseRefError` | `ReferenceParseError` |
| `verseLabel` | `VerseRef.label` |
| `copyWith` | `with(book:)`, `with(chapter:)`, `with(verse:)`, `with(subdivision:)` |
| `toJson` / `fromJson` | `Codable` |
| `referenceFromOsisIdentifier` | `Reference(osisIdentifier:)` |
| `BibleBookEnum.fromAbbreviation` | `BibleBook(abbreviation:)` |
| `BibleLanguageEnum.tryParse` | `BibleLanguage(_:)` |
| `ReferenceExtractor.extract` | `ReferenceExtractor.extract(from:)` |
| `bookNamesByLanguage` | `BookTerms.names` |

Text offsets are UTF-16 code units, and lookups compare text code unit by code
unit, as in the other packages. Swift's own string comparison would treat
canonically equivalent spellings (such as a precomposed and a decomposed
Hangul syllable) as equal; this package does not, so it gives the same answer
as the others. Swift strings cannot hold unpaired UTF-16 surrogates, so input
that has them, which the parity check generates, cannot be given to this
package; like Rust, it skips those cases.

The names that the other packages keep only for older callers are not part of
this package: the deprecated aliases (`fromStr`, `findAll`, `linkify`,
`markdownLinkify`, `startOffset`, `endOffset`) and Dart's legacy
`verseRefFromStr` helpers. There is no command line tool.

## Development

The package manifest is `Package.swift` at the root of the monorepo, because
SwiftPM reads a manifest only there. From the root, with Swift 5.9 or later:

```sh
swift build
swift test                       # native tests and every shared fixture
swift format lint --strict --recursive Package.swift packages/swift
```

The tests run every shared fixture under `tests/fixtures`. The files under
`Sources/BibleIOReferences/Generated` are written by
`python tools/generate_data.py` from `data/`; do not edit them by hand. See
[tools/parity/README.md](https://github.com/m0ty/bible-io-references/blob/main/tools/parity/README.md)
for the cross-package parity check;
`swift run -c release BibleIOReferencesParity CORPUS OUTPUT` runs its runner.

## License

[AGPL-3.0-only](LICENSE).
