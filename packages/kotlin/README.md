# BibleIO References for Kotlin and Java

Parse, format, serialize and extract multilingual Bible references and rich
passage expressions on the JVM and Android. This is the Kotlin member of the
[BibleIO References](https://github.com/m0ty/bible-io-references) family, with
the same behavior as the Dart, Python, Rust, TypeScript and C# 2.0.0 packages.

- Verses, ranges and subdivisions: `John 3:16`, `John 3:16-4:1`, `John 1:5a`
- Whole books, chapters, verse lists and sequences: `John 3:16,18-20; Acts 2`
- English plus 12 language packs, with automatic language detection
- Unicode-aware input: fullwidth forms, Arabic-Indic digits, right-to-left marks
- Localized formatting with long or short book names
- OSIS and USFM identifiers, and stable JSON
- Extraction of references from prose, with exact source offsets
- Immutable values with structural equality, safe to share between threads
- Written for Kotlin and pleasant from Java; no coroutines, no reflection
- Java 8 bytecode, Android API level 21 and later; the only dependency is the
  Kotlin standard library

## Installation

Gradle (Kotlin DSL):

```kotlin
dependencies {
    implementation("io.github.m0ty:bible-io-references:2.0.0")
}
```

Maven:

```xml
<dependency>
  <groupId>io.github.m0ty</groupId>
  <artifactId>bible-io-references</artifactId>
  <version>2.0.0</version>
</dependency>
```

The library needs Java 8 or later, or Android API level 21 or later with no
desugaring. Kotlin projects need Kotlin 2.0 or later. All data is compiled
into the library: there are no resource files to shrink away and no
ProGuard or R8 rules to add.

## Quick start

```kotlin
import io.github.m0ty.bibleio.references.*

val reference = Reference.parse("Jn 3:16-18")
println(reference)                                // John 3:16-18
println(reference.format(BibleLanguage.SPANISH))  // Juan 3:16-18
println(reference.osisIdentifier)                 // John.3.16-John.3.18

if (reference is VerseRangeRef) {
    println(reference.start.book.fullName)        // John
    println(reference.end.verse)                  // 18
}

// User input: no exceptions.
Reference.parseOrNull(userInput)?.let { show(it) }
```

The same in Java:

```java
import io.github.m0ty.bibleio.references.*;

Reference reference = Reference.parse("Jn 3:16-18");
System.out.println(reference);                                // John 3:16-18
System.out.println(reference.format(BibleLanguage.SPANISH));  // Juan 3:16-18
System.out.println(reference.getOsisIdentifier());            // John.3.16-John.3.18

if (reference instanceof VerseRangeRef) {
    VerseRangeRef range = (VerseRangeRef) reference;
    System.out.println(range.getEnd().getVerse());            // 18
}

Reference parsed = Reference.parseOrNull(userInput);          // null when invalid
```

## References

`Reference` is either a `VerseRef` or a `VerseRangeRef`. All three have
`parse`, `parseOrNull` and `parseDetailed`.

```kotlin
val verse = VerseRef.parse("John 1:5a")
verse.book          // BibleBook.JOHN
verse.chapter       // 1
verse.verse         // 5
verse.subdivision   // 'a'

val range = VerseRangeRef.parse("John 21:25 – Acts 1:2")
range.displayString // "John 21:25-Acts 1:2"

val built = VerseRef(BibleBook.PSALMS, 23, 1)
built == VerseRef.parse("Ps 23:1")              // true
built < VerseRef(BibleBook.PSALMS, 23, 2)       // true
built.withVerse(4).withSubdivision('b')         // Psalms 23:4b
```

Constructors validate and throw `IllegalArgumentException`: chapters and
verses must be 1 to 999, a subdivision one letter `a` to `z`, and a range must
end after it starts. The limits are broad sanity checks. The library describes
locations and does not check them against a particular edition.

`parseDetailed` returns a `ParseResult` with the value and what the parser
learned, or the error:

```kotlin
val result = Reference.parseDetailed("Jn 3:16")
if (result.isSuccess) {
    result.value                        // John 3:16
    result.metadata?.detectedLanguage   // BibleLanguage.ENGLISH
    result.metadata?.hasAmbiguity       // true: Jn is Jonah in Portuguese
} else {
    result.errorCode                    // ReferenceParseErrorCode.UNKNOWN_BOOK
    result.errorCode?.codeName          // "unknown_book"
}
```

`parse` throws `ReferenceParseException`, an `IllegalArgumentException`, with
the same `code`. `codeName` is the snake_case name shared by every BibleIO
References package.

## Passages

`Passage` covers what a reader may cite: a `BookPassage`, a `ChapterPassage`,
a `VersePassage` or a `PassageSequence`.

```kotlin
val passage = Passage.parse("John 3:16,18-20; Acts 2; Jude 5")
if (passage is PassageSequence) {
    passage.passages[0]   // VersePassage  John 3:16,18-20
    passage.passages[1]   // ChapterPassage  Acts 2
    passage.passages[2]   // VersePassage  Jude 1:5
}

passage.usfmIdentifier    // "JHN 3:16,18-20; ACT 2; JUD 1:5"
```

`Reference` and `Passage` are sealed classes, so a Kotlin `when` over their
subclasses needs no `else` branch.

In Obadiah, Philemon, 2 John, 3 John and Jude a lone number is a verse. Pass
your own list to `PassageParser(singleChapterBooks = ...)` to change that.

## Languages

Book names are recognized in English, Arabic, Chinese, French, German, Hebrew,
Hindi, Indonesian, Korean, Portuguese, Russian, Spanish and Tagalog. The
language is detected unless you name one.

```kotlin
Reference.parse("Juan 3:16")                              // detected
Reference.parse("Jn 1:1", BibleLanguage.PORTUGUESE)       // Jonah 1:1
Reference.parse("יוחנן 3:16")                             // Hebrew: John 3:16
BibleLanguage.parse("pt-BR")                              // BibleLanguage.PORTUGUESE
BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN)    // [Juan]
```

When a term names different books in different languages, English wins, then
the languages in `BookTerms.autoLanguagePrecedence`. A `ReferenceParser`
changes that, and adds your own aliases:

```kotlin
val parser = ReferenceParser(
    aliases = mapOf("favorite" to BibleBook.JOHN),
    preferredLanguages = listOf(BibleLanguage.PORTUGUESE),
)

parser.parse("favorite 3:16")     // John 3:16
parser.parse("Jn 1:1")            // Jonah 1:1
parser.parseBookOrNull("1 Cor")   // BibleBook.FIRST_CORINTHIANS

val passages = PassageParser(parser)
```

From Java, use the builder:

```java
ReferenceParser parser = ReferenceParser.builder()
    .alias("favorite", BibleBook.JOHN)
    .preferLanguage(BibleLanguage.PORTUGUESE)
    .build();
```

Parsers and extractors are immutable and safe to share between threads.
Results never depend on the default locale.

## Formatting

```kotlin
val reference = Reference.parse("John 3:16-17")
reference.format(BibleLanguage.FRENCH)                                // "Jean 3:16-17"
reference.format(BibleLanguage.SPANISH, ReferenceBookNameStyle.SHORT) // "Jn 3:16-17"
reference.format(compactRanges = false)                               // "John 3:16-John 3:17"

val formatter = ReferenceFormatter(BibleLanguage.GERMAN)
formatter.format(Passage.parse("John 3; Acts 2"))                     // "Johannes 3; Apostelgeschichte 2"
```

## JSON, OSIS and USFM

```kotlin
val json = reference.toJson()
// {"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},"end":{...}}
val same = Reference.fromJson(json)

Reference.fromOsisIdentifier("2Cor.6.14-2Cor.7.1")
Reference.fromUsfmIdentifier("JHN 3:16-17")
```

The JSON shape is the same in every BibleIO References package, so values can
be exchanged with Dart, Python, Rust, TypeScript and C# code. The library
reads and writes JSON text itself. To embed a value in a document that
another JSON library builds, use the map form, which holds only strings,
integers, lists and maps:

```kotlin
val map: Map<String, Any?> = reference.toMap()
val restored = Reference.fromMap(map)

// Android's org.json, for example:
val bookmark = JSONObject().put("title", "Favorite").put("reference", JSONObject(map))
```

A `BibleBook` is written as its compact code, such as `jo`. Jonah's code is
`jon`; data stored with its earlier code `jn` is still read as Jonah.
`fromJson`, `fromMap` and the identifier parsers throw
`ReferenceFormatException`.

## Finding references in text

```kotlin
val extractor = ReferenceExtractor()
for (match in extractor.extract("Study John 3:16 and Acts 2:1-4 today.")) {
    println("${match.start}-${match.end}: ${match.sourceText} = ${match.passage}")
}
// 6-15: John 3:16 = John 3:16
// 20-30: Acts 2:1-4 = Acts 2:1-4

val linked = extractor.linkifyMarkdown("See John 3:16.") {
    "https://example.org/${it.passage.osisIdentifier}"
}
// "See [John 3:16](https://example.org/John.3.16)."

val tagged = extractor.replaceMatches(text) { "<ref>${it.sourceText}</ref>" }
```

`start` and `end` are offsets into the original string, in UTF-16 code units
like every JVM string index, so `source.substring(match.start, match.end)` is
`match.sourceText`. They can be passed straight to an Android `Spannable`.
Whole-book mentions are left out unless you pass `includeBareBooks = true`.

In Java the callbacks are lambdas:

```java
String linked = new ReferenceExtractor().linkifyMarkdown(
    "See John 3:16.", match -> "https://example.org/" + match.getPassage().getOsisIdentifier());
```

Extraction of a long document takes time in proportion to its length. On
Android, run it off the main thread like any other work on a large text.

## Verse labels and input normalization

```kotlin
val label = VerseLabel.parse("3–4")     // a combined verse in a translation
label.source                            // "3–4", exactly as stored
label.displayString                     // "3-4"
label.toReference(BibleBook.JOHN, 1)    // John 1:3-4

ReferenceInputNormalizer.normalize("John ٣：١٦")   // "John 3:16"
```

## Names in the other packages

| Dart | Kotlin |
| --- | --- |
| `BibleBookEnum.john` | `BibleBook.JOHN` |
| `BibleLanguageEnum.spanish` | `BibleLanguage.SPANISH` |
| `parse` / `tryParse` / `parseResult` | `parse` / `parseOrNull` / `parseDetailed` |
| `ParseVerseRefError` | `ReferenceParseException` |
| `verseLabel` | `VerseRef.label` |
| `copyWith` | `withBook`, `withChapter`, `withVerse`, `withSubdivision` |
| `toJson` / `fromJson` (maps) | `toMap` / `fromMap`; `toJson` / `fromJson` are text |
| `referenceFromOsisIdentifier` | `Reference.fromOsisIdentifier` |
| `ReferenceInputNormalizer.normalize` | `ReferenceInputNormalizer.normalize` |
| `bookNamesByLanguage` | `BookTerms.names` |

The names that the other packages keep only for older callers are not part of
this package: the deprecated aliases (`fromStr`, `findAll`, `linkify`,
`markdownLinkify`, `startOffset`, `endOffset`) and Dart's legacy
`verseRefFromStr` helpers. There is no command line tool; the Dart, Python,
Rust, TypeScript and C# packages each have one.

## Development

From `packages/kotlin` in the monorepo, with JDK 17 or later:

```sh
./gradlew build                   # format check, compile, tests, Android API check
./gradlew ktlintFormat            # apply the formatting rules
./gradlew centralBundle           # the Maven artifacts under build/staging
```

The tests run every shared fixture under `tests/fixtures`, and a Java test
calls the API the way a Java project does. The book tables under
`src/main/kotlin/generated` and the entries of `BibleBook` are written by
`python tools/generate_data.py` from `data/`; do not edit them by hand. See
[tools/parity/README.md](https://github.com/m0ty/bible-io-references/blob/main/tools/parity/README.md)
for the cross-package parity check, which compares this package's answers with
every other package's; `./gradlew parity` runs its runner here.

## License

[AGPL-3.0-only](LICENSE).
