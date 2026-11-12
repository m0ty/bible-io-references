import pickle
import re

import pytest

from bible_io_references.bible_book_enums import BibleBookEnum
from bible_io_references.identifiers import (
    BIBLE_BOOK_IDENTIFIERS,
    IdentifierError,
    IdentifierErrorCode,
    IdentifierFormat,
    book_from_osis_identifier,
    book_from_usfm_identifier,
    osis_book_identifier,
    osis_identifier,
    reference_from_osis_identifier,
    reference_from_usfm_identifier,
    usfm_book_identifier,
    usfm_identifier,
)
from bible_io_references.references import VerseRangeRef, VerseRef


EXPECTED_OSIS_IDENTIFIERS = (
    "Gen",
    "Exod",
    "Lev",
    "Num",
    "Deut",
    "Josh",
    "Judg",
    "Ruth",
    "1Sam",
    "2Sam",
    "1Kgs",
    "2Kgs",
    "1Chr",
    "2Chr",
    "Ezra",
    "Neh",
    "Esth",
    "Job",
    "Ps",
    "Prov",
    "Eccl",
    "Song",
    "Isa",
    "Jer",
    "Lam",
    "Ezek",
    "Dan",
    "Hos",
    "Joel",
    "Amos",
    "Obad",
    "Jonah",
    "Mic",
    "Nah",
    "Hab",
    "Zeph",
    "Hag",
    "Zech",
    "Mal",
    "Matt",
    "Mark",
    "Luke",
    "John",
    "Acts",
    "Rom",
    "1Cor",
    "2Cor",
    "Gal",
    "Eph",
    "Phil",
    "Col",
    "1Thess",
    "2Thess",
    "1Tim",
    "2Tim",
    "Titus",
    "Phlm",
    "Heb",
    "Jas",
    "1Pet",
    "2Pet",
    "1John",
    "2John",
    "3John",
    "Jude",
    "Rev",
    "Tob",
    "Jdt",
    "Wis",
    "Sir",
    "Bar",
    "1Macc",
    "2Macc",
    "AddEsth",
    "PrAzar",
    "Sus",
    "Bel",
    "1Esd",
    "2Esd",
    "PrMan",
    "AddPs",
    "3Macc",
    "4Macc",
)

EXPECTED_USFM_IDENTIFIERS = (
    "GEN",
    "EXO",
    "LEV",
    "NUM",
    "DEU",
    "JOS",
    "JDG",
    "RUT",
    "1SA",
    "2SA",
    "1KI",
    "2KI",
    "1CH",
    "2CH",
    "EZR",
    "NEH",
    "EST",
    "JOB",
    "PSA",
    "PRO",
    "ECC",
    "SNG",
    "ISA",
    "JER",
    "LAM",
    "EZK",
    "DAN",
    "HOS",
    "JOL",
    "AMO",
    "OBA",
    "JON",
    "MIC",
    "NAM",
    "HAB",
    "ZEP",
    "HAG",
    "ZEC",
    "MAL",
    "MAT",
    "MRK",
    "LUK",
    "JHN",
    "ACT",
    "ROM",
    "1CO",
    "2CO",
    "GAL",
    "EPH",
    "PHP",
    "COL",
    "1TH",
    "2TH",
    "1TI",
    "2TI",
    "TIT",
    "PHM",
    "HEB",
    "JAS",
    "1PE",
    "2PE",
    "1JN",
    "2JN",
    "3JN",
    "JUD",
    "REV",
    "TOB",
    "JDT",
    "WIS",
    "SIR",
    "BAR",
    "1MA",
    "2MA",
    "ADE",
    "S3Y",
    "SUS",
    "BEL",
    "1ES",
    "2ES",
    "MAN",
    "PS2",
    "3MA",
    "4MA",
)


