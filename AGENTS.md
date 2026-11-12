# Instructions for BibleIO References contributors and coding agents

## Before editing

Read spec/README.md, spec/api.md, spec/reference-format.md, spec/compatibility.md,
the relevant shared fixtures, and the equivalent implementation in every
affected package. Read docs/development.md for commands and docs/verification.md
for current evidence. Preserve existing public APIs, registry identities,
package versions, licenses, native conventions and useful tests.

## Shared behavior

For every shared feature or behavior change:

1. Determine whether the observable contract changes; update the specification
   and its version/declarations when appropriate.
2. Add or update language-neutral fixtures with explicit expected values/errors.
3. Update every affected native implementation. Do not introduce divergent
   behavior without explaining it in spec/compatibility.md.
4. Run native suites and shared compatibility tests in all affected packages.
5. Update documentation and verification evidence; inspect the final diff.

A feature is complete across supported packages only when all its applicable
shared cases pass. Never skip a failing fixture, adjust an expectation merely
to hide a defect, or claim parity without evidence. Document intentionally
unsupported capabilities and their justification explicitly. Source spans may
use native UTF-16/code-point/UTF-8 offsets as specified.

## Data and package boundaries

Edit canonical book/localized data under data/; regenerate with
`python tools/generate_data.py` using the development environment. Never hand
edit generated tables or duplicate data that can be generated reproducibly.
Preserve documented native alias supersets via data/*-overrides.json. Run
`python tools/validate_shared.py` and `python tools/generate_data.py --check`.
Never invent a universal canon, verse counts, or edition mappings.

Each package must build, test, install and publish independently. Consumers
must never need the monorepo's data/, tests/, or another language runtime.
Shared fixture adapters require a checkout; standalone packages retain native
tests. Rust's dependency-free default and optional serde API must stay usable.

## Verification and release discipline

Run the native tests, compatibility cases, formatters and static checks described
in docs/testing.md. For packaging changes, build and run tools/verify_packages.py.
Inspect unintended changes, metadata, generated drift and fixture IDs. Keep
commits focused and report limitations honestly.

Keep temporary command logs in the ignored `.migration/logs/` directory or a
system temporary directory. Do not write logs into the repository root. Remove
temporary logs after recording useful results in documentation.

Package versions advance independently; update spec compatibility separately.
Do not publish packages, push remotely, create releases, archive source
repositories, or delete original histories without explicit authorization.
Release configuration is described in docs/releasing.md. Legacy workflows under
packages/*/.github are historical, inactive in the monorepo; root workflows
are authoritative.
