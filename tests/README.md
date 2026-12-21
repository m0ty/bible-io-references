# Shared compatibility tests

All 580 cases under fixtures/ are run by Dart `test/compatibility_test.dart`,
Python `test/test_compatibility.py`, Rust `tests/compatibility.rs` with serde,
and TypeScript `test/compatibility.test.ts`.
Rust reports the number of cases inside one native integration test. Dart,
pytest and Vitest expose each fixture ID as a native test name. Failures show original IDs,
expected values/errors and actual values. No language allowlists are used.
C# `tests/BibleIO.References.Tests/CompatibilityTests.cs` runs the same cases,
one xUnit test per fixture ID.
Swift `packages/swift/Tests/BibleIOReferencesTests/CompatibilityTests.swift`
runs them in one XCTest method and names each failing fixture ID.
Kotlin `src/test/kotlin/CompatibilityTest.kt` runs them as one JUnit dynamic
test per fixture ID.

Fixtures are JSON arrays conforming to schemas/fixture.schema.json (JSON Schema
2020-12). Each case has a globally unique id, operation, input object, exactly
one of expected/expected_error, and optional description/spec references.
Operations cover parsing, ranges, rich passages, book lookup, localized
formatting, strict identifiers, normalization, extraction and source labels.

Expected successes were recorded once from Dart 1.2.0 and reviewed through the
existing native behavior tests; they are committed expectations, never rewritten
by tests/CI. Cases cover every book identifier, every subdivision letter, all
localized packs, Unicode syntax, boundaries, invalid input and representative
extraction. Native suites retain deeper alias/metadata, offsets, property,
concurrency, CLI and platform coverage.

Stable error codes are compared where equivalent. `invalid_reference` requires
an actual parse failure where existing component-specific error precedence is
allowed. `invalid_identifier` requires the native identifier-parser error.
Unrelated exceptions, assertions and panics remain failures.

Run `python tools/validate_shared.py` to check schemas, global IDs, data inventory
and specification declarations. Fixture changes trigger every language because
CI always runs all jobs. See docs/testing.md for native commands. Adapters fail
on missing/empty fixtures in a monorepo checkout. Standalone package archives
explicitly omit shared contract execution when the shared checkout is absent;
native tests remain available.
