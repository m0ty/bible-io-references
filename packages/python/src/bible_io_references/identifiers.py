"""Strict OSIS and USFM machine identifiers.

The parsers in this module deliberately accept only the exact, case-sensitive
machine forms they serialize.  Human-facing normalization belongs to the
localized reference parser instead.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import TYPE_CHECKING, Mapping

from .bible_book_enums import BibleBookEnum
from .references import VerseRangeRef, VerseRef

if TYPE_CHECKING:
    from .passages import Passage


class IdentifierFormat(str, Enum):
    """A supported machine-readable Bible reference vocabulary."""

    OSIS = "OSIS"
    USFM = "USFM"

    def __str__(self) -> str:
        return self.value


class IdentifierErrorCode(str, Enum):
    """Stable classifications for machine-identifier parse failures."""

    INVALID_SYNTAX = "invalid_identifier_syntax"
    UNKNOWN_BOOK = "unknown_identifier_book"
    INVALID_CHAPTER = "invalid_identifier_chapter"
    INVALID_VERSE = "invalid_identifier_verse"
    RANGE_NOT_ASCENDING = "identifier_range_not_ascending"

    def __str__(self) -> str:
        return self.value


class IdentifierError(ValueError):
    """A typed failure to parse an OSIS or USFM identifier.

    Attributes:
        format: The identifier vocabulary that was being parsed.
        kind: The stable typed failure classification.
        code: The stable string form of ``kind``.
        input: The complete rejected identifier.
        details: An input-specific diagnostic.
    """

    def __init__(
        self,
        format: IdentifierFormat,
        code: IdentifierErrorCode | str,
        input: str,
        details: str | None = None,
    ) -> None:
        self.format = format
        self.kind = IdentifierErrorCode(code)
        self.code = self.kind.value
        self.input = input
        self.details = details or self.code
        super().__init__(self.code)

    def __str__(self) -> str:
        return (
            f"{self.code} {self.format.value} identifier {self.input!r}: {self.details}"
        )

    def __reduce__(self) -> tuple[object, tuple[object, ...]]:
        """Preserve typed diagnostics when pickled across processes."""

        return (
            type(self),
            (self.format, self.kind, self.input, self.details),
        )

    def to_dict(self) -> dict[str, str]:
        """Return stable, machine-readable diagnostics."""

        return {
            "format": self.format.value,
            "code": self.code,
            "input": self.input,
            "details": self.details,
        }


@dataclass(frozen=True, slots=True)
class BookIdentifiers:
    """The canonical OSIS and USFM identifiers assigned to one book."""

    osis: str
    usfm: str


_BOOK_IDENTIFIERS: dict[BibleBookEnum, BookIdentifiers] = {
    BibleBookEnum.Genesis: BookIdentifiers("Gen", "GEN"),
    BibleBookEnum.Exodus: BookIdentifiers("Exod", "EXO"),
    BibleBookEnum.Leviticus: BookIdentifiers("Lev", "LEV"),
    BibleBookEnum.Numbers: BookIdentifiers("Num", "NUM"),
    BibleBookEnum.Deuteronomy: BookIdentifiers("Deut", "DEU"),
    BibleBookEnum.Joshua: BookIdentifiers("Josh", "JOS"),
    BibleBookEnum.Judges: BookIdentifiers("Judg", "JDG"),
    BibleBookEnum.Ruth: BookIdentifiers("Ruth", "RUT"),
    BibleBookEnum.FirstSamuel: BookIdentifiers("1Sam", "1SA"),
    BibleBookEnum.SecondSamuel: BookIdentifiers("2Sam", "2SA"),
    BibleBookEnum.FirstKings: BookIdentifiers("1Kgs", "1KI"),
    BibleBookEnum.SecondKings: BookIdentifiers("2Kgs", "2KI"),
    BibleBookEnum.FirstChronicles: BookIdentifiers("1Chr", "1CH"),
    BibleBookEnum.SecondChronicles: BookIdentifiers("2Chr", "2CH"),
    BibleBookEnum.Ezra: BookIdentifiers("Ezra", "EZR"),
    BibleBookEnum.Nehemiah: BookIdentifiers("Neh", "NEH"),
    BibleBookEnum.Esther: BookIdentifiers("Esth", "EST"),
    BibleBookEnum.Job: BookIdentifiers("Job", "JOB"),
    BibleBookEnum.Psalms: BookIdentifiers("Ps", "PSA"),
    BibleBookEnum.Proverbs: BookIdentifiers("Prov", "PRO"),
    BibleBookEnum.Ecclesiastes: BookIdentifiers("Eccl", "ECC"),
    BibleBookEnum.SongOfSolomon: BookIdentifiers("Song", "SNG"),
    BibleBookEnum.Isaiah: BookIdentifiers("Isa", "ISA"),
    BibleBookEnum.Jeremiah: BookIdentifiers("Jer", "JER"),
    BibleBookEnum.Lamentations: BookIdentifiers("Lam", "LAM"),
    BibleBookEnum.Ezekiel: BookIdentifiers("Ezek", "EZK"),
    BibleBookEnum.Daniel: BookIdentifiers("Dan", "DAN"),
    BibleBookEnum.Hosea: BookIdentifiers("Hos", "HOS"),
    BibleBookEnum.Joel: BookIdentifiers("Joel", "JOL"),
    BibleBookEnum.Amos: BookIdentifiers("Amos", "AMO"),
    BibleBookEnum.Obadiah: BookIdentifiers("Obad", "OBA"),
    BibleBookEnum.Jonah: BookIdentifiers("Jonah", "JON"),
    BibleBookEnum.Micah: BookIdentifiers("Mic", "MIC"),
    BibleBookEnum.Nahum: BookIdentifiers("Nah", "NAM"),
    BibleBookEnum.Habakkuk: BookIdentifiers("Hab", "HAB"),
    BibleBookEnum.Zephaniah: BookIdentifiers("Zeph", "ZEP"),
    BibleBookEnum.Haggai: BookIdentifiers("Hag", "HAG"),
    BibleBookEnum.Zechariah: BookIdentifiers("Zech", "ZEC"),
    BibleBookEnum.Malachi: BookIdentifiers("Mal", "MAL"),
    BibleBookEnum.Matthew: BookIdentifiers("Matt", "MAT"),
    BibleBookEnum.Mark: BookIdentifiers("Mark", "MRK"),
    BibleBookEnum.Luke: BookIdentifiers("Luke", "LUK"),
    BibleBookEnum.John: BookIdentifiers("John", "JHN"),
    BibleBookEnum.Acts: BookIdentifiers("Acts", "ACT"),
    BibleBookEnum.Romans: BookIdentifiers("Rom", "ROM"),
    BibleBookEnum.FirstCorinthians: BookIdentifiers("1Cor", "1CO"),
    BibleBookEnum.SecondCorinthians: BookIdentifiers("2Cor", "2CO"),
    BibleBookEnum.Galatians: BookIdentifiers("Gal", "GAL"),
    BibleBookEnum.Ephesians: BookIdentifiers("Eph", "EPH"),
    BibleBookEnum.Philippians: BookIdentifiers("Phil", "PHP"),
    BibleBookEnum.Colossians: BookIdentifiers("Col", "COL"),
    BibleBookEnum.FirstThessalonians: BookIdentifiers("1Thess", "1TH"),
    BibleBookEnum.SecondThessalonians: BookIdentifiers("2Thess", "2TH"),
    BibleBookEnum.FirstTimothy: BookIdentifiers("1Tim", "1TI"),
    BibleBookEnum.SecondTimothy: BookIdentifiers("2Tim", "2TI"),
    BibleBookEnum.Titus: BookIdentifiers("Titus", "TIT"),
    BibleBookEnum.Philemon: BookIdentifiers("Phlm", "PHM"),
    BibleBookEnum.Hebrews: BookIdentifiers("Heb", "HEB"),
    BibleBookEnum.James: BookIdentifiers("Jas", "JAS"),
    BibleBookEnum.FirstPeter: BookIdentifiers("1Pet", "1PE"),
    BibleBookEnum.SecondPeter: BookIdentifiers("2Pet", "2PE"),
    BibleBookEnum.FirstJohn: BookIdentifiers("1John", "1JN"),
    BibleBookEnum.SecondJohn: BookIdentifiers("2John", "2JN"),
    BibleBookEnum.ThirdJohn: BookIdentifiers("3John", "3JN"),
    BibleBookEnum.Jude: BookIdentifiers("Jude", "JUD"),
    BibleBookEnum.Revelation: BookIdentifiers("Rev", "REV"),
    BibleBookEnum.Tobit: BookIdentifiers("Tob", "TOB"),
    BibleBookEnum.Judith: BookIdentifiers("Jdt", "JDT"),
    BibleBookEnum.Wisdom: BookIdentifiers("Wis", "WIS"),
    BibleBookEnum.Sirach: BookIdentifiers("Sir", "SIR"),
    BibleBookEnum.Baruch: BookIdentifiers("Bar", "BAR"),
    BibleBookEnum.FirstMaccabees: BookIdentifiers("1Macc", "1MA"),
    BibleBookEnum.SecondMaccabees: BookIdentifiers("2Macc", "2MA"),
    BibleBookEnum.EstherAdditions: BookIdentifiers("AddEsth", "ADE"),
    BibleBookEnum.DanielSongOfThree: BookIdentifiers("PrAzar", "S3Y"),
    BibleBookEnum.DanielSusanna: BookIdentifiers("Sus", "SUS"),
    BibleBookEnum.DanielBelAndTheDragon: BookIdentifiers("Bel", "BEL"),
    BibleBookEnum.FirstEsdras: BookIdentifiers("1Esd", "1ES"),
    BibleBookEnum.SecondEsdras: BookIdentifiers("2Esd", "2ES"),
    BibleBookEnum.PrayerOfManasseh: BookIdentifiers("PrMan", "MAN"),
    BibleBookEnum.Psalm151: BookIdentifiers("AddPs", "PS2"),
    BibleBookEnum.ThirdMaccabees: BookIdentifiers("3Macc", "3MA"),
    BibleBookEnum.FourthMaccabees: BookIdentifiers("4Macc", "4MA"),
}

# A read-only public view makes the complete interoperability table available
# without allowing callers to alter process-wide parsing behavior.
BIBLE_BOOK_IDENTIFIERS: Mapping[BibleBookEnum, BookIdentifiers] = MappingProxyType(
    _BOOK_IDENTIFIERS
)

_BOOKS_BY_OSIS_IDENTIFIER: dict[str, BibleBookEnum] = {
    identifiers.osis: book for book, identifiers in _BOOK_IDENTIFIERS.items()
}
_BOOKS_BY_USFM_IDENTIFIER: dict[str, BibleBookEnum] = {
    identifiers.usfm: book for book, identifiers in _BOOK_IDENTIFIERS.items()
}
_CANONICAL_BOOK_ORDER: dict[BibleBookEnum, int] = {
    book: index for index, book in enumerate(BibleBookEnum)
}

if set(_BOOK_IDENTIFIERS) != set(BibleBookEnum):
    raise RuntimeError("machine identifier table must cover every Bible book")
if len(_BOOKS_BY_OSIS_IDENTIFIER) != len(_BOOK_IDENTIFIERS):
    raise RuntimeError("OSIS book identifiers must be unique")
if len(_BOOKS_BY_USFM_IDENTIFIER) != len(_BOOK_IDENTIFIERS):
    raise RuntimeError("USFM book identifiers must be unique")


_OSIS_REFERENCE_PATTERN = re.compile(
    r"(?P<start_book>[A-Za-z0-9]+)\."
    r"(?P<start_chapter>[0-9]+)\."
    r"(?P<start_verse>[0-9]+(?:![a-z])?)"
    r"(?:-(?P<end_book>[A-Za-z0-9]+)\."
    r"(?P<end_chapter>[0-9]+)\."
    r"(?P<end_verse>[0-9]+(?:![a-z])?))?"
)
_USFM_SAME_BOOK_REFERENCE_PATTERN = re.compile(
    r"(?P<book>[A-Z1-4]{3}) "
    r"(?P<start_chapter>[0-9]+):(?P<start_verse>[0-9]+[a-z]?)"
    r"(?:-(?P<end_first>[0-9]+[a-z]?)(?::(?P<end_verse>[0-9]+[a-z]?))?)?"
)
_USFM_CROSS_BOOK_REFERENCE_PATTERN = re.compile(
    r"(?P<start_book>[A-Z1-4]{3})-(?P<end_book>[A-Z1-4]{3}) "
    r"(?P<start_chapter>[0-9]+):(?P<start_verse>[0-9]+[a-z]?)-"
    r"(?P<end_chapter>[0-9]+):(?P<end_verse>[0-9]+[a-z]?)"
)


def osis_book_identifier(book: BibleBookEnum) -> str:
    """Return the canonical, case-sensitive OSIS identifier for ``book``."""

    return _book_identifiers(book).osis


def usfm_book_identifier(book: BibleBookEnum) -> str:
    """Return the canonical, case-sensitive USFM identifier for ``book``."""

    return _book_identifiers(book).usfm


def book_from_osis_identifier(identifier: str) -> BibleBookEnum:
    """Resolve an exact, case-sensitive OSIS book identifier."""

    _require_string(identifier)
    try:
        return _BOOKS_BY_OSIS_IDENTIFIER[identifier]
    except KeyError:
        raise _unknown_book(IdentifierFormat.OSIS, identifier, identifier) from None


def book_from_usfm_identifier(identifier: str) -> BibleBookEnum:
    """Resolve an exact, case-sensitive USFM book identifier."""

    _require_string(identifier)
    try:
        return _BOOKS_BY_USFM_IDENTIFIER[identifier]
    except KeyError:
        raise _unknown_book(IdentifierFormat.USFM, identifier, identifier) from None


def osis_identifier(
    value: BibleBookEnum | VerseRef | VerseRangeRef | "Passage",
) -> str:
    """Serialize a book, reference, or rich passage as canonical OSIS."""

    if isinstance(value, BibleBookEnum):
        return osis_book_identifier(value)
    if isinstance(value, VerseRef):
        return _verse_to_osis(value)
    if isinstance(value, VerseRangeRef):
        return f"{_verse_to_osis(value.start)}-{_verse_to_osis(value.end)}"
    passage = _passage_identifier(value, IdentifierFormat.OSIS)
    if passage is not None:
        return passage
    raise TypeError("value must be a book, reference, or passage")


def usfm_identifier(
    value: BibleBookEnum | VerseRef | VerseRangeRef | "Passage",
) -> str:
    """Serialize a book, reference, or rich passage as canonical USFM."""

    if isinstance(value, BibleBookEnum):
        return usfm_book_identifier(value)
    if isinstance(value, VerseRef):
        return _verse_to_usfm(value)
    if isinstance(value, VerseRangeRef):
        start = value.start
        end = value.end
        if start.book != end.book:
            return (
                f"{usfm_book_identifier(start.book)}-"
                f"{usfm_book_identifier(end.book)} "
                f"{start.chapter}:{start.verse_label}-{end.chapter}:{end.verse_label}"
            )
        if start.chapter == end.chapter:
            return (
                f"{usfm_book_identifier(start.book)} "
                f"{start.chapter}:{start.verse_label}-{end.verse_label}"
            )
        return (
            f"{usfm_book_identifier(start.book)} "
            f"{start.chapter}:{start.verse_label}-{end.chapter}:{end.verse_label}"
        )
    passage = _passage_identifier(value, IdentifierFormat.USFM)
    if passage is not None:
        return passage
    raise TypeError("value must be a book, reference, or passage")


def _passage_identifier(value: object, format: IdentifierFormat) -> str | None:
    """Serialize a rich passage, importing its value types cycle-safely."""
    from .passages import (
        BookPassage,
        ChapterPassage,
        PassageSequence,
        VersePassage,
    )

    book_identifier = (
        osis_book_identifier
        if format is IdentifierFormat.OSIS
        else usfm_book_identifier
    )
    reference_identifier = (
        osis_identifier if format is IdentifierFormat.OSIS else usfm_identifier
    )
    if isinstance(value, BookPassage):
        return book_identifier(value.book)
    if isinstance(value, ChapterPassage):
        book = book_identifier(value.book)
        if value.end_chapter is None:
            return (
                f"{book}.{value.start_chapter}"
                if format is IdentifierFormat.OSIS
                else (f"{book} {value.start_chapter}")
            )
        if format is IdentifierFormat.OSIS:
            return f"{book}.{value.start_chapter}-{book}.{value.end_chapter}"
        return f"{book} {value.start_chapter}-{value.end_chapter}"
    if isinstance(value, VersePassage):
        if format is IdentifierFormat.OSIS:
            return " ".join(reference_identifier(item) for item in value.selections)
        return _verse_passage_to_usfm(value)
    if isinstance(value, PassageSequence):
        separator = " " if format is IdentifierFormat.OSIS else "; "
        return separator.join(reference_identifier(item) for item in value.passages)
    return None


def _verse_passage_to_usfm(passage: "object") -> str:
    from .passages import VersePassage

    assert isinstance(passage, VersePassage)
    first, *rest = passage.selections
    output = [usfm_identifier(first)]
    anchor = first if isinstance(first, VerseRef) else first.start
    for selection in rest:
        start = selection if isinstance(selection, VerseRef) else selection.start
        if isinstance(selection, VerseRef):
            if start.book is anchor.book and start.chapter == anchor.chapter:
                output.append(start.verse_label)
            else:
                output.append(usfm_identifier(selection))
            continue

        end = selection.end
        if (
            start.book is anchor.book
            and end.book is anchor.book
            and start.chapter == anchor.chapter
            and end.chapter == anchor.chapter
        ):
            output.append(f"{start.verse_label}-{end.verse_label}")
        else:
            output.append(usfm_identifier(selection))
    return ",".join(output)


def reference_from_osis_identifier(identifier: str) -> VerseRef | VerseRangeRef:
    """Parse an OSIS verse or full-endpoint range identifier.

    Supported shapes are ``John.3.16`` and
    ``2Cor.6.14-2Cor.7.1``.
    """

    _require_string(identifier)
    match = _OSIS_REFERENCE_PATTERN.fullmatch(identifier)
    if match is None:
        raise _invalid_syntax(IdentifierFormat.OSIS, identifier)

    start_book_token = match.group("start_book")
    start_book = _lookup_book(
        start_book_token,
        IdentifierFormat.OSIS,
        identifier,
    )
    start = _build_verse(
        start_book,
        match.group("start_chapter"),
        match.group("start_verse"),
        IdentifierFormat.OSIS,
        identifier,
    )

    end_book_token = match.group("end_book")
    if end_book_token is None:
        return start

    end_book = _lookup_book(end_book_token, IdentifierFormat.OSIS, identifier)
    end_chapter_token = match.group("end_chapter")
    end_verse_token = match.group("end_verse")
    assert end_chapter_token is not None
    assert end_verse_token is not None
    end = _build_verse(
        end_book,
        end_chapter_token,
        end_verse_token,
        IdentifierFormat.OSIS,
        identifier,
    )
    return _checked_range(start, end, IdentifierFormat.OSIS, identifier)


def reference_from_usfm_identifier(identifier: str) -> VerseRef | VerseRangeRef:
    """Parse a USFM verse or range identifier.

    Standard same-book shapes are ``JHN 3:16``, ``JHN 3:16-17``, and
    ``JHN 3:16-4:1``.  The reversible package extension
    ``JHN-ACT 21:25-1:2`` represents a cross-book verse range.
    """

    _require_string(identifier)
    cross_book_match = _USFM_CROSS_BOOK_REFERENCE_PATTERN.fullmatch(identifier)
    if cross_book_match is not None:
        return _parse_cross_book_usfm(cross_book_match, identifier)

    same_book_match = _USFM_SAME_BOOK_REFERENCE_PATTERN.fullmatch(identifier)
    if same_book_match is None:
        raise _invalid_syntax(IdentifierFormat.USFM, identifier)
    return _parse_same_book_usfm(same_book_match, identifier)


def _parse_same_book_usfm(
    match: re.Match[str], source: str
) -> VerseRef | VerseRangeRef:
    book = _lookup_book(match.group("book"), IdentifierFormat.USFM, source)
    start_chapter_token = match.group("start_chapter")
    start = _build_verse(
        book,
        start_chapter_token,
        match.group("start_verse"),
        IdentifierFormat.USFM,
        source,
    )

    end_first = match.group("end_first")
    if end_first is None:
        return start

    explicit_end_verse = match.group("end_verse")
    if explicit_end_verse is None:
        end_chapter_token = start_chapter_token
        end_verse_token = end_first
    else:
        end_chapter_token = end_first
        end_verse_token = explicit_end_verse
    end = _build_verse(
        book,
        end_chapter_token,
        end_verse_token,
        IdentifierFormat.USFM,
        source,
    )
    return _checked_range(start, end, IdentifierFormat.USFM, source)


def _parse_cross_book_usfm(match: re.Match[str], source: str) -> VerseRangeRef:
    start_book = _lookup_book(
        match.group("start_book"),
        IdentifierFormat.USFM,
        source,
    )
    end_book = _lookup_book(
        match.group("end_book"),
        IdentifierFormat.USFM,
        source,
    )
    start = _build_verse(
        start_book,
        match.group("start_chapter"),
        match.group("start_verse"),
        IdentifierFormat.USFM,
        source,
    )
    end = _build_verse(
        end_book,
        match.group("end_chapter"),
        match.group("end_verse"),
        IdentifierFormat.USFM,
        source,
    )
    return _checked_range(start, end, IdentifierFormat.USFM, source)


def _book_identifiers(book: BibleBookEnum) -> BookIdentifiers:
    if not isinstance(book, BibleBookEnum):
        raise TypeError("book must be a BibleBookEnum")
    return _BOOK_IDENTIFIERS[book]


def _require_string(identifier: object) -> None:
    if not isinstance(identifier, str):
        raise TypeError("identifier must be a string")


def _verse_to_osis(verse: VerseRef) -> str:
    return (
        f"{osis_book_identifier(verse.book)}.{verse.chapter}.{verse.verse}"
        f"{'!' + verse.subdivision if verse.subdivision else ''}"
    )


def _verse_to_usfm(verse: VerseRef) -> str:
    return f"{usfm_book_identifier(verse.book)} {verse.chapter}:{verse.verse_label}"


def _lookup_book(
    token: str,
    format: IdentifierFormat,
    source: str,
) -> BibleBookEnum:
    lookup = (
        _BOOKS_BY_OSIS_IDENTIFIER
        if format is IdentifierFormat.OSIS
        else _BOOKS_BY_USFM_IDENTIFIER
    )
    try:
        return lookup[token]
    except KeyError:
        raise _unknown_book(format, source, token) from None


def _build_verse(
    book: BibleBookEnum,
    chapter_token: str,
    verse_token: str,
    format: IdentifierFormat,
    source: str,
) -> VerseRef:
    chapter = _parse_coordinate(chapter_token, "chapter", format, source)
    pattern = (
        r"([0-9]+)(?:!([a-z]))?"
        if format is IdentifierFormat.OSIS
        else r"([0-9]+)([a-z])?"
    )
    match = re.fullmatch(pattern, verse_token)
    if match is None:
        raise _invalid_syntax(format, source)
    verse = _parse_coordinate(match[1], "verse", format, source)
    return VerseRef(book=book, chapter=chapter, verse=verse, subdivision=match[2])


def _parse_coordinate(
    token: str,
    coordinate: str,
    format: IdentifierFormat,
    source: str,
) -> int:
    try:
        value = int(token)
    except ValueError:
        raise _invalid_coordinate(format, source, coordinate, token) from None
    if not 1 <= value <= 999:
        raise _invalid_coordinate(format, source, coordinate, token)
    return value


def _checked_range(
    start: VerseRef,
    end: VerseRef,
    format: IdentifierFormat,
    source: str,
) -> VerseRangeRef:
    if end <= start:
        raise IdentifierError(
            format,
            IdentifierErrorCode.RANGE_NOT_ASCENDING,
            source,
            f"range end {end} must come after start {start}",
        )
    return VerseRangeRef(start=start, end=end)


def _invalid_syntax(format: IdentifierFormat, input: str) -> IdentifierError:
    if format is IdentifierFormat.OSIS:
        expected = (
            "expected BOOK.CHAPTER.VERSE or BOOK.CHAPTER.VERSE-BOOK.CHAPTER.VERSE"
        )
    else:
        expected = (
            "expected BOOK CHAPTER:VERSE, BOOK CHAPTER:VERSE-VERSE, "
            "BOOK CHAPTER:VERSE-CHAPTER:VERSE, or "
            "BOOK-BOOK CHAPTER:VERSE-CHAPTER:VERSE"
        )
    return IdentifierError(
        format,
        IdentifierErrorCode.INVALID_SYNTAX,
        input,
        expected,
    )


def _unknown_book(
    format: IdentifierFormat,
    input: str,
    book: str,
) -> IdentifierError:
    return IdentifierError(
        format,
        IdentifierErrorCode.UNKNOWN_BOOK,
        input,
        f"unknown or non-canonical {format.value} book identifier {book!r}",
    )


def _invalid_coordinate(
    format: IdentifierFormat,
    input: str,
    coordinate: str,
    value: str,
) -> IdentifierError:
    code = (
        IdentifierErrorCode.INVALID_CHAPTER
        if coordinate == "chapter"
        else IdentifierErrorCode.INVALID_VERSE
    )
    return IdentifierError(
        format,
        code,
        input,
        f"{coordinate} must be between 1 and 999 (got {value})",
    )


__all__ = [
    "BIBLE_BOOK_IDENTIFIERS",
    "BookIdentifiers",
    "IdentifierError",
    "IdentifierErrorCode",
    "IdentifierFormat",
    "book_from_osis_identifier",
    "book_from_usfm_identifier",
    "osis_book_identifier",
    "osis_identifier",
    "reference_from_osis_identifier",
    "reference_from_usfm_identifier",
    "usfm_book_identifier",
    "usfm_identifier",
]
