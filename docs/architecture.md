# Architecture

The root coordinates development; packages/dart, packages/python and
packages/rust remain native packages with their original internal layouts and
registry identities. packages/typescript was written in this monorepo as a
port of Dart 2.0.0 with JavaScript naming; it has no earlier history. There is no heavyweight monorepo framework, root runtime
package, cross-language runtime bridge, or dependency between implementations.
packages/csharp was likewise written in this monorepo as a port of Dart 2.0.0
with .NET naming; it has no earlier history.
packages/kotlin was written here as well, as a port of the C# package (and so
of Dart 2.0.0) with Kotlin naming and Java-friendly entry points; it has no
earlier history and no command line tool.
packages/swift is a port of the Kotlin package with Swift naming. Swift
Package Manager only reads a manifest at the repository root, so the root
Package.swift points its targets into packages/swift; it has no command line
tool.

The behavioral contract lives in spec/, versioned independently from package
releases. compatibility.json declares each package's supported contract version.
Shared fixtures under tests/ describe public behavior; native adapters invoke
the real parsers, models, formatters, identifiers and extractor and normalize
only wire representation or documented native error conventions.

data/reference-data.json is the canonical book/alias source. Explicit native
alias overrides preserve preexisting supersets. tools/generate_data.py emits
native enums, identifier tables and localized constants/arrays into packages
(for TypeScript, modules under src/generated/);
CI detects drift. Consumers use those embedded structures directly. For C# the
generator writes `*.g.cs` files under src/BibleIO.References/Generated/. For
Kotlin it writes the enum region of src/main/kotlin/BibleBook.kt and the term
tables under src/main/kotlin/generated/. For Swift it writes the files under
packages/swift/Sources/BibleIOReferences/Generated/.

Native tests cover each language's contracts and platform semantics. Shared
fixtures cover cross-language behavior. tools/verify_packages.py inspects built
artifacts and exercises installs outside the source tree, including both Python
distribution formats, Rust's default and serde builds, and the npm tarball
under Node.js plus Deno and Bun when they are installed. For C# it inspects
both NuGet packages, restores the library into a consumer from a local feed and
installs and runs the command line tool. For Kotlin it inspects the staged
Maven artifacts (jar, sources, javadoc, POM and module metadata) and builds and
runs a Java consumer outside the checkout against them. For Swift it copies
the manifest and package to a temporary directory, runs the tests there and
builds and runs a consumer package that depends on that copy.

Root GitHub Actions are authoritative. CI deliberately always runs shared,
Dart, Python, Rust, MSRV and TypeScript jobs for every change; no path filters can miss a
shared change or leave required checks pending. The C#, Kotlin and Swift jobs run the same way. This modest project favors
correctness over conditional change detection. Required checks aggregates all
results. Publishing workflows call CI, verify namespaced tags, and build only
their selected package for publication. Registry OIDC identities, explicit
enable variables and protected environments are configured separately.

All original commits remain ancestors through nonsquashed subtree imports.
Historical package workflows and documentation remain available for attribution
and audit, but do not control root CI or releases.
