# Initial migration assessment

Assessed 2026-11-12, before changing implementation code. Only the three
reference repositories were discovered in the local repositories directory.
All source worktrees were clean. The destination initially contained LICENSE
and commit `96a0c20`, with origin `m0ty/bible-io-references`.

| Source repository (under `C:/Users/MotyF/repos`) | Source HEAD | Package | Version | Distribution |
| --- | --- | --- | --- | --- |
| bible-io-references-dart | 9a3ac68 | bible_io_references | 1.2.0 | pub.dev |
| bible-io-references-py | 91dd309 | bible-io-references | 1.1.0 | PyPI |
| bible-io-references-rust | ee6b0ca | bible-io-references | 1.1.1 | crates.io |

Each origin is `https://github.com/m0ty/<source-name>.git`. Licenses are
AGPL-3.0; the root license and every package license are retained.

## Baseline evidence

Pristine subtree imports were tested before changing implementation code.
Local toolchains: Dart 3.11.4, Python 3.14.0, Rust/Cargo 1.99.0.

| Directory | Command | Result |
| --- | --- | --- |
| packages/dart | `dart pub get`, `dart test --reporter compact` | 2,611 passed |
| packages/python | `PYTHONPATH=src python -m pytest -q` | 2,709 passed |
| packages/rust | `cargo test --all-features --locked` | 81 library, 11 CLI, 7 integration, 6 documentation tests passed (105 total) |

The native suites include public API, languages, normalization, identifiers,
passages, formatting, extraction, and CLI coverage. Dart also has property,
integration, concurrency, and benchmark tests. These tests remain in place.

## Behavior and gaps

All implementations expose immutable references and ascending ranges, typed
diagnostics/nonthrowing parsing, configurable aliases and ambiguity metadata,
book/chapter/list/sequence passages, localized formatting, Unicode normalization,
source spans, prose extraction/linkification, OSIS/USFM identifiers, serialization,
and a batch CLI. They model 83 ordered books and English plus 12 localized packs.
No implementation enforces edition-specific chapter/verse counts or canon
membership. Coordinates use sanity bounds 1..999.

Python and Rust explicitly target Dart 1.1.0 (`8399fac`). Dart 1.2.0 adds
subdivisions and source-preserving VerseLabel values across these functional
families. This is the parity work required during consolidation.

Offsets intentionally differ: Dart UTF-16 units, Python code points, Rust UTF-8
bytes. Existing Python/Rust alias and punctuation supersets must be retained.
Rust JSON support remains optional through its serde feature. Existing positional
constructors, checked APIs, legacy imports, and wire shapes must stay compatible.

Book identifiers, ordering and localized names/abbreviations are duplicated.
Central data must preserve native-only accepted aliases. There are no authoritative
edition-specific verse count tables to consolidate.

## Existing builds/releases and risks

Dart uses pub, SDK >=3.0, no runtime dependencies, tests/lints as dev dependencies.
Its CI uses stable Dart and a reusable pub.dev publish workflow on Release tags.
Python uses hatchling, Python >=3.10, no runtime dependencies, pytest/mypy/build
development tools, uv.lock, and a PyPI release workflow. Rust uses edition 2024,
MSRV 1.85, optional serde, serde_json for tests, and crates.io publish automation.
All source release tags have been imported with language namespaces.

Risks: incomplete subdivision propagation (especially identifiers, extraction,
CLI and JSON), lost alias supersets, missing packaged assets, stale monorepo
paths, and old publishing triggers. Release automation will be prepared with
explicit approval gates; no remote push, release, archive or publication is
authorized by this migration.

## Execution

Use nonsquashed `git subtree add` imports and namespaced legacy tags. First
retain native tests, then establish a shared specification/fixtures, port
Dart 1.2 behavior, centralize portable data with reproducible embedded outputs,
and validate builds, isolated installs, CI and documentation. Preserve package
versions during migration; choose new release versions separately before publishing.
