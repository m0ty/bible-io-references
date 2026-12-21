# Final local verification

Verified 2026-11-12 on Windows with Dart 3.11.4, Python 3.14.0, stable
Rust/Cargo 1.99.0 and Rust 1.85.0. Python tooling used pytest 9.2.0, mypy 2.4.1
and Ruff 0.17.5. CI's other Python versions and Linux runners are configured,
but their hosted runs have not occurred locally.

## Tests and static checks

| Working directory | Command | Result |
| --- | --- | --- |
| packages/dart | `dart pub get --enforce-lockfile` | Passed |
| packages/dart | `dart format --output=none --set-exit-if-changed .` | 72 files, no changes |
| packages/dart | `dart analyze --fatal-infos` | No issues |
| packages/dart | `dart test --reporter expanded` | **3,177 passed** (benchmarks skipped), including all **547 shared cases** |
| root | `python -m pytest packages/python/test -q` with workspace temporary/cache paths below | **3,272 passed**, including all **547 shared cases** |
| root | `python -m mypy --strict packages/python/src` | 28 source files, no issues |
| root | `python -m ruff format --check tools packages/python` | 65 files already formatted |
| packages/rust | `cargo fmt --all -- --check` | Passed |
| packages/rust | `cargo clippy --all-targets --all-features --locked -- -D warnings` | Passed |
| packages/rust | `cargo test --all-features --locked` | **115 native harness tests passed**, including one adapter executing all **547 shared cases** |
| packages/rust | `cargo test --no-default-features --locked` | **105 passed**; serde-based shared adapter intentionally absent |
| packages/rust | `cargo doc --all-features --no-deps --locked` | Passed with `RUSTDOCFLAGS='-D warnings -D missing_docs'` |
| packages/rust | `cargo +1.85.0 check --all-targets --all-features --locked` | MSRV passed |
| root | `python tools/validate_shared.py` | 547 unique cases, schema/declarations/data valid |
| root | `python tools/generate_data.py --check` | 33 embedded data files verified |
| root | `python -m unittest discover -s tools -p 'test_*.py'` | 3 tooling regression tests passed |
| root | `.migration/actionlint.exe -color` | actionlint 1.7.12: all four root workflows valid |

The final pytest command used these additional arguments to avoid a sandbox
account's inaccessible preexisting user temporary/cache directories:

```text
--basetemp=.migration/pytest-c0e2c7fb3c324c849ff6b875dfe7d472
-o cache_dir=.migration/pytest-cache-77c8fc12be794cb0b67dafdf81d8aafb
```

Local `dart` commands used the installed SDK executable directly at
`C:/FlutterSDK/flutter/bin/cache/dart-sdk/bin/dart.exe`, avoiding Flutter's
Windows bootstrap wrapper. Temporary migration logs were removed after the
results were recorded here. Initial baselines are in assessment.md.

The Rust all-feature breakdown is 85 library tests, 11 CLI tests, 13 integration
tests and 6 doctests. Its single shared integration test executes 547 fixture
cases internally; these are not reported as 547 additional native test functions.

## TypeScript package (added 2026-12-09)

Verified on Linux with Node.js 22.23.5, npm 10.9.9, TypeScript 5.9.3, Vitest
5.1.2, Dart 3.11.4, Deno 2.9.9, Bun 1.4.5 and Chromium 158. Windows and the
other Node.js versions are configured in CI but were not run locally.

| Working directory | Command | Result |
| --- | --- | --- |
| root | `python tools/generate_data.py --check` | 47 embedded data files verified |
| root | `python tools/validate_shared.py` | 547 unique cases; four packages declare spec 1.0.0 |
| root | `python -m unittest discover -s tools -p 'test_*.py'` | 3 tooling regression tests passed |
| packages/typescript | `npm run format:check` | Passed |
| packages/typescript | `npm run typecheck` | No errors (strict) |
| packages/typescript | `npm test` | **623 passed**, including all **547 shared cases** |
| packages/typescript | `npm pack` | Tarball built: 70 files |
| root | `python tools/verify_packages.py typescript` | Tarball installed outside the checkout and exercised on Node.js, Deno and Bun; CLI JSON, the classic-script bundle and a TypeScript consumer verified |
| packages/typescript | parity commands in testing.md, seed 1, then seeds 2 and 3 at size 3 | **364,945 observations, 0 differences** from Dart 2.0.0 |

