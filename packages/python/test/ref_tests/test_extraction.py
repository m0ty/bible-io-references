from urllib.parse import quote

import pytest

from bible_io_references.bible_book_enums import BibleBookEnum
from bible_io_references.language_enums import BibleLanguageEnum
from bible_io_references.extraction import (
    DEFAULT_MAX_LOOKAHEAD,
    DEFAULT_MAX_LOOKBEHIND,
    MAX_LOOKAROUND,
    MIN_LOOKAROUND,
    PassageMatch,
    ReferenceExtractor,
)
from bible_io_references.parser import ReferenceParser
from bible_io_references.passages import BookPassage, PassageParser


def _source_texts(matches):
    return [match.source_text for match in matches]


def test_finds_repeated_references_with_exact_code_point_ranges():
    source = "Read \U0001f4d6 (John 3:16), then Juan 3:16!"
    matches = ReferenceExtractor().extract(source)

    assert _source_texts(matches) == ["John 3:16", "Juan 3:16"]
    assert matches[0].start == source.index("John 3:16")
    assert matches[1].start == source.index("Juan 3:16")
    for match in matches:
        assert source[match.start : match.end] == match.source_text
        assert list(match.range) == list(range(match.start, match.end))
        assert len(match) == match.length == len(match.source_text)
        assert match.exact_source == match.source_text
        with pytest.deprecated_call():
            assert match.start_offset == match.start
        with pytest.deprecated_call():
            assert match.end_offset == match.end
        assert match.metadata is not None
        assert match.metadata.normalized_input == match.source_text
        assert match.metadata.book_matches


def test_prefers_complete_lists_and_sequences_over_fragments():
    source = "Study John 3:16,18-20; Acts 2:1-4 today."

    matches = ReferenceExtractor().extract(source)

    assert len(matches) == 1
    assert matches[0].source_text == "John 3:16,18-20; Acts 2:1-4"
    assert str(matches[0].passage) == matches[0].source_text


def test_extracts_chapters_and_multilingual_references():
    source = "Compare John 3 with Juan 3:16."

    with pytest.deprecated_call():
        found = ReferenceExtractor().find_all(source)
    assert _source_texts(found) == [
        "John 3",
        "Juan 3:16",
    ]


def test_supports_cjk_references_adjacent_to_prose():
    reference = "\u7ea6\u7ff0\u798f\u97f33:16"
    source = f"\u8bf7\u8bfb{reference}\u8c22\u8c22"

    matches = ReferenceExtractor().extract(source)

    assert _source_texts(matches) == [reference]
    assert matches[0].start == source.index(reference)
    assert matches[0].end == matches[0].start + len(reference)


@pytest.mark.parametrize(
    "source",
    [
        "At 12:30, please mark 3:16 on the form; the job 2:4 is queued.",
        "This is 3:16, so 2:4 am 5:6.",
        "prefixJohn 3:16 suffix",
        "Read John 3:16\u00e9clair",
        "Read John 3:16-17more",
    ],
)
def test_suppresses_common_words_and_unsafe_word_boundaries(source):
    assert ReferenceExtractor().extract(source) == []


def test_keeps_capitalized_mark_and_job_references():
    source = "Read Mark 3:16 and Job 2:4."

    assert _source_texts(ReferenceExtractor().extract(source)) == [
        "Mark 3:16",
        "Job 2:4",
    ]


def test_explicit_language_allows_intentional_short_lowercase_aliases():
    assert _source_texts(
        ReferenceExtractor().extract("Read jn 3:16", language="es")
    ) == ["jn 3:16"]


def test_bare_books_are_opt_in():
    source = "Read Mark and Job."

    assert ReferenceExtractor().extract(source) == []
    assert _source_texts(
        ReferenceExtractor(include_bare_books=True).extract(source)
    ) == ["Mark", "Job"]


def test_bare_book_search_suppresses_auto_language_common_words():
    source = "At noon it is so. Read John."

    assert _source_texts(
        ReferenceExtractor(include_bare_books=True).extract(source)
    ) == ["John"]


