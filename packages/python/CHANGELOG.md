## Unreleased

- Consolidate into BibleIO References monorepo with preserved package identity/version.
- Port Dart 1.2 subdivisions and source-preserving VerseLabel throughout parsing, ranges, passages, formatting, identifiers, extraction, JSON, and CLI.
- Preserve existing APIs and add 515 shared compatibility cases plus native subdivision regressions.
- Generate embedded reference data from the shared canonical inventory, retaining native alias supersets.
- Fix `Ps 23` parsing as Psalm 151 chapter 3: a number after a space is a chapter unless an alias is spelled with that space, and passages are never split between two digits.
- Add common English names and abbreviations for parsing (`Gen`, `Matt`, `Psalm`, `Song of Songs`), generated from shared data.
- Accept Roman, ordinal and spelled-out book numbers: `II Cor`, `2nd Cor`, `Second Corinthians`.
- **Breaking:** Jonah's compact code is now `jon` instead of `jn` (JSON `book` value and short English display). Stored `jn` codes still load as Jonah.
- **Breaking:** typed `Jn` is now John in English and auto mode; write `Jon` for Jonah. `Jo` is still John, and Portuguese keeps `Jn` for Jonas.

# Changelog

## 1.1.0 - 2026-08-13

### Added

- Checked immutable reference construction, `1..999` coordinate bounds, total verse ordering, ascending same-book and cross-book range validation, non-throwing parse results, copy helpers, and stable dictionary round trips.
- Reusable configurable parsing with custom aliases, preferred languages, reject/prefer ambiguity policies, and detection metadata.
- Rich book, chapter, chapter-range, verse-list, and passage-sequence grammar.
- Unicode input normalization with exact source-span mapping.
- Localized long/short formatting and parsing-support introspection.
- Complete OSIS and USFM identifiers for all 83 modelled books.
- Parser-validated prose extraction, replacement, and Markdown linkification.
- Single-value and batch CLI output in text, JSON, OSIS, or USFM.
- Public-package identity, all-book identifier, Unicode, JSON, CLI, extraction, and cross-language parity tests.

### Changed

- Ambiguous cross-book shorthand such as `John 3:16-Acts 2` is rejected instead of silently inheriting chapter 3 for the end book.
- Direct constructors now reject invalid coordinates and descending ranges.
- Whitespace-only input reports `empty_reference`; malformed language suffixes and unsupported reserved languages are rejected explicitly.
- Package metadata now correctly declares the repository's AGPL-3.0-only license instead of the previous conflicting MIT classifier.
- Tests import the installed `bible_io_references` namespace, preventing duplicate module/class identities.

### Compatibility

- Existing enum members, abbreviations, canonical English string output, accepted separators, automatic-language precedence, `from_str` helpers, and legacy error string remain available.
