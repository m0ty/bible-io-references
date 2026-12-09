from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from bible_io_references.bible_book_enums import BibleBookEnum
from bible_io_references.language_enums import BibleLanguageEnum
from bible_io_references.passages import (
    BookPassage,
    ChapterPassage,
    Passage,
    PassageParser,
    PassageSequence,
    VersePassage,
    format_passage,
    parse_passage,
    passage_from_dict,
)
from bible_io_references.parser import ParseFailure, ParseSuccess, ReferenceParser
from bible_io_references.references import ParseVerseRefError, VerseRangeRef, VerseRef


def test_passage_values_are_immutable_validated_and_round_trip_dicts():
    values = (
        BookPassage(BibleBookEnum.John),
        ChapterPassage(BibleBookEnum.John, 3, 4),
        VersePassage((VerseRef(BibleBookEnum.John, 3, 16),)),
        PassageSequence(
            (
                BookPassage(BibleBookEnum.John),
                ChapterPassage(BibleBookEnum.Acts, 2),
            )
        ),
    )

    for value in values:
        assert passage_from_dict(value.to_dict()) == value
        assert hash(passage_from_dict(value.to_dict())) == hash(value)

    with pytest.raises(FrozenInstanceError):
        values[0].book = BibleBookEnum.Acts
    with pytest.raises(ValueError):
        ChapterPassage(BibleBookEnum.John, 0)
    with pytest.raises(ValueError):
        ChapterPassage(BibleBookEnum.John, 4, 4)
    with pytest.raises(ValueError):
        VersePassage(())
    with pytest.raises(ValueError):
        PassageSequence(())


@pytest.mark.parametrize(
    ("source", "expected", "expected_type"),
    [
        ("John", "John", BookPassage),
        ("John 3", "John 3", ChapterPassage),
        ("John 3-4", "John 3-4", ChapterPassage),
        ("John 3:16", "John 3:16", VersePassage),
        ("John 3:16-4:1", "John 3:16-4:1", VersePassage),
        ("John 3:16-Acts 1:2", "John 3:16-Acts 1:2", VersePassage),
        ("John 3:16,18-20", "John 3:16,18-20", VersePassage),
        ("John 3:16,4:1-5:2", "John 3:16,4:1-5:2", VersePassage),
        (
            "John 3:16; Acts 2:1-4; Romans 8",
            "John 3:16; Acts 2:1-4; Romans 8",
            PassageSequence,
        ),
    ],
)
def test_parse_rich_passage_grammar(source, expected, expected_type):
    parsed = parse_passage(source)

    assert isinstance(parsed, expected_type)
    assert str(parsed) == expected


def test_compact_lists_use_original_chapter_as_default_for_each_selection():
    parsed = parse_passage("John 3:16,4:1,18")

    assert isinstance(parsed, VersePassage)
    assert parsed.selections == (
        VerseRef(BibleBookEnum.John, 3, 16),
        VerseRef(BibleBookEnum.John, 4, 1),
        VerseRef(BibleBookEnum.John, 3, 18),
    )


def test_usfm_list_keeps_a_full_prefix_for_a_cross_chapter_selection():
    passage = Passage.parse("John 3:16,18-4:2")

    assert passage.usfm_identifier == "JHN 3:16,JHN 3:18-4:2"


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Obadiah 3", "Obadiah 1:3"),
        ("Philemon 3-5", "Philemon 1:3-5"),
        ("2 John 3", "2 John 1:3"),
        ("3 John 3", "3 John 1:3"),
        ("Jude 3", "Jude 1:3"),
    ],
)
def test_standard_single_chapter_book_shorthand(source, expected):
    assert str(parse_passage(source)) == expected


def test_single_chapter_set_is_replaceable_and_immutable():
    parser = PassageParser(single_chapter_books={BibleBookEnum.John})

    assert str(parser.parse("John 3")) == "John 1:3"
    assert str(parser.parse("Jude 3")) == "Jude 3"
    assert isinstance(parser.single_chapter_books, frozenset)


class _AliasParser:
    def parse(self, value, *, language=BibleLanguageEnum.AUTO):
        if value.startswith("favorite "):
            value = value.replace("favorite", "John", 1)
        from bible_io_references.references import parse_reference

        return parse_reference(value, language=language)


def test_passage_parser_reuses_duck_typed_reference_parser():
    parser = PassageParser(reference_parser=_AliasParser())

    assert str(parser.parse("favorite 3:16,18")) == "John 3:16,18"


