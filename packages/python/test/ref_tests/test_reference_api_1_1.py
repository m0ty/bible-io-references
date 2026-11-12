from __future__ import annotations

import pytest

import bible_io_references as public_api
from bible_io_references import (
    AUTO_LANGUAGE_COLLISIONS,
    BibleBookEnum,
    BibleLanguageEnum,
    ParseFailure,
    ParseSuccess,
    ParseVerseRefError,
    ReferenceAmbiguityPolicy,
    ReferenceFormatter,
    ReferenceParseErrorCode,
    ReferenceParser,
    VerseRangeRef,
    VerseRef,
    parse_reference_result,
    reference_from_dict,
    supported_parsing_languages,
    try_parse_reference,
)


def test_public_package_uses_one_class_and_enum_identity() -> None:
    parsed = public_api.parse_reference("John 3:16")

    assert type(parsed) is public_api.VerseRef
    assert parsed.book is public_api.BibleBookEnum.John
    assert len(public_api.__all__) == len(set(public_api.__all__))


@pytest.mark.parametrize(
    ("chapter", "verse"),
    [(0, 1), (1000, 1), (1, 0), (1, 1000), (-1, 1)],
)
def test_direct_verse_construction_checks_broad_bounds(
    chapter: int, verse: int
) -> None:
    with pytest.raises(ValueError):
        VerseRef(BibleBookEnum.John, chapter, verse)


def test_reference_values_are_ordered_and_checked_across_books() -> None:
    john = VerseRef(BibleBookEnum.John, 21, 25)
    acts = VerseRef(BibleBookEnum.Acts, 1, 1)

    assert john < acts
    assert VerseRangeRef(john, acts).end is acts
    with pytest.raises(ValueError):
        VerseRangeRef(acts, john)
    with pytest.raises(ValueError):
        VerseRangeRef(john, john)


def test_cross_book_end_requires_an_explicit_chapter_and_ascends() -> None:
    with pytest.raises(ParseVerseRefError) as missing:
        VerseRangeRef.parse("John 3:16-Acts 2")
    assert missing.value.error_code is ReferenceParseErrorCode.PATTERN_MISMATCH

    with pytest.raises(ParseVerseRefError) as descending:
        VerseRangeRef.parse("Acts 1:1-John 21:25")
    assert (
        descending.value.error_code
        is ReferenceParseErrorCode.CROSS_BOOK_RANGE_NOT_ASCENDING
    )


@pytest.mark.parametrize(
    "source",
    [
        "\u200fJohn \u0663\uff1a\u0661\u0666",
        "\uff2a\uff4f\uff48\uff4e\uff13\uff1a\uff11\uff16",
        "John\u0663\u2236\u0661\u0666",
    ],
)
def test_modern_parser_normalizes_unicode_syntax(source: str) -> None:
    assert VerseRef.parse(source) == VerseRef(BibleBookEnum.John, 3, 16)


def test_modern_parser_accepts_book_coordinate_adjacency() -> None:
    assert str(VerseRef.parse("John3:16")) == "John 3:16"
    assert str(VerseRangeRef.parse("1John1:1-2John1:2")) == ("1 John 1:1-2 John 1:2")


def test_try_parse_and_typed_result_apis_preserve_strict_shapes() -> None:
    success = parse_reference_result("Juan 3:16")
    failure = VerseRef.parse_result("not a reference")

    assert isinstance(success, ParseSuccess)
    assert success.is_success
    assert success.value_or_none == VerseRef(BibleBookEnum.John, 3, 16)
    assert success.metadata_or_none.detected_language is BibleLanguageEnum.SPANISH
    assert isinstance(failure, ParseFailure)
    assert not failure.is_success
    assert failure.error_or_none.code in {"pattern_mismatch", "unknown_book"}
    assert try_parse_reference("not a reference") is None
    assert VerseRef.try_parse("John 3:16-17") is None
    assert VerseRangeRef.try_parse("John 3:16") is None


def test_configurable_parser_aliases_priority_ambiguity_and_metadata() -> None:
    parser = ReferenceParser(
        aliases={"favorite": BibleBookEnum.John},
        preferred_languages=[BibleLanguageEnum.SPANISH],
    )

    custom = parser.parse_detailed("favorite 3:16")
    preferred = parser.parse_detailed("jn 1:1")

    assert custom.value == VerseRef(BibleBookEnum.John, 3, 16)
    assert custom.metadata.book_matches[0].selected.is_custom
    assert custom.metadata.detected_language is None
    assert preferred.value.book is BibleBookEnum.John
    assert preferred.metadata.has_ambiguity
    assert preferred.metadata.detected_language is BibleLanguageEnum.SPANISH

    rejecting = ReferenceParser(ambiguity_policy=ReferenceAmbiguityPolicy.REJECT)
    with pytest.raises(ParseVerseRefError) as error:
        rejecting.parse("jn 1:1")
    assert error.value.error_code is ReferenceParseErrorCode.AMBIGUOUS_BOOK