The parity corpus covers every registered alias in every language as a book,
reference and passage, formatting of every book in every language and style,
generated references, passages, prose extraction (including bare books,
custom parsers and look-around bounds), normalization spans, OSIS/USFM
identifiers, verse labels and language names. It compares values, error
codes, parse metadata and UTF-16 offsets.

Both browser bundles and the unbundled ES modules were loaded in headless
Chromium from a local server: parsing, localized formatting and the README's
text-node linking example ran without console errors. The minified bundle is
about 207 kB, 42 kB gzipped. Extraction of 10 kB of prose took about 0.2 s and
20,000 reference parses about 0.1 s on the verification machine.

## Distributables and independent installs

| Command | Result |
| --- | --- |
| `python -m build --no-isolation packages/python` | Wheel and sdist built, including building the wheel from the sdist |
| `python tools/verify_packages.py python` | Both artifacts inspected, independently installed in fresh environments outside the checkout, and exercised with isolated imports, all localized packs, subdivisions, identifiers, labels, extraction and CLI JSON |
| `cargo package --manifest-path packages/rust/Cargo.toml --locked --offline` | Clean committed crate packaged and build-verified; 48 files, about 111 KiB compressed |
| `python tools/verify_packages.py rust` | Crate unpacked outside checkout, default-feature CLI JSON verified and serde feature compiled |
| `dart compile exe bin/bible_io_references.dart -o build/bible-io-references.exe` (packages/dart) | Standalone executable built |
| `dart pub publish --dry-run` (packages/dart) | **0 warnings**, approximately 115 KiB publication archive; nothing uploaded |
| `python tools/verify_packages.py dart` | Local package snapshot archived/unpacked outside checkout; external consumer installed it and exercised subdivisions/VerseLabel and every localized pack |

Python artifacts are under packages/python/dist/; the Rust crate is under
packages/rust/target/package/; the local Dart install-test archive is under
.migration/dist/. These generated outputs are ignored. The Dart snapshot
utility checks installation/assets; pub's own dry run independently validates
actual publication contents.

## Migration and compatibility audit

All three imported source HEADs remain ancestors of the monorepo HEAD, retaining
82 original commits (12 Dart, 65 Python, 5 Rust). All eight original release tag
objects match their namespaced legacy refs exactly. Original licenses match
byte-for-byte. All original native test files remain: 34 Dart, 26 Python and 15
Rust files, including test documentation/initializers. Dart/Rust test files match
their original contents; Python test syntax trees match after formatting.
Source worktrees remain clean. See history-imports.json for complete source
hashes, commit counts and tags.

No known compatibility defect remains in the shared cases. Python/Rust now
support Dart 1.2 subdivisions and source labels throughout the reference APIs.
Expanded extraction fixtures verify malformed-label rejection, cross-book
continuations, sentence periods, Unicode/CJK prose and complete source text.
Intentional native span units, alias supersets, legacy helper conventions and
optional Rust serde are documented in spec/compatibility.md. Existing plain
wire shapes and Python's numeric sort_key shape remain compatible; value
comparisons include subdivisions.

## Acceptance and external follow-up

All accessible implementations are consolidated with preserved histories,
APIs, licenses, versions and native tests. Shared specifications, fixtures,
adapters, canonical data, generation, CI, prepared independent releases, agent
instructions and development/architecture/testing/migration/release docs exist
and have the local evidence above.