def test_passage_parse_result_is_non_throwing_and_available_on_base_type():
    success = Passage.parse_result("John 3:16")
    failure = Passage.parse_result("John 4-3")

    assert isinstance(success, ParseSuccess)
    assert str(success.value) == "John 3:16"
    assert success.metadata.normalized_input == "John 3:16"
    assert isinstance(failure, ParseFailure)
    assert failure.error.code == "same_book_range_not_ascending"


def test_passage_metadata_aggregates_sequence_book_matches_in_source_order():
    result = Passage.parse_result("Juan 3:16; Hechos 2; Juan 4")

    assert isinstance(result, ParseSuccess)
    assert result.metadata.normalized_input == "Juan 3:16; Hechos 2; Juan 4"
    assert result.metadata.detected_language is BibleLanguageEnum.SPANISH
    assert [match.selected.book for match in result.metadata.book_matches] == [
        BibleBookEnum.John,
        BibleBookEnum.Acts,
        BibleBookEnum.John,
    ]


def test_passage_metadata_preserves_custom_aliases_and_ambiguity():
    parser = PassageParser(
        reference_parser=ReferenceParser(
            aliases_by_language={
                BibleLanguageEnum.SPANISH: {"shared": BibleBookEnum.John},
                BibleLanguageEnum.FRENCH: {"shared": BibleBookEnum.Jonah},
            },
            preferred_languages=(BibleLanguageEnum.FRENCH,),
        )
    )

    result = parser.parse_result("shared 2")

    assert isinstance(result, ParseSuccess)
    assert isinstance(result.value, ChapterPassage)
    assert result.value.book is BibleBookEnum.Jonah
    assert result.metadata.detected_language is BibleLanguageEnum.FRENCH
    assert result.metadata.has_ambiguity
    assert result.metadata.alternate_matches


def test_passage_metadata_uses_full_normalized_input_and_cross_book_matches():
    result = Passage.parse_result(
        "\uff2a\uff4f\uff48\uff4e\uff13\uff1a\uff11\uff16\uff0d\uff21\uff43\uff54\uff53\uff12\uff1a\uff11"
    )

    assert isinstance(result, ParseSuccess)
    assert result.metadata.normalized_input == "John3:16-Acts2:1"
    assert [match.selected.book for match in result.metadata.book_matches] == [
        BibleBookEnum.John,
        BibleBookEnum.Acts,
    ]


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("", "empty_reference"),
        ("John 3:16;", "pattern_mismatch"),
        ("John 3:16-", "pattern_mismatch"),
        ("John 3:16,,18", "pattern_mismatch"),
        ("John 4-3", "same_book_range_not_ascending"),
        ("John 3:18-16,20", "same_book_range_not_ascending"),
        ("John 0", "non_positive_numeric_token"),
        ("John 1000", "numeric_token_out_of_range"),
    ],
)
def test_passage_failures_are_structured(source, code):
    with pytest.raises(ParseVerseRefError) as exc_info:
        parse_passage(source)

    assert exc_info.value.code == code
    assert PassageParser().try_parse(source) is None


def test_localized_long_short_and_expanded_formatting():
    passage = parse_passage("John 3:16,18-20,4:1")

    assert format_passage(passage, BibleLanguageEnum.SPANISH) == ("Juan 3:16,18-20,4:1")
    assert (
        format_passage(
            ChapterPassage(BibleBookEnum.John, 3),
            "es",
            book_name_style="short",
        )
        == "Jn 3"
    )
    assert (
        format_passage(
            passage,
            BibleLanguageEnum.SPANISH,
            compact_ranges=False,
        )
        == "Juan 3:16,Juan 3:18-Juan 3:20,Juan 4:1"
    )


def test_localized_sequence_and_cross_book_range_format_all_books():
    passage = PassageSequence(
        (
            BookPassage(BibleBookEnum.John),
            VersePassage(
                (
                    VerseRangeRef(
                        VerseRef(BibleBookEnum.John, 3, 16),
                        VerseRef(BibleBookEnum.Acts, 1, 2),
                    ),
                )
            ),
        )
    )

    assert format_passage(passage, "Spanish") == ("Juan; Juan 3:16-Hechos 1:2")


def test_unsupported_format_language_falls_back_to_english():
    passage = BookPassage(BibleBookEnum.John)

    assert format_passage(passage, BibleLanguageEnum.GREEK) == "John"
    assert (
        format_passage(
            passage,
            BibleLanguageEnum.AUTO,
            book_name_style="short",
        )
        == "jo"
    )


