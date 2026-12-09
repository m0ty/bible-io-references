# Changelog

All notable changes to the TypeScript package are documented in this file.

## 2.0.0

First release of the TypeScript package. It starts at 2.0.0 because it follows
the behavior of the Dart, Python and Rust 2.0.0 packages, and implements
shared specification 1.0.0.

### Added

- `Reference`, `VerseRef` and `VerseRangeRef` with `parse`, `tryParse`,
  `parseResult`, `fromJSON`, `toJSON`, `equals`, `compareTo` and `copyWith`.
- Verse subdivisions (`John 1:5a`) and `VerseLabel` for source labels such as
  `3-4`.
- `Passage` values for whole books, chapters, verse lists and sequences, with
  single-chapter-book shorthand (`Jude 5`).
- `ReferenceParser` and `PassageParser` with custom aliases, per-language
  aliases, preferred languages, an ambiguity policy and parse metadata.
- English plus 12 localized language packs, generated from the shared `data/`
  tables, with automatic language detection.
- `ReferenceFormatter` and `format()` for localized long or short book names.
- OSIS and USFM identifiers for references and passages, and strict parsers
  for both.
- `normalizeReferenceInput` for fullwidth forms, Arabic-Indic digits,
  right-to-left controls and marks, with UTF-16 source mapping.
- `ReferenceExtractor` to find passages in prose, replace them, and write
  Markdown links.
- A `bible-io-references` command for single and batch parsing.
- ES modules with type declarations, and single-file browser bundles under
  `dist/browser/`.

### Notes

- Jonah's compact code is `jon` and John's is `jo`. Stored data that still
  uses Jonah's earlier code `jn` is read as Jonah. Typed English `Jn` is John.
- Names that the other packages keep only for backward compatibility are not
  part of this package: the deprecated aliases (`fromStr`, `findAll`,
  `linkify`, `markdownLinkify`, `startOffset`, `endOffset`) and Dart's legacy
  `verseRefFromStr` helpers.
