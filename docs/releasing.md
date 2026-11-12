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
workflows. No actual release or publication was created during migration.

Every release invokes the full CI workflow, including native/shared suites,
format/static checks, shared schema/data validation and package install checks.
Prepare jobs verify versions and build/inspect their selected distribution.
Python uploads its validated wheel/sdist for the publish job; Rust packages
and later publishes the same checked-out commit; Dart's official reusable
workflow validates and archives its selected directory before publishing.
The reusable Dart publisher uses stable SDK because its maintained archive
transport may need newer SDK flags than the pinned development formatter.

Publication jobs are disabled unless the corresponding repository variable
ENABLE_DART_PUBLISH, ENABLE_PYTHON_PUBLISH or ENABLE_RUST_PUBLISH equals `true`.
Before enabling any of them, configure the dedicated environments below with
required reviewers and appropriate tag restrictions, then explicitly authorize
the intended package release. If environment protection is unavailable, keep
the enable variable off until a separately reviewed release action is approved.

| Registry | Required configuration |
| --- | --- |
| pub.dev | Existing bible_io_references package: repository `m0ty/bible-io-references`, tag pattern `dart-v{{version}}`, environment `pub-dev` |
| PyPI | Existing bible-io-references project: trusted publisher owner `m0ty`, repository `bible-io-references`, workflow `release-python.yml`, environment `pypi` |
| crates.io | Existing bible-io-references crate: trusted publisher for `m0ty/bible-io-references`, workflow `release-rust.yml`, environment `crates-io` |

All publish jobs request short-lived OIDC credentials; no tokens are invented
or stored by these workflows. Follow the official
[pub.dev automated publishing instructions](https://dart.dev/tools/pub/automated-publishing),
[PyPI trusted publisher setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/),
and [crates.io authentication action](https://github.com/rust-lang/crates-io-auth-action)
when connecting registry identities. Remote registry permissions and environment
protection have not been inspected or changed by this local migration.

After authorization: commit the package's new version/changelog, run the local
verification commands, push the reviewed monorepo commit, then push only the
intended namespaced tag. Do not push legacy tags indiscriminately. Monitor CI
and approve its protected publishing environment. Packages release independently;
never bump unrelated packages only to match versions.
