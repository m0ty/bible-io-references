# Reference syntax

References include `John 3:16`, `John3.16`, `John 3:16-17`, `John 3:16-4:1`,
and `John 21:25-Acts 1:2`. Optional single ASCII letters follow verse numbers:
`John 3:16A` normalizes to `John 3:16a`; `John 3:16a-16b` is ascending.
Chapter subdivisions, multi-letter subdivisions, equal or descending endpoints,
zero and coordinates above 999 are invalid. Checked values require lowercase
letters; user-facing parsing accepts uppercase and normalized fullwidth forms.

Normalization covers compatibility punctuation, dash variants, fullwidth forms,
Arabic-Indic digits, combining/vocalization marks, RTL controls and spacing.
Localized names and abbreviations may be selected explicitly or autodetected.
Custom aliases, language priority and ambiguity rejection are configurable.

Passages include whole books (`John`), chapters (`John 3`), chapter ranges,
verse lists (`John 3:16,18-20,4:1`) and semicolon-separated sequences. Single
chapter books (Obadiah, Philemon, 2/3 John, Jude) use configurable
verse shorthand. The implementation's default book set is authoritative and
checked in shared tests; changing it is a contract change.

English display uses compact repeated-book/chapter elision. Formatting can use
localized long/short names and unelided ranges. OSIS uses `John.3.16!a`, requiring
full endpoints in ranges. USFM uses `JHN 3:16a`, compact same-book ranges, and
the existing reversible cross-book extension `JHN-ACT 21:25a-1:2b`. Machine
identifiers are strict and case-sensitive, without surrounding whitespace.

VerseLabel accepts one verse token or two ascending tokens separated by a
normalized dash. Its source, including original spaces/digits/case, is retained
in `{"label": source}`. Display and reference conversion normalize spelling.
