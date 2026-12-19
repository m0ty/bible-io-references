# Changelog

All notable changes to the Swift package are documented in this file.

## 2.0.0

First release of the `BibleIOReferences` Swift package. It starts at 2.0.0
because it follows the behavior of the Dart, Python, Rust, TypeScript, C# and
Kotlin 2.0.0 packages, and implements shared specification 1.0.0.

### Added

- `Reference` (`.verse` or `.range`), `VerseRef` and `VerseRangeRef` with
  `parse`, `parseDetailed`, `Codable`, value equality and ordering.
- Verse subdivisions (`John 1:5a`) and `VerseLabel` for source labels such as
  `3-4`.
- `Passage` values for whole books, chapters, verse lists and sequences, with
  single-chapter-book shorthand (`Jude 5`).
- `ReferenceParser` and `PassageParser` with custom aliases, per-language
  aliases, preferred languages, an ambiguity policy and parse metadata.
- English plus 12 localized language packs, generated from the shared `data/`
  tables, with automatic language detection.
- `ReferenceFormatter` and `formatted(...)` for localized long or short book
  names.
- OSIS and USFM identifiers for references and passages, and strict parsers
  for both.
- `ReferenceInputNormalizer` for fullwidth forms, Arabic-Indic digits,
  right-to-left controls and marks, with UTF-16 source mapping.
- `ReferenceExtractor` to find passages in prose, replace them, and write
  Markdown links.
- No dependencies, not even Foundation. Swift 5.9 or later; tested on Linux
  and macOS.
