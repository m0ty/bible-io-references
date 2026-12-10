"""Unicode normalization tailored to Bible-reference input.

This module deliberately performs syntax-oriented normalization rather than
general-purpose Unicode normalization or case folding.  Letter case and
whitespace runs are preserved by :func:`normalize_reference_input`.

All offsets in this module are native Python string offsets: half-open indices
counting Unicode code points, not UTF-8 bytes or UTF-16 code units.  In
particular, a non-BMP character such as an emoji occupies one offset.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

__all__ = [
    "NormalizedInput",
    "SourceSpan",
    "collapse_whitespace",
    "normalize_for_parsing",
    "normalize_reference_input",
    "normalize_reference_input_detailed",
]


_COMMA_CODE_POINTS = frozenset(
    {
        0x060C,  # Arabic comma
        0x3001,  # Ideographic comma
        0xFE10,  # Presentation form for vertical comma
        0xFE11,  # Presentation form for vertical ideographic comma
        0xFE50,  # Small comma
        0xFE51,  # Small ideographic comma
        0xFF64,  # Halfwidth ideographic comma
    }
)
_SEMICOLON_CODE_POINTS = frozenset({0x061B, 0xFE14, 0xFE54})
_COLON_CODE_POINTS = frozenset({0x2236, 0xFE13, 0xFE55})
_DOT_CODE_POINTS = frozenset({0x066B, 0x06D4, 0x2024, 0x3002, 0xFE52, 0xFF61})
_DASH_CODE_POINTS = frozenset(
    {
        0x05BE,  # Hebrew maqaf
        0x2212,  # Minus sign
        0x2E3A,  # Two-em dash
        0x2E3B,  # Three-em dash
        0xFE58,  # Small em dash
        0xFE63,  # Small hyphen-minus
    }
)
_SPACE_CODE_POINTS = frozenset({0x00A0, 0x1680, 0x202F, 0x205F, 0x3000})
_BIDI_CONTROL_CODE_POINTS = frozenset({0x061C, 0x200E, 0x200F})
_INVISIBLE_FORMAT_CODE_POINTS = frozenset({0x00AD, 0x180E, 0x2060, 0xFEFF})


def _require_string(value: object, parameter: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{parameter} must be a string")
    return value


def _is_inclusive(value: int, start: int, end: int) -> bool:
    return start <= value <= end


def _is_bidi_control(value: int) -> bool:
    return (
        value in _BIDI_CONTROL_CODE_POINTS
        or _is_inclusive(value, 0x202A, 0x202E)
        or _is_inclusive(value, 0x2066, 0x206F)
    )


def _is_invisible_format(value: int) -> bool:
    return value in _INVISIBLE_FORMAT_CODE_POINTS or _is_inclusive(
        value, 0x200B, 0x200D
    )


def _is_variation_selector(value: int) -> bool:
    return _is_inclusive(value, 0xFE00, 0xFE0F) or _is_inclusive(
        value, 0xE0100, 0xE01EF
    )


def _is_combining_diacritic(value: int) -> bool:
    return (
        _is_inclusive(value, 0x0300, 0x036F)
        or _is_inclusive(value, 0x1DC0, 0x1DFF)
        or _is_inclusive(value, 0x20D0, 0x20FF)
        or _is_inclusive(value, 0xFE20, 0xFE2F)
    )


def _is_hebrew_mark(value: int) -> bool:
    return (
        _is_inclusive(value, 0x0591, 0x05BD)
        or value == 0x05BF
        or _is_inclusive(value, 0x05C1, 0x05C2)
        or _is_inclusive(value, 0x05C4, 0x05C5)
        or value == 0x05C7
    )


def _is_arabic_mark(value: int) -> bool:
    return (
        _is_inclusive(value, 0x0610, 0x061A)
        or _is_inclusive(value, 0x064B, 0x065F)
        or value == 0x0670
        or _is_inclusive(value, 0x06D6, 0x06DC)
        or _is_inclusive(value, 0x06DF, 0x06E4)
        or _is_inclusive(value, 0x06E7, 0x06E8)
        or _is_inclusive(value, 0x06EA, 0x06ED)
        or _is_inclusive(value, 0x08D3, 0x08E1)
        or _is_inclusive(value, 0x08E3, 0x08FF)
    )


def _is_removed_code_point(value: int) -> bool:
    """Return whether ``value`` is ignored in reference syntax."""
    return (
        _is_bidi_control(value)
        or _is_invisible_format(value)
        or _is_variation_selector(value)
        or _is_combining_diacritic(value)
        or _is_hebrew_mark(value)
        or _is_arabic_mark(value)
    )


def _normalize_character(character: str) -> str:
    value = ord(character)

    # Fullwidth ASCII forms.
    if _is_inclusive(value, 0xFF01, 0xFF5E):
        return chr(value - 0xFEE0)

    # Arabic-Indic and Eastern Arabic/Persian digits.
    if _is_inclusive(value, 0x0660, 0x0669):
        return chr(ord("0") + value - 0x0660)
    if _is_inclusive(value, 0x06F0, 0x06F9):
        return chr(ord("0") + value - 0x06F0)

    if value in _COMMA_CODE_POINTS:
        return ","
    if value in _SEMICOLON_CODE_POINTS:
        return ";"
    if value in _COLON_CODE_POINTS:
        return ":"
    if value in _DOT_CODE_POINTS:
        return "."
    if value in _DASH_CODE_POINTS or _is_inclusive(value, 0x2010, 0x2015):
        return "-"
    if value in _SPACE_CODE_POINTS or _is_inclusive(value, 0x2000, 0x200A):
        return " "
    return character


def normalize_reference_input(value: str) -> str:
    """Normalize compatibility characters commonly used in references.

    This preserves letter case, leading/trailing whitespace, and repeated
    whitespace.  Directional controls, invisible formatting characters,
    variation selectors, combining diacritics, Hebrew marks, and Arabic marks
    are removed.
    """
    value = _require_string(value, "value")
    # ASCII is never removed or replaced, so most input is returned as is.
    if value.isascii():
        return value
    return "".join(map(_mapped_character, value))


# Non-ASCII characters seen so far and their normalized replacement, which is
# the empty string for a removed character. Inputs reuse few distinct
# characters, so this stays small while saving the range checks per call.
_MAPPED_CHARACTERS: dict[str, str] = {}


def _mapped_character(character: str) -> str:
    if character < "\x80":
        return character
    mapped = _MAPPED_CHARACTERS.get(character)
    if mapped is None:
        mapped = (
            ""
            if _is_removed_code_point(ord(character))
            else _normalize_character(character)
        )
        if len(_MAPPED_CHARACTERS) < 4096:
            _MAPPED_CHARACTERS[character] = mapped
    return mapped


# Unicode White_Space, the same set in every BibleIO References package.
# ``str.split`` would also treat U+001C-U+001F as whitespace.
_WHITESPACE_RUN = re.compile(
    "[\t-\r \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+"
)
# The information separators are whitespace to ``str`` and ``re`` but not to
# reference syntax, so parsers see a control character that neither treats as
# whitespace in their place.
_SEPARATORS_AS_CONTROL = {0x1C: 0x1A, 0x1D: 0x1A, 0x1E: 0x1A, 0x1F: 0x1A}


def collapse_whitespace(value: str) -> str:
    """Trim ``value`` and replace each Unicode whitespace run with one space."""
    value = _require_string(value, "value")
    return _WHITESPACE_RUN.sub(" ", value).strip(" ")


def normalize_for_parsing(value: str) -> str:
    """Apply reference normalization, then trim and collapse whitespace."""
    return collapse_whitespace(normalize_reference_input(value))


def _parser_text(value: str) -> str:
    """Return :func:`normalize_for_parsing` output safe for ``str`` and ``re``."""
    return normalize_for_parsing(value).translate(_SEPARATORS_AS_CONTROL)


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """A validated half-open span measured in Python Unicode code points."""

    start: int
    end: int

    def __post_init__(self) -> None:
        if not isinstance(self.start, int) or isinstance(self.start, bool):
            raise TypeError("span start must be an integer")
        if not isinstance(self.end, int) or isinstance(self.end, bool):
            raise TypeError("span end must be an integer")
        if self.start < 0:
            raise ValueError("span start must not be negative")
        if self.end < self.start:
            raise ValueError("span end must not precede its start")

    def __len__(self) -> int:
        """Return the number of code points covered by this span."""
        return self.end - self.start

    @property
    def length(self) -> int:
        """Return the number of code points covered by this span."""
        return len(self)

    @property
    def is_empty(self) -> bool:
        """Return whether this span contains no code points."""
        return self.start == self.end

    def text_from(self, text: str) -> str:
        """Extract this span from ``text`` using Python string offsets."""
        text = _require_string(text, "text")
        if self.end > len(text):
            raise IndexError("span lies outside text")
        return text[self.start : self.end]

    def __str__(self) -> str:
        return f"{self.start}..{self.end}"


@dataclass(frozen=True, slots=True)
class NormalizedInput:
    """Normalized text together with source spans into the original text.

    ``source_spans`` contains one span per code point in ``normalized_text``.
    Removed marks attach to the preceding output code point, or to the first
    output code point when they occur at the beginning of the input.
    """

    original_text: str
    normalized_text: str
    source_spans: tuple[SourceSpan, ...]

    def __post_init__(self) -> None:
        _require_string(self.original_text, "original_text")
        _require_string(self.normalized_text, "normalized_text")

        spans = tuple(self.source_spans)
        object.__setattr__(self, "source_spans", spans)
        if len(spans) != len(self.normalized_text):
            raise ValueError(
                "source_spans must contain one span per normalized code point"
            )

        original_length = len(self.original_text)
        for span in spans:
            if not isinstance(span, SourceSpan):
                raise TypeError("source_spans must contain SourceSpan values")
            if span.end > original_length:
                raise ValueError("source span lies outside original_text")

    @property
    def changed(self) -> bool:
        """Return whether normalization changed the input text."""
        return self.normalized_text != self.original_text

    def __len__(self) -> int:
        """Return the normalized length in Python Unicode code points."""
        return len(self.normalized_text)

    @property
    def normalized_length(self) -> int:
        """Return the normalized length in Python Unicode code points."""
        return len(self)

    @property
    def is_empty(self) -> bool:
        """Return whether the normalized text is empty."""
        return not self.normalized_text

    def map_normalized_span(self, start: int, end: int) -> SourceSpan:
        """Map normalized ``[start, end)`` offsets to the original input.

        Empty ranges map to a deterministic boundary.  If normalization
        removed the entire input, its only empty normalized range maps to the
        complete original source extent.

        Raises:
            TypeError: If either offset is not an integer.
            IndexError: If either offset is outside the normalized text.
            ValueError: If ``end`` precedes ``start``.
        """
        if not isinstance(start, int) or isinstance(start, bool):
            raise TypeError("start must be an integer")
        if not isinstance(end, int) or isinstance(end, bool):
            raise TypeError("end must be an integer")

        normalized_length = len(self)
        if not 0 <= start <= normalized_length:
            raise IndexError("start lies outside normalized_text")
        if not 0 <= end <= normalized_length:
            raise IndexError("end lies outside normalized_text")
        if end < start:
            raise ValueError("end must not be less than start")

        if start < end:
            return SourceSpan(
                self.source_spans[start].start,
                self.source_spans[end - 1].end,
            )

        if not self.source_spans:
            return SourceSpan(0, len(self.original_text))
        if start == 0:
            offset = self.source_spans[0].start
        elif start == normalized_length:
            offset = self.source_spans[-1].end
        else:
            offset = self.source_spans[start].start
        return SourceSpan(offset, offset)

    def original_text_for(self, start: int, end: int) -> str:
        """Return original text represented by normalized ``[start, end)``."""
        span = self.map_normalized_span(start, end)
        return self.original_text[span.start : span.end]

    def __str__(self) -> str:
        return self.normalized_text


def normalize_reference_input_detailed(value: str) -> NormalizedInput:
    """Normalize ``value`` while retaining exact source-code-point spans."""
    value = _require_string(value, "value")
    normalized_characters: list[str] = []
    source_spans: list[SourceSpan] = []
    pending_removed_start: int | None = None

    for source_start, character in enumerate(value):
        source_end = source_start + 1
        if _is_removed_code_point(ord(character)):
            if source_spans:
                previous = source_spans[-1]
                source_spans[-1] = SourceSpan(previous.start, source_end)
            elif pending_removed_start is None:
                pending_removed_start = source_start
            continue

        normalized_characters.append(_normalize_character(character))
        mapped_start = (
            pending_removed_start if pending_removed_start is not None else source_start
        )
        pending_removed_start = None
        source_spans.append(SourceSpan(mapped_start, source_end))

    return NormalizedInput(
        original_text=value,
        normalized_text="".join(normalized_characters),
        source_spans=tuple(source_spans),
    )
