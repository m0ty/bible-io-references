# Independent releases

Package names and current versions remain unchanged during migration. The
updated Python/Rust source is unreleased; choose appropriate new package
versions and changelog entries before publishing. Do not reuse existing
registry versions. Specification compatibility is separately declared in
spec/VERSION and compatibility.json.

Each root release workflow accepts only its own tag: dart-vX.Y.Z,
python-vX.Y.Z, rust-vX.Y.Z. tools/check_release.py rejects wrong prefixes,
malformed tags and mismatches with the corresponding manifest. Legacy tags
under legacy/<language>/... preserve release history and never trigger these
workflows. The TypeScript package uses `typescript-vX.Y.Z` and its version is
read from packages/typescript/package.json; keep the `version` constant in
src/index.ts equal to it (the build fails otherwise). The C# package uses `csharp-vX.Y.Z`; its version is the `<Version>`
in packages/csharp/Directory.Build.props and applies to both NuGet packages.
The Kotlin package uses `kotlin-vX.Y.Z`; its version is the `version` line in
packages/kotlin/gradle.properties.
The Swift package uses `swift-vX.Y.Z`; its version is
`bibleIOReferencesVersion` in packages/swift/Sources/BibleIOReferences/Version.swift.
No actual release or publication was created during migration.

Every release invokes the full CI workflow, including native/shared suites,
format/static checks, shared schema/data validation and package install checks.
Prepare jobs verify versions and build/inspect their selected distribution.
Python uploads its validated wheel/sdist for the publish job; Rust packages
and later publishes the same checked-out commit; Dart's official reusable
workflow validates and archives its selected directory before publishing.
TypeScript packs one npm tarball, verifies it, and publishes that same file.
C# packs `BibleIO.References` and `BibleIO.References.Cli` once, verifies them,
and publishes those same files.
Kotlin builds the Maven artifacts once (jar, sources, javadoc, POM and Gradle
module metadata), verifies them, and the publish job signs and uploads those
same files.
Swift has no registry upload: Swift Package Manager and the Swift Package
Index read versions from plain semantic version tags at the repository root
(prefixed tags such as `swift-v2.0.0` are ignored). After CI and
`verify_packages.py swift` pass, the publish job creates the tag `X.Y.Z` on
the commit the `swift-vX.Y.Z` tag names. It never moves an existing tag.
The reusable Dart publisher uses stable SDK because its maintained archive
transport may need newer SDK flags than the pinned development formatter.

Publication jobs are disabled unless the corresponding repository variable
ENABLE_DART_PUBLISH, ENABLE_PYTHON_PUBLISH, ENABLE_RUST_PUBLISH or
ENABLE_TYPESCRIPT_PUBLISH equals `true`.
The C# job is gated the same way by ENABLE_CSHARP_PUBLISH, and the Kotlin job
by ENABLE_KOTLIN_PUBLISH, and the Swift job by ENABLE_SWIFT_PUBLISH.
Before enabling any of them, configure the dedicated environments below with
required reviewers and appropriate tag restrictions, then explicitly authorize
the intended package release. If environment protection is unavailable, keep
the enable variable off until a separately reviewed release action is approved.

| Registry | Required configuration |
| --- | --- |
| pub.dev | Existing bible_io_references package: repository `m0ty/bible-io-references`, tag pattern `dart-v{{version}}`, environment `pub-dev` |
| PyPI | Existing bible-io-references project: trusted publisher owner `m0ty`, repository `bible-io-references`, workflow `release-python.yml`, environment `pypi` |
| crates.io | Existing bible-io-references crate: trusted publisher for `m0ty/bible-io-references`, workflow `release-rust.yml`, environment `crates-io` |
| npm | New bible-io-references package: trusted publisher owner `m0ty`, repository `bible-io-references`, workflow `release-typescript.yml`, environment `npm`, with direct `npm publish` allowed |
| NuGet | New BibleIO.References and BibleIO.References.Cli packages: trusted publishing policy with owner `m0ty`, repository `bible-io-references`, workflow file `release-csharp.yml`, environment `nuget`; repository variable `NUGET_USER` set to the nuget.org profile name that owns the policy |
| Maven Central | New `io.github.m0ty:bible-io-references` component: verified namespace `io.github.m0ty` on the Central Portal, environment `maven-central` holding the secrets `MAVEN_CENTRAL_USERNAME`, `MAVEN_CENTRAL_PASSWORD`, `MAVEN_SIGNING_KEY` and `MAVEN_SIGNING_PASSWORD` |
| Swift Package Index | Environment `swift`; the job uses the workflow's own token with `contents: write` to create the plain version tag. Add `https://github.com/m0ty/bible-io-references` once at swiftpackageindex.com/add-a-package |

