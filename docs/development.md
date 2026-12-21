# Development

Install Python 3.14 for repository tooling, Dart SDK 3.11.4 for reproducible
formatting/testing, stable Rust with rustfmt/clippy, and Node.js 22.12 or later
with npm for the TypeScript package. Python runtime support
remains >=3.10 and Rust MSRV remains 1.85. Dart runtime metadata remains >=3.0;
the current development test/lint lockfile requires >=3.11. CI covers Python
3.10–3.14 and Linux/Windows, Dart on Linux/Windows and Rust on Linux/Windows plus
the MSRV, and TypeScript on Node.js 22, 24 and 26 on Linux plus Node.js 24 on
Windows. The built TypeScript package itself supports Node.js 18 and later,
current browsers, Deno and Bun; a CI job runs the packed package on Node.js 18,
Deno and Bun. Local verification versions are recorded separately.

The C# package needs the .NET 8 and .NET 10 SDKs. CI builds it on Linux and
Windows and runs its tests on .NET 8 and .NET 10, plus once against the
.NET Standard 2.0 build of the library. In packages/csharp, `dotnet restore`
fetches the test dependencies; the library itself has no dependencies on
.NET 8 and only System.Text.Json on .NET Standard 2.0.

The Kotlin package needs JDK 17 or later to run its Gradle build (CI uses 21);
the Gradle wrapper in packages/kotlin downloads Gradle and the Kotlin compiler.
The library is compiled for Java 8 and checked against the Android API level 21
signatures, and its only dependency is the Kotlin standard library. CI builds
it on Linux and Windows and also runs the tests on a Java 8 runtime.

The Swift package needs Swift 5.9 or later (CI uses 6.2 on Linux and macOS and
5.9 on Linux) and has no dependencies, not even Foundation. Its manifest is the
root Package.swift, so run `swift` commands from the repository root; build
output goes to the ignored .build/. On Linux the official `swift` Docker
images work (`docker run --rm -v "$PWD:/repo" -w /repo swift:6.2-noble swift test`).

From the repository root:

```sh
python -m venv .venv
# Activate .venv (Windows PowerShell: .venv/Scripts/Activate.ps1).
# POSIX shells: source .venv/bin/activate
python -m pip install -r tools/requirements.txt
python -m pip install -e './packages/python[dev]' build hatchling
```

In packages/dart run `dart pub get --enforce-lockfile`; Cargo resolves locked
development dependencies during tests. In packages/typescript run `npm ci`,
which installs the locked TypeScript, Vitest, Prettier and esbuild versions. Each package also works with its native
tools from its own directory. Python's existing uv.lock is retained; pip is the
documented common setup and CI path. No global Git configuration is required.
If Git reports sandbox ownership differences, use a command-local
`git -c safe.directory=<absolute-checkout-path> ...` for your known checkout.

Run the commands in [testing](testing.md). To change behavior, inspect every
equivalent implementation and the specification, add shared expected cases,
port the behavior using native APIs, and run all affected native suites.
Keep constructors, imports, registry names, old wire shapes and language-specific
aliases compatible. Breaking changes require a deliberate versioned contract.

For data changes edit data/reference-data.json (or a justified native override),
run `python tools/generate_data.py`, then validate and run all seven suites.
Do not edit generated language maps or enum/identifier regions manually; that
includes everything under packages/typescript/src/generated/ and the `*.g.cs`
files under packages/csharp, plus the marked region of
packages/kotlin/src/main/kotlin/BibleBook.kt and everything under
packages/kotlin/src/main/kotlin/generated/, and everything under
packages/swift/Sources/BibleIOReferences/Generated/.
The generator requires the SDK/formatter versions stated above. Use
`python tools/generate_data.py --check` before committing.

To add an implementation, first obtain explicit scope authorization, preserve
its native package layout and history, implement every relevant fixture operation
with its native test framework, add independent CI/build/install verification,
declare spec compatibility, and document any capability gaps. Do not hide gaps
with fixture allowlists. See AGENTS.md for the mandatory maintenance workflow.
