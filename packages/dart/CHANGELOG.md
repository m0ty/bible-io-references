## 2.0.0 - 2026-12-09

### Breaking changes

- Jonah's compact code is now `jon` instead of `jn`. It is the value of
  `BibleBookEnum.jonah.abbreviation` and of `book` in JSON output.
  `BibleBookEnum.fromAbbreviation('jn')` and stored JSON with `"book": "jn"`
  still read as Jonah (see `legacyBookAbbreviations`).
- Typed `Jn` now means John in English and auto mode (`Jn 3:16`), where it
  used to mean Jonah. Write `Jon` or `Jonah` for Jonah. `Jo` is still John.
  Portuguese keeps `Jn` for Jonas when selected.

### Added

- Common English names and abbreviations (`Gen`, `Matt`, `Rom`, `Rev`,
  `Psalm`, `Song of Songs`, `Ecclesiasticus`), so they also parse with
  `language: BibleLanguageEnum.english` and are detected as English. The
  generated table is `englishBookAliases` in `languages/english.dart`.
- Roman, ordinal, and spelled-out book numbers in every language: `II Cor`,
  `2nd Cor`, `Second Corinthians`, `I John`
- `ReferenceParser.tryParseBook` to resolve a book name or abbreviation alone
- `BibleBookEnum.fromAbbreviation` and `tryFromAbbreviation`
- `BibleLanguageEnum.parse` and `tryParse`

### Fixed

- `Passage.parse('Ps 23')` and prose extraction no longer return Psalm 151
  chapter 3. A number after a space is a chapter unless an alias is spelled
  with that space, so the compact aliases `PS2` (Psalm 151) and `요1` (1 John)
  no longer absorb a chapter digit, and a passage is never split between two
  digits. A few aliases that end in a number change with this: `Sal 151` and
  `Mzm 151` are now Psalms chapter 151, where `Sal151`, `Salmo 151` and
  `Psalm 151` still name the book.
- `ReferenceExtractor.extract` is no longer quadratic around every number.
  It searches only from offsets that begin with a book name and reuses parse
  results, which turns minutes into milliseconds for long prose and returns
  the same matches.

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
  `numeric_token_out_of_range` (was `invalid_numeric_token`), `parseVerse` given range
  syntax is a `pattern_mismatch`, and input with no book such as `12:3` is a
  `pattern_mismatch` (was `unknown_book`).
- The `input` of a book match in parse metadata has its whitespace runs
  collapsed, like `normalizedInput`.

### Deprecated

These still work and will be removed in a future major version.

- `BibleBookEnum.fromStr` and `asStr()`: use `fromAbbreviation` and
  `abbreviation`
- `BibleLanguageEnum.fromStr`: use `BibleLanguageEnum.parse`
- `ReferenceExtractor.findAll`, `linkify` and `markdownLinkify`: use
  `extract`, `replaceMatches` and `linkifyMarkdown`
- `PassageMatch.startOffset` and `endOffset`: use `start` and `end`

### Changed

- `ParseBibleBookError` also implements `Exception`, so `on Exception`
  handlers catch it like the other parse failures. It still extends `Error`.
- Parsing normalizes and matches each input once, language and JSON book
  lookups use tables, and very long digit-heavy input no longer costs
  quadratic time
- `ReferenceInputNormalizer.normalize` returns already-normalized input
  without building source spans
- Every public member has a doc comment, and the `const` `VerseRef` and
  `VerseRangeRef` constructors are documented as validating with assertions
  only; `.checked` validates in every build mode
- Removed the unused `bin/package.dart` wrapper. The `bible_io_references`
  executable is unchanged.

## 1.2.0 - 2026-09-22

### Added

- Optional `VerseRef.subdivision` and `verseLabel` for labels such as `5a`,
  including parsing, ordering, checked copies, and backward-compatible JSON
- Subdivision-aware ranges, passage lists, single-chapter shorthand, localized
  formatting, prose extraction, CLI output, and OSIS/USFM round trips
- `VerseLabel` to retain one source entry's exact combined or subdivided label,
  serialize it to JSON, and resolve it to a verse or range within a chapter
- Public import compatibility and subdivision regression tests

### Changed

- Organized the reference library into focused parts for models, parsers,
  metadata, alias lookup, legacy parsing, and shared validation

## 1.1.0 - 2026-07-12

### Added

- Conventional `package:bible_io_references/bible_io_references.dart` entrypoint
- Non-throwing `tryParse` and typed `ParseResult` APIs
- Typed parse error classifications while preserving legacy string codes
- Value equality, checked copying, comparison, and JSON round-tripping
- Localized long/short reference formatting and supported-language introspection
- Configurable `ReferenceParser` aliases, language priority, and ambiguity rejection
- Detected-language, selected-book, custom-alias, and alternate-match metadata
- Immutable `Passage` values and `PassageParser` support for whole books,
  chapters, chapter ranges, verse lists, semicolon-separated sequences, and
  configurable single-chapter shorthand
- Localized passage formatting plus OSIS and USFM serialization for every
  passage variant
- Reference-oriented Unicode normalization for compatibility punctuation,
  fullwidth forms, Arabic-Indic digits, combining/vocalization marks, RTL
  controls, Unicode spacing, and CJK book/chapter adjacency
- UTF-16 source-span mapping through `ReferenceInputNormalization`
- Parser-driven `ReferenceExtractor` matches with exact original offsets,
  one-pass replacement, generic linkification, and escaped Markdown links
- Complete OSIS and USFM book/reference identifiers with reverse parsing
- Published CLI executable with rich-passage language/text/JSON/OSIS/USFM
  output and a package example
- UTF-8 CLI batch processing from stdin or files with JSON Lines and exit codes
- Linux and Windows CI for formatting, analysis, and the full test suite

### Changed

- Reference validation remains edition-neutral: chapter and verse numbers use
  broad sanity limits, while canon membership and edition-specific numbering
  are intentionally not enforced

### Fixed

- Cross-book ranges are now recognized by `Reference.parse`
- Empty input has a dedicated `empty_reference` diagnostic
- Horizontal-bar range separators are supported
- Pathological chapter and verse numbers are rejected by broad sanity limits
- Previously undiscovered property, integration, concurrency, and benchmark tests now run by default
- Ambiguous two-character Arabic aliases no longer silently select different books
- README license badge and wording now match the repository's AGPL-3.0 license

## 1.0.0

### 🎉 Initial Release

**Core Features:**
- Parse single verse references (`VerseRef`)
- Parse verse ranges (`VerseRangeRef`)
- Support for flexible formatting (colons, dots, various dash types)
- Multi-language support with intelligent auto-detection
- Comprehensive error handling with detailed diagnostics

**API Design:**
- Immutable, thread-safe data structures
- Sealed class hierarchy for type safety
- Static parsing methods on classes
- Backward-compatible legacy functions

**Languages Supported:**
- English (complete)
- Spanish (complete)
- French (complete)
- German (complete)
- Portuguese (complete)
- Russian (complete)
- Korean (complete)
- Chinese (complete)
- Hebrew (complete)
- Hindi (complete)
- Indonesian (complete)
- Tagalog (complete)

**Quality Assurance:**
- 2400+ comprehensive tests
- Property-based testing
- Performance benchmarks
- Language data quality validation
- Concurrent operation testing

**Performance:**
- Sub-millisecond parsing performance
- Zero external dependencies
- Memory efficient implementation
- Thread-safe operations
