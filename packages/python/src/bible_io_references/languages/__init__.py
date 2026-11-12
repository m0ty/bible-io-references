from collections.abc import Iterable, Mapping
from types import MappingProxyType

from ..bible_book_enums import BibleBookEnum
from . import (
    arabic,
    chinese,
    french,
    german,
    hebrew,
    hindi,
    indonesian,
    korean,
    portuguese,
    russian,
    spanish,
    tagalog,
)
from .quality import (
    DOCUMENTED_LANGUAGE_TERM_COLLISIONS,
    DuplicateLanguageTermIssue,
    EmptyLanguageTermIssue,
    LanguageTermAuditReport,
    LanguageTermCollisionIssue,
    MissingLanguageBookEntriesIssue,
    WhitespaceLanguageTermIssue,
    audit_language_terms,
)

BookTermTable = Mapping[BibleBookEnum, tuple[str, ...]]


def _freeze_table(
    table: Mapping[BibleBookEnum, Iterable[str]],
) -> BookTermTable:
    return MappingProxyType({book: tuple(terms) for book, terms in table.items()})


def _freeze_registry(
    tables: Mapping[str, Mapping[BibleBookEnum, Iterable[str]]],
) -> Mapping[str, BookTermTable]:
    return MappingProxyType(
        {code: _freeze_table(table) for code, table in tables.items()}
    )


BOOK_NAMES_BY_LANGUAGE = _freeze_registry(
    {
        "ru": russian.BOOK_NAMES,
        "he": hebrew.BOOK_NAMES,
        "es": spanish.BOOK_NAMES,
        "pt": portuguese.BOOK_NAMES,
        "fr": french.BOOK_NAMES,
        "de": german.BOOK_NAMES,
        "zh": chinese.BOOK_NAMES,
        "ko": korean.BOOK_NAMES,
        "tl": tagalog.BOOK_NAMES,
        "id": indonesian.BOOK_NAMES,
        "ar": arabic.BOOK_NAMES,
        "hi": hindi.BOOK_NAMES,
    }
)

BOOK_ABBREVIATIONS_BY_LANGUAGE = _freeze_registry(
    {
        "ru": russian.BOOK_ABBREVIATIONS,
        "he": hebrew.BOOK_ABBREVIATIONS,
        "es": spanish.BOOK_ABBREVIATIONS,
        "pt": portuguese.BOOK_ABBREVIATIONS,
        "fr": french.BOOK_ABBREVIATIONS,
        "de": german.BOOK_ABBREVIATIONS,
        "zh": chinese.BOOK_ABBREVIATIONS,
        "ko": korean.BOOK_ABBREVIATIONS,
        "tl": tagalog.BOOK_ABBREVIATIONS,
        "id": indonesian.BOOK_ABBREVIATIONS,
        "ar": arabic.BOOK_ABBREVIATIONS,
        "hi": hindi.BOOK_ABBREVIATIONS,
    }
)

__all__ = [
    "BOOK_NAMES_BY_LANGUAGE",
    "BOOK_ABBREVIATIONS_BY_LANGUAGE",
    "BookTermTable",
    "DOCUMENTED_LANGUAGE_TERM_COLLISIONS",
    "DuplicateLanguageTermIssue",
    "EmptyLanguageTermIssue",
    "LanguageTermAuditReport",
    "LanguageTermCollisionIssue",
    "MissingLanguageBookEntriesIssue",
    "WhitespaceLanguageTermIssue",
    "audit_language_terms",
]
