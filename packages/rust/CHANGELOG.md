# Changelog

## 2.0.0 - 2026-12-09

This release brings the crate to parity with the Dart package 2.0.0 and the
shared specification 1.0.0, now maintained in the BibleIO References monorepo.

### Breaking changes

- Jonah's compact code is now `jon` instead of `jn`. It is the value of
  `Book::Jonah.abbreviation()`, of `book` in serde JSON, and of the short
  English display. `Book::from_abbreviation("jn")` and stored JSON with
  `"book": "jn"` still read as Jonah.
- Typed `Jn` now means John in English and auto mode (`Jn 3:16`), where it
  used to mean Jonah. Write `Jon` or `Jonah` for Jonah. `Jo` is still John.
  Portuguese keeps `Jn` for Jonas when selected.

### Added

- Verse subdivisions (`5a`) and the source-preserving `VerseLabel` throughout
  parsing, ranges, passages, formatting, OSIS/USFM identifiers, extraction,
  JSON and the CLI, ported from Dart 1.2
- `ReferenceParser::try_parse_book` and `try_parse_book_with_language` to
  resolve a book name or abbreviation on its own, like Dart's `tryParseBook`
- Common English names and abbreviations generated from shared data
  (`Psalm`, `Song of Songs`, `Ecclesiasticus`)
- Roman, ordinal and spelled-out book numbers: `II Cor`, `2nd Cor`,
  `Second Corinthians`
- 547 shared compatibility cases run in the native test suite (with the
  `serde` feature), plus native subdivision regressions

### Fixed

- `Ps 23` no longer parses as Psalm 151 chapter 3. A number after a space is
  a chapter unless an alias is spelled with that space, and passages are never
  split between two digits.
- `ReferenceExtractor` searches only from offsets that begin with a book name
  and reuses parse results. 10 KB of reference-dense prose drops from about
  17 s to 0.2 s, with the same matches.
- Passage parsing no longer resolves a book for every number in long verse
  lists: a 5,000-item list drops from 1.5 s to under 2 ms.
- Extraction follows Dart at two edges: a dash before another book's dotted
  reference (`John 3:16 - Hos.1.1`) is treated like a failed cross-book range,
  and with bare books enabled a book directly before punctuation and a number
  (`Zephaniah:1 Kings 1:1`) is extracted.

### Aligned with the other packages

The six packages are now compared with each other on generated input
(tools/parity in the repository) and give the same answer for every case.
Reaching that changed these behaviors:

- Reference parsing follows the shared grammar exactly. Malformed input
  reports the shared error codes: `pattern_mismatch` where this crate used to
  report `missing_numeric_token` or `invalid_numeric_token`, and
  `numeric_token_out_of_range` for a run of digits too long for an integer.
  An unsupported language is reported before the syntax is judged.
- A book token is looked up as typed, then without periods, then without
  spaces, and the first spelling that names a book wins. Parse metadata
  therefore reports the alias as registered (`1 Kgs`, not `1kgs`) and lists
  only the alternatives of that spelling.
- More Arabic, German and Korean book names and abbreviations are accepted
  (142 terms that only the Python package knew).
- `ReferenceExtractor` search windows (`max_lookbehind`, `max_lookahead`)
  count characters of the normalized text instead of bytes, so a window
  reaches equally far in every script.
- Extraction treats U+0085, U+2028 and U+2029 as whitespace, a cross-book
  continuation may span a line break, and word boundaries use Unicode general
  categories (letters, marks and numbers; table generated from shared data).
- `auto_language_collisions` still lists each collision once, under its
  compact spelling.

### Deprecated

These still work and will be removed in a future major version.

- `ReferenceExtractor::find_all` and `find_all_with_language`: use `extract`
  and `extract_with_language`
- `ReferenceExtractor::linkify` and `linkify_with_language`: use
  `replace_matches` and `replace_matches_with_language`
- `ReferenceExtractor::markdown_linkify` and `markdown_linkify_with_language`:
  use `linkify_markdown` and `linkify_markdown_with_language`
- `PassageMatch::start_offset` and `end_offset`: use `start` and `end`

### Changed

- Consolidated into the BibleIO References monorepo with the same crate name
- Embedded reference data is generated from the shared canonical inventory,
  keeping the crate's documented extra aliases
- The Dart parity pin is Dart 2.0.0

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
