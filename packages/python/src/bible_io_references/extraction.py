"""Parser-driven extraction and replacement of passages in prose.

Offsets in this module are native Python string offsets: half-open indices
counting Unicode code points.  Candidate text is normalized for searching,
then mapped back to the exact original source slice before it is returned.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeAlias

from .bible_book_enums import BibleBookEnum
from .language_enums import BibleLanguageEnum
from .normalization import (
    NormalizedInput,
    SourceSpan,
    normalize_reference_input_detailed,
)
from .parser import Parsed, ReferenceParseMetadata
from .passages import (
    BookPassage,
    ChapterPassage,
    Passage,
    PassageParser,
    PassageSequence,
    VersePassage,
)
from .references import ParseVerseRefError, VerseRangeRef, VerseRef

DEFAULT_MAX_LOOKBEHIND = 96
DEFAULT_MAX_LOOKAHEAD = 256
MIN_LOOKAROUND = 1
MAX_LOOKAROUND = 4096

Language: TypeAlias = BibleLanguageEnum | str | None


@dataclass(frozen=True, slots=True)
class PassageMatch:
    """A parsed passage and its exact half-open span in source text."""

    passage: Passage
    start: int
    end: int
    source_text: str
    metadata: ReferenceParseMetadata | None = None

    def __post_init__(self) -> None:
        if not isinstance(
            self.passage,
            (BookPassage, ChapterPassage, VersePassage, PassageSequence),
        ):
            raise TypeError("passage must be a Passage value")
        if not isinstance(self.start, int) or isinstance(self.start, bool):
            raise TypeError("start must be an integer")
        if not isinstance(self.end, int) or isinstance(self.end, bool):
            raise TypeError("end must be an integer")
        if self.start < 0:
            raise ValueError("start must not be negative")
        if self.end < self.start:
            raise ValueError("end must not precede start")
        if not isinstance(self.source_text, str):
            raise TypeError("source_text must be a string")
        if len(self.source_text) != self.end - self.start:
            raise ValueError("source_text length must match the source span")
        if self.metadata is not None and not isinstance(
            self.metadata,
            ReferenceParseMetadata,
        ):
            raise TypeError("metadata must be ReferenceParseMetadata or None")

    def __len__(self) -> int:
        """Return the matched length in Unicode code points."""

        return self.end - self.start

    @property
    def length(self) -> int:
        """Return the matched length in Unicode code points."""

        return len(self)

    @property
    def range(self) -> range:
        """Return the half-open code-point range in the original source."""

        return range(self.start, self.end)

    @property
    def exact_source(self) -> str:
        """Alias for the exact substring copied from the source."""

        return self.source_text

    @property
    def start_offset(self) -> int:
        """Alias for :attr:`start`."""

        return self.start

    @property
    def end_offset(self) -> int:
        """Alias for :attr:`end`."""

        return self.end

    @property
    def is_empty(self) -> bool:
        """Return whether the matched span is empty."""

        return self.start == self.end


PassageReplacement: TypeAlias = Callable[[PassageMatch], str]
PassageUriBuilder: TypeAlias = Callable[[PassageMatch], object]
PassageLabelBuilder: TypeAlias = Callable[[PassageMatch], str]


class ReferenceExtractor:
    """Find parseable Bible passages embedded in arbitrary prose.

    Results are returned from left to right, never overlap, and prefer the
    longest successful parse beginning at a given source offset.
    """

    __slots__ = (
        "_parser",
        "_include_bare_books",
        "_max_lookbehind",
        "_max_lookahead",
    )

    def __init__(
        self,
        parser: PassageParser | None = None,
        *,
        include_bare_books: bool = False,
        max_lookbehind: int = DEFAULT_MAX_LOOKBEHIND,
        max_lookahead: int = DEFAULT_MAX_LOOKAHEAD,
    ) -> None:
        if parser is not None and not isinstance(parser, PassageParser):
            raise TypeError("parser must be a PassageParser or None")
        if not isinstance(include_bare_books, bool):
            raise TypeError("include_bare_books must be a boolean")
        self._parser = PassageParser() if parser is None else parser
        self._include_bare_books = include_bare_books
        self._max_lookbehind = _validated_window(
            max_lookbehind,
            "max_lookbehind",
        )
        self._max_lookahead = _validated_window(
            max_lookahead,
            "max_lookahead",
        )

    @property
    def parser(self) -> PassageParser:
        """Return the parser used to validate candidates."""

        return self._parser

    @property
    def include_bare_books(self) -> bool:
        """Return whether whole-book matches are enabled."""

        return self._include_bare_books

    @property
    def max_lookbehind(self) -> int:
        """Return the code-point search window before numeric anchors."""

        return self._max_lookbehind

    @property
    def max_lookahead(self) -> int:
        """Return the code-point search window after numeric anchors."""

        return self._max_lookahead

    def extract(
        self,
        source: str,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> list[PassageMatch]:
        """Find deterministic, non-overlapping passages in ``source``."""

        _require_source(source)
        if not source:
            return []

        normalization = normalize_reference_input_detailed(source)
        search_text = normalization.normalized_text
        candidates: dict[tuple[int, int], PassageMatch] = {}
        parse_cache: dict[str, Parsed[Passage] | None] = {}
        anchors = _numeric_anchors(search_text)
        candidate_starts = self._numeric_candidate_starts(
            search_text,
            anchors=anchors,
            language=language,
            parse_cache=parse_cache,
        )

        for anchor_start, anchor_end in anchors:
            self._search_window(
                search_text,
                normalization=normalization,
                minimum_start=max(0, anchor_start - self._max_lookbehind),
                required_start_before=anchor_start,
                required_end_after=anchor_end,
                maximum_end=min(
                    len(search_text),
                    anchor_end + self._max_lookahead,
                ),
                language=language,
                output=candidates,
                candidate_starts=candidate_starts,
                parse_cache=parse_cache,
            )

        if self._include_bare_books:
            bare_candidate_starts = candidate_starts | self._bare_candidate_starts(
                search_text,
                language=language,
                parse_cache=parse_cache,
            )
            self._search_bare_passages(
                search_text,
                normalization=normalization,
                language=language,
                output=candidates,
                candidate_starts=bare_candidate_starts,
                parse_cache=parse_cache,
            )

        ordered = sorted(
            candidates.values(),
            key=lambda candidate: (candidate.start, -candidate.end),
        )
        selected: list[PassageMatch] = []
        consumed_through = 0
        for candidate in ordered:
            if candidate.start < consumed_through:
                continue
            selected.append(candidate)
            consumed_through = candidate.end
        return selected

    def find_all(
        self,
        source: str,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> list[PassageMatch]:
        """Alias for :meth:`extract`."""

        return self.extract(source, language=language)

    def _numeric_candidate_starts(
        self,
        search_text: str,
        *,
        anchors: list[tuple[int, int]],
        language: Language,
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> frozenset[int]:
        """Return starts whose leading token can identify a Bible book.

        Every numeric passage accepted by :class:`PassageParser` begins with
        a book token followed by a numeric body.  Establishing that invariant
        once per source start avoids sending arbitrary prose through the full
        passage grammar for every possible numeric end.  The later window
        search is intentionally unchanged, so qualified starts retain the
        extractor's longest-match and lookaround behavior.
        """

        if not anchors:
            return frozenset()

        anchor_starts = [start for start, _end in anchors]
        result: set[int] = set()
        for start in range(len(search_text)):
            if not _can_start_at(search_text, start):
                continue

            first_anchor = bisect_right(anchor_starts, start)
            final_anchor = bisect_right(
                anchor_starts,
                start + self._max_lookbehind,
            )
            for anchor_index in range(first_anchor, final_anchor):
                prefix = search_text[start : anchor_starts[anchor_index]].strip()
                if not prefix:
                    continue

                # A semicolon can follow a valid bare-book first segment when
                # bare passages are enabled (``John; Acts 2``).  Colons and
                # commas cannot occur inside a book token; once reached, an
                # earlier numeric anchor was the only viable body boundary.
                book_prefix = prefix
                if ";" in book_prefix:
                    if not self._include_bare_books:
                        break
                    book_prefix = book_prefix.split(";", 1)[0].strip()
                if ":" in book_prefix or "," in book_prefix:
                    break

                parsed = self._parse_candidate(
                    book_prefix,
                    language,
                    parse_cache=parse_cache,
                )
                if parsed is not None and isinstance(parsed.value, BookPassage):
                    result.add(start)
                    break

        return frozenset(result)

    def _bare_candidate_starts(
        self,
        search_text: str,
        *,
        language: Language,
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> frozenset[int]:
        """Return starts having a complete bare-book prefix."""

        result: set[int] = set()
        for start in range(len(search_text)):
            if not _can_start_at(search_text, start):
                continue
            maximum_end = min(len(search_text), start + self._max_lookahead)
            for end in range(start + 1, maximum_end + 1):
                candidate = search_text[start:end]
                if any(delimiter in candidate for delimiter in ":,;"):
                    break
                if not _can_end_at(search_text, end):
                    continue
                if not _has_safe_outer_boundaries(search_text, start, end):
                    continue
                parsed = self._parse_candidate(
                    candidate,
                    language,
                    parse_cache=parse_cache,
                )
                if parsed is not None and isinstance(parsed.value, BookPassage):
                    result.add(start)
                    break
        return frozenset(result)

    def replace_matches(
        self,
        source: str,
        replacement: PassageReplacement,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> str:
        """Replace matches once, without scanning replacement text again."""

        _require_source(source)
        if not callable(replacement):
            raise TypeError("replacement must be callable")
        matches = self.extract(source, language=language)
        if not matches:
            return source

        pieces: list[str] = []
        copied_through = 0
        for passage_match in matches:
            pieces.append(source[copied_through : passage_match.start])
            rendered = replacement(passage_match)
            if not isinstance(rendered, str):
                raise TypeError("replacement must return a string")
            pieces.append(rendered)
            copied_through = passage_match.end
        pieces.append(source[copied_through:])
        return "".join(pieces)

    def linkify(
        self,
        source: str,
        link_builder: PassageReplacement,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> str:
        """Alias for :meth:`replace_matches` with link-oriented naming."""

        return self.replace_matches(source, link_builder, language=language)

    def linkify_markdown(
        self,
        source: str,
        uri_builder: PassageUriBuilder,
        label_builder: PassageLabelBuilder | None = None,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> str:
        """Replace matches with safely escaped Markdown links."""

        if not callable(uri_builder):
            raise TypeError("uri_builder must be callable")
        if label_builder is not None and not callable(label_builder):
            raise TypeError("label_builder must be callable or None")

        def render(passage_match: PassageMatch) -> str:
            label = (
                passage_match.source_text
                if label_builder is None
                else label_builder(passage_match)
            )
            if not isinstance(label, str):
                raise TypeError("label_builder must return a string")
            destination = str(uri_builder(passage_match))
            return (
                f"[{_escape_markdown_label(label)}]"
                f"({_escape_markdown_destination(destination)})"
            )

        return self.replace_matches(source, render, language=language)

    def markdown_linkify(
        self,
        source: str,
        uri_builder: PassageUriBuilder,
        label_builder: PassageLabelBuilder | None = None,
        *,
        language: Language = BibleLanguageEnum.AUTO,
    ) -> str:
        """Alias for :meth:`linkify_markdown`."""

        return self.linkify_markdown(
            source,
            uri_builder,
            label_builder,
            language=language,
        )

    def _search_window(
        self,
        search_text: str,
        *,
        normalization: NormalizedInput,
        minimum_start: int,
        required_start_before: int,
        required_end_after: int,
        maximum_end: int,
        language: Language,
        output: dict[tuple[int, int], PassageMatch],
        candidate_starts: frozenset[int],
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> None:
        starts = (
            index
            for index in range(minimum_start, required_start_before)
            if index in candidate_starts
        )
        ends = [
            index
            for index in range(required_end_after, maximum_end + 1)
            if _can_numeric_end_at(search_text, index)
        ]

        for start in starts:
            for end in reversed(ends):
                if end <= start or not _has_safe_outer_boundaries(
                    search_text,
                    start,
                    end,
                ):
                    continue
                if self._try_candidate(
                    search_text,
                    start,
                    end,
                    normalization=normalization,
                    language=language,
                    output=output,
                    parse_cache=parse_cache,
                ):
                    break

    def _search_bare_passages(
        self,
        search_text: str,
        *,
        normalization: NormalizedInput,
        language: Language,
        output: dict[tuple[int, int], PassageMatch],
        candidate_starts: frozenset[int],
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> None:
        for start in range(len(search_text)):
            if start not in candidate_starts:
                continue
            maximum_end = min(len(search_text), start + self._max_lookahead)
            for end in range(maximum_end, start, -1):
                if not _can_end_at(search_text, end):
                    continue
                if not _has_safe_outer_boundaries(search_text, start, end):
                    continue
                self._try_candidate(
                    search_text,
                    start,
                    end,
                    normalization=normalization,
                    language=language,
                    output=output,
                    parse_cache=parse_cache,
                )

    def _try_candidate(
        self,
        search_text: str,
        start: int,
        end: int,
        *,
        normalization: NormalizedInput,
        language: Language,
        output: dict[tuple[int, int], PassageMatch],
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> bool:
        normalized_candidate = search_text[start:end]
        parsed = self._parse_candidate(
            normalized_candidate,
            language,
            parse_cache=parse_cache,
        )
        if parsed is None:
            return False
        passage = parsed.value
        metadata = parsed.metadata
        last = passage.passages[-1] if isinstance(passage, PassageSequence) else passage
        if _can_numeric_end_at(search_text, end) and (
            _has_numeric_continuation(
                search_text, end, isinstance(last, ChapterPassage)
            )
            or self._has_cross_book_continuation(
                search_text, end, language, parse_cache
            )
        ):
            return False
        if not self._include_bare_books and (
            _contains_bare_book(passage)
            or not _contains_reference_number(normalized_candidate)
        ):
            return False

        mapped_span = normalization.map_normalized_span(start, end)
        original_span = _trim_bidi_controls(normalization.original_text, mapped_span)
        key = (original_span.start, original_span.end)
        if key in output:
            return True
        source_text = normalization.original_text[
            original_span.start : original_span.end
        ]
        original_parsed = self._parse_candidate(
            source_text,
            language,
            parse_cache=parse_cache,
        )
        if original_parsed is not None:
            passage = original_parsed.value
            metadata = original_parsed.metadata
        # Suppression operates on normalized spelling, matching the parser's
        # token metadata even when the source uses fullwidth forms or controls.
        if _looks_like_common_word(passage, normalized_candidate, language):
            return False

        output[key] = PassageMatch(
            passage=passage,
            start=original_span.start,
            end=original_span.end,
            source_text=source_text,
            metadata=metadata,
        )
        return True

    def _has_cross_book_continuation(
        self,
        source: str,
        end: int,
        language: Language,
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> bool:
        match = re.match(
            r"^\s*-\s*(.+?)\s*[0-9]+\s*[:.]\s*[0-9]",
            source[end : end + self._max_lookahead],
        )
        if match is None:
            return False
        parsed = self._parse_candidate(match[1], language, parse_cache=parse_cache)
        return parsed is not None and isinstance(parsed.value, BookPassage)

    def _parse_candidate(
        self,
        candidate: str,
        language: Language,
        *,
        parse_cache: dict[str, Parsed[Passage] | None],
    ) -> Parsed[Passage] | None:
        if candidate in parse_cache:
            return parse_cache[candidate]
        try:
            result = self._parser.parse_result(candidate, language=language)
        except (ParseVerseRefError, ValueError):
            parse_cache[candidate] = None
            return None
        if not result.is_success:
            parse_cache[candidate] = None
            return None
        passage = result.value_or_none
        metadata = result.metadata_or_none
        if passage is None or metadata is None:
            parse_cache[candidate] = None
            return None
        parsed = Parsed(passage, metadata)
        parse_cache[candidate] = parsed
        return parsed


def _validated_window(value: int, parameter: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{parameter} must be an integer")
    if not MIN_LOOKAROUND <= value <= MAX_LOOKAROUND:
        raise ValueError(
            f"{parameter} must be between {MIN_LOOKAROUND} and "
            f"{MAX_LOOKAROUND} (got {value})"
        )
    return value


def _require_source(source: object) -> None:
    if not isinstance(source, str):
        raise TypeError("source must be a string")


def _numeric_anchors(source: str) -> list[tuple[int, int]]:
    anchors: list[tuple[int, int]] = []
    index = 0
    while index < len(source):
        if not _is_ascii_digit(source[index]):
            index += 1
            continue
        start = index
        index += 1
        while index < len(source) and _is_ascii_digit(source[index]):
            index += 1
        anchors.append((start, index))
    return anchors


def _contains_reference_number(value: str) -> bool:
    return any(_is_ascii_digit(character) for character in value)


def _contains_bare_book(passage: Passage) -> bool:
    if isinstance(passage, BookPassage):
        return True
    if isinstance(passage, PassageSequence):
        return any(_contains_bare_book(item) for item in passage.passages)
    return False


def _can_start_at(source: str, index: int) -> bool:
    if not 0 <= index < len(source):
        return False
    current = source[index]
    if _is_edge_delimiter(current):
        return False
    if index == 0:
        return True
    return not _forms_word_continuation(source[index - 1], current)


def _can_end_at(source: str, index: int) -> bool:
    return 0 < index <= len(source) and not _is_edge_delimiter(source[index - 1])


def _can_numeric_end_at(source: str, index: int) -> bool:
    return _can_end_at(source, index) and (
        _is_ascii_digit(source[index - 1])
        or (
            index >= 2
            and source[index - 1].isascii()
            and source[index - 1].isalpha()
            and _is_ascii_digit(source[index - 2])
        )
    )


def _has_safe_outer_boundaries(source: str, start: int, end: int) -> bool:
    if start > 0 and _forms_word_continuation(source[start - 1], source[start]):
        return False
    if end < len(source):
        if _has_numeric_continuation(source, end, False):
            return False
        if _forms_word_continuation(source[end - 1], source[end]):
            return False
    return True


def _has_numeric_continuation(source: str, end: int, allow_spaced_period: bool) -> bool:
    remaining = source[end:].lstrip()
    if not remaining or remaining[0] not in ":.-,":
        return False
    after = remaining[1:]
    if remaining[0] == "." and not allow_spaced_period and after and after[0].isspace():
        return False
    return bool(after.lstrip()) and _is_ascii_digit(after.lstrip()[0])


def _trim_bidi_controls(source: str, span: SourceSpan) -> SourceSpan:
    start = span.start
    end = span.end
    while start < end and _is_bidi_control(source[start]):
        start += 1
    while end > start and _is_bidi_control(source[end - 1]):
        end -= 1
    return SourceSpan(start, end)


def _looks_like_common_word(
    passage: Passage,
    source_text: str,
    language: Language,
) -> bool:
    automatic = _is_automatic_language(language)
    segments = source_text.split(";")
    passage_parts = _passage_parts(passage)
    for segment, part in zip(segments, passage_parts):
        token = _book_token(segment, part)
        compact_token = token.casefold().replace(" ", "").replace(".", "")
        if automatic and compact_token in {"am", "at", "is", "so"}:
            return True

        ascii_letter_count = 0
        first_ascii_letter_is_lowercase = False
        simple_ascii_alias = True
        for character in token:
            if "A" <= character <= "Z":
                ascii_letter_count += 1
            elif "a" <= character <= "z":
                if ascii_letter_count == 0:
                    first_ascii_letter_is_lowercase = True
                ascii_letter_count += 1
            elif character not in " ." and not _is_ascii_digit(character):
                simple_ascii_alias = False

        if not first_ascii_letter_is_lowercase:
            continue
        book = _passage_book(part)
        if book in (BibleBookEnum.Mark, BibleBookEnum.Job):
            return True
        if automatic and simple_ascii_alias and ascii_letter_count <= 3:
            return True
    return False


def _passage_parts(passage: Passage) -> tuple[Passage, ...]:
    if isinstance(passage, PassageSequence):
        return passage.passages
    return (passage,)


def _passage_book(passage: Passage) -> BibleBookEnum:
    if isinstance(passage, (BookPassage, ChapterPassage)):
        return passage.book
    if isinstance(passage, VersePassage):
        first = passage.selections[0]
        return first.book if isinstance(first, VerseRef) else first.start.book
    if isinstance(passage, PassageSequence):
        return _passage_book(passage.passages[0])
    raise TypeError("unsupported passage value")


def _book_token(segment: str, passage: Passage) -> str:
    if isinstance(passage, BookPassage):
        return segment.strip()
    digit_positions = [
        index for index, character in enumerate(segment) if _is_ascii_digit(character)
    ]
    # The first viable numeric boundary is the chapter/verse boundary for the
    # simple aliases that need prose suppression.  Leading digits in numbered
    # books produce an empty token and are naturally skipped.
    for position in digit_positions:
        token = segment[:position].strip()
        body = segment[position:].strip()
        if (
            token
            and not any(character in token for character in ":,;")
            and not token.endswith(("-", "\u2013", "\u2014", "\u2015"))
            and body
            and _is_ascii_digit(body[0])
        ):
            return token
    return segment.strip()


def _is_automatic_language(language: Language) -> bool:
    if language is None or language is BibleLanguageEnum.AUTO:
        return True
    if isinstance(language, str):
        try:
            return BibleLanguageEnum.from_str(language) is BibleLanguageEnum.AUTO
        except ValueError:
            return False
    return False


def _forms_word_continuation(left: str, right: str) -> bool:
    if _is_east_asian(left) or _is_east_asian(right):
        return False
    return (left.isalnum() or left == "_") and (right.isalnum() or right == "_")


def _is_east_asian(character: str) -> bool:
    value = ord(character)
    return (
        0x1100 <= value <= 0x11FF
        or 0x2E80 <= value <= 0x2FFF
        or 0x3040 <= value <= 0x30FF
        or 0x3130 <= value <= 0x318F
        or 0x3400 <= value <= 0x4DBF
        or 0x4E00 <= value <= 0x9FFF
        or 0xAC00 <= value <= 0xD7AF
        or 0xF900 <= value <= 0xFAFF
        or 0x20000 <= value <= 0x2FA1F
    )


def _is_bidi_control(character: str) -> bool:
    value = ord(character)
    return (
        value in (0x061C, 0x200E, 0x200F)
        or 0x202A <= value <= 0x202E
        or 0x2066 <= value <= 0x206F
    )


def _is_edge_delimiter(character: str) -> bool:
    return (
        ord(character) <= 0x20
        or ord(character) == 0x7F
        or _is_bidi_control(character)
        or character in ".,!?;:()[]{}<>\"'"
    )


def _is_ascii_digit(character: str) -> bool:
    return "0" <= character <= "9"


def _escape_markdown_label(value: str) -> str:
    return value.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _escape_markdown_destination(value: str) -> str:
    # Unbracketed CommonMark destinations cannot contain whitespace/control
    # characters, and a literal backslash can alter the Markdown parse.
    pieces: list[str] = []
    for character in value:
        code_point = ord(character)
        if character == "(":
            pieces.append("%28")
        elif character == ")":
            pieces.append("%29")
        elif character == "\\":
            pieces.append("%5C")
        elif character.isspace() or code_point < 0x20 or code_point == 0x7F:
            pieces.extend(f"%{byte:02X}" for byte in character.encode("utf-8"))
        else:
            pieces.append(character)
    return "".join(pieces)


__all__ = [
    "DEFAULT_MAX_LOOKAHEAD",
    "DEFAULT_MAX_LOOKBEHIND",
    "MAX_LOOKAROUND",
    "MIN_LOOKAROUND",
    "PassageLabelBuilder",
    "PassageMatch",
    "PassageReplacement",
    "PassageUriBuilder",
    "ReferenceExtractor",
]
