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

A book token is looked up as typed, then without periods, then without
spaces. The first spelling that names a book in the requested language wins,
so Spanish `1John` is found for `1 John` although only English spells it with
the space. A reference needs a book of at least one character, and the chapter
is a whole number: `12:3` and ` 1:3 ` are pattern mismatches, not book `1`.

Whitespace is the Unicode White_Space set: U+0009-U+000D, U+0020, U+0085,
U+00A0, U+1680, U+2000-U+200A, U+2028, U+2029, U+202F, U+205F and U+3000.
U+001C-U+001F are not whitespace. Normalization turns the space separators
(U+00A0, U+1680, U+2000-U+200A, U+202F, U+205F, U+3000) into U+0020 and keeps
tabs and line breaks; parsing and extraction then treat every whitespace
character as a plain space and ignore whitespace around the input.

A run of digits is a number however long it is: `John 99999999999999999999:1`
is `numeric_token_out_of_range`, not `invalid_numeric_token`. The shape of a
reference, a verse selection or a label is judged before its numbers, so
`1038-13ab` is a `pattern_mismatch`. Parsing a single verse from range syntax
is a `pattern_mismatch`.

Extraction never starts or ends a match inside a word. A word is a run of
letters, marks and numbers of any script (Unicode general categories L, M and
N) and the underscore, so `sus` is not found in `Jésus`. Chinese, Japanese
and Korean characters (U+1100-U+11FF, U+2E80-U+2FFF, U+3040-U+30FF,
U+3130-U+318F, U+3400-U+4DBF, U+4E00-U+9FFF, U+AC00-U+D7AF, U+F900-U+FAFF,
U+20000-U+2FA1F) never join a word, because those scripts are written without
spaces. An unpaired surrogate is a character of its own.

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
