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

English accepts each book's name and compact code plus the common names and
abbreviations recorded under `english_aliases` in data/ (`Gen`, `Matt`, `Rom`,
`Psalm`, `Song of Songs`). A leading Roman, ordinal or spelled-out book number
equals its digit when the token is otherwise unknown: `II Cor`, `2nd Cor` and
`Second Corinthians` are `2 Corinthians` in every language. Typed English `Jn`
and `Jo` are John and `Jon` is Jonah; other languages keep their own
conventions (Portuguese `Jn` is Jonas).

Book tokens ignore case, periods and spacing, so `1John`, `1 John` and `1 Jn.`
are equivalent. A number that follows whitespace at the end of a token is a
coordinate unless an alias is spelled with that space: `Ps 2` and `Ps 23` are
Psalms chapters although `PS2` is an alias of Psalm 151, while `Psalm 151`
names the book. A passage is split into book and coordinates only in front of
a whole number, never between two digits.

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
