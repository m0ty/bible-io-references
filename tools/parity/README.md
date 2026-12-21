# Cross-package parity check

The shared fixtures under tests/fixtures are the contract: reviewed inputs with
explicit expected answers. This check complements them with a large generated
corpus and asks a different question: do all packages give the same answer?
No package is the reference. A difference means at least one package is wrong,
or the contract does not say what the answer should be. Either way the case
should be decided, recorded as a shared fixture, and fixed where needed.

The check cannot see a mistake that every package shares; only fixtures and the
specification can.

## Pieces

| Piece | Location |
| --- | --- |
| Corpus generator | `tools/parity/corpus.py` (Python, reads data/) |
| Comparison | `tools/parity/compare.py` |
| Dart runner | `packages/dart/tool/parity.dart` |
| Python runner | `packages/python/tools/parity/run.py` |
| Rust runner | `packages/rust/examples/parity.rs` (needs the serde feature) |
| TypeScript runner | `packages/typescript/tools/parity/run.mjs` (needs dist/) |
| C# runner | `packages/csharp/tools/parity/Runner` |
| Kotlin runner | `packages/kotlin/tools/parity/runner` (`./gradlew parity`) |
| Swift runner | `packages/swift/Tools/Parity` (executable target `BibleIOReferencesParity` in the root Package.swift) |

A runner reads the corpus and writes exactly one JSON value per corpus line,
in the same order, using the package's public API only.

## Corpus cases

Each line is an object with `op`, `text` and, depending on the operation,
`language` (a language code or null for the default), `config` (custom parser:
`aliases`, `aliasesByLanguage`, `preferred`, `ambiguity`), `single`
(single-chapter book codes), `bare`, `behind`/`ahead` (extractor windows),
`style` and `compact` (formatting).

| op | Answer |
| --- | --- |
| `ref`, `verse`, `range` | non-throwing parse: `{value, display, meta}` or `{error}` |
| `passage` | as above plus `osis` and `usfm` |
| `book` | book code or null |
| `extract` | list of `{start, end, source, value, meta}` |
| `format` | formatted passage string |
| `lang` | language code or null |
| `norm` | `{text, spans}`, one `[start, end]` span per UTF-16 unit of `text` |
| `osis`, `usfm` | reference JSON or `{"error": "format"}` |
| `label` | `{display, combined, reference, normalized}` or `{error}` |

`value` is the package's stable JSON (spec/api.md), `meta` the parse metadata
(`normalizedInput`, `detectedLanguage`, `detectedLanguages`, `bookMatches`),
and `error` the stable error code. All offsets are UTF-16 code units: packages
that count code points (Python) or UTF-8 bytes (Rust) convert them.

Any other exception is answered as `{"crash": message}` and is always a
failure. A package that cannot represent a case natively answers
`{"skip": reason}` and is left out of that case; Rust does this for text with
unpaired UTF-16 surrogates, which cannot be a Rust string, and Swift does the same for the same reason.

## Running it

From the repository root, with each package built as in docs/testing.md:

```sh
python tools/parity/corpus.py "$TMP/corpus.jsonl" 1
(cd packages/dart && dart run tool/parity.dart "$TMP/corpus.jsonl" "$TMP/dart.jsonl")
python packages/python/tools/parity/run.py "$TMP/corpus.jsonl" "$TMP/python.jsonl"
(cd packages/rust && cargo run --release --features serde --example parity -- "$TMP/corpus.jsonl" "$TMP/rust.jsonl")
(cd packages/typescript && node tools/parity/run.mjs "$TMP/corpus.jsonl" "$TMP/typescript.jsonl")
(cd packages/csharp && dotnet run --project tools/parity/Runner -c Release -- "$TMP/corpus.jsonl" "$TMP/csharp.jsonl")
(cd packages/kotlin && ./gradlew parity "-Pcorpus=$TMP/corpus.jsonl" "-Presults=$TMP/kotlin.jsonl")
swift run -c release BibleIOReferencesParity "$TMP/corpus.jsonl" "$TMP/swift.jsonl"
python tools/parity/compare.py "$TMP/corpus.jsonl" dart="$TMP/dart.jsonl" \
  python="$TMP/python.jsonl" rust="$TMP/rust.jsonl" \
  typescript="$TMP/typescript.jsonl" csharp="$TMP/csharp.jsonl" \
  kotlin="$TMP/kotlin.jsonl" swift="$TMP/swift.jsonl" \
  --details "$TMP/differences.jsonl"
```

The corpus arguments are a seed and an optional size multiplier. Any subset of
two or more packages can be compared. `--report-only NAME` lists a package's
differences without failing the run. CI does not use it: since 2026-12-10 all
six packages agree and any difference fails the run.

Besides realistic references, prose and identifiers, the corpus builds short
strings from a small alphabet (a book, numbers, separators, whitespace). Those
reach corners of the grammar that realistic text rarely does, such as input
with no book or a dangling dash.

Two kinds of input are skipped for Rust and reported as such: text with
unpaired surrogates, which a Rust string cannot hold, and extraction with
explicit search windows over text with characters outside the Basic
Multilingual Plane, where Rust counts characters and the others UTF-16 units.

CI runs the check on every push and pull request with seed 1, and nightly with
a seed taken from the run, so new inputs are tried every night. A failing
nightly run prints the seed needed to reproduce it.
