"""Source-preserving labels for individual translation entries."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping

from .bible_book_enums import BibleBookEnum
from .normalization import _parser_text, normalize_for_parsing
from .parser import (
    ParseFailure,
    ParseResult,
    ParseSuccess,
    ReferenceParseMetadata,
    _parse_verse_token,
)
from .references import ParseVerseRefError, Reference, VerseRangeRef, VerseRef


@dataclass(frozen=True, slots=True, init=False)
class VerseLabel:
    """One exact source label, such as ``3–4`` or ``5A–5b``."""

    source: str
    start_verse: int
    start_subdivision: str | None
    end_verse: int | None
    end_subdivision: str | None

    def __init__(self, source: str) -> None:
        normalized = _parser_text(source)
        if not normalized:
            raise ParseVerseRefError(code="empty_reference")
        match = re.fullmatch(
            r"([0-9]+[a-zA-Z]?)(?:\s*-\s*([0-9]+[a-zA-Z]?))?", normalized
        )
        if match is None:
            raise ParseVerseRefError(code="pattern_mismatch")
        start, start_subdivision = _parse_verse_token(match[1])
        end, end_subdivision = (
            _parse_verse_token(match[2]) if match[2] else (None, None)
        )
        if end is not None and (start, start_subdivision or "") >= (
            end,
            end_subdivision or "",
        ):
            raise ParseVerseRefError(code="same_book_range_not_ascending")
        for name, value in (
            ("source", source),
            ("start_verse", start),
            ("start_subdivision", start_subdivision),
            ("end_verse", end),
            ("end_subdivision", end_subdivision),
        ):
            object.__setattr__(self, name, value)

    @classmethod
    def parse(cls, source: str) -> VerseLabel:
        return cls(source)

    @classmethod
    def try_parse(cls, source: str) -> VerseLabel | None:
        return cls.parse_result(source).value_or_none

    @classmethod
    def parse_result(cls, source: str) -> ParseResult[VerseLabel]:
        try:
            return ParseSuccess(
                cls(source), ReferenceParseMetadata(normalize_for_parsing(source))
            )
        except ParseVerseRefError as error:
            return ParseFailure(error)

    @property
    def is_combined(self) -> bool:
        return self.end_verse is not None

    @property
    def display_string(self) -> str:
        start = f"{self.start_verse}{self.start_subdivision or ''}"
        return (
            f"{start}-{self.end_verse}{self.end_subdivision or ''}"
            if self.is_combined
            else start
        )

    def __str__(self) -> str:
        return self.display_string

    def to_reference(self, *, book: BibleBookEnum, chapter: int) -> Reference:
        start = VerseRef(book, chapter, self.start_verse, self.start_subdivision)
        if self.end_verse is None:
            return start
        return VerseRangeRef(
            start, VerseRef(book, chapter, self.end_verse, self.end_subdivision)
        )

    def to_dict(self) -> dict[str, str]:
        return {"label": self.source}

    @classmethod
    def from_dict(cls, value: Mapping[str, object]) -> VerseLabel:
        source = value.get("label")
        if not isinstance(source, str):
            raise TypeError("label must be a string")
        return cls(source)
