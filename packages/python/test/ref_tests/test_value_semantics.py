from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import pickle

import pytest

from bible_io_references import (
    BibleBookEnum,
    BookPassage,
    ChapterPassage,
    Passage,
    PassageSequence,
    ReferenceParser,
    VersePassage,
    VerseRangeRef,
    VerseRef,
    ParseVerseRefError,
    ParseFailure,
    reference_from_dict,
)


ALL_BOOKS = tuple(BibleBookEnum)


@pytest.mark.parametrize("book", ALL_BOOKS)
def test_every_book_round_trips_through_json_and_pickle(
    book: BibleBookEnum,
) -> None:
    verse = VerseRef(book, 1, 1)
    verse_range = VerseRangeRef(verse, VerseRef(book, 1, 2))

    assert BibleBookEnum.parse(book.abbreviation) is book
    assert BibleBookEnum.parse(book.full_name) is book
    assert BibleBookEnum.parse(book.name) is book

    for reference in (verse, verse_range):
        payload = json.dumps(
            reference.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        restored = reference_from_dict(json.loads(payload))

        assert restored == reference
        assert type(restored) is type(reference)
        assert hash(restored) == hash(reference)
        assert (
            pickle.loads(pickle.dumps(reference, protocol=pickle.HIGHEST_PROTOCOL))
            == reference
        )


def test_nested_passage_json_and_pickle_preserve_value_semantics() -> None:
    verse = VerseRef(BibleBookEnum.John, 3, 16)
    passage = PassageSequence(
        (
            BookPassage(BibleBookEnum.Genesis),
            ChapterPassage(BibleBookEnum.Psalms, 1, 2),
            VersePassage(
                (
                    verse,
                    VerseRangeRef(verse, VerseRef(BibleBookEnum.John, 3, 18)),
                )
            ),
        )
    )

    payload = json.dumps(
        passage.to_dict(),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    restored_from_json = Passage.from_dict(json.loads(payload))
    restored_from_pickle = pickle.loads(
        pickle.dumps(passage, protocol=pickle.HIGHEST_PROTOCOL)
    )

    assert restored_from_json == passage
    assert restored_from_pickle == passage
    assert type(restored_from_json) is PassageSequence
    assert type(restored_from_pickle) is PassageSequence
    assert hash(restored_from_json) == hash(passage)
    assert hash(restored_from_pickle) == hash(passage)


def test_jonah_is_stored_as_jon_and_the_earlier_jn_code_still_loads() -> None:
    jonah = VerseRef(BibleBookEnum.Jonah, 1, 1)

    assert BibleBookEnum.Jonah.abbreviation == "jon"
    assert jonah.to_dict()["book"] == "jon"
    assert BibleBookEnum.from_abbreviation("jn") is BibleBookEnum.Jonah
    assert BibleBookEnum.from_abbreviation("jo") is BibleBookEnum.John
    for code in ("jon", "jn", "JN"):
        stored = {"type": "verse", "book": code, "chapter": 1, "verse": 1}
        assert reference_from_dict(stored) == jonah
        assert Passage.from_dict({"type": "book", "book": code}) == Passage.from_dict(
            {"type": "book", "book": "jon"}
        )
    # Typed text is different: Jn is the usual English short form of John.
    assert VerseRef.from_str("Jn 3:16").book is BibleBookEnum.John
    assert VerseRef.from_str("Jon 1:1").book is BibleBookEnum.Jonah


def test_reference_hashing_and_order_follow_canonical_book_order() -> None:
    verses = tuple(VerseRef(book, 1, 1) for book in ALL_BOOKS)
    equivalent = tuple(reference_from_dict(verse.to_dict()) for verse in verses)

    assert tuple(sorted(reversed(verses))) == verses
    assert len(set(verses)) == len(ALL_BOOKS) == 83
    assert dict(zip(verses, ALL_BOOKS, strict=True)) == dict(
        zip(equivalent, ALL_BOOKS, strict=True)
    )


def test_standard_parser_is_safe_for_concurrent_reuse() -> None:
    expected = tuple(
        reference
        for book in ALL_BOOKS
        for reference in (
            VerseRef(book, 1, 1),
            VerseRangeRef(VerseRef(book, 1, 1), VerseRef(book, 1, 2)),
        )
    )
    sources = tuple(str(reference) for reference in expected) * 4

    with ThreadPoolExecutor(max_workers=16) as executor:
        parsed = tuple(executor.map(ReferenceParser.standard.parse, sources))

    assert parsed == expected * 4


def test_parse_errors_and_failures_are_pickle_safe() -> None:
    error = ParseVerseRefError(code="unknown_book", details="missing")

    restored_error = pickle.loads(pickle.dumps(error))
    restored_failure = pickle.loads(pickle.dumps(ParseFailure(error)))

    assert restored_error.code == "unknown_book"
    assert restored_error.details == "missing"
    assert str(restored_error) == "invalid verse reference"
    assert restored_failure.error.code == "unknown_book"


def test_reference_dict_book_values_are_trimmed_like_sibling_json() -> None:
    restored = reference_from_dict(
        {"type": "verse", "book": " jo ", "chapter": 3, "verse": 16}
    )

    assert restored == VerseRef(BibleBookEnum.John, 3, 16)
