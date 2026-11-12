import pytest
from bible_io_references import (
    BibleBookEnum as Book,
    VerseRef,
    VerseRangeRef,
    VerseLabel,
    reference_from_osis_identifier,
    reference_from_usfm_identifier,
)


def test_all_books_and_letters_round_trip():
    for book in Book:
        for letter in "abcdefghijklmnopqrstuvwxyz":
            verse = VerseRef(book, 1, 999, letter)
            assert reference_from_osis_identifier(verse.osis_identifier) == verse
            assert reference_from_usfm_identifier(verse.usfm_identifier) == verse
            assert VerseRef.from_dict(verse.to_dict()) == verse


def test_copy_ordering_and_hashing():
    plain = VerseRef(Book.John, 1, 5)
    divided = plain.copy_with(subdivision="a")
    assert len(plain.sort_key) == 3
    assert plain.sort_key == divided.sort_key
    assert (
        plain < divided < divided.copy_with(subdivision="b") < plain.copy_with(verse=6)
    )
    assert divided.copy_with(chapter=2).subdivision == "a"
    assert divided.copy_with(clear_subdivision=True) == plain
    assert len({plain, divided, divided.copy_with()}) == 2
    assert VerseRangeRef(plain, divided).end == divided


@pytest.mark.parametrize("suffix", ["", "A", "ab", "1", " a", "a\n", "α"])
def test_checked_values_reject_invalid_subdivisions(suffix):
    with pytest.raises(ValueError):
        VerseRef(Book.John, 1, 5, suffix)
    with pytest.raises(ValueError):
        VerseRef.from_dict(
            dict(type="verse", book="jo", chapter=1, verse=5, subdivision=suffix)
        )


def test_labels_preserve_source_identity_and_validate_chapter():
    source = " ٥Ａ–٦b "
    label = VerseLabel.parse(source)
    assert label.source == source
    assert str(label) == "5a-6b"
    assert label != VerseLabel.parse("5a-6b")
    assert VerseLabel.try_parse("bad") is None
    assert VerseLabel.parse_result("5a").value_or_none == VerseLabel.parse("5a")
    with pytest.raises(ValueError):
        label.to_reference(book=Book.John, chapter=0)
