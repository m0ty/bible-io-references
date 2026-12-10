# Testing and verification

Activate the root development environment from docs/development.md. From root:

```sh
python tools/validate_shared.py
python tools/generate_data.py --check
python -m unittest discover -s tools -p 'test_*.py'
python -m ruff format --check tools packages/python
python -m mypy --strict packages/python/src
python -m pytest packages/python/test
python -m build --no-isolation packages/python
python tools/verify_packages.py python
```

From packages/dart:

```sh
dart pub get --enforce-lockfile
dart format --output=none --set-exit-if-changed .
dart analyze --fatal-infos
dart test
dart pub publish --dry-run
```

From packages/rust:

```sh
cargo fmt --all -- --check
cargo clippy --all-targets --all-features --locked -- -D warnings
cargo test --all-features --locked
cargo test --no-default-features --locked
cargo doc --all-features --no-deps --locked
cargo package --locked
```

From packages/typescript:

```sh
npm ci
npm run format:check
npm run typecheck
npm test
npm pack
```

`npm pack` builds dist/ first (ES modules, type declarations and the two
browser bundles) and writes the tarball that
`python tools/verify_packages.py typescript` then installs into a fresh consumer
outside the checkout. That check runs the library on Node.js, and on Deno and
Bun when they are on PATH, runs the CLI, loads the classic-script browser
bundle, and type-checks a TypeScript consumer.

From packages/csharp:

```sh
dotnet restore
dotnet format --verify-no-changes --no-restore
dotnet build -c Release --no-restore
dotnet test -c Release --no-build
dotnet test -c Release -f net8.0 -p:TestNetStandard=true
dotnet pack -c Release -o artifacts
```

The build treats warnings as errors and requires documentation on every public
member. The second test command runs the same tests against the
.NET Standard 2.0 build of the library. `dotnet pack` writes both NuGet packages
to artifacts/, which `python tools/verify_packages.py csharp` inspects, restores
into a consumer outside the checkout and installs as a tool.

From packages/kotlin (on Windows use `gradlew.bat`):

```sh
./gradlew build
./gradlew test -PtestJdk=8
./gradlew centralBundle
```

`build` runs ktlint, compiles with warnings as errors and explicit API mode,
runs the tests (JUnit 5, including a Java test of the Java-facing API and the
README examples), checks the library against the Android API level 21
signatures and builds the Javadoc with Dokka, which fails on an undocumented
public member. The second command reruns the tests on a Java 8 runtime; Gradle
must be able to find a JDK 8 (see the CI job for how its location is passed).
`centralBundle` stages the Maven artifacts under build/staging, which
`python tools/verify_packages.py kotlin` inspects and resolves into a Java
consumer outside the checkout.

Set RUSTDOCFLAGS to `-D warnings -D missing_docs` for the strict documentation
check used by CI. `cargo package` requires a clean commit; during local iteration
`--allow-dirty` is permitted for packaging verification only. From root run
`python tools/verify_packages.py rust` after packaging and
`python tools/verify_packages.py dart` for a standalone Dart consumer test.
The Dart utility makes a local source archive for the install test; pub's
official publication file checks are independently verified by the dry run.
No verification command publishes a package.

For only the shared cases use `dart test test/compatibility_test.dart`,
`python -m pytest packages/python/test/test_compatibility.py`,
`cargo test --all-features --test compatibility -- --nocapture`, and
`npx vitest run test/compatibility.test.ts` in the appropriate
package/root directories. The Rust adapter prints its 547 case count, while
the other frameworks count individual fixture IDs. Rust's default tests omit
the serde-based shared adapter; CI runs both feature configurations.

Expected fixture values are committed and reviewed. Native suites are not
replaced by shared cases. A missing/empty shared fixture collection fails in
a monorepo checkout. Standalone archives retain native tests without needing
repository-only shared assets. Source offsets remain natively tested in their
own UTF-16/code-point/UTF-8 units.

To compare TypeScript with the Dart reference on generated input, build the
TypeScript package and run, from packages/typescript with Dart packages
resolved in packages/dart:

```sh
node tools/parity/corpus.mjs corpus.jsonl 1
node tools/parity/run.mjs corpus.jsonl ts.jsonl
dart --packages=../dart/.dart_tool/package_config.json tools/parity/dart_ts_parity.dart corpus.jsonl dart.jsonl
node tools/parity/compare.mjs corpus.jsonl dart.jsonl ts.jsonl
```

The arguments after the corpus path are a seed and an optional size multiplier.
Write the three files to a temporary directory, not into the repository.

For only the shared cases in C# use
`dotnet test -c Release --filter FullyQualifiedName~CompatibilityTests`. C#
offsets are UTF-16 units, as in Dart.

To compare C# with the Dart reference on generated input, run from
packages/csharp with Dart packages resolved in packages/dart:

```sh
python tools/parity/corpus.py corpus.jsonl 1
dart --packages=../dart/.dart_tool/package_config.json tools/parity/dart_csharp_parity.dart corpus.jsonl dart.jsonl
dotnet run --project tools/parity/Runner -c Release -- corpus.jsonl csharp.jsonl
python tools/parity/compare.py corpus.jsonl dart.jsonl csharp.jsonl
```

The arguments are the same as for the TypeScript comparison above.

For only the shared cases in Kotlin use
`./gradlew test --tests '*CompatibilityTest'`. Kotlin offsets are UTF-16
units, as in Dart.

To compare Kotlin with the Dart reference on generated input, run from
packages/kotlin with Dart packages resolved in packages/dart:

```sh
python tools/parity/corpus.py corpus.jsonl 1
dart --packages=../dart/.dart_tool/package_config.json tools/parity/dart_kotlin_parity.dart corpus.jsonl dart.jsonl
./gradlew parity -Pcorpus=corpus.jsonl -Presults=kotlin.jsonl
python tools/parity/compare.py corpus.jsonl dart.jsonl kotlin.jsonl
```

Give the Gradle task absolute paths if the files are outside packages/kotlin.

See verification.md for commands actually run and their results; configured
GitHub matrices are distinct from locally executed evidence.
