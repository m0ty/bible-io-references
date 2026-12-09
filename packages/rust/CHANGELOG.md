## Unreleased

- Consolidate into BibleIO References monorepo with preserved package identity/version.
- Port Dart 1.2 subdivisions and source-preserving VerseLabel throughout parsing, ranges, passages, formatting, identifiers, extraction, JSON, and CLI.
- Preserve existing APIs and add 515 shared compatibility cases plus native subdivision regressions.
- Generate embedded reference data from the shared canonical inventory, retaining native alias supersets.
- Fix `Ps 23` parsing as Psalm 151 chapter 3: a number after a space is a chapter unless an alias is spelled with that space, and passages are never split between two digits.
- Generate the common English alias table from shared data and extend it (`Psalm`, `Song of Songs`, `Ecclesiasticus`).
- Accept Roman, ordinal and spelled-out book numbers: `II Cor`, `2nd Cor`, `Second Corinthians`.
- **Breaking:** Jonah's compact code is now `jon` instead of `jn` (JSON `book` value and short English display). Stored `jn` codes still load as Jonah.
- **Breaking:** typed `Jn` is now John in English and auto mode; write `Jon` for Jonah. `Jo` is still John, and Portuguese keeps `Jn` for Jonas.
- Match Dart 2.0.0 (parity pin advanced from Dart 1.2.0):
  - Add `ReferenceParser::try_parse_book` and `try_parse_book_with_language` to resolve a book name or abbreviation on its own, like Dart's `tryParseBook`.
  - `ReferenceExtractor` searches only from offsets that begin with a book name and reuses parse results, as Dart 2.0 does. 10 KB of reference-dense prose drops from about 17 s to 0.2 s, with the same matches.
  - Passage parsing no longer resolves a book for every number in long verse lists: a 5,000-item list drops from 1.5 s to under 2 ms.
  - Extraction follows Dart at two edges: a dash before another book's dotted reference (`John 3:16 - Hos.1.1`) is treated like a failed cross-book range, and with bare books enabled a book directly before punctuation and a number (`Zephaniah:1 Kings 1:1`) is extracted.
  - Deprecate `ReferenceExtractor::find_all`, `linkify`, `markdown_linkify` (and their `_with_language` forms) and `PassageMatch::start_offset`/`end_offset`, as Dart 2.0 does. Use `extract`, `replace_matches`, `linkify_markdown`, `start` and `end`.

# Changelog

## 1.1.1 - 2026-08-13

- Pinned the authoritative Dart upstream to an exact release commit
- Added exhaustive language-data and collision-contract regression tests
- Added a cross-runtime Dart/Rust parity checker and scheduled drift workflow
- Added Dart-compatible fallback errors, named parsing helpers, and checked
  verse-range copy helpers

## 1.1.0 - 2026-08-02

- Initial Rust implementation based on `bible-io-references-dart` Release 1.1.0
- Added checked book, verse, range, passage, language, and error value types
- Added multilingual configurable parsing and Unicode source normalization
- Added localized formatting, OSIS/USFM interoperability, and extraction
- Added optional Dart-compatible Serde representations and a batch CLI
- Added Dart-compatible metadata serialization and public alias introspection
- Added streaming CLI batch input and a crates.io-style executable name
- Moved all test implementations into `tests/unit`