No remote push, GitHub release, registry publication, credential setup or source
repository archival was performed. Before releases, choose new Python/Rust
versions, review/push the monorepo with authorization, run the hosted CI matrix,
and configure registry trusted publishers, protected environments and explicit
publish-enable variables as described in releasing.md. Those external actions
are the remaining adoption steps, not locally verified outcomes.

## Rust parity with Dart 2.0.0 (2026-12-09)

Run on Linux with Rust/Cargo 1.97.0, Rust 1.85.0 and Dart 3.11.4 after porting
Dart 2.0.0's `tryParseBook`, extraction pruning and passage split pruning to Rust.

| Working directory | Command | Result |
| --- | --- | --- |
| packages/rust | `cargo fmt --all -- --check` | Passed |
| packages/rust | `cargo clippy --all-targets --all-features --locked -- -D warnings` | Passed |
| packages/rust | `cargo test --all-features --locked` | 121 passed (91 library, 11 CLI, 13 integration, 6 doctests), 1 opt-in benchmark ignored; all 547 shared cases |
| packages/rust | `cargo test --no-default-features --locked` | 111 passed, 1 opt-in benchmark ignored |
| packages/rust | `cargo doc --all-features --no-deps --locked` | Passed with `RUSTDOCFLAGS='-D warnings -D missing_docs'` |
| packages/rust | `cargo +1.85.0 check --all-targets --all-features --locked` | MSRV passed |
| packages/rust | `dart --packages=../dart/.dart_tool/package_config.json tools/parity/dart_rust_parity.dart target/debug/bible-io-references` | 47,251 Dart/Rust observations, no differences |
| packages/rust | `cargo test --release --lib -- --ignored extraction_performance` | 10 KB of reference-dense prose extracted in about 0.2 s (about 17 s before) |

Extraction was also compared with Dart on about 900 generated documents built
from the shared fixture inputs, with and without bare books. The only remaining
differences are the documented Unicode word boundaries (`John 1:5α` is not
extracted in Rust).

## C# package (added 2026-12-09)

Verified on Linux with .NET SDK 10.0.115 and 8.0.134, Dart 3.11.4 and Python
3.13. Windows is configured in CI but was not run locally.

| Working directory | Command | Result |
| --- | --- | --- |
| root | `python tools/generate_data.py --check` | 61 embedded data files verified |
| root | `python tools/validate_shared.py` | 547 unique cases; five packages declare spec 1.0.0 |
| root | `python -m unittest discover -s tools -p 'test_*.py'` | 3 tooling regression tests passed |
| packages/csharp | `dotnet format --verify-no-changes --no-restore` | Passed |
| packages/csharp | `dotnet build -c Release --no-restore` | 0 warnings, 0 errors (warnings are errors) |
| packages/csharp | `dotnet test -c Release --no-build` | **678 passed** on .NET 8 and on .NET 10, including all **547 shared cases** |
| packages/csharp | `dotnet test -c Release -f net8.0 -p:TestNetStandard=true` | **678 passed** against the .NET Standard 2.0 build |
| packages/csharp | `dotnet pack -c Release -o artifacts` | BibleIO.References 2.0.0 (with symbols) and BibleIO.References.Cli 2.0.0 |
| root | `python tools/verify_packages.py csharp` | Packages inspected; library restored from a local feed into a consumer outside the checkout, 12 localized packs verified; tool installed and CLI JSON verified |
| packages/csharp | parity commands in testing.md, seed 1, then seeds 2 and 3 at size 3 | **364,696 observations, 0 differences** from Dart 2.0.0 |

The parity corpus covers every registered alias in every language as a book,
reference and passage, formatting of every book in every language and style,
generated references, passages, prose extraction (including bare books,
custom parsers and look-around bounds), normalization spans, OSIS/USFM
identifiers, verse labels and language names. It compares values, error
codes, parse metadata and UTF-16 offsets.

## Kotlin package (added 2026-12-10)

Verified on Linux with OpenJDK 21, Gradle 9.9.3 (wrapper), Kotlin 2.3.21,
Dart 3.11.4 and Python 3.13. The Java 8 test run and Windows are configured in
CI but were not run locally (no JDK 8 was available). The release workflow's
signing and upload to the Central Portal have not been run.

