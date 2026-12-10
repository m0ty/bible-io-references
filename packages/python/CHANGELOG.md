# Changelog

## 2.0.0 - 2026-12-09

### Breaking changes

- Jonah's compact code is now `jon` instead of `jn`. It is the value of `BibleBookEnum.Jonah.abbreviation`, of `book` in JSON-shaped dictionaries, and of the short English display. `BibleBookEnum.from_abbreviation("jn")` and stored dictionaries with `"book": "jn"` still read as Jonah (see `LEGACY_BOOK_ABBREVIATIONS`).
- Typed `Jn` now means John in English and auto mode (`Jn 3:16`), where it used to mean Jonah. Write `Jon` or `Jonah` for Jonah. `Jo` is still John, and Portuguese keeps `Jn` for Jonas when selected.

### Added

- Dart 1.2 subdivisions (`VerseRef.subdivision`, labels such as `5a`) and source-preserving `VerseLabel`, throughout parsing, ranges, passages, formatting, identifiers, extraction, JSON-shaped dictionaries, and the CLI.
- Common English names and abbreviations for parsing (`Gen`, `Matt`, `Psalm`, `Song of Songs`, `Ecclesiasticus`), generated from shared data.
- Roman, ordinal and spelled-out book numbers in every language: `II Cor`, `2nd Cor`, `Second Corinthians`, `I John`.
- `ReferenceParser.try_parse_book` and `parse_book_result` to resolve a book name or abbreviation on its own (`1 Cor`, `II Cor`, `Juan`).
- `BibleBookEnum.from_abbreviation` and `try_from_abbreviation`, `BibleLanguageEnum.parse` and `try_parse`, and the read-only `LEGACY_BOOK_ABBREVIATIONS` mapping.

### Fixed

- `Ps 23` no longer parses as Psalm 151 chapter 3. A number after a space is a chapter unless an alias is spelled with that space, and a passage is never split between two digits. A few aliases that end in a number change with this: `Sal 151` and `Mzm 151` are now Psalms chapter 151, where `Sal151` and `Psalm 151` still name the book.
- Extraction now matches the Dart package on three edge cases: a lowercase common word (`is`, `am`, `mark`) is no longer read as the end book of a cross-book range (`Gen 1:1 - is.1.3`); with bare books enabled, a book directly before `:` or ` - ` followed by a reference is still found (`Isaiah - 1Pet.1.1`); and a cross-book range with a dotted end (`John 1.2 - Jean 3.4`) parses instead of failing with a range error.

### Aligned with the other packages

The six packages are now compared with each other on generated input (tools/parity in the repository) and give the same answer for every case. Reaching that changed these behaviors:

- The Arabic, German and Korean names and abbreviations that only this package accepted are now shared data and accepted by every package. Two Arabic short forms were dropped because they collided: `مر` is Mark only (Lamentations is `مرا`) and `يو` is John only (Joel is `يؤ`). `DOCUMENTED_LANGUAGE_TERM_COLLISIONS` is empty, and `data/python-overrides.json` no longer adds terms.
- Language names with a region or edition suffix are accepted: `BibleLanguageEnum.parse("Spanish-MX")` is Spanish, as `es-MX` already was.
- U+001C to U+001F are no longer whitespace. Whitespace is the Unicode White_Space set; U+1680 is normalized to a space.
- With an explicit language, a book is found by its compact spelling even when only another language spells it with a space.
- Extraction treats combining marks as part of a word, so a bare book is not found directly in front of a number after a vowel sign (`फिले16`).
- Error codes: parsing a single verse from range syntax and malformed labels or selections are `pattern_mismatch` before any number is judged; a passage whose book token ends in a dash is an `unknown_book`.
- The parser splits book and coordinates only at ASCII digits.

### Deprecated

These still work, emit a `DeprecationWarning`, and will be removed in a future major version. They are the names the Dart package deprecated in 2.0.0.

- `BibleBookEnum.from_str` and `as_str()`: use `from_abbreviation` and `abbreviation`
- `BibleLanguageEnum.from_str`: use `BibleLanguageEnum.parse`
- `ReferenceExtractor.find_all`, `linkify` and `markdown_linkify`: use `extract`, `replace_matches` and `linkify_markdown`
- `PassageMatch.start_offset` and `end_offset`: use `start` and `end`

### Changed

- Parsing and extraction are much faster on long input. Already-normalized text is not rebuilt, the passage parser stops trying ever-longer book tokens past the longest known alias, chapter patterns no longer backtrack through every digit of a long number, and the extractor checks candidate starts with a book lookup instead of a full passage parse. A 40,000-character run of numbers fails in milliseconds instead of minutes.
- The package moved into the BibleIO References monorepo with its identity preserved. Its embedded reference data is generated from the shared canonical inventory, keeping Python's extra aliases, and it runs the 547 shared compatibility cases.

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
