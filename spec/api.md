# Capabilities

All packages expose ordered book identifiers, immutable verse/range values,
checked coordinates, configurable parsing and ambiguity metadata, nonthrowing
parse results, localized formatting, Unicode normalization with source mapping,
rich passages, prose extraction/replacement/linkification, OSIS/USFM conversion,
serialization, and single/batch command-line parsing. Native naming and error
representations are preserved. Rust serialization uses its optional serde feature.

Verse coordinates have a book, integer chapter, integer verse, and optional
lowercase ASCII subdivision. Sorting uses book order, chapter, verse, then
subdivision (whole verse before `a`). Ranges require strictly increasing
endpoints. Source-preserving VerseLabel values represent a single translation
entry, including combined labels; equality includes the exact source spelling.

Stable JSON verse fields: `type: verse`, `book` (compact code), `chapter`,
`verse`, and `subdivision` only when present. A range has `type: range`, `start`
and `end`. Passage variants are `book`, `chapter` (startChapter/endChapter),
`verses` (selections), and `sequence` (passages). Null/absent subdivisions both
mean whole verse. Old wire shapes remain valid.

Jonah's compact code is `jon` and John's is `jo`. Readers of stored codes also
accept Jonah's earlier code `jn`; writers always emit `jon`.

Book order, compact codes, English names, OSIS/USFM identifiers and localized
terms are recorded centrally under data/. The 83-book inventory is not a claim
that every edition includes every book. No verse counts or versification maps
are currently supplied. Coordinates are checked against 1..999 only.
