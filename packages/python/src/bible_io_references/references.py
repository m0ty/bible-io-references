"""Immutable verse-reference values and compatibility parsing helpers.

The configurable parser lives in :mod:`bible_io_references.parser`.  Imports
from that module are intentionally local so the value types remain small and
can be constructed without initializing the language registries.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from functools import total_ordering
from typing import TYPE_CHECKING, Mapping, TypeAlias

from .bible_book_enums import BibleBookEnum
from .language_enums import BibleLanguageEnum

if TYPE_CHECKING:
    from .parser import (
        AUTO_LANGUAGE_COLLISIONS,
        AUTO_LANGUAGE_PRECEDENCE,
        ParseResult,
    )


MAX_CHAPTER_NUMBER = 999
"""Broad, edition-neutral upper bound for chapter coordinates."""

MAX_VERSE_NUMBER = 999
"""Broad, edition-neutral upper bound for verse coordinates."""


class ReferenceParseErrorCode(str, Enum):
    """Stable machine-readable classifications for reference parse errors."""

    UNKNOWN = "unknown"
    EMPTY_REFERENCE = "empty_reference"
    PATTERN_MISMATCH = "pattern_mismatch"
    UNKNOWN_BOOK = "unknown_book"
    INVALID_NUMERIC_TOKEN = "invalid_numeric_token"
    NON_POSITIVE_NUMERIC_TOKEN = "non_positive_numeric_token"
    NUMERIC_TOKEN_OUT_OF_RANGE = "numeric_token_out_of_range"
    EMPTY_BOOK_TOKEN = "empty_book_token"
    AMBIGUOUS_BOOK = "ambiguous_book"
    UNSUPPORTED_LANGUAGE = "unsupported_language"
    SAME_BOOK_RANGE_NOT_ASCENDING = "same_book_range_not_ascending"
    CROSS_BOOK_RANGE_NOT_ASCENDING = "cross_book_range_not_ascending"
    MISSING_NUMERIC_TOKEN = "missing_numeric_token"
    INVALID_REFERENCE_TYPE = "invalid_reference_type"

    def __str__(self) -> str:
        return self.value

    @classmethod
    def from_wire_name(cls, value: str) -> "ReferenceParseErrorCode":
        """Resolve a legacy code, falling back to :attr:`UNKNOWN`."""
        try:
            return cls(value)
        except ValueError:
            return cls.UNKNOWN


class ParseVerseRefError(ValueError):
    """Raised when reference text cannot be parsed.

    ``code`` remains a string for compatibility with version 1.0.  The
    :attr:`error_code` property exposes the corresponding typed enum.
    """

    def __init__(
        self,
        message: str = "invalid verse reference",
        *,
        code: str | ReferenceParseErrorCode = ReferenceParseErrorCode.UNKNOWN,
        details: str | None = None,
    ) -> None:
        self.code = code.value if isinstance(code, ReferenceParseErrorCode) else code
        self.details = details
        # Accept the positional message used by BaseException's pickle
        # protocol.  The public string remains stable through __str__.
        super().__init__(message)

    @property
    def error_code(self) -> ReferenceParseErrorCode:
        """Return the typed equivalent of :attr:`code`."""
        return ReferenceParseErrorCode.from_wire_name(self.code)

    def __str__(self) -> str:
        # Preserve the concise 1.0 string representation.  Context remains
        # available through ``code``, ``details``, and ``to_dict``.
        return "invalid verse reference"

    def to_dict(self) -> dict[str, str]:
        """Return stable, JSON-compatible diagnostics."""
        result = {"code": self.code}
        if self.details is not None:
            result["details"] = self.details
        return result


def _require_coordinate(value: int, component: str, maximum: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{component} must be an integer")
    if not 1 <= value <= maximum:
        raise ValueError(f"{component} must be between 1 and {maximum} (got {value})")


def _require_book(book: BibleBookEnum) -> None:
    if not isinstance(book, BibleBookEnum):
        raise TypeError("book must be a BibleBookEnum")


_BOOK_ORDER = {book: index for index, book in enumerate(BibleBookEnum)}


@total_ordering
@dataclass(frozen=True, slots=True)
class VerseRef:
    """A checked, immutable Bible verse coordinate."""

    book: BibleBookEnum
    chapter: int
    verse: int
    subdivision: str | None = None

    def __post_init__(self) -> None:
        _require_book(self.book)
        _require_coordinate(self.chapter, "chapter", MAX_CHAPTER_NUMBER)
        _require_coordinate(self.verse, "verse", MAX_VERSE_NUMBER)
        if self.subdivision is not None and (
            not isinstance(self.subdivision, str)
            or len(self.subdivision) != 1
            or not "a" <= self.subdivision <= "z"
        ):
            raise ValueError("subdivision must be one lowercase ASCII letter")

    @property
    def sort_key(self) -> tuple[int, int, int]:
        """Return the historical numeric key; compare values to include subdivisions."""
        return (_BOOK_ORDER[self.book], self.chapter, self.verse)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, VerseRef):
            return NotImplemented
        return (*self.sort_key, self.subdivision or "") < (
            *other.sort_key,
            other.subdivision or "",
        )

    @property
    def verse_label(self) -> str:
        """The numeric verse plus its optional subdivision."""
        return f"{self.verse}{self.subdivision or ''}"

    def __str__(self) -> str:
        return f"{self.book.full_name} {self.chapter}:{self.verse_label}"

    @property
    def display_string(self) -> str:
        """Canonical English display string."""
        return str(self)

    @classmethod
    def parse(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "VerseRef":
        """Parse only a single-verse reference."""
        from .parser import ReferenceParser

        return ReferenceParser.standard.parse_verse(ref, language=language)

    from_str = parse

    @classmethod
    def try_parse(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "VerseRef | None":
        """Parse a verse, returning ``None`` for invalid input."""
        from .parser import ReferenceParser

        return ReferenceParser.standard.try_parse_verse(ref, language=language)

    @classmethod
    def parse_result(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "ParseResult[VerseRef]":
        """Parse a verse without throwing, retaining metadata on success."""
        from .parser import ReferenceParser

        return ReferenceParser.standard.parse_verse_result(ref, language=language)

    def copy_with(
        self,
        *,
        book: BibleBookEnum | None = None,
        chapter: int | None = None,
        verse: int | None = None,
        subdivision: str | None = None,
        clear_subdivision: bool = False,
    ) -> "VerseRef":
        """Return a validated copy with selected fields replaced."""
        return replace(
            self,
            book=self.book if book is None else book,
            chapter=self.chapter if chapter is None else chapter,
            verse=self.verse if verse is None else verse,
            subdivision=(
                None
                if clear_subdivision
                else self.subdivision
                if subdivision is None
                else subdivision
            ),
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize to the stable Dart/Rust-compatible mapping."""
        return {
            "type": "verse",
            "book": self.book.abbreviation,
            "chapter": self.chapter,
            "verse": self.verse,
            **(
                {"subdivision": self.subdivision}
                if self.subdivision is not None
                else {}
            ),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, object]) -> "VerseRef":
        """Restore and revalidate a verse mapping."""
        if value.get("type", "verse") != "verse":
            raise ValueError("reference type must be 'verse'")
        book_value = value.get("book")
        chapter = value.get("chapter")
        verse = value.get("verse")
        if not isinstance(book_value, str):
            raise TypeError("book must be a string")
        if not isinstance(chapter, int) or isinstance(chapter, bool):
            raise TypeError("chapter must be an integer")
        if not isinstance(verse, int) or isinstance(verse, bool):
            raise TypeError("verse must be an integer")
        subdivision = value.get("subdivision")
        if subdivision is not None and not isinstance(subdivision, str):
            raise TypeError("subdivision must be a string")
        return cls(
            subdivision=subdivision,
            book=BibleBookEnum.parse(book_value),
            chapter=chapter,
            verse=verse,
        )

    def format(
        self,
        *,
        language: BibleLanguageEnum | str = BibleLanguageEnum.ENGLISH,
        book_name_style: str = "long",
        compact_ranges: bool = True,
    ) -> str:
        """Format this verse with localized book names."""
        from .formatting import format_reference

        return format_reference(
            self,
            language=language,
            book_name_style=book_name_style,
            compact_ranges=compact_ranges,
        )

    @property
    def osis_identifier(self) -> str:
        from .identifiers import osis_identifier

        return osis_identifier(self)

    @property
    def usfm_identifier(self) -> str:
        from .identifiers import usfm_identifier

        return usfm_identifier(self)