All registry publish jobs except Kotlin's request short-lived OIDC credentials; no
tokens are invented or stored by these workflows. Maven Central has no OIDC
publishing, so the Kotlin job reads the four secrets above from its protected
environment. Follow the official
[pub.dev automated publishing instructions](https://dart.dev/tools/pub/automated-publishing),
[PyPI trusted publisher setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/),
[crates.io authentication action](https://github.com/rust-lang/crates-io-auth-action)
and [npm trusted publishers](https://docs.npmjs.com/trusted-publishers)
when connecting registry identities. Remote registry permissions and environment
protection have not been inspected or changed by this local migration.

The npm package `bible-io-references` was created on 2026-12-18: 2.0.0 was
published by hand from the maintainer account `m0tyf`, because npm adds a
trusted publisher from an existing package's settings page. npm also listed a
`0.0.0-stage` version, a placeholder it creates when a new package is set up
for staged publishing; it is not built from this repository. The trusted
publisher (workflow `release-typescript.yml`, environment `npm`) allows direct
`npm publish`. A trusted publisher expires unless its first publish succeeds
within two days, so 2.0.1 exists to validate it through the workflow.
Trusted publishing needs npm 11.5.1 or later, which the workflow installs.

NuGet uses [trusted publishing](https://learn.microsoft.com/nuget/nuget-org/trusted-publishing):
the `NuGet/login` action exchanges the workflow's OIDC token for an API key that
is valid for about an hour. The package IDs `BibleIO.References` and
`BibleIO.References.Cli` were unclaimed on 2026-12-09 and have never been
published. A policy can be created before the packages exist; the first push
creates them under the policy owner. A new policy may be only
temporarily active (7 days) until its first publish succeeds, so create it
shortly before the first release.

Maven Central is published through the
[Central Portal](https://central.sonatype.org/publish/publish-portal-api/).
Before the first release, sign in at central.sonatype.com with the GitHub
account `m0ty` (which verifies the `io.github.m0ty` namespace automatically, or
add and verify it under Namespaces), generate a user token there, and store its
two parts as `MAVEN_CENTRAL_USERNAME` and `MAVEN_CENTRAL_PASSWORD`. Central
[requires GPG signatures](https://central.sonatype.org/publish/requirements/gpg/):
create a key, publish its public half to a key server such as
keys.openpgp.org, and store the ASCII-armored private key as
`MAVEN_SIGNING_KEY` and its passphrase as `MAVEN_SIGNING_PASSWORD`. The
workflow uploads the signed bundle with publishing type `AUTOMATIC`: the
Portal validates the deployment and, if it passes, publishes it to Maven
Central with no manual step. The job then polls the deployment's status and
fails if the Portal rejects it (the errors are printed in the log and shown
under Deployments on central.sonatype.com). If the `maven-central` environment
requires a reviewer, that approval is the last chance to stop a release. A published
version can never be changed or removed.

The Swift Package Index finds new versions by itself once the repository has
been added; it reads `.spi.yml` at the root to build the documentation of the
`BibleIOReferences` target. A plain version tag, once consumers have resolved
it, must never be deleted or moved.

After authorization: commit the package's new version/changelog, run the local
verification commands, push the reviewed monorepo commit, then push only the
intended namespaced tag. Do not push legacy tags indiscriminately. Monitor CI
and approve its protected publishing environment. Packages release independently;
never bump unrelated packages only to match versions.
