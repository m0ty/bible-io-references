"""Localized formatting for references and rich passages."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import TYPE_CHECKING

from .bible_book_enums import BibleBookEnum
from .language_enums import BibleLanguageEnum
from .languages import BOOK_ABBREVIATIONS_BY_LANGUAGE, BOOK_NAMES_BY_LANGUAGE
from .references import Reference, VerseRangeRef, VerseRef

if TYPE_CHECKING:
    from .passages import Passage


class BookNameStyle(str, Enum):
    """Whether localized book names use long or abbreviated forms."""

    LONG = "long"
    SHORT = "short"

    def __str__(self) -> str:
        return self.value


# Python retains several useful legacy aliases beyond the authoritative Dart
# tables.  These explicit display choices prevent those supplements from
# changing canonical cross-language output (especially when an extra alias is
# shorter than the upstream abbreviation).
_CANONICAL_TERM_OVERRIDES = {
    (BibleLanguageEnum.ARABIC, BookNameStyle.SHORT, BibleBookEnum.Lamentations): (
        "مراثي"
    ),
    (BibleLanguageEnum.ARABIC, BookNameStyle.SHORT, BibleBookEnum.Joel): "يوئيل",
    (BibleLanguageEnum.ARABIC, BookNameStyle.SHORT, BibleBookEnum.Mark): "مرقس",
    (BibleLanguageEnum.ARABIC, BookNameStyle.SHORT, BibleBookEnum.John): "يوحنا",
    (BibleLanguageEnum.GERMAN, BookNameStyle.LONG, BibleBookEnum.Ruth): "Ruth",
    (BibleLanguageEnum.GERMAN, BookNameStyle.LONG, BibleBookEnum.Esther): "Esther",
    (BibleLanguageEnum.GERMAN, BookNameStyle.LONG, BibleBookEnum.Tobit): "Tobias",
    (BibleLanguageEnum.GERMAN, BookNameStyle.LONG, BibleBookEnum.Judith): "Judith",
    (BibleLanguageEnum.GERMAN, BookNameStyle.LONG, BibleBookEnum.Sirach): (
        "Jesus Sirach"
    ),
}


def _language(value: BibleLanguageEnum | str | None) -> BibleLanguageEnum:
    if value is None:
        return BibleLanguageEnum.ENGLISH
    if isinstance(value, BibleLanguageEnum):
        return value
    if isinstance(value, str):
        return BibleLanguageEnum.from_str(value)
    raise TypeError("language must be a BibleLanguageEnum, string, or None")


@dataclass(frozen=True, slots=True)
class ReferenceFormatter:
    """Immutable localized formatting options.

    Unsupported languages fall back to canonical English names.  Automatic
    detection is a parsing concern and likewise formats in English.
    """

    language: BibleLanguageEnum = BibleLanguageEnum.ENGLISH
    book_name_style: BookNameStyle = BookNameStyle.LONG
    compact_ranges: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "language", _language(self.language))
        object.__setattr__(
            self, "book_name_style", BookNameStyle(self.book_name_style)
        )
        if not isinstance(self.compact_ranges, bool):
            raise TypeError("compact_ranges must be a bool")

    @classmethod
    def for_language(
        cls, language: BibleLanguageEnum | str
    ) -> "ReferenceFormatter":
        return cls(language=_language(language))

    def with_language(
        self, language: BibleLanguageEnum | str
    ) -> "ReferenceFormatter":
        return replace(self, language=_language(language))

    def with_book_name_style(
        self, style: BookNameStyle | str
    ) -> "ReferenceFormatter":
        return replace(self, book_name_style=BookNameStyle(style))

    def with_compact_ranges(self, compact: bool) -> "ReferenceFormatter":
        return replace(self, compact_ranges=compact)

    def format_book_name(self, book: BibleBookEnum) -> str:
        """Return the preferred localized name for ``book``."""
        if not isinstance(book, BibleBookEnum):
            raise TypeError("book must be a BibleBookEnum")
        canonical_override = _CANONICAL_TERM_OVERRIDES.get(
            (self.language, self.book_name_style, book)
        )
        if canonical_override is not None:
            return canonical_override
        if self.language not in (
            BibleLanguageEnum.AUTO,
            BibleLanguageEnum.ENGLISH,
        ) and self.language.is_parsing_supported:
            table = (
                BOOK_NAMES_BY_LANGUAGE
                if self.book_name_style is BookNameStyle.LONG
                else BOOK_ABBREVIATIONS_BY_LANGUAGE
            )
            terms = tuple(
                term
                for term in table.get(self.language.code, {}).get(book, ())
                if term.strip()
            )
            if terms:
                if self.book_name_style is BookNameStyle.LONG:
                    return terms[0]
                return min(terms, key=len)
        return (
            book.full_name
            if self.book_name_style is BookNameStyle.LONG
            else book.as_str()
        )

    # Short sibling-compatible alias.
    book_name = format_book_name

    def format_book(self, book: BibleBookEnum) -> str:
        return self.format_book_name(book)

    def _format_verse(self, verse: VerseRef) -> str:
        return (
            f"{self.format_book_name(verse.book)} "
            f"{verse.chapter}:{verse.verse}"
        )

    def format_reference(self, reference: Reference) -> str:
        """Format a verse or verse range."""
        if isinstance(reference, VerseRef):
            return self._format_verse(reference)
        if not isinstance(reference, VerseRangeRef):
            raise TypeError("reference must be a VerseRef or VerseRangeRef")
        start, end = reference.start, reference.end
        if not self.compact_ranges or start.book is not end.book:
            return f"{self._format_verse(start)}-{self._format_verse(end)}"
        start_text = self._format_verse(start)
        if start.chapter == end.chapter:
            return f"{start_text}-{end.verse}"
        return f"{start_text}-{end.chapter}:{end.verse}"

    format = format_reference

    def format_passage(self, passage: "Passage") -> str:
        """Format any rich-passage value with these options."""
        from .passages import format_passage

        return format_passage(
            passage,
            language=self.language,
            book_name_style=self.book_name_style.value,
            compact_ranges=self.compact_ranges,
        )


def format_reference(
    reference: Reference,
    *,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.ENGLISH,
    book_name_style: BookNameStyle | str = BookNameStyle.LONG,
    compact_ranges: bool = True,
) -> str:
    """Format a reference using one-off options."""
    return ReferenceFormatter(
        language=_language(language),
        book_name_style=BookNameStyle(book_name_style),
        compact_ranges=compact_ranges,
    ).format_reference(reference)


__all__ = ["BookNameStyle", "ReferenceFormatter", "format_reference"]
