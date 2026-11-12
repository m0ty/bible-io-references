from dataclasses import FrozenInstanceError

import pytest

from bible_io_references.normalization import (
    NormalizedInput,
    SourceSpan,
    collapse_whitespace,
    normalize_for_parsing,
    normalize_reference_input,
    normalize_reference_input_detailed,
)


def test_keeps_ascii_case_and_whitespace_runs() -> None:
    value = "JoHn  3:16-18, 20; Acts\t2:1"

    assert normalize_reference_input(value) == value


def test_normalizes_fullwidth_ascii_and_both_arabic_digit_sets() -> None:
    assert (
        normalize_reference_input(
            "\uff2a\uff4f\uff48\uff4e\u3000\uff13\uff1a\uff11\uff16"
            "\uff0d\uff11\uff18\uff1b\uff21\uff43\uff54\uff53\u3000"
            "\uff12\uff1a\uff11"
        )
        == "John 3:16-18;Acts 2:1"
    )
    assert (
        normalize_reference_input(
            "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
        )
        == "0123456789"
    )
    assert (
        normalize_reference_input(
            "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"
        )
        == "0123456789"
    )


@pytest.mark.parametrize(
    ("variants", "expected"),
    [
        (",\uff0c\u060c\u3001\ufe10\ufe11\ufe50\ufe51\uff64", ","),
        (";\uff1b\u061b\ufe14\ufe54", ";"),
        (":\uff1a\u2236\ufe13\ufe55", ":"),
        (".\uff0e\u066b\u06d4\u2024\u3002\ufe52\uff61", "."),
        (
            "-\uff0d\u05be\u2010\u2011\u2012\u2013\u2014\u2015"
            "\u2212\u2e3a\u2e3b\ufe58\ufe63",
            "-",
        ),
    ],
)
def test_normalizes_reference_punctuation_variants(
    variants: str,
    expected: str,
) -> None:
    for variant in variants:
        assert normalize_reference_input(f"16{variant}18") == f"16{expected}18"


def test_normalizes_unicode_spaces_without_collapsing_runs() -> None:
    variants = (
        "\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
        "\u2007\u2008\u2009\u200a\u202f\u205f\u3000"
    )

    for variant in variants:
        assert normalize_reference_input(f"John{variant}3") == "John 3"
    assert normalize_reference_input("John\u00a0\u30003") == "John  3"


def test_removes_directional_controls() -> None:
    controls = (
        "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
        "\u2066\u2067\u2068\u2069\u206a\u206b\u206c\u206d\u206e\u206f"
    )

    for control in controls:
        assert normalize_reference_input(f"{control}John{control}") == "John"


def test_removes_invisible_controls_variation_selectors_and_marks() -> None:
    assert (
        normalize_reference_input(
            "\ufeffJo\u00ad\u200bhn\u2060 3\u223616\u05be18\ufe0f\U000e0100"
        )
        == "John 3:16-18"
    )
    assert normalize_reference_input("Ge\u0301ne\u0302sis JOHN") == "Genesis JOHN"
    assert (
        normalize_reference_input(
            "\u05d1\u05b0\u05bc\u05e8\u05b5\u05d0\u05e9\u05b4\u05c1\u05d9\u05ea"
        )
        == "\u05d1\u05e8\u05d0\u05e9\u05d9\u05ea"
    )
    assert (
        normalize_reference_input(
            "\u064a\u064f\u0648\u062d\u064e\u0646\u064e\u0651\u0627"
        )
        == "\u064a\u0648\u062d\u0646\u0627"
    )


def test_detailed_normalization_maps_transformed_and_removed_code_points() -> None:
    value = "\u200fJo\u0301hn\u200e \u0663\uff1a\u0661\u0666"

    result = normalize_reference_input_detailed(value)

    assert result.normalized_text == "John 3:16"
    assert result.original_text == value
    assert result.changed
    assert len(result) == 9
    assert result.normalized_length == 9
    assert len(result.source_spans) == 9
    assert result.map_normalized_span(0, 4) == SourceSpan(0, 7)
    assert result.original_text_for(0, 4) == "\u200fJo\u0301hn\u200e"
    assert result.map_normalized_span(1, 2) == SourceSpan(2, 4)
    assert result.original_text_for(1, 2) == "o\u0301"
    assert result.map_normalized_span(5, 9) == SourceSpan(8, 12)
    assert result.original_text_for(5, 9) == "\u0663\uff1a\u0661\u0666"
    assert result.map_normalized_span(0, len(result)) == SourceSpan(0, 12)


def test_detailed_mapping_uses_python_code_point_offsets_for_emoji() -> None:
    result = normalize_reference_input_detailed("A\U0001f600\u200fB")

    assert result.normalized_text == "A\U0001f600B"
    assert len(result) == 3
    assert len(result.source_spans) == 3
    assert result.map_normalized_span(1, 2) == SourceSpan(1, 3)
    assert result.original_text_for(1, 2) == "\U0001f600\u200f"
    assert result.map_normalized_span(0, 3) == SourceSpan(0, 4)


def test_detailed_mapping_handles_empty_ranges_and_removed_input() -> None:
    result = normalize_reference_input_detailed("A\u200fB")

    assert result.map_normalized_span(0, 0) == SourceSpan(0, 0)
    assert result.map_normalized_span(1, 1) == SourceSpan(2, 2)
    assert result.map_normalized_span(2, 2) == SourceSpan(3, 3)

    removed = "\u200f\u0301\u200e"
    removed_result = normalize_reference_input_detailed(removed)
    assert removed_result.is_empty
    assert removed_result.map_normalized_span(0, 0) == SourceSpan(0, 3)
    assert removed_result.original_text_for(0, 0) == removed


def test_detailed_mapping_is_immutable_and_validates_ranges() -> None:
    result = normalize_reference_input_detailed("John")

    assert isinstance(result.source_spans, tuple)
    with pytest.raises(FrozenInstanceError):
        result.normalized_text = "Acts"  # type: ignore[misc]
    with pytest.raises(IndexError):
        result.map_normalized_span(-1, 1)
    with pytest.raises(IndexError):
        result.map_normalized_span(0, 5)
    with pytest.raises(ValueError, match="less than start"):
        result.map_normalized_span(3, 2)


def test_whitespace_helpers_prepare_parser_input() -> None:
    assert collapse_whitespace(" \tJohn\n  3:16\u3000") == "John 3:16"
    assert (
        normalize_for_parsing(
            "\u200f\uff2a\uff4f\uff48\uff4e\u3000\u0663\uff1a\u0661\u0666  "
        )
        == "John 3:16"
    )


def test_source_span_is_an_immutable_validated_value() -> None:
    span = SourceSpan(1, 2)

    assert len(span) == 1
    assert span.length == 1
    assert not span.is_empty
    assert span.text_from("A\U0001f600B") == "\U0001f600"
    assert str(span) == "1..2"
    assert span == SourceSpan(1, 2)
    with pytest.raises(FrozenInstanceError):
        span.start = 0  # type: ignore[misc]
    with pytest.raises(ValueError, match="negative"):
        SourceSpan(-1, 0)
    with pytest.raises(ValueError, match="precede"):
        SourceSpan(2, 1)


def test_normalized_input_validates_mapping_shape() -> None:
    with pytest.raises(ValueError, match="one span"):
        NormalizedInput("John", "John", ())
