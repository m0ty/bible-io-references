# Current monorepo contract

This package now implements shared spec **1.0.0**, extracted from Dart **1.2.0**
(commit `9a3ac68`), including verse subdivisions and VerseLabel. All 515 shared
fixtures execute in the native suite. See [specification](../../spec/README.md)
and [migration evidence](../../docs/verification.md). The audit below is preserved
as a historical account of the pre-migration 1.1 baseline; its external parity
workflow and pin advancement instructions are superseded by root CI and AGENTS.md.

---

# Upstream parity

The companion Dart implementation is the behavioral data contract for the 1.1 API. The Rust package explicitly pins that Dart release as its upstream source.

- Dart: `m0ty/bible-io-references-dart` 1.1.0, commit `8399fac944f0d44bb539a628bf81419a2e435bbc`
- Rust: `m0ty/bible-io-references-rust` 1.1.1, audited at commit `ee6b0caf6081fa63c1c13aa7e5927e3a8f4c7b4b`

Python 1.1 implements the same functional families: checked references, typed parse results, configurable aliases and ambiguity metadata, rich passages, Unicode normalization and source mapping, localized formatting, OSIS/USFM interoperability, extraction/linkification, stable JSON-compatible data, and the batch CLI.

## Python-specific conventions

- Serialization methods are named `to_dict` and `from_dict`; their shapes are JSON-compatible and match the sibling wire format.
- Source offsets count Python Unicode code points. Dart reports UTF-16 code-unit offsets; Rust reports UTF-8 byte offsets.
- Python keeps backward-compatible `from_str` entry points and all useful existing localized aliases. The canonical companion terms are included without deleting Python's broader accepted vocabulary.
- Immutable tuples, frozen slotted dataclasses, enums, mappings, and `None`-returning `try_parse` methods follow Python conventions while preserving the same semantics.

When changing shared behavior or language data, update the Dart contract first, port its behavior tests, and record the pinned commit here.
