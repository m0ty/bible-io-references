# bible-io-references

Parse, format, serialize and extract multilingual Bible references and rich
passage expressions in TypeScript and JavaScript. It runs in browsers,
Node.js, Deno and Bun, has no dependencies, and ships its own type
declarations.

This is the TypeScript member of the
[BibleIO References](https://github.com/m0ty/bible-io-references) family. It
behaves like the Dart, Python and Rust packages: all four are generated from
the same book and language data and pass the same shared test cases.

- Verses, ranges and subdivisions: `John 3:16`, `John 3:16-4:1`, `John 1:5a`
- Whole passages: `John`, `John 3`, `John 3:16,18-20; Acts 2`, `Jude 5`
- English plus 12 language packs, with automatic language detection
- Localized formatting with long or short book names
- Stable JSON, OSIS and USFM forms
- Unicode-aware input: fullwidth forms, Arabic-Indic digits, right-to-left text
- Finding and linking references in ordinary prose
- A command-line tool for single and batch parsing

## Install

```sh
npm install bible-io-references
```

```ts
import { Reference } from "bible-io-references";
```

In Deno, import `npm:bible-io-references`. In a web page without a build
step, load the single-file bundle from a CDN that serves npm packages:

```html
<script type="module">
  import { Reference } from "https://cdn.jsdelivr.net/npm/bible-io-references@2/dist/browser/bible-io-references.min.js";
  console.log(Reference.parse("John 3:16").format({ language: "es" }));
</script>
```

A classic script is available too. It defines one global, `BibleIO`:

```html
<script src="https://cdn.jsdelivr.net/npm/bible-io-references@2/dist/browser/bible-io-references.global.min.js"></script>
<script>
  console.log(BibleIO.Reference.parse("John 3:16").displayString);
</script>
```

The bundle is about 42 kB gzipped. Most of that is the book names of the 13
languages, which automatic language detection needs.

## Quick start

```ts
import { Passage, Reference, ReferenceExtractor } from "bible-io-references";

const reference = Reference.parse("John 3:16-17");
reference.displayString; // "John 3:16-17"
reference.type; // "range"
if (reference.type === "range") {
  reference.start.book.fullName; // "John"
  reference.end.verse; // 17
}

Reference.parse("Juan 3:16", { language: "es" }).format({ language: "fr" }); // "Jean 3:16"

const passage = Passage.parse("Jn 3:16,18-20; Acts 2");
passage.displayString; // "John 3:16,18-20; Acts 2"

const matches = new ReferenceExtractor().extract("Study John 3:16 and Acts 2:1-4 today.");
matches.map((match) => match.sourceText); // ["John 3:16", "Acts 2:1-4"]
```

## Parsing

`Reference.parse` returns a `VerseRef` or a `VerseRangeRef`; check `type`
(`"verse"` or `"range"`) to tell them apart. `VerseRef.parse` and
`VerseRangeRef.parse` accept only their own kind.

```ts
import { Reference, ReferenceParseError, VerseRef } from "bible-io-references";

VerseRef.parse("jo 3.16"); // John 3:16
Reference.parse("John 21:25-Acts 1:2"); // a range across books
Reference.parse("II Cor 5:17"); // 2 Corinthians 5:17
Reference.parse("يوحنا ٣:١٦"); // John 3:16
```

Every parser comes in three forms. Use the one that suits the input:

```ts
Reference.parse(text); // throws ReferenceParseError
Reference.tryParse(text); // returns null on failure

const result = Reference.parseResult(text);
if (result.ok) {
  result.value; // the reference
  result.metadata.detectedLanguage; // for example Languages.spanish
} else {
  result.error.code; // for example "unknown_book"
  result.error.details; // a sentence for people
}
```

The error codes are `empty_reference`, `pattern_mismatch`, `unknown_book`,
`invalid_numeric_token`, `non_positive_numeric_token`,
`numeric_token_out_of_range`, `empty_book_token`, `ambiguous_book`,
`unsupported_language`, `same_book_range_not_ascending`,
`cross_book_range_not_ascending` and `missing_numeric_token`.

Chapters and verses are checked against 1 to 999 only. The package describes
locations; it does not check that a verse exists in a particular edition.

### Languages

Book names are recognized in English, Arabic, Chinese, French, German,
Hebrew, Hindi, Indonesian, Korean, Portuguese, Russian, Spanish and Tagalog.
Without a `language` option the parser tries all of them and prefers English
when a name is shared. Pass a language to restrict parsing to it:

```ts
import { Languages, Reference } from "bible-io-references";

Reference.parse("Jn 3:16").displayString; // "John 3:16"
Reference.parse("Jn 3:16", { language: "pt" }).displayString; // "Jonah 3:16"
Reference.parse("Juan 3:16", { language: Languages.spanish });
```

A language may be a `Languages` value or a string such as `"es"`, `"Spanish"`
or `"es-MX"`.

### Verse subdivisions and source labels

A verse may carry one letter `a` to `z`. Uppercase input is accepted and
written in lowercase.

```ts
import { Books, VerseLabel, VerseRef } from "bible-io-references";

const verse = VerseRef.parse("John 1:5A");
verse.verse; // 5
verse.subdivision; // "a"
verse.verseLabel; // "5a"
```

A translation may store verses 3 and 4 as one entry labeled `3-4`.
`VerseLabel` keeps that label exactly as written and resolves it when the
book and chapter are known:

```ts
const label = VerseLabel.parse("3–4");
label.source; // "3–4"
label.displayString; // "3-4"
label.toReference({ book: Books.john, chapter: 1 }).displayString; // "John 1:3-4"
```

### Passages

`Passage.parse` reads whole books, chapters, verse lists and
semicolon-separated sequences. The result is a `BookPassage`,
`ChapterPassage`, `VersePassage` or `PassageSequence`; check `type` (`"book"`,
`"chapter"`, `"verses"` or `"sequence"`).

```ts
import { Passage } from "bible-io-references";

Passage.parse("John").type; // "book"
Passage.parse("John 3-5").type; // "chapter"
Passage.parse("John 3:16,18-20,4:1").type; // "verses"
Passage.parse("Jude 5").displayString; // "Jude 1:5"
```

In the single-chapter books (Obadiah, Philemon, 2 John, 3 John and Jude) a
lone number is a verse. Pass `singleChapterBooks` to `PassageParser` to
change that set.

### Custom aliases

```ts
import { Books, PassageParser, ReferenceParser } from "bible-io-references";

const parser = new ReferenceParser({
  aliases: { favorite: Books.john }, // any language; outranks built-in names
  aliasesByLanguage: { fi: { Johannes: Books.john } },
  preferredLanguages: ["pt"], // tried first when a name is shared
  ambiguityPolicy: "reject", // fail instead of choosing between books
});
parser.parse("favorite 3:16").displayString; // "John 3:16"
parser.tryParseBook("1 Cor"); // Books.firstCorinthians

const passages = new PassageParser({ referenceParser: parser });
```

## Formatting

```ts
const reference = Reference.parse("John 3:16-17");
reference.displayString; // "John 3:16-17"
reference.format({ language: "es" }); // "Juan 3:16-17"
reference.format({ language: "es", bookNameStyle: "short" }); // "Jn 3:16-17"
reference.format({ compactRanges: false }); // "John 3:16-John 3:17"
```

Passages have the same `format` method. Use `ReferenceFormatter` to format
many values with one set of options.

## JSON, OSIS and USFM

`toJSON` returns the stable form shared by all four packages, so
`JSON.stringify` works directly. `fromJSON` reads it back.

```ts
const verse = Reference.parse("John 1:5a");
JSON.stringify(verse);
// {"type":"verse","book":"jo","chapter":1,"verse":5,"subdivision":"a"}
Reference.fromJSON(JSON.parse(text)).equals(verse); // true

verse.osisIdentifier; // "John.1.5!a"
verse.usfmIdentifier; // "JHN 1:5a"
referenceFromOsisIdentifier("2Cor.6.14-2Cor.7.1");
referenceFromUsfmIdentifier("JHN 3:16-17");
```

The `book` value is the book's compact code. Jonah's code is `jon` and
John's is `jo`; data written before 2.0.0 that uses `jn` for Jonah still
loads.

Values are immutable and compared with `equals`, not `===`. Verses sort with
`compareTo`:

```ts
verses.sort((left, right) => left.compareTo(right));
```

## Finding references in text

```ts
import { ReferenceExtractor } from "bible-io-references";

const extractor = new ReferenceExtractor();
const text = "Study John 3:16 and Acts 2:1-4 today.";

for (const match of extractor.extract(text)) {
  match.sourceText; // "John 3:16"
  match.start; // 6, a UTF-16 offset as used by String.prototype.slice
  match.end; // 15
  match.passage; // the parsed Passage
}

extractor.replaceMatches(text, (match) => `<${match.passage.osisIdentifier}>`);

extractor.linkifyMarkdown(text, {
  uriBuilder: (match) => `https://example.org/${match.passage.osisIdentifier}`,
});
// "Study [John 3:16](https://example.org/John.3.16) and [Acts 2:1-4](https://example.org/Acts.2.1-Acts.2.4) today."
```

Matches run left to right and never overlap. Whole-book names without a
number, such as "Genesis", are skipped unless you pass
`includeBareBooks: true`. Short lowercase words that happen to be
abbreviations ("is", "am", "mark") are not matched.

To link references in a web page, run the extractor over text nodes rather
than over HTML source, so that tags and attributes are never rewritten:

```ts
const extractor = new ReferenceExtractor();
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
const nodes: Text[] = [];
while (walker.nextNode()) nodes.push(walker.currentNode as Text);

