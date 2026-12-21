# BibleIO References

Parse, format, serialize, and extract multilingual Bible references and rich
passage expressions in Dart, Python, Rust, TypeScript, C#, Kotlin, and Swift. This monorepo keeps independent
native packages aligned through one behavioral specification, canonical data,
and shared compatibility fixtures.

| Language | Package | Version | Shared spec | Shared cases |
| --- | --- | --- | --- | --- |
| [Dart](packages/dart/README.md) | `bible_io_references` | 2.0.0 | 1.0.0 | 580 passing |
| [Python](packages/python/README.md) | `bible-io-references` | 2.0.0 | 1.0.0 | 580 passing |
| [Rust](packages/rust/README.md) | `bible-io-references` | 2.0.0 | 1.0.0 | 580 passing |
| [TypeScript](packages/typescript/README.md) | `bible-io-references` (npm) | 2.0.0 | 1.0.0 | 580 passing |
| [C#](packages/csharp/README.md) | `BibleIO.References` (NuGet) | 2.0.0 | 1.0.0 | 580 passing |
| [Kotlin](packages/kotlin/README.md) | `io.github.m0ty:bible-io-references` (Maven Central) | 2.0.0 | 1.0.0 | 580 passing |
| [Swift](packages/swift/README.md) | `BibleIOReferences` (Swift Package Manager) | 2.0.0 | 1.0.0 | 580 passing |

Dart, Python and Rust versions and registry identities are preserved from the
original repositories. The TypeScript package is new in this monorepo and has
**not yet been published** to npm.
The migrated Python/Rust source includes Dart 1.2 subdivision support; those
changes are **not yet published**. Installed registry versions may therefore
differ from this checkout. Select new package versions before releasing.
The C# package is also new in this monorepo and has **not yet been published**
to NuGet; it targets .NET Standard 2.0 and .NET 8, and its command line tool is
the separate `BibleIO.References.Cli` package.
The Kotlin package is new in this monorepo too and has **not yet been
published** to Maven Central; it runs on the JVM (Java 8 and later) and on
Android (API level 21 and later), is callable from Java, and has no command
line tool.
The Swift package is new as well and has **not yet been released**; it needs
Swift 5.9 or later, has no dependencies (not even Foundation), is tested on
Linux and macOS, and has no command line tool.

## Install

```sh
dart pub add bible_io_references
python -m pip install bible-io-references
cargo add bible-io-references
npm install bible-io-references
dotnet add package BibleIO.References
```

For Kotlin or Java with Gradle, add
`implementation("io.github.m0ty:bible-io-references:2.0.0")`.

For Swift, add
`.package(url: "https://github.com/m0ty/bible-io-references.git", from: "2.0.0")`
to Package.swift and depend on the `BibleIOReferences` product.

For the migrated source, use `dart pub get` in `packages/dart`,
`python -m pip install -e ./packages/python` from the root, or a Cargo path
dependency on `packages/rust`, or `npm ci && npm run build` in
`packages/typescript`. Public import paths, constructors and existing
calls remain compatible. Rust JSON serialization uses the optional `serde`
feature.

All seven packages support 83 ordered book identifiers, English and 12 localized
language packs, verses/subdivisions, ascending ranges, rich passages, Unicode
normalization, localized formatting, OSIS/USFM identifiers and extraction; all
but Kotlin and Swift include a batch CLI. The TypeScript package runs in browsers, Node.js, Deno and Bun.
Validation is edition-neutral: coordinates use broad 1..999 limits,
without enforcing any particular canon or versification.

## Develop and contribute

Start with [development](docs/development.md) and [agent instructions](AGENTS.md).
Changes to shared behavior require a [specification](spec/README.md) update,
[fixtures](tests/README.md), and matching native implementations. Existing native
tests are preserved. The 580 shared cases execute against the actual public
libraries in each language, including JSON round trips and stable error semantics.

Canonical book/language data lives in [data/](data/README.md); checked-in native
tables are generated and drift-checked. Installed packages contain all their own
data and have no runtime dependency on this repository.

See [architecture](docs/architecture.md), [testing](docs/testing.md),
[verification evidence](docs/verification.md), and [migration](docs/migration.md).
CI runs every language on every change, avoiding missed shared changes and
indefinitely pending required checks.

## Versions and releases

Each package is independently versioned. [compatibility.json](compatibility.json)
declares compatibility with [spec/VERSION](spec/VERSION). Namespaced tags use
`dart-vX.Y.Z`, `python-vX.Y.Z`, `rust-vX.Y.Z`, `typescript-vX.Y.Z`, `csharp-vX.Y.Z`, `kotlin-vX.Y.Z`, and `swift-vX.Y.Z`
(which creates the plain `X.Y.Z` tag that Swift Package Manager reads). Prepared release workflows test,
build and inspect packages; publication is disabled until explicitly enabled
and registry/environment settings are configured. See [releasing](docs/releasing.md).

All three original Git histories (Dart, Python, Rust) and namespaced legacy release tags are
preserved locally. No original repository was changed or archived.

Licensed under [AGPL-3.0-only](LICENSE); original package licenses and attribution
remain with their source.
