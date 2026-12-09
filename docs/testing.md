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

Set RUSTDOCFLAGS to `-D warnings -D missing_docs` for the strict documentation
check used by CI. `cargo package` requires a clean commit; during local iteration
`--allow-dirty` is permitted for packaging verification only. From root run
`python tools/verify_packages.py rust` after packaging and
`python tools/verify_packages.py dart` for a standalone Dart consumer test.
The Dart utility makes a local source archive for the install test; pub's
official publication file checks are independently verified by the dry run.
No verification command publishes a package.

For only the shared cases use `dart test test/compatibility_test.dart`,
`python -m pytest packages/python/test/test_compatibility.py`, and
`cargo test --all-features --test compatibility -- --nocapture` in the appropriate
package/root directories. The Rust adapter prints its 541 case count, while
the other frameworks count individual fixture IDs. Rust's default tests omit
the serde-based shared adapter; CI runs both feature configurations.

Expected fixture values are committed and reviewed. Native suites are not
replaced by shared cases. A missing/empty shared fixture collection fails in
a monorepo checkout. Standalone archives retain native tests without needing
repository-only shared assets. Source offsets remain natively tested in their
own UTF-16/code-point/UTF-8 units.

See verification.md for commands actually run and their results; configured
GitHub matrices are distinct from locally executed evidence.
