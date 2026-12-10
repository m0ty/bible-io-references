# Canonical reference data

`reference-data.json` contains the ordered 83-book inventory (stable native names,
compact codes, English display names, OSIS and USFM identifiers) and all 12
localized name/abbreviation tables. English is modeled by the book inventory,
and `english_aliases` adds common English names and abbreviations for parsing
only; they never change formatting or codes.
Array order matters for formatting and alias resolution.

Provenance: extracted from `m0ty/bible-io-references-dart` 1.2.0, commit
`9a3ac68`, on 2026-11-12. The imported Dart license is AGPL-3.0; these data
retain that provenance and license. Existing machine-code conventions include
the separate-work AddEsth/ADE and AddPs/PS2 mappings documented in the package's
reference_identifiers source. They are preserved without adding aliases.

`python-overrides.json` and `rust-overrides.json` preserve preexisting native
tables where their accepted vocabulary/order differs. They were extracted from
Python `91dd309` and Rust `ee6b0ca`. Every override must retain all corresponding
canonical terms; the validator rejects lost aliases. Empty overrides mean no
divergence. These are explicit compatibility exceptions, not alternate canons.

Run `python tools/generate_data.py` from the configured development environment
to generate 75 native source files/regions; use `--check` to detect drift without
writing. The generator needs Dart 3.11.4 and the pinned Ruff in
tools/requirements.txt for reproducible formatting. The CI checks regeneration.
Edit data here, preserve order, regenerate, run native and shared suites, and
review behavioral changes.

Generated C# tables (packages/csharp/src/BibleIO.References/Generated/, 14
files, canonical tables without overrides) are checked in like the others.
Generated Kotlin tables (the enum region in
packages/kotlin/src/main/kotlin/BibleBook.kt and 13 files under
packages/kotlin/src/main/kotlin/generated/, canonical tables without overrides)
are checked in the same way.
Generated Dart constants, Python tuples/dictionaries, Rust static arrays, and
TypeScript modules (packages/typescript/src/generated/, 14 files, canonical
tables without overrides) are checked in and included in package builds. There is no runtime JSON loading
or dependency on this directory. The inventory does not assert universal canon
membership. No authoritative edition-specific chapter/verse counts or
versification mappings exist in these sources; none have been invented.