@dataclass(frozen=True, slots=True)
class VerseRangeRef:
    """A strictly ascending, inclusive range of Bible verses."""

    start: VerseRef
    end: VerseRef

    def __post_init__(self) -> None:
        if not isinstance(self.start, VerseRef) or not isinstance(self.end, VerseRef):
            raise TypeError("start and end must be VerseRef values")
        if self.start >= self.end:
            raise ValueError(f"range end {self.end} must come after start {self.start}")

    def __str__(self) -> str:
        if self.start.book == self.end.book:
            if self.start.chapter == self.end.chapter:
                return f"{self.start}-{self.end.verse_label}"
            return f"{self.start}-{self.end.chapter}:{self.end.verse_label}"
        return f"{self.start}-{self.end}"

    @property
    def display_string(self) -> str:
        return str(self)

    @classmethod
    def parse(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "VerseRangeRef":
        """Parse only a verse-range reference."""
        from .parser import ReferenceParser

        return ReferenceParser.standard.parse_range(ref, language=language)

    from_str = parse

    @classmethod
    def try_parse(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "VerseRangeRef | None":
        from .parser import ReferenceParser

        return ReferenceParser.standard.try_parse_range(ref, language=language)

    @classmethod
    def parse_result(
        cls,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> "ParseResult[VerseRangeRef]":
        from .parser import ReferenceParser

        return ReferenceParser.standard.parse_range_result(ref, language=language)

    def copy_with(
        self,
        *,
        start: VerseRef | None = None,
        end: VerseRef | None = None,
    ) -> "VerseRangeRef":
        return replace(
            self,
            start=self.start if start is None else start,
            end=self.end if end is None else end,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "range",
            "start": self.start.to_dict(),
            "end": self.end.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, object]) -> "VerseRangeRef":
        if value.get("type", "range") != "range":
            raise ValueError("reference type must be 'range'")
        start = value.get("start")
        end = value.get("end")
        if not isinstance(start, Mapping) or not isinstance(end, Mapping):
            raise TypeError("range start and end must be mappings")
        return cls(start=VerseRef.from_dict(start), end=VerseRef.from_dict(end))

    def format(
        self,
        *,
        language: BibleLanguageEnum | str = BibleLanguageEnum.ENGLISH,
        book_name_style: str = "long",
        compact_ranges: bool = True,
    ) -> str:
        from .formatting import format_reference

        return format_reference(
            self,
            language=language,
            book_name_style=book_name_style,
            compact_ranges=compact_ranges,
        )

    @property
    def osis_identifier(self) -> str:
        from .identifiers import osis_identifier

        return osis_identifier(self)

    @property
    def usfm_identifier(self) -> str:
        from .identifiers import usfm_identifier

        return usfm_identifier(self)


Reference: TypeAlias = VerseRef | VerseRangeRef


def reference_from_dict(value: Mapping[str, object]) -> Reference:
    """Restore a reference from its stable mapping representation."""
    kind = value.get("type")
    if kind == "verse":
        return VerseRef.from_dict(value)
    if kind == "range":
        return VerseRangeRef.from_dict(value)
    raise ValueError(f"unknown reference type: {kind!r}")


def parse_reference(
    ref: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> Reference:
    """Parse a single verse or an inclusive range."""
    from .parser import ReferenceParser

    return ReferenceParser.standard.parse(ref, language=language)


def try_parse_reference(
    ref: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> Reference | None:
    """Parse a reference, returning ``None`` for invalid input."""
    from .parser import ReferenceParser

    return ReferenceParser.standard.try_parse(ref, language=language)


def parse_reference_result(
    ref: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> "ParseResult[Reference]":
    """Parse a reference into an explicit success or failure result."""
    from .parser import ReferenceParser

    return ReferenceParser.standard.parse_result(ref, language=language)


def __getattr__(name: str) -> object:
    """Lazily expose historical parser diagnostics without an import cycle."""

    if name in {"AUTO_LANGUAGE_COLLISIONS", "AUTO_LANGUAGE_PRECEDENCE"}:
        from . import parser

        return getattr(parser, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AUTO_LANGUAGE_COLLISIONS",
    "AUTO_LANGUAGE_PRECEDENCE",
    "MAX_CHAPTER_NUMBER",
    "MAX_VERSE_NUMBER",
    "ParseVerseRefError",
    "Reference",
    "ReferenceParseErrorCode",
    "VerseRangeRef",
    "VerseRef",
    "parse_reference",
    "parse_reference_result",
    "reference_from_dict",
    "try_parse_reference",
]
