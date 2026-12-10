# Compatibility requirements

Each package executes every shared fixture. No language allowlist or silent
skip may hide a failed contract case. Native suites supplement these fixtures.

Errors normalize to stable existing codes for empty input, unknown books,
numeric bounds and descending ranges. Identifier parser errors use the existing
identifier codes. Malformed syntax can have component-specific diagnostic
precedence; fixtures use an `invalid_reference` semantic category when exact
codes legitimately differ. This category requires failure, never a success.

Source spans use native offsets: UTF-16 units in Dart, TypeScript and C#, Unicode
code points in Python, UTF-8 bytes in Rust. Shared extraction cases compare exact source text
and parsed passages, avoiding artificial offset conversions. Native tests cover
offset correctness.

Existing Python/Rust extra aliases and punctuation are preserved; a common alias
must retain its documented resolution. Rust accepts underscore locale tags,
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

Python retains its historical three-component numeric `sort_key` property.
Comparing VerseRef values directly includes the optional subdivision, preserving
old property shapes while giving new values their correct ordering.

Installed packages contain their generated data. Consumers never need data/
or tests/ from the monorepo. Shared tests run in a checkout; ordinary native
package tests remain usable in standalone distributables.