for (const node of nodes) {
  if (node.parentElement?.closest("a, script, style, textarea")) continue;
  const matches = extractor.extract(node.data);
  // Work backwards so that earlier offsets stay valid.
  for (const match of matches.reverse()) {
    const range = document.createRange();
    range.setStart(node, match.start);
    range.setEnd(node, match.end);
    const link = document.createElement("a");
    link.href = `https://example.org/${match.passage.osisIdentifier}`;
    range.surroundContents(link);
  }
}
```

## Books and languages

```ts
import { BibleBook, Books, bookNamesByLanguage } from "bible-io-references";

Books.john.fullName; // "John"
Books.john.abbreviation; // "jo"
Books.firstCorinthians.osisIdentifier; // "1Cor"
BibleBook.values.length; // 83
BibleBook.fromAbbreviation("mt"); // Books.matthew
bookNamesByLanguage.es.john; // ["Juan"]
```

The 83 books cover the Protestant canon, the Catholic deuterocanonical books
and additional Eastern Orthodox books. The list is an inventory, not a claim
that every edition includes every book.

## Command line

```sh
npx bible-io-references "John 3:16-17"                    # John 3:16-17
npx bible-io-references --format json "John 1:5a"
npx bible-io-references --format osis "John 3:16-17"      # John.3.16-John.3.17
npx bible-io-references --language es "Juan 3:16"
npx bible-io-references --batch --format json < references.txt
npx bible-io-references --input references.txt
```

Batch input is UTF-8 with one passage per line; with `--format json` the
output is JSON Lines, including one line per failure. Exit codes are 0 for
success, 64 for bad usage, 65 for a parse failure and 66 for unreadable
input.

## Coming from the other packages

The behavior is the same; the names follow JavaScript conventions.

| Dart                                        | TypeScript                                         |
| ------------------------------------------- | -------------------------------------------------- |
| `BibleBookEnum.john`                        | `Books.john` (a `BibleBook`)                       |
| `BibleLanguageEnum.spanish`                 | `Languages.spanish`, or the string `"es"`          |
| `Reference.parse(s, language: l)`           | `Reference.parse(s, { language: l })`              |
| `reference is VerseRef`                     | `reference.type === "verse"`                       |
| `VerseRef.checked(...)`                     | `new VerseRef({ ... })`, which always validates    |
| `a == b`                                    | `a.equals(b)`                                      |
| `toJson()` / `fromJson()`                   | `toJSON()` / `fromJSON()`                          |
| `result.valueOrNull` / `result.errorOrNull` | `result.ok`, then `result.value` or `result.error` |
| `ParseVerseRefError`                        | `ReferenceParseError`                              |
| `FormatException`                           | `ReferenceFormatError`                             |
| `ReferenceInputNormalizer.normalize(s)`     | `normalizeReferenceInput(s)`                       |
| `ReferenceAmbiguityPolicy.reject`           | `"reject"`                                         |
| `copyWith(clearSubdivision: true)`          | `copyWith({ subdivision: null })`                  |

Source offsets are UTF-16 code units, as in Dart and in JavaScript strings.
The deprecated aliases of the other packages and Dart's legacy
`verseRefFromStr` helpers are not included.

## Development

See the monorepo's [development](../../docs/development.md),
[testing](../../docs/testing.md) and [release](../../docs/releasing.md)
guides. The book and language tables under `src/generated/` are generated
from `data/`; do not edit them by hand.

```sh
npm ci
npm run format:check
npm run typecheck
npm test
npm run build
```

## License

[AGPL-3.0-only](LICENSE)
