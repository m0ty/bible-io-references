"""Current API names, their deprecated aliases, and lookup helpers."""

import time

import pytest

from bible_io_references import (
    AUTO_LANGUAGE_COLLISIONS,
    LEGACY_BOOK_ABBREVIATIONS,
    BibleBookEnum,
    BibleLanguageEnum,
    ParseBibleBookError,
    PassageParser,
    ReferenceAmbiguityPolicy,
    ReferenceExtractor,
    ReferenceParser,
)


def test_from_abbreviation_resolves_compact_codes():
    assert BibleBookEnum.from_abbreviation("jo") is BibleBookEnum.John
    assert BibleBookEnum.from_abbreviation("JO") is BibleBookEnum.John
    assert BibleBookEnum.try_from_abbreviation("jon") is BibleBookEnum.Jonah
    assert BibleBookEnum.try_from_abbreviation("jn") is BibleBookEnum.Jonah
    assert BibleBookEnum.try_from_abbreviation("John") is None
    assert BibleBookEnum.try_from_abbreviation("") is None


@pytest.mark.parametrize("code", ["", "xyz", " jo"])
def test_unknown_codes_raise_a_value_error(code):
    with pytest.raises(ParseBibleBookError) as raised:
        BibleBookEnum.from_abbreviation(code)
    assert isinstance(raised.value, ValueError)


def test_legacy_codes_are_exported_and_read_only():
    assert dict(LEGACY_BOOK_ABBREVIATIONS) == {"jn": BibleBookEnum.Jonah}
    with pytest.raises(TypeError):
        LEGACY_BOOK_ABBREVIATIONS["xx"] = BibleBookEnum.John  # type: ignore[index]
    assert BibleBookEnum.Jonah.abbreviation == "jon"


def test_deprecated_book_names_still_work():
    for book in BibleBookEnum:
        with pytest.deprecated_call():
            assert book.as_str() == book.abbreviation
        with pytest.deprecated_call():
            assert BibleBookEnum.from_str(book.abbreviation) is book
    with pytest.deprecated_call(), pytest.raises(ParseBibleBookError):
        BibleBookEnum.from_str("xyz")


def test_language_parse_and_try_parse():
    assert BibleLanguageEnum.parse("fr") is BibleLanguageEnum.FRENCH
    assert BibleLanguageEnum.parse(" French ") is BibleLanguageEnum.FRENCH
    assert BibleLanguageEnum.parse("pt-BR") is BibleLanguageEnum.PORTUGUESE
    assert BibleLanguageEnum.parse("pt_BR") is BibleLanguageEnum.PORTUGUESE
    assert BibleLanguageEnum.try_parse("fil") is BibleLanguageEnum.TAGALOG
    assert BibleLanguageEnum.try_parse("xx") is None
    assert BibleLanguageEnum.try_parse("  ") is None
    with pytest.raises(ValueError):
        BibleLanguageEnum.parse("xx")
    with pytest.raises(ValueError):
        BibleLanguageEnum.parse("")


def test_deprecated_language_from_str_matches_parse():
    for language in BibleLanguageEnum:
        for alias in language.aliases:
            with pytest.deprecated_call():
                assert BibleLanguageEnum.from_str(alias) is BibleLanguageEnum.parse(
                    alias
                )
    with pytest.deprecated_call(), pytest.raises(ValueError):
        BibleLanguageEnum.from_str("xx")


def test_deprecated_extractor_names_return_what_current_names_return():
    extractor = ReferenceExtractor()
    source = "Read John 3:16 and Rom 8:1."

    def uri_for(match):
        return f"/b/{match.start}"

    matches = extractor.extract(source)
    assert len(matches) == 2
    with pytest.deprecated_call():
        assert extractor.find_all(source) == matches
    with pytest.deprecated_call():
        assert matches[0].start_offset == matches[0].start
    with pytest.deprecated_call():
        assert matches[0].end_offset == matches[0].end
    with pytest.deprecated_call():
        assert extractor.linkify(
            source, lambda match: f"<{match.source_text}>"
        ) == extractor.replace_matches(source, lambda match: f"<{match.source_text}>")
    with pytest.deprecated_call():
        assert extractor.markdown_linkify(
            source, uri_for
        ) == extractor.linkify_markdown(source, uri_for)


def test_try_parse_book_resolves_names_and_abbreviations_on_their_own():
    parser = ReferenceParser.standard

    assert parser.try_parse_book("John") is BibleBookEnum.John
    assert parser.try_parse_book(" 1 Cor. ") is BibleBookEnum.FirstCorinthians
    assert parser.try_parse_book("II Cor") is BibleBookEnum.SecondCorinthians
    assert (
        parser.try_parse_book("Juan", language=BibleLanguageEnum.SPANISH)
        is BibleBookEnum.John
    )
    assert parser.try_parse_book("Juan", language="es") is BibleBookEnum.John
    assert parser.try_parse_book("Ps 2") is None
    assert parser.try_parse_book("John 3") is None
    assert parser.try_parse_book("") is None
    assert parser.try_parse_book("Juan", language=BibleLanguageEnum.ENGLISH) is None
    assert parser.try_parse_book("John", language=BibleLanguageEnum.FINNISH) is None
    assert parser.try_parse_book("John", language="xx") is None


def test_try_parse_book_honors_custom_aliases_and_the_ambiguity_policy():
    custom = ReferenceParser(aliases={"Fourth": BibleBookEnum.John})
    assert custom.try_parse_book("fourth") is BibleBookEnum.John

    strict = ReferenceParser(ambiguity_policy=ReferenceAmbiguityPolicy.REJECT)
    ambiguous = next(iter(AUTO_LANGUAGE_COLLISIONS))
    assert ReferenceParser.standard.try_parse_book(ambiguous) is not None
    assert strict.try_parse_book(ambiguous) is None


def test_parse_book_result_reports_failures_without_raising():
    parser = ReferenceParser.standard

    success = parser.parse_book_result("Rom")
    assert success.is_success
    assert success.value_or_none is BibleBookEnum.Romans
    assert success.metadata_or_none is not None

    failure = parser.parse_book_result("Nope")
    assert not failure.is_success
    assert failure.error_or_none is not None
    assert failure.error_or_none.code == "unknown_book"


def test_very_long_digit_heavy_input_fails_quickly():
    numbers = " ".join(["1"] * 20000)
    started = time.perf_counter()

    assert PassageParser().try_parse(numbers) is None
    assert PassageParser().try_parse(f"John {numbers}") is None
    assert PassageParser().try_parse("John " + "1" * 20000) is None
    # The unbounded book search took minutes on input of this size.
    assert time.perf_counter() - started < 10


def test_long_prose_with_many_numbers_is_searched_quickly():
    paragraph = (
        "In the beginning (Genesis 1:1) God created; later in 1999 about 250 "
        "people met at 10:30 on 5 May. See John 3:16-18 and Rom 8:28, also "
        "1 Cor 13:4-7. It cost 45.50 for 3 items, call 555-1234. "
    )
    source = "".join(f"{index}. {paragraph}" for index in range(60))
    extractor = ReferenceExtractor()
    started = time.perf_counter()

    matches = extractor.extract(source)

    assert len(matches) == 240
    assert [match.source_text for match in matches[:4]] == [
        "Genesis 1:1",
        "John 3:16-18",
        "Rom 8:28",
        "1 Cor 13:4-7",
    ]
    assert extractor.extract(" ".join(str(index) for index in range(2000))) == []
    assert len(ReferenceExtractor(include_bare_books=True).extract(source)) == 240
    # Each number used to cost thousands of parses: this took over a minute.
    assert time.perf_counter() - started < 30
