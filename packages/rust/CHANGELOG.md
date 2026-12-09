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