def test_language_specific_custom_alias_enables_reserved_language() -> None:
    parser = ReferenceParser(
        aliases_by_language={BibleLanguageEnum.GREEK: {"agapito": BibleBookEnum.John}}
    )

    parsed = parser.parse_detailed("agapito 3:16", language="el")

    assert parsed.value.book is BibleBookEnum.John
    assert parsed.metadata.detected_language is BibleLanguageEnum.GREEK


def test_language_registry_and_locale_identifiers_are_explicit() -> None:
    assert len(tuple(BibleLanguageEnum)) == 19
    assert len(supported_parsing_languages) == 14
    assert BibleLanguageEnum.SPANISH.is_parsing_supported
    assert not BibleLanguageEnum.GREEK.is_parsing_supported
    assert BibleLanguageEnum.from_str("pt_BR") is BibleLanguageEnum.PORTUGUESE
    assert BibleLanguageEnum.from_str("spa-rva-1602") is BibleLanguageEnum.SPANISH
    with pytest.raises(ValueError):
        BibleLanguageEnum.from_str("Spanish-not-a-locale")


def test_nonthrowing_apis_capture_malformed_language_strings() -> None:
    reference_result = VerseRef.parse_result("John 3:16", language="xx-invalid")
    passage_result = public_api.Passage.parse_result(
        "John 3",
        language="xx-invalid",
    )

    assert reference_result.error_or_none.error_code is (
        ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE
    )
    assert passage_result.error_or_none.error_code is (
        ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE
    )
    assert public_api.Passage.try_parse("John 3", language="xx-invalid") is None


def test_auto_collision_contract_matches_sibling_packages() -> None:
    assert tuple(AUTO_LANGUAGE_COLLISIONS) == ("jc", "jn", "jud", "so")
    assert set(AUTO_LANGUAGE_COLLISIONS["jn"]) == {
        BibleBookEnum.Jonah,
        BibleBookEnum.John,
    }
    with pytest.raises(TypeError):
        AUTO_LANGUAGE_COLLISIONS["new"] = (BibleBookEnum.John,)  # type: ignore[index]


def test_reference_dict_round_trip_revalidates_invariants() -> None:
    reference = VerseRangeRef.parse("John 3:16-4:1")

    assert reference_from_dict(reference.to_dict()) == reference
    with pytest.raises(ValueError):
        reference_from_dict(
            {
                "type": "verse",
                "book": "jo",
                "chapter": 0,
                "verse": 16,
            }
        )


def test_checked_copies_and_localized_formatter() -> None:
    verse = VerseRef.parse("John 3:16")
    next_verse = verse.copy_with(verse=17)

    assert next_verse == VerseRef(BibleBookEnum.John, 3, 17)
    with pytest.raises(ValueError):
        verse.copy_with(chapter=0)

    formatter = ReferenceFormatter.for_language("es").with_book_name_style("short")
    assert formatter.format_reference(verse) == "Jn 3:16"
    assert (
        ReferenceFormatter.for_language("es").format_reference(
            VerseRangeRef.parse("John 3:16-18")
        )
        == "Juan 3:16-18"
    )


@pytest.mark.parametrize(
    ("language", "style", "book", "expected"),
    [
        ("ar", "short", BibleBookEnum.Lamentations, "مراثي"),
        ("ar", "short", BibleBookEnum.Joel, "يوئيل"),
        ("ar", "short", BibleBookEnum.Mark, "مرقس"),
        ("ar", "short", BibleBookEnum.John, "يوحنا"),
        ("de", "long", BibleBookEnum.Ruth, "Ruth"),
        ("de", "long", BibleBookEnum.Esther, "Esther"),
        ("de", "long", BibleBookEnum.Tobit, "Tobias"),
        ("de", "long", BibleBookEnum.Judith, "Judith"),
        ("de", "long", BibleBookEnum.Sirach, "Jesus Sirach"),
    ],
)
def test_formatter_preserves_authoritative_canonical_terms_with_extra_aliases(
    language: str,
    style: str,
    book: BibleBookEnum,
    expected: str,
) -> None:
    formatter = ReferenceFormatter.for_language(language).with_book_name_style(style)

    assert formatter.format_book_name(book) == expected


def test_error_diagnostics_keep_legacy_and_typed_forms() -> None:
    with pytest.raises(ParseVerseRefError) as caught:
        VerseRef.parse("Unknown 3:16")

    error = caught.value
    assert error.code == "unknown_book"
    assert error.error_code is ReferenceParseErrorCode.UNKNOWN_BOOK
    assert error.to_dict() == {"code": "unknown_book", "details": error.details}