def test_passage_formatting_preserves_authoritative_canonical_terms():
    assert (
        Passage.parse("مراثي إرميا 1:1", language="ar").format(
            language="ar",
            book_name_style="short",
        )
        == "مراثي 1:1"
    )
    assert (
        Passage.parse("Rut 1:1", language="de").format(
            language="de",
        )
        == "Ruth 1:1"
    )


def test_passage_dict_validation_rejects_bad_shapes_and_descending_ranges():
    with pytest.raises(ValueError):
        passage_from_dict({"type": "other"})
    with pytest.raises(TypeError):
        passage_from_dict({"type": "verses", "selections": 1})
    with pytest.raises(ValueError):
        passage_from_dict(
            {
                "type": "verses",
                "selections": [
                    {
                        "type": "range",
                        "start": {
                            "type": "verse",
                            "book": "jo",
                            "chapter": 3,
                            "verse": 18,
                        },
                        "end": {
                            "type": "verse",
                            "book": "jo",
                            "chapter": 3,
                            "verse": 16,
                        },
                    }
                ],
            }
        )


def test_spaced_number_is_a_chapter_not_part_of_a_compact_alias():
    # ``PS2`` is the USFM code for Psalm 151 and must not absorb a chapter.
    for text, expected in (
        ("Ps 2", "Psalms 2"),
        ("Ps 21", "Psalms 21"),
        ("Ps 23", "Psalms 23"),
        ("Ps23", "Psalms 23"),
        ("Ps 23:1", "Psalms 23:1"),
    ):
        assert str(parse_passage(text)) == expected
    assert str(parse_passage("Ps 2", language=BibleLanguageEnum.FRENCH)) == "Psalms 2"
    assert str(parse_passage("요 13", language=BibleLanguageEnum.KOREAN)) == "John 13"


def test_aliases_that_contain_a_number_still_resolve():
    for text, expected in (
        ("Psalm 151", "Psalm 151"),
        ("PS2", "Psalm 151"),
        ("Ps151", "Psalm 151"),
        ("PS2 3", "Psalm 151 3"),
        ("Psalm 151 1:2", "Psalm 151 1:2"),
        ("1 John 3", "1 John 3"),
        ("1John 3:16", "1 John 3:16"),
    ):
        assert str(parse_passage(text)) == expected
    assert (
        str(parse_passage("Ps 151", language=BibleLanguageEnum.FRENCH)) == "Psalm 151"
    )
    assert str(parse_passage("요1 3", language=BibleLanguageEnum.KOREAN)) == "1 John 3"
    with pytest.raises(ParseVerseRefError) as error:
        parse_passage("23")
    assert error.value.code == "unknown_book"


def test_english_aliases_and_leading_book_numbers():
    english = BibleLanguageEnum.ENGLISH
    for text, expected in (
        ("Gen 1:1", "Genesis 1:1"),
        ("Matt 5:3", "Matthew 5:3"),
        ("Rom 8:28", "Romans 8:28"),
        ("Rev. 21:1", "Revelation 21:1"),
        ("Psalm 23", "Psalms 23"),
        ("Song of Songs 2:1", "Song of Solomon 2:1"),
        ("II Cor 5:17", "2 Corinthians 5:17"),
        ("2nd Cor. 5:17", "2 Corinthians 5:17"),
        ("Second Corinthians 5:17", "2 Corinthians 5:17"),
        ("I John 1:9", "1 John 1:9"),
        ("iv macc 1:1", "4 Maccabees 1:1"),
    ):
        assert str(parse_passage(text, language=english)) == expected
        assert str(parse_passage(text)) == expected
    assert str(parse_passage("III Juan 4", language=BibleLanguageEnum.SPANISH)) == (
        "3 John 1:4"
    )
    # The French abbreviation keeps its auto-detected meaning.
    assert str(parse_passage("Sg 1:1")) == "Wisdom 1:1"
    for text in ("II Mark 1:1", "I am 3:3"):
        with pytest.raises(ParseVerseRefError) as error:
            parse_passage(text)
        assert error.value.code == "unknown_book"


def test_dotted_cross_book_range_parses_like_colon_form():
    dotted = parse_passage("John 105.23 - Jean 129.24a")
    assert dotted == parse_passage("John 105:23-Jean 129:24a")
    assert str(dotted) == "John 105:23-129:24a"