def test_identifier_table_exactly_covers_all_83_books():
    books = tuple(BibleBookEnum)

    assert len(books) == 83
    assert tuple(BIBLE_BOOK_IDENTIFIERS) == books
    assert tuple(osis_book_identifier(book) for book in books) == (
        EXPECTED_OSIS_IDENTIFIERS
    )
    assert tuple(usfm_book_identifier(book) for book in books) == (
        EXPECTED_USFM_IDENTIFIERS
    )
    assert len(set(EXPECTED_OSIS_IDENTIFIERS)) == 83
    assert len(set(EXPECTED_USFM_IDENTIFIERS)) == 83
    assert all(
        re.fullmatch(r"[A-Za-z0-9]+", code) for code in EXPECTED_OSIS_IDENTIFIERS
    )
    assert all(re.fullmatch(r"[A-Z1-4]{3}", code) for code in EXPECTED_USFM_IDENTIFIERS)


@pytest.mark.parametrize("book", tuple(BibleBookEnum))
def test_every_book_identifier_round_trips_strictly(book):
    osis = osis_book_identifier(book)
    usfm = usfm_book_identifier(book)

    assert book_from_osis_identifier(osis) is book
    assert book_from_usfm_identifier(usfm) is book
    assert osis_identifier(book) == osis
    assert usfm_identifier(book) == usfm


@pytest.mark.parametrize("identifier", ["", "john", "John ", "Ps151", "Unknown"])
def test_rejects_unknown_or_noncanonical_osis_book_identifiers(identifier):
    with pytest.raises(IdentifierError) as exc_info:
        book_from_osis_identifier(identifier)

    assert exc_info.value.format is IdentifierFormat.OSIS
    assert exc_info.value.kind is IdentifierErrorCode.UNKNOWN_BOOK
    assert exc_info.value.code == "unknown_identifier_book"
    assert exc_info.value.input == identifier


def test_identifier_errors_preserve_typed_diagnostics_when_pickled():
    with pytest.raises(IdentifierError) as exc_info:
        reference_from_osis_identifier("Unknown.3.16")

    restored = pickle.loads(pickle.dumps(exc_info.value))

    assert restored.to_dict() == exc_info.value.to_dict()
    assert restored.kind is IdentifierErrorCode.UNKNOWN_BOOK


@pytest.mark.parametrize("identifier", ["", "jhn", "JHN ", "JOH", "ESG", "XXX"])
def test_rejects_unknown_or_noncanonical_usfm_book_identifiers(identifier):
    with pytest.raises(IdentifierError) as exc_info:
        book_from_usfm_identifier(identifier)

    assert exc_info.value.format is IdentifierFormat.USFM
    assert exc_info.value.kind is IdentifierErrorCode.UNKNOWN_BOOK
    assert exc_info.value.input == identifier


def test_serializes_osis_verses_and_full_endpoint_ranges():
    verse = VerseRef(BibleBookEnum.John, 3, 16)
    same_book_range = VerseRangeRef(
        VerseRef(BibleBookEnum.SecondCorinthians, 6, 14),
        VerseRef(BibleBookEnum.SecondCorinthians, 7, 1),
    )
    cross_book_range = VerseRangeRef(
        VerseRef(BibleBookEnum.John, 21, 25),
        VerseRef(BibleBookEnum.Acts, 1, 2),
    )

    assert osis_identifier(verse) == "John.3.16"
    assert osis_identifier(same_book_range) == "2Cor.6.14-2Cor.7.1"
    assert osis_identifier(cross_book_range) == "John.21.25-Acts.1.2"


def test_serializes_usfm_compact_ranges_and_cross_book_extension():
    verse = VerseRef(BibleBookEnum.John, 3, 16)
    same_chapter = VerseRangeRef(verse, VerseRef(BibleBookEnum.John, 3, 17))
    cross_chapter = VerseRangeRef(verse, VerseRef(BibleBookEnum.John, 4, 1))
    cross_book = VerseRangeRef(
        VerseRef(BibleBookEnum.John, 21, 25),
        VerseRef(BibleBookEnum.Acts, 1, 2),
    )

    assert usfm_identifier(verse) == "JHN 3:16"
    assert usfm_identifier(same_chapter) == "JHN 3:16-17"
    assert usfm_identifier(cross_chapter) == "JHN 3:16-4:1"
    assert usfm_identifier(cross_book) == "JHN-ACT 21:25-1:2"


@pytest.mark.parametrize("book", tuple(BibleBookEnum))
def test_reference_identifiers_round_trip_a_verse_for_every_book(book):
    verse = VerseRef(book, 1, 1)

    assert reference_from_osis_identifier(osis_identifier(verse)) == verse
    assert reference_from_usfm_identifier(usfm_identifier(verse)) == verse