| Working directory | Command | Result |
| --- | --- | --- |
| root | `python tools/generate_data.py --check` | 75 embedded data files verified |
| root | `python tools/validate_shared.py` | 547 unique cases; six packages declare spec 1.0.0 |
| root | `python -m unittest discover -s tools -p 'test_*.py'` | 3 tooling regression tests passed |
| root | `python tools/check_release.py kotlin kotlin-v2.0.0` | Tag and version verified |
| packages/kotlin | `./gradlew clean build centralBundle` | ktlint clean; 0 warnings (warnings are errors); **599 tests passed**, including all **547 shared cases** and the Java API test; Android API 21 signature check passed; Javadoc built with no undocumented public members |
| root | `python tools/verify_packages.py kotlin` | Maven artifacts inspected (Java 8 class files, Kotlin standard library as the one dependency); a Java application outside the checkout resolved the staged module and verified 12 localized packs |
| packages/kotlin | parity commands in testing.md, seed 1, then seeds 2 and 3 at size 3 | **364,696 observations, 0 differences** from Dart 2.0.0 |

The parity corpus is the one described for C# above. The Android signature
check was confirmed to fail on a deliberate use of `java.util.Optional`.

## Swift package (added 2026-12-19)

Verified on Linux in the official Docker images swift:6.2-noble and
swift:5.9-jammy, with Dart 3.11.4 and Python 3.13. macOS is configured in CI
but was not run locally. The release workflow's tag step has not been run.

| Working directory | Command | Result |
| --- | --- | --- |
| root | `python tools/generate_data.py --check` | 91 embedded data files verified |
| root | `python tools/validate_shared.py` | 580 shared fixtures validated |
| root | `python -m unittest discover -s tools -p 'test_*.py'` | 3 tooling regression tests passed |
| root | `python tools/check_release.py swift swift-v2.0.0` | Tag and version verified |
| root | `swift format lint --strict --recursive Package.swift packages/swift` | Clean |
| root | `swift build --target BibleIOReferences` in Swift 6 language mode with warnings as errors | 0 warnings |
| root | `swift test` (Swift 6.2) | **39 tests passed**, including all **580 shared cases** |
| copy of the package | `swift test` (Swift 5.9) | 39 tests, 0 failures (shared cases skipped: no fixtures in the copy) |
| root | `python tools/verify_packages.py swift` | Package tested outside the checkout; a consumer package built against it and verified the localized packs |
| root | parity commands in tools/parity/README.md, Swift against Python: seed 1, then seeds 7 and 2026 at size 2 | **349,520 cases, 0 differences** (472, 980 and 954 cases skipped for unpaired surrogates) |

## Cross-package parity check (2026-12-10)

Run on Linux with Dart 3.11.4, Python 3.13, Rust/Cargo 1.97.0, Node.js 22.23.5,
.NET SDK 10.0.115 and OpenJDK 21, using the commands in tools/parity/README.md.

| Seed | Cases | Result |
| --- | --- | --- |
| 1 | 88,494 | Dart, TypeScript, C# and Kotlin agree on every case. Python is the odd one out in 2,694 cases, Rust in 8,230 (463 skipped: unpaired surrogates) |
| 2 | 88,531 | Dart, TypeScript and C# agree on every case (Kotlin not run). Python 2,634, Rust 8,264 (464 skipped) |

In 1,142 of the seed 1 cases Python and Rust agree with each other and not
with Dart, TypeScript, C# and Kotlin, which share their lineage (TypeScript
and C# are ports of Dart 2.0.0, Kotlin of C#). Being outvoted is therefore not proof of being wrong.
The main groups:

- Whitespace: U+1680 is a space in Python and Rust but not in the others;
  Python also treats U+001C-U+001F, and Rust U+0085, as whitespace.