def test_custom_passage_parser_aliases_are_used():
    reference_parser = ReferenceParser(aliases={"favorite": BibleBookEnum.John})
    extractor = ReferenceExtractor(PassageParser(reference_parser=reference_parser))

    matches = extractor.extract("Read favorite 3:16.")

    assert _source_texts(matches) == ["favorite 3:16"]
    assert str(matches[0].passage) == "John 3:16"
    assert matches[0].metadata is not None
    assert matches[0].metadata.book_matches[0].selected.is_custom


def test_sequence_match_retains_ordered_book_detection_metadata():
    match = ReferenceExtractor().extract("Study Juan 3:16; Hechos 2; Juan 4 today.")[0]

    assert match.metadata is not None
    assert match.metadata.normalized_input == "Juan 3:16; Hechos 2; Juan 4"
    assert [item.selected.book for item in match.metadata.book_matches] == [
        BibleBookEnum.John,
        BibleBookEnum.Acts,
        BibleBookEnum.John,
    ]
    assert match.metadata.detected_language is not None
    assert match.metadata.detected_language.code == "es"


class _RecordingPassageParser(PassageParser):
    def __init__(self):
        super().__init__()
        self.result_inputs = []

    def parse_result(self, value, language=BibleLanguageEnum.AUTO):
        self.result_inputs.append(value)
        return super().parse_result(value, language=language)


def test_original_source_retry_supplies_match_metadata():
    parser = _RecordingPassageParser()
    reference = "Jo\u200fhn \u0663:\u0661\u0666"

    match = ReferenceExtractor(parser).extract(f"Read {reference} today.")[0]

    assert "John 3:16" in parser.result_inputs
    assert reference in parser.result_inputs
    assert match.metadata is not None
    assert match.metadata.normalized_input == "John 3:16"
    assert match.metadata.book_matches[0].input == "John"


@pytest.mark.parametrize("include_bare_books", [False, True])
def test_numeric_heavy_prose_does_not_expand_parser_work_quadratically(
    include_bare_books,
):
    parser = _RecordingPassageParser()
    source = " ".join(f"word {number}:99 noise" for number in range(100))

    assert (
        ReferenceExtractor(
            parser,
            include_bare_books=include_bare_books,
        ).extract(source)
        == []
    )

    # Repeated prose prefixes are checked once and cached.  This structural
    # bound is more stable than a wall-clock assertion while guarding the
    # Cartesian candidate scan that previously made this input take seconds.
    assert len(parser.result_inputs) <= 12


def test_surrounding_bidi_controls_stay_outside_the_match():
    reference = "John \u0663:\u0661\u0666"
    source = f"Before \u200f{reference}\u200f after"

    match = ReferenceExtractor().extract(source)[0]

    assert match.source_text == reference
    assert source[match.start : match.end] == reference


def test_directional_controls_inside_a_match_are_retained():
    reference = "Jo\u200fhn \u0663:\u0661\u0666"
    source = f"Read {reference} today."

    match = ReferenceExtractor().extract(source)[0]

    assert match.source_text == reference
    assert match.start == source.index(reference)
    assert match.end == match.start + len(reference)


@pytest.mark.parametrize(
    ("keyword", "value", "error_type"),
    [
        ("max_lookbehind", MIN_LOOKAROUND - 1, ValueError),
        ("max_lookbehind", MAX_LOOKAROUND + 1, ValueError),
        ("max_lookahead", MIN_LOOKAROUND - 1, ValueError),
        ("max_lookahead", MAX_LOOKAROUND + 1, ValueError),
        ("max_lookbehind", True, TypeError),
        ("max_lookahead", 1.5, TypeError),
    ],
)
def test_validates_lookaround_configuration(keyword, value, error_type):
    with pytest.raises(error_type):
        ReferenceExtractor(**{keyword: value})


