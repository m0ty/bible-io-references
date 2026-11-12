# Migration audit

Migration date: 2026-11-12. Destination:
`C:/Users/MotyF/repos/bible-io-references`, origin
`https://github.com/m0ty/bible-io-references.git`. The original destination
commit `96a0c20` and its license are retained. Discovery/baseline evidence is
in assessment.md.

| Original local repository | Imported HEAD | New location |
| --- | --- | --- |
| bible-io-references-dart | 9a3ac68 | packages/dart |
| bible-io-references-py | 91dd309 | packages/python |
| bible-io-references-rust | ee6b0ca | packages/rust |

Original remotes are https://github.com/m0ty/ followed by the original name.
Every source worktree was clean before import. No other reference implementation
was discovered locally. Translation/content, Interlinear and application
repositories were not consolidated or changed.

## Reproducible history import

From the clean destination run, in order:

```sh
git subtree add --prefix=packages/dart ../bible-io-references-dart HEAD
git fetch --no-tags ../bible-io-references-dart '+refs/tags/*:refs/tags/legacy/dart/*'
git subtree add --prefix=packages/python ../bible-io-references-py HEAD
git fetch --no-tags ../bible-io-references-py '+refs/tags/*:refs/tags/legacy/python/*'
git subtree add --prefix=packages/rust ../bible-io-references-rust HEAD
git fetch --no-tags ../bible-io-references-rust '+refs/tags/*:refs/tags/legacy/rust/*'
```

Use the recorded immutable source HEADs when reproducing this snapshot rather
than a source HEAD that has advanced. No squash was used: original source
commits, parents, authors, timestamps and metadata remain unchanged/reachable.
The import merge commits carry git-subtree-dir and git-subtree-split trailers.
Use `git log <imported-source-head>` to view original history; original paths
exist before each subtree merge, so simple new-path logs do not span that boundary.

The actual tag fetches initially used Git's default tag-follow behavior and
also brought in some unnamespaced Release-* aliases. Those aliases were removed
locally after namespaced copies were verified, avoiding collisions between
languages. The namespaced legacy tags retain annotated tag objects/metadata.
No original or remote tags were deleted or changed.

## Compatibility and data

Versions/registry names and existing APIs are retained. Dart 1.2.0 is the
behavioral source for the new shared spec. Python/Rust gain optional subdivisions,
source-preserving VerseLabel, and corresponding ranges, formatting, identifiers,
extraction, JSON and CLI output. Existing calls and plain-verse JSON retain their
old shapes. Shared cases exposed and fixed Python passage/identifier serialization
paths that would otherwise lose subdivisions. Malformed Rust identifier tokens
also have a regression test ensuring errors rather than panics.

Intentional differences (offset units, extra aliases, serde and legacy helper
conventions) are documented in spec/compatibility.md. Data is centrally sourced,
with explicit compatibility overrides and checked-in generated native structures.
Native tests/licenses/docs remain. Historical nested .github workflows are inert;
root workflows and docs/releasing.md replace their release instructions.

## Verification, rollback and remaining actions

See verification.md for final commands and results. Original repositories were
not modified, deleted, archived or pushed. This migration is committed locally
in separate import, baseline, implementation and infrastructure checkpoints.
Rollback before publication can use a separate worktree at an import or baseline
commit; do not destroy another contributor's worktree or rewrite shared history.
Once changes are shared, use reviewed revert commits when necessary.

Before remote adoption, review this branch, authorize its push, configure required
CI/environment/registry settings, choose new Python/Rust versions, and separately
authorize releases. GitHub-hosted OS/version matrices, registry authentication,
actual publication and original-repository archival require external actions
and have not been represented as locally verified.