- Bare-book extraction inside words: Dart, TypeScript and C# extract `sus`
  (Susanna) from inside `Jésus`; Python and Rust do not.
- Error codes for malformed input often differ (allowed by
  spec/compatibility.md for malformed syntax).
- Python's extra aliases (data/python-overrides.json) change some results,
  for example Arabic `مر` resolves to Lamentations instead of Mark and `يو` to
  Joel instead of John, and add metadata alternatives.
- Python does not accept language names with a region suffix such as
  `English-XX`.
- Rust reports a normalized alias (`1kgs`) instead of the matched alias text
  (`1 Kgs`) in parse metadata, lists more alternatives, and accepts some
  abbreviations with a trailing period (`Neh.`) that the others reject.

CI runs the check with Python and Rust as report-only packages until these are
decided and fixed.

## Cross-package alignment (2026-12-10)

Every difference found by the parity check above was decided and fixed, and
CI now fails on any difference in any of the six packages. The rules are in
spec/reference-format.md and each package's changelog lists what changed for
it. In short:

- Aliases: the 142 Arabic, German and Korean terms that only Python accepted
  are shared data. Arabic `مر` for Lamentations and `يو` for Joel were dropped
  because they collided with Mark and John. No display name changed.
- Whitespace is the Unicode White_Space set in every package; U+001C-U+001F
  are not whitespace.
- A book token is looked up as typed, then without periods, then without
  spaces, and the first spelling that names a book in the requested language
  wins.
- Extraction word boundaries cover letters, marks and numbers of every script,
  with the East Asian exception.
- Error codes are the same in every package, including for malformed input.
- Rust's reference grammar and alias lookup were rewritten to follow the
  shared rules; its extraction windows count characters.

Run on Linux with Dart 3.11.4, Python 3.13, Rust/Cargo 1.97.0 (and 1.85.0 for
the minimum supported version), Node.js 22.23.5, .NET SDK 10.0.115 and
OpenJDK 21.

| Working directory | Command | Result |
| --- | --- | --- |
| root | parity check, seed 1 (commands in tools/parity/README.md) | 95,885 cases, **0 differences** in six packages (478 skipped for Rust) |
| root | parity check, seed 2 | 95,974 cases, **0 differences** (484 skipped for Rust) |
| root | parity check, seeds 11-13 and 21-23 at three times the size | about 157,600 cases each, **0 differences** |
| root | `python tools/validate_shared.py` | 580 unique cases (33 new in tests/fixtures/cross_package_alignment.json) |
| root | `python tools/generate_data.py --check` | 76 embedded data files verified |
| root | `python -m pytest tools -q` | 3 passed |
| packages/dart | `dart format --output=none --set-exit-if-changed .`, `dart analyze --fatal-infos`, `dart test` | clean; **3,210 passed** (benchmarks skipped) |
| packages/python | `ruff format --check .`, `python -m mypy src`, `python -m pytest -q` | clean; **3,327 passed** |
| packages/rust | `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test --all-features`, `cargo test --no-default-features`, `cargo doc`, `cargo package`, `cargo +1.85.0 check --all-features` | clean; **121 passed** with all features, 111 without default features |
| packages/typescript | `npm run format:check`, `npm run typecheck`, `npm test`, `npm pack` | clean; **656 passed** |
| packages/csharp | `dotnet format --verify-no-changes`, `dotnet build -c Release`, `dotnet test -c Release`, `dotnet test -c Release -f net8.0 -p:TestNetStandard=true`, `dotnet pack` | clean, 0 warnings; **711 passed** on .NET 8, .NET 10 and the .NET Standard build |
| packages/kotlin | `./gradlew clean build centralBundle` | ktlint clean; **632 tests passed** |
| root | `python tools/verify_packages.py <package>` for all six | every built package installed and exercised outside the checkout |

The Rust runner skips two kinds of input (tools/parity/README.md): text with
unpaired surrogates, and extraction with explicit windows over text with
characters outside the Basic Multilingual Plane.
