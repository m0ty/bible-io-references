# Changelog

All notable changes to the C# packages are documented in this file.

## 2.0.0

First release of `BibleIO.References` and `BibleIO.References.Cli`. They start
at 2.0.0 because they follow the behavior of the Dart, Python and Rust 2.0.0
packages, and implement shared specification 1.0.0.

### Added

- `Reference`, `VerseRef` and `VerseRangeRef` with `Parse`, `TryParse`,
  `ParseDetailed`, `FromJson`, `ToJson`, value equality, ordering and `With`.
- Verse subdivisions (`John 1:5a`) and `VerseLabel` for source labels such as
  `3-4`.
- `Passage` values for whole books, chapters, verse lists and sequences, with
  single-chapter-book shorthand (`Jude 5`).
- `ReferenceParser` and `PassageParser` with custom aliases, per-language
  aliases, preferred languages, an ambiguity policy and parse metadata.
- English plus 12 localized language packs, generated from the shared `data/`
  tables, with automatic language detection.
- `ReferenceFormatter` and `Format()` for localized long or short book names.
- OSIS and USFM identifiers for references and passages, and strict parsers
  for both.
- `ReferenceInputNormalizer` for fullwidth forms, Arabic-Indic digits,
  right-to-left controls and marks, with UTF-16 source mapping.
- `ReferenceExtractor` to find passages in prose, replace them, and write
  Markdown links.
- `System.Text.Json` converters on every model, `BibleBook` and
  `BibleLanguage`.
- The `bible-io-references` command, as the .NET tool package
  `BibleIO.References.Cli`, for single and batch parsing.
- Targets .NET Standard 2.0 and .NET 8, with nullable annotations, XML
  documentation, and trimming and native AOT compatibility.

### Aligned with the other packages

The six packages are now compared with each other on generated input
(tools/parity in the repository) and give the same answer for every case.
Reaching that changed these behaviors:

- More Arabic, German and Korean book names and abbreviations are accepted
  (142 terms that only the Python package knew, such as `Erstes Buch Mose`).
- With an explicit language, a book is found by its compact spelling even
  when only another language spells it with a space: `1 John 1:1` now parses
  as Spanish, which lists `1John`.
- U+1680 is normalized to a space. Parsing and extraction treat U+0085,
  U+2028 and U+2029 as whitespace, like tabs and line breaks, and ignore
  whitespace around the input.
- Extraction no longer starts or ends a match inside a word of any script:
  `sus` (Susanna) is not found in `Jésus`. Letters, marks and numbers count;
  Chinese, Japanese and Korean text still needs no spaces.
- Error codes: a run of digits too long for an integer is
  `numeric_token_out_of_range` (was `invalid_numeric_token`), `VerseRef.Parse` given range
  syntax is a `pattern_mismatch`, and input with no book such as `12:3` is a
  `pattern_mismatch` (was `unknown_book`).
- The `input` of a book match in parse metadata has its whitespace runs
  collapsed, like `normalizedInput`.

### Notes

- Jonah's compact code is `jon` and John's is `jo`. Stored data that still
  uses Jonah's earlier code `jn` is read as Jonah. Typed English `Jn` is John.
- Names that the other packages keep only for backward compatibility are not
  part of this package: the deprecated aliases (`fromStr`, `findAll`,
  `linkify`, `markdownLinkify`, `startOffset`, `endOffset`) and Dart's legacy
  `verseRefFromStr` helpers.
