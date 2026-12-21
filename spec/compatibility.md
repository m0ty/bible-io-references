# Compatibility requirements

Each package executes every shared fixture. No language allowlist or silent
skip may hide a failed contract case. Native suites supplement these fixtures.

Errors normalize to stable existing codes for empty input, unknown books,
numeric bounds and descending ranges. Identifier parser errors use the existing
identifier codes. Fixtures may use an `invalid_reference` semantic category,
which requires failure, never a success.

The cross-package parity check (tools/parity) runs the same generated inputs
through every package and requires identical results, including error codes,
metadata and extraction spans. No package is the reference; a difference is
resolved by deciding the rule, writing it in reference-format.md, adding
fixtures and changing every package that disagrees.

Source spans use native offsets: UTF-16 units in Dart, TypeScript, C# and Kotlin, Unicode
code points in Python, UTF-8 bytes in Rust. Shared extraction cases compare exact source text
and parsed passages, avoiding artificial offset conversions. Native tests cover
offset correctness. The extractor's search windows count the same native unit,
except in Rust, where they count characters so that a window reaches equally
far in every script; windows therefore differ between packages only for text
with characters outside the Basic Multilingual Plane. Rust strings cannot hold
unpaired surrogates, so the parity check skips such inputs for Rust.

Every package accepts the same book names and abbreviations: the aliases that
only Python used to accept are part of the shared data, except the Arabic
short forms `مر` for Lamentations and `يو` for Joel, which collided with Mark
and John and were dropped (`مرا` and `يؤ` remain). Rust accepts underscore locale tags,
offers FromStr/convenience parsing and a hyphenated CLI, and gates JSON behind
serde. Dart legacy helpers retain their older grammar. These conventions are
intentional. Pre-migration Python/Rust do not support Dart 1.2 subdivisions or
VerseLabel; the migration ports those capabilities without changing old calls.

TypeScript is a port of Dart 2.0.0 with JavaScript naming: values are compared
with `equals`, JSON uses `toJSON`/`fromJSON`, results are `{ ok, value }` or
`{ ok, error }`, and languages may be given as codes. Its constructors always
validate. It omits what the other packages keep only for older callers: the
deprecated aliases and Dart's legacy `verseRefFromStr` helpers and their
grammar. Its string functions accept an unknown language name as an
`unsupported_language` failure, where typed languages cannot express one.

C# is a port of Dart 2.0.0 with .NET naming. Offsets are UTF-16 units. Values
have value equality and operators, parsing offers `Parse`, `TryParse` and
`ParseDetailed`, and failures are `ReferenceParseException` or
`ReferenceFormatException`, both derived from `FormatException`. JSON uses
`ToJson`/`FromJson` and System.Text.Json converters; a document of the wrong
shape is a `ReferenceFormatException`. C# omits what the other packages keep
only for older callers: the deprecated aliases and Dart's legacy
`verseRefFromStr` helpers and their grammar. Case folding of characters outside
the bundled data follows each platform's Unicode tables, so a custom alias with
a character such as U+0130 can match differently than in Dart.

Kotlin is a port of the C# package with Kotlin naming and entry points that
read naturally from Java. Offsets are UTF-16 units. Values have value equality
(verse references are also comparable), parsing offers `parse`,
`parseOrNull` and `parseDetailed`,
and failures are `ReferenceParseException` or `ReferenceFormatException`, both
derived from `IllegalArgumentException`. JSON uses `toJson`/`fromJson` for text
and `toMap`/`fromMap` for plain maps, with no JSON library dependency; a
document of the wrong shape is a `ReferenceFormatException`. Enum constants use
upper snake case (`BibleBook.FIRST_SAMUEL`). Kotlin has no command line tool,
and like C# it omits the deprecated aliases and Dart's legacy `verseRefFromStr`
helpers and their grammar. The same note on case folding of characters outside
the bundled data applies.

Swift is a port of the Kotlin package with Swift naming. Offsets are UTF-16
units (`PassageMatch.utf16Range`, with `range` as `String.Index` bounds), and
the engine compares text by UTF-16 units, not by Swift's canonical string
equality, so it matches exactly what the other packages match. `Reference` and
`Passage` are enums with associated values, constructors that validate are
throwing initializers, parsing offers `parse` (throwing) and `parseDetailed`
(a `ParseResult`), and failures are `ReferenceParseError` (with the shared
snake_case codes) or `ReferenceFormatError`. JSON uses `Codable`; a document of
the wrong shape is a `DecodingError.dataCorrupted`. Swift has no command line
tool, omits the deprecated aliases and Dart's legacy `verseRefFromStr` helpers,
and lowercases like Java's `String.toLowerCase` (full mappings and final
sigma). Swift strings cannot hold unpaired surrogates, so parity runs skip
those generated inputs, as Rust does.

Python retains its historical three-component numeric `sort_key` property.
Comparing VerseRef values directly includes the optional subdivision, preserving
old property shapes while giving new values their correct ordering.

Installed packages contain their generated data. Consumers never need data/
or tests/ from the monorepo. Shared tests run in a checkout; ordinary native
package tests remain usable in standalone distributables.
