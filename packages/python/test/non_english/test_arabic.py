import pytest
from bible_io_references.references import VerseRef
from bible_io_references.language_enums import BibleLanguageEnum
from bible_io_references.bible_book_enums import BibleBookEnum
from bible_io_references.languages import (
    DOCUMENTED_LANGUAGE_TERM_COLLISIONS,
    arabic,
)
from bible_io_references.parser import ReferenceAmbiguityPolicy, ReferenceParser
from bible_io_references.references import ReferenceParseErrorCode

LANGUAGE = BibleLanguageEnum.ARABIC


@pytest.mark.parametrize(
    "reference, expected",
    [
        ("يوحنا 3:16", (BibleBookEnum.John, 3, 16)),
        ("رؤ 21:4", (BibleBookEnum.Revelation, 21, 4)),
    ],
)
def test_parse_arabic_reference(reference, expected):
    ref = VerseRef.from_str(reference, language=LANGUAGE)

    assert (ref.book, ref.chapter, ref.verse) == expected


@pytest.mark.parametrize("expected_book", list(BibleBookEnum))
def test_parse_arabic_book_names(expected_book):
    names = arabic.BOOK_NAMES.get(expected_book)

    assert names, f"Missing BOOK_NAMES entry for {expected_book.name}"

    ref = VerseRef.from_str(f"{names[0]} 1:1", language=LANGUAGE)

    assert (ref.book, ref.chapter, ref.verse) == (expected_book, 1, 1)


@pytest.mark.parametrize("expected_book", list(BibleBookEnum))
def test_parse_arabic_book_abbreviations(expected_book):
    abbreviations = arabic.BOOK_ABBREVIATIONS.get(expected_book)

    assert abbreviations, f"Missing BOOK_ABBREVIATIONS entry for {expected_book.name}"

    for abbreviation in abbreviations:
        ref = VerseRef.from_str(f"{abbreviation} 1:1", language=LANGUAGE)
        documented_books = DOCUMENTED_LANGUAGE_TERM_COLLISIONS.get(
            (LANGUAGE.code, abbreviation)
        )
        if documented_books is None:
            assert (ref.book, ref.chapter, ref.verse) == (expected_book, 1, 1)
        else:
            assert ref.book in documented_books
            assert (ref.chapter, ref.verse) == (1, 1)


@pytest.mark.parametrize(
    "alias, expected_books",
    [
        ("مر", {BibleBookEnum.Lamentations, BibleBookEnum.Mark}),
        ("يو", {BibleBookEnum.Joel, BibleBookEnum.John}),
    ],
)
def test_documented_arabic_ambiguities_are_visible_in_metadata(alias, expected_books):
    parsed = ReferenceParser().parse_verse_detailed(f"{alias} 1:1", language=LANGUAGE)

    match = parsed.metadata.book_matches[0]
    assert {match.selected.book, *(item.book for item in match.alternatives)} == (
        expected_books
    )
    assert match.is_ambiguous


@pytest.mark.parametrize("alias", ["مر", "يو"])
def test_documented_arabic_ambiguities_can_be_rejected(alias):
    result = ReferenceParser(
        ambiguity_policy=ReferenceAmbiguityPolicy.REJECT
    ).parse_verse_result(f"{alias} 1:1", language=LANGUAGE)

    assert not result.is_success
    assert result.error_or_none is not None
    assert result.error_or_none.error_code is ReferenceParseErrorCode.AMBIGUOUS_BOOK
