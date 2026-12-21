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

The Swift package is built from the repository root, because Swift Package
Manager reads only the root Package.swift (Swift 5.9 or later; CI uses 6.2 on
Linux and macOS and 5.9 on Linux):

```sh
swift format lint --strict --recursive Package.swift packages/swift
swift build --target BibleIOReferences -Xswiftc -swift-version -Xswiftc 6 -Xswiftc -warnings-as-errors
swift test
python3 tools/verify_packages.py swift
```

The second command checks the library in the Swift 6 language mode with
warnings as errors; the package itself declares Swift 5 mode so that Swift 5.9
toolchains can use it. `swift format` reads the root .swift-format, which
requires documentation on every public declaration. `verify_packages.py swift`
copies the package out of the checkout, tests it there and builds a consumer
package against the copy.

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
package/root directories. The Rust adapter prints its 580 case count, while
the other frameworks count individual fixture IDs. Rust's default tests omit
the serde-based shared adapter; CI runs both feature configurations.

Expected fixture values are committed and reviewed. Native suites are not
replaced by shared cases. A missing/empty shared fixture collection fails in
a monorepo checkout. Standalone archives retain native tests without needing
repository-only shared assets. Source offsets remain natively tested in their
own UTF-16/code-point/UTF-8 units.

The cross-package parity check runs every package on the same generated
corpus and compares each package's answers with every other package's; no
package is the reference. CI runs it on every push and pull request (seed 1)
and nightly with a new seed. Commands, the result format and how to read the
report are in [tools/parity/README.md](../tools/parity/README.md).

For only the shared cases in C# use
`dotnet test -c Release --filter FullyQualifiedName~CompatibilityTests`. C#
offsets are UTF-16 units, as in Dart.

For only the shared cases in Kotlin use
`./gradlew test --tests '*CompatibilityTest'`. Kotlin offsets are UTF-16
units, as in Dart.

For only the shared cases in Swift use
`swift test --filter CompatibilityTests` from the root. Swift offsets are
UTF-16 units too.

See verification.md for commands actually run and their results; configured
GitHub matrices are distinct from locally executed evidence.