def test_accepts_window_limits_and_exposes_defaults():
    default = ReferenceExtractor()
    limited = ReferenceExtractor(
        max_lookbehind=MIN_LOOKAROUND,
        max_lookahead=MAX_LOOKAROUND,
    )

    assert default.max_lookbehind == DEFAULT_MAX_LOOKBEHIND
    assert default.max_lookahead == DEFAULT_MAX_LOOKAHEAD
    assert limited.max_lookbehind == MIN_LOOKAROUND
    assert limited.max_lookahead == MAX_LOOKAROUND


def test_replacement_is_one_pass_and_preserves_unmatched_text():
    source = "Read John 3:16 once."
    calls = 0

    def replacement(_match):
        nonlocal calls
        calls += 1
        return "Acts 1:1 and Mark 2:2"

    result = ReferenceExtractor().replace_matches(source, replacement)

    assert calls == 1
    assert result == "Read Acts 1:1 and Mark 2:2 once."


def test_linkify_is_a_deprecated_alias_for_one_pass_replacement():
    with pytest.deprecated_call():
        result = ReferenceExtractor().linkify(
            "Read John 3:16.",
            lambda match: f"<{match.source_text}>",
        )

    assert result == "Read <John 3:16>."


def test_markdown_linkification_escapes_labels_and_destinations():
    uri_calls = 0

    def uri_builder(_match):
        nonlocal uri_calls
        uri_calls += 1
        return "https://example.test/(passage)?q=John+3"

    result = ReferenceExtractor().linkify_markdown(
        "Read John 3:16.",
        uri_builder=uri_builder,
        label_builder=lambda _match: "[John] \\",
    )

    assert uri_calls == 1
    assert result == (
        r"Read [\[John\] \\](https://example.test/%28passage%29?q=John+3)."
    )


def test_markdown_linkification_defaults_to_exact_source_label():
    with pytest.deprecated_call():
        result = ReferenceExtractor().markdown_linkify(
            "Read Jn 3:16",
            lambda match: f"/passage?q={quote(str(match.passage))}",
            language="es",
        )

    assert result == "Read [Jn 3:16](/passage?q=John%203%3A16)"


def test_markdown_linkification_escapes_whitespace_controls_and_backslashes():
    result = ReferenceExtractor().linkify_markdown(
        "Read John 3:16.",
        lambda _match: "/passage?q=John.3.16 Acts.2.1\n\\raw",
    )

    assert result == ("Read [John 3:16](/passage?q=John.3.16%20Acts.2.1%0A%5Craw).")


def test_empty_and_non_string_inputs():
    assert ReferenceExtractor().extract("") == []
    with pytest.raises(TypeError):
        ReferenceExtractor().extract(None)  # type: ignore[arg-type]


def test_passage_match_validates_its_span():
    with pytest.raises(ValueError):
        PassageMatch(BookPassage(BibleBookEnum.John), 2, 1, "")
    with pytest.raises(ValueError):
        PassageMatch(BookPassage(BibleBookEnum.John), 0, 3, "John")


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # A lowercase common word is not the end book of a cross-book range,
        # and the start is not cut short in front of it either.
        ("Gen 56.9 - is.1.3 then", []),
        ("Mt 67.15 - mark.5.3 chapter", []),
        ("Psalm 104:2 - am.1.1 Song of Songs 57.6", ["Song of Songs 57.6"]),
        # A dotted cross-book range end is part of the passage.
        ("also John 105.23 - Jean 129.24a for", ["John 105.23 - Jean 129.24a"]),
        ("Zephaniah 1:1 - Amos.1.1", ["Amos.1.1"]),
    ],
)
def test_cross_book_range_edges_match_the_dart_package(source, expected):
    assert _source_texts(ReferenceExtractor().extract(source)) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Zephaniah:1 Kings 1:1", ["Zephaniah", "1 Kings 1:1"]),
        ("Isaiah - 1Pet.1.1", ["Isaiah", "1Pet.1.1"]),
    ],
)
def test_bare_books_before_punctuation_match_the_dart_package(source, expected):
    extractor = ReferenceExtractor(include_bare_books=True)
    assert _source_texts(extractor.extract(source)) == expected