@pytest.mark.parametrize(
    "identifier",
    [
        "John.3.16",
        "John.3.16-John.3.17",
        "John.3.16-John.4.1",
        "John.21.25-Acts.1.2",
    ],
)
def test_osis_reference_shapes_round_trip(identifier):
    assert osis_identifier(reference_from_osis_identifier(identifier)) == identifier


@pytest.mark.parametrize(
    "identifier",
    ["JHN 3:16", "JHN 3:16-17", "JHN 3:16-4:1", "JHN-ACT 21:25-1:2"],
)
def test_usfm_reference_shapes_round_trip(identifier):
    assert usfm_identifier(reference_from_usfm_identifier(identifier)) == identifier


def test_leading_zero_coordinates_are_accepted_and_normalized():
    osis = reference_from_osis_identifier("John.003.016")
    usfm = reference_from_usfm_identifier("JHN 003:016")

    assert osis_identifier(osis) == "John.3.16"
    assert usfm_identifier(usfm) == "JHN 3:16"


@pytest.mark.parametrize(
    "identifier",
    [
        "",
        "John",
        "John.3",
        "John.3.16-17",
        "Unknown.1.1-bad",
        " John.3.16",
        "John.3.16\n",
        "John.\u0663.16",
    ],
)
def test_rejects_invalid_osis_syntax(identifier):
    with pytest.raises(IdentifierError) as exc_info:
        reference_from_osis_identifier(identifier)

    assert exc_info.value.kind is IdentifierErrorCode.INVALID_SYNTAX


@pytest.mark.parametrize(
    "identifier",
    [
        "",
        "JHN",
        "JHN 3",
        "JHN.3.16",
        "jhn 3:16",
        "XXX nope",
        " JHN 3:16",
        "JHN 3:16\n",
        "JHN \u0663:16",
    ],
)
def test_rejects_invalid_usfm_syntax(identifier):
    with pytest.raises(IdentifierError) as exc_info:
        reference_from_usfm_identifier(identifier)

    assert exc_info.value.kind is IdentifierErrorCode.INVALID_SYNTAX


@pytest.mark.parametrize(
    ("parser", "identifier", "expected_code"),
    [
        (
            reference_from_osis_identifier,
            "Unknown.3.16",
            IdentifierErrorCode.UNKNOWN_BOOK,
        ),
        (reference_from_usfm_identifier, "XXX 3:16", IdentifierErrorCode.UNKNOWN_BOOK),
        (
            reference_from_osis_identifier,
            "John.0.16",
            IdentifierErrorCode.INVALID_CHAPTER,
        ),
        (
            reference_from_osis_identifier,
            "John.1000.1",
            IdentifierErrorCode.INVALID_CHAPTER,
        ),
        (reference_from_usfm_identifier, "JHN 3:0", IdentifierErrorCode.INVALID_VERSE),
        (
            reference_from_usfm_identifier,
            "JHN 1:1000",
            IdentifierErrorCode.INVALID_VERSE,
        ),
        (
            reference_from_osis_identifier,
            "Acts.1.2-John.21.25",
            IdentifierErrorCode.RANGE_NOT_ASCENDING,
        ),
        (
            reference_from_usfm_identifier,
            "ACT-JHN 1:2-21:25",
            IdentifierErrorCode.RANGE_NOT_ASCENDING,
        ),
        (
            reference_from_osis_identifier,
            "John.3.16-John.3.16",
            IdentifierErrorCode.RANGE_NOT_ASCENDING,
        ),
    ],
)
def test_typed_parse_errors_retain_diagnostics(parser, identifier, expected_code):
    with pytest.raises(IdentifierError) as exc_info:
        parser(identifier)

    error = exc_info.value
    assert error.kind is expected_code
    assert error.code == expected_code.value
    assert error.input == identifier
    assert error.to_dict() == {
        "format": error.format.value,
        "code": expected_code.value,
        "input": identifier,
        "details": error.details,
    }


def test_identifier_serializers_reject_unsupported_values():
    with pytest.raises(TypeError):
        osis_identifier("John")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        usfm_identifier("JHN")  # type: ignore[arg-type]
