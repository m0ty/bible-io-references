"""Rich Bible passage values, parsing, serialization, and formatting.

``Reference`` intentionally models only one verse or one contiguous verse
range.  This module adds the broader forms commonly accepted by Bible apps:
whole books, chapters, chapter ranges, verse lists, and passage sequences.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol, cast

from .bible_book_enums import BibleBookEnum
from .language_enums import BibleLanguageEnum
from .normalization import normalize_for_parsing
from .parser import (
    ParseFailure,
    ParseResult,
    ParseSuccess,
    Parsed,
    ReferenceParseMetadata,
    ReferenceParser,
)
from .references import (
    ParseVerseRefError,
    Reference,
    VerseRangeRef,
    VerseRef,
)

MAX_REFERENCE_NUMBER = 999

_RANGE_SEPARATOR = r"[-\u2013\u2014\u2015]"
_CHAPTER_PATTERN = re.compile(r"^(\d+)$")
_CHAPTER_RANGE_PATTERN = re.compile(rf"^(\d+)\s*{_RANGE_SEPARATOR}\s*(\d+)$")
_VERSE_LIST_PATTERN = re.compile(r"^(\d+)\s*[:.]\s*(.+)$")
_VERSE_SELECTION_PATTERN = re.compile(
    rf"^(?:(\d+)\s*[:.]\s*)?(\d+[a-zA-Z]?)"
    rf"(?:\s*{_RANGE_SEPARATOR}\s*(?:(\d+)\s*[:.]\s*)?(\d+[a-zA-Z]?))?$"
)
_BODY_START_PATTERN = re.compile(r"^\d")
_BOOK_ORDER = {book: index for index, book in enumerate(BibleBookEnum)}


class Passage:
    """Base class for whole books, chapters, verse lists, and sequences."""

    __slots__ = ()

    @classmethod
    def parse(
        cls,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Passage:
        """Parse any supported rich-passage expression."""
        return parse_passage(value, language=language)

    @classmethod
    def try_parse(
        cls,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Passage | None:
        """Parse a passage, returning ``None`` when it is invalid."""
        return _STANDARD_PASSAGE_PARSER.try_parse(value, language=language)

    @classmethod
    def parse_detailed(
        cls,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[Passage]:
        """Parse a passage and retain normalization and book-token metadata."""

        return _STANDARD_PASSAGE_PARSER.parse_detailed(value, language=language)

    @classmethod
    def parse_result(
        cls,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[Passage]:
        """Parse without throwing, retaining metadata on success."""

        return _STANDARD_PASSAGE_PARSER.parse_result(value, language=language)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> Passage:
        """Restore and revalidate a stable passage mapping."""
        return passage_from_dict(data)

    def to_dict(self) -> dict[str, object]:
        """Serialize this passage to its stable mapping shape."""
        raise NotImplementedError

    @property
    def display_string(self) -> str:
        return str(self)

    def format(
        self,
        *,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.ENGLISH,
        book_name_style: str = "long",
        compact_ranges: bool = True,
    ) -> str:
        """Format this passage with localized book names."""
        return format_passage(
            self,
            language=language,
            book_name_style=book_name_style,
            compact_ranges=compact_ranges,
        )

    @property
    def osis_identifier(self) -> str:
        from .identifiers import osis_identifier

        return osis_identifier(self)

    @property
    def usfm_identifier(self) -> str:
        from .identifiers import usfm_identifier

        return usfm_identifier(self)


class ReferenceParserLike(Protocol):
    """Structural type accepted by :class:`PassageParser`."""

    def parse(
        self,
        ref: str,
        *,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Reference: ...


def _significant_length(value: str) -> int:
    """Count the characters of ``value`` other than whitespace and periods."""

    return sum(1 for character in value if character > " " and character != ".")


def _validate_book(book: BibleBookEnum) -> None:
    if not isinstance(book, BibleBookEnum):
        raise TypeError("book must be a BibleBookEnum")


def _validate_number(value: int, component: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{component} must be an integer")
    if not 1 <= value <= MAX_REFERENCE_NUMBER:
        raise ValueError(f"{component} must be between 1 and {MAX_REFERENCE_NUMBER}")


def _reference_key(value: VerseRef) -> tuple[int, int, int, str]:
    return (*value.sort_key, value.subdivision or "")


def _validate_reference(value: Reference) -> None:
    if isinstance(value, VerseRef):
        _validate_book(value.book)
        _validate_number(value.chapter, "chapter")
        _validate_number(value.verse, "verse")
        return
    if isinstance(value, VerseRangeRef):
        _validate_reference(value.start)
        _validate_reference(value.end)
        if _reference_key(value.start) >= _reference_key(value.end):
            raise ValueError("range end must come after range start")
        return
    raise TypeError("selection must be a VerseRef or VerseRangeRef")


def _reference_start(value: Reference) -> VerseRef:
    return value if isinstance(value, VerseRef) else value.start


def _compact_selection(value: Reference, anchor: VerseRef) -> str:
    start = _reference_start(value)
    if start.book != anchor.book:
        return str(value)

    prefix = (
        start.verse_label
        if start.chapter == anchor.chapter
        else f"{start.chapter}:{start.verse_label}"
    )
    if isinstance(value, VerseRef):
        return prefix

    end = value.end
    if end.book != start.book:
        return f"{prefix}-{end.book.full_name} {end.chapter}:{end.verse_label}"
    if end.chapter == start.chapter:
        return f"{prefix}-{end.verse_label}"
    return f"{prefix}-{end.chapter}:{end.verse_label}"


@dataclass(frozen=True, slots=True)
class BookPassage(Passage):
    """A passage covering an entire Bible book."""

    book: BibleBookEnum

    def __post_init__(self) -> None:
        _validate_book(self.book)

    def __str__(self) -> str:
        return self.book.full_name

    def to_dict(self) -> dict[str, object]:
        return {"type": "book", "book": self.book.abbreviation}

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> BookPassage:
        return cls(_book_from_wire(data.get("book")))


@dataclass(frozen=True, slots=True)
class ChapterPassage(Passage):
    """A whole chapter or an inclusive ascending range of chapters."""

    book: BibleBookEnum
    start_chapter: int
    end_chapter: int | None = None

    def __post_init__(self) -> None:
        _validate_book(self.book)
        _validate_number(self.start_chapter, "start_chapter")
        if self.end_chapter is not None:
            _validate_number(self.end_chapter, "end_chapter")
            if self.end_chapter <= self.start_chapter:
                raise ValueError("end_chapter must come after start_chapter")

    def __str__(self) -> str:
        start = f"{self.book.full_name} {self.start_chapter}"
        return start if self.end_chapter is None else f"{start}-{self.end_chapter}"

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "chapter",
            "book": self.book.abbreviation,
            "startChapter": self.start_chapter,
            "endChapter": self.end_chapter,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> ChapterPassage:
        start = _integer_from_wire(data, "startChapter", "start_chapter")
        raw_end = data.get("endChapter", data.get("end_chapter"))
        if raw_end is not None and (
            not isinstance(raw_end, int) or isinstance(raw_end, bool)
        ):
            raise TypeError("endChapter must be an integer or None")
        return cls(_book_from_wire(data.get("book")), start, raw_end)


@dataclass(frozen=True, slots=True)
class VersePassage(Passage):
    """One or more discrete verse references in source order."""

    selections: tuple[Reference, ...]

    def __post_init__(self) -> None:
        selections = tuple(self.selections)
        if not selections:
            raise ValueError("selections must not be empty")
        for selection in selections:
            _validate_reference(selection)
        object.__setattr__(self, "selections", selections)

    def __str__(self) -> str:
        first = self.selections[0]
        anchor = _reference_start(first)
        suffixes = (_compact_selection(item, anchor) for item in self.selections[1:])
        return ",".join((str(first), *suffixes))

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "verses",
            "selections": [_reference_to_dict(value) for value in self.selections],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> VersePassage:
        raw_selections = data.get("selections")
        if not isinstance(raw_selections, list):
            raise TypeError("selections must be a list")
        return cls(tuple(_reference_from_dict(item) for item in raw_selections))


@dataclass(frozen=True, slots=True)
class PassageSequence(Passage):
    """A source-ordered, semicolon-separated sequence of passages."""

    passages: tuple[Passage, ...]

    def __post_init__(self) -> None:
        passages = tuple(self.passages)
        if not passages:
            raise ValueError("passages must not be empty")
        if not all(isinstance(value, _PASSAGE_TYPES) for value in passages):
            raise TypeError("passages must contain passage values")
        object.__setattr__(self, "passages", passages)

    def __str__(self) -> str:
        return "; ".join(map(str, self.passages))

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "sequence",
            "passages": [value.to_dict() for value in self.passages],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> PassageSequence:
        raw_passages = data.get("passages")
        if not isinstance(raw_passages, list):
            raise TypeError("passages must be a list")
        return cls(tuple(passage_from_dict(item) for item in raw_passages))


_PASSAGE_TYPES = (BookPassage, ChapterPassage, VersePassage, PassageSequence)


def passage_from_dict(data: Mapping[str, object] | object) -> Passage:
    """Restore a passage produced by :meth:`to_dict`."""

    if not isinstance(data, Mapping):
        raise TypeError("passage data must be a mapping")
    passage_type = data.get("type")
    if passage_type == "book":
        return BookPassage.from_dict(data)
    if passage_type == "chapter":
        return ChapterPassage.from_dict(data)
    if passage_type == "verses":
        return VersePassage.from_dict(data)
    if passage_type == "sequence":
        return PassageSequence.from_dict(data)
    raise ValueError(f"unknown passage type: {passage_type!r}")


class PassageParser:
    """Reusable parser for books, chapters, verse lists, and sequences."""

    __slots__ = ("reference_parser", "single_chapter_books")

    def __init__(
        self,
        reference_parser: ReferenceParserLike | Callable[..., Reference] | None = None,
        single_chapter_books: Iterable[BibleBookEnum] | None = None,
    ) -> None:
        self.reference_parser = reference_parser
        books = (
            single_chapter_books
            if single_chapter_books is not None
            else (
                BibleBookEnum.Obadiah,
                BibleBookEnum.Philemon,
                BibleBookEnum.SecondJohn,
                BibleBookEnum.ThirdJohn,
                BibleBookEnum.Jude,
            )
        )
        checked_books = frozenset(books)
        for book in checked_books:
            _validate_book(book)
        self.single_chapter_books = checked_books

    def parse(
        self,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Passage:
        """Parse one rich passage expression."""

        return self.parse_detailed(value, language=language).value

    def parse_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[Passage]:
        """Parse a passage with ordered book-resolution metadata."""

        if not isinstance(value, str):
            raise ParseVerseRefError(
                code="invalid_reference_type",
                details=f"passage must be a string, got {type(value).__name__}",
            )
        normalized = normalize_for_parsing(value)
        if not normalized:
            raise ParseVerseRefError(
                code="empty_reference", details="passage must not be empty"
            )

        segments = normalized.split(";")
        if any(not segment.strip() for segment in segments):
            raise ParseVerseRefError(
                code="pattern_mismatch",
                details="passage sequence contains an empty expression",
            )

        parsed_segments = tuple(
            self._parse_segment_detailed(segment.strip(), language)
            for segment in segments
        )
        passages = tuple(parsed.value for parsed in parsed_segments)
        passage = passages[0] if len(passages) == 1 else PassageSequence(passages)
        book_matches = tuple(
            match
            for parsed in parsed_segments
            for match in parsed.metadata.book_matches
        )
        return Parsed(
            passage,
            ReferenceParseMetadata(normalized, book_matches),
        )

    def try_parse(
        self,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Passage | None:
        """Return ``None`` instead of raising for invalid passage syntax."""

        try:
            return self.parse(value, language=language)
        except (ParseVerseRefError, ValueError):
            return None

    def parse_result(
        self,
        value: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[Passage]:
        """Return a non-throwing parse result with metadata on success."""

        try:
            parsed = self.parse_detailed(value, language=language)
        except ParseVerseRefError as error:
            return ParseFailure(error)
        except ValueError as error:
            return ParseFailure(
                ParseVerseRefError(
                    code="unsupported_language",
                    details=str(error),
                )
            )
        return ParseSuccess(parsed.value, parsed.metadata)

    def _parse_segment(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Passage:
        return self._parse_segment_detailed(value, language).value

    def _parse_segment_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Parsed[Passage]:
        whole_book = self._try_resolve_book_detailed(value, language)
        if whole_book is not None:
            return Parsed(
                BookPassage(whole_book.value),
                ReferenceParseMetadata(
                    value,
                    whole_book.metadata.book_matches,
                ),
            )

        book_token, body, resolved_book = self._split_book_and_body_detailed(
            value,
            language,
        )
        book = resolved_book.value
        book_metadata = ReferenceParseMetadata(
            value,
            resolved_book.metadata.book_matches,
        )

        if book in self.single_chapter_books and ":" not in body and "." not in body:
            return Parsed(
                VersePassage((self._parse_verse_selection(body, book, 1),)),
                book_metadata,
            )

        chapter_match = _CHAPTER_PATTERN.fullmatch(body)
        if chapter_match is not None:
            number = self._parse_number(
                chapter_match.group(1),
                "verse" if book in self.single_chapter_books else "chapter",
            )
            if book in self.single_chapter_books:
                return Parsed(
                    VersePassage((VerseRef(book, 1, number),)),
                    book_metadata,
                )
            return Parsed(ChapterPassage(book, number), book_metadata)

        chapter_range_match = _CHAPTER_RANGE_PATTERN.fullmatch(body)
        if chapter_range_match is not None:
            component = "verse" if book in self.single_chapter_books else "chapter"
            start = self._parse_number(
                chapter_range_match.group(1), f"start {component}"
            )
            end = self._parse_number(chapter_range_match.group(2), f"end {component}")
            if end <= start:
                raise ParseVerseRefError(
                    code="same_book_range_not_ascending",
                    details=f"end {component} must come after start {component}",
                )
            if book in self.single_chapter_books:
                return Parsed(
                    VersePassage(
                        (
                            VerseRangeRef(
                                VerseRef(book, 1, start),
                                VerseRef(book, 1, end),
                            ),
                        )
                    ),
                    book_metadata,
                )
            return Parsed(ChapterPassage(book, start, end), book_metadata)

        if "," in body:
            return Parsed(self._parse_verse_list(book, body), book_metadata)

        parsed_reference = self._parse_reference_detailed(
            f"{book_token} {body}",
            language,
        )
        _validate_reference(parsed_reference.value)
        return Parsed(
            VersePassage((parsed_reference.value,)),
            ReferenceParseMetadata(
                value,
                parsed_reference.metadata.book_matches,
            ),
        )

    def _parse_verse_list(self, book: BibleBookEnum, body: str) -> VersePassage:
        match = _VERSE_LIST_PATTERN.fullmatch(body)
        if match is None:
            raise ParseVerseRefError(
                code="pattern_mismatch",
                details=f"verse list {body!r} does not match expected format",
            )
        default_chapter = self._parse_number(match.group(1), "chapter")
        tokens = match.group(2).split(",")
        if any(not token.strip() for token in tokens):
            raise ParseVerseRefError(
                code="pattern_mismatch",
                details="verse list contains an empty selection",
            )
        return VersePassage(
            tuple(
                self._parse_verse_selection(token.strip(), book, default_chapter)
                for token in tokens
            )
        )

    def _parse_verse_selection(
        self,
        value: str,
        book: BibleBookEnum,
        default_chapter: int,
    ) -> Reference:
        match = _VERSE_SELECTION_PATTERN.fullmatch(value)
        if match is None:
            raise ParseVerseRefError(
                code="pattern_mismatch",
                details=f"verse selection {value!r} does not match expected format",
            )
        start_chapter = (
            default_chapter
            if match.group(1) is None
            else self._parse_number(match.group(1), "start chapter")
        )
        from .parser import _parse_verse_token

        start_verse, start_subdivision = _parse_verse_token(
            match.group(2), "start verse"
        )
        start = VerseRef(
            book,
            start_chapter,
            start_verse,
            start_subdivision,
        )
        if match.group(4) is None:
            return start

        end_chapter = (
            start_chapter
            if match.group(3) is None
            else self._parse_number(match.group(3), "end chapter")
        )
        end_verse, end_subdivision = _parse_verse_token(match.group(4), "end verse")
        end = VerseRef(
            book,
            end_chapter,
            end_verse,
            end_subdivision,
        )
        if _reference_key(start) >= _reference_key(end):
            raise ParseVerseRefError(
                code="same_book_range_not_ascending",
                details="end reference must come after start reference",
            )
        return VerseRangeRef(start, end)

    def _split_book_and_body(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> tuple[str, str, BibleBookEnum]:
        book_token, body, resolved = self._split_book_and_body_detailed(
            value,
            language,
        )
        return book_token, body, resolved.value

    def _split_book_and_body_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> tuple[str, str, Parsed[BibleBookEnum]]:
        last_error: ParseVerseRefError | None = None
        # A book token ends before a whole number: splitting ``Ps 23`` into
        # ``Ps 2`` and ``3`` would read a chapter digit as part of the name.
        positions = [
            match.start() for match in re.finditer(r"\d+", value) if match.start()
        ]
        if not positions and _BODY_START_PATTERN.match(value) is not None:
            # Input that opens with a number has no book token at all.  Keep
            # reporting its first digit as the unknown book.
            positions = [1]

        # A book token is never longer than the longest known alias, so a
        # long run of numbers does not resolve one ever-longer prefix per
        # number.  Positions past that bound are ruled out; the leftmost one
        # that would have been tried is still resolved below, only to report
        # the same error as before.
        longest_token = self._longest_book_token_length()
        viable = len(positions)
        if longest_token is not None:
            significant = 0
            scanned = 0
            for index, position in enumerate(positions):
                significant += _significant_length(value[scanned:position])
                scanned = position
                if significant > longest_token:
                    viable = index
                    break

        def split_at(position: int) -> tuple[str, str] | None:
            book_token = value[:position].strip()
            body = value[position:].strip()
            # Later digits may belong to the verse/range body.  Resolving a
            # synthetic reference from such a prefix can accidentally parse
            # it as a descending range (for example ``John 3:16-``).  Book
            # tokens never contain reference-list punctuation; numbered book
            # names themselves remain supported by considering positions from
            # right to left.
            if (
                not book_token
                or any(character in book_token for character in ":,;")
                or book_token.endswith(("-", "\u2013", "\u2014", "\u2015"))
                or _BODY_START_PATTERN.match(body) is None
            ):
                return None
            return book_token, body

        for position in reversed(positions[:viable]):
            split = split_at(position)
            if split is None:
                continue
            book_token, body = split
            try:
                return (
                    book_token,
                    body,
                    self._resolve_book_detailed(book_token, language),
                )
            except ParseVerseRefError as error:
                if error.code not in {"unknown_book", "pattern_mismatch"}:
                    raise
                last_error = error
        if last_error is None:
            for position in positions[viable:]:
                split = split_at(position)
                if split is None:
                    continue
                book_token, body = split
                try:
                    return (
                        book_token,
                        body,
                        self._resolve_book_detailed(book_token, language),
                    )
                except ParseVerseRefError as error:
                    if error.code not in {"unknown_book", "pattern_mismatch"}:
                        raise
                    last_error = error
                break
        if last_error is not None:
            raise last_error
        raise ParseVerseRefError(
            code="pattern_mismatch",
            details=f"passage {value!r} does not match expected format",
        )

    def _longest_book_token_length(self) -> int | None:
        """Return a bound on a book token's length, or ``None`` if unknown."""

        parser = self.reference_parser
        if parser is None:
            return ReferenceParser.standard._longest_book_token_length
        if isinstance(parser, ReferenceParser):
            return parser._longest_book_token_length
        return None

    def _is_whole_book(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> bool:
        """Return whether ``value`` alone parses as a whole-book passage."""

        parser = self.reference_parser
        if parser is None:
            parser = ReferenceParser.standard
        if type(parser) is ReferenceParser:
            # Same answer as a full passage parse, without the grammar.
            return parser.try_parse_book(value, language=language) is not None
        return isinstance(self.try_parse(value, language=language), BookPassage)

    def _try_resolve_book(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> BibleBookEnum | None:
        resolved = self._try_resolve_book_detailed(value, language)
        return None if resolved is None else resolved.value

    def _try_resolve_book_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Parsed[BibleBookEnum] | None:
        try:
            return self._resolve_book_detailed(value, language)
        except ParseVerseRefError as error:
            # This is a speculative whole-book probe.  Syntax/numeric/range
            # errors can be artifacts of appending the synthetic ``1:1``;
            # let the real passage grammar classify them instead.  Genuine
            # book-selection failures must remain visible to callers.
            if error.code in {"ambiguous_book", "unsupported_language"}:
                raise
            return None

    def _resolve_book(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> BibleBookEnum:
        return self._resolve_book_detailed(value, language).value

    def _resolve_book_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Parsed[BibleBookEnum]:
        parser = self.reference_parser
        if parser is None or type(parser) is ReferenceParser:
            # Resolve the token directly.  The synthetic reference below can
            # read a token such as ``John 1.2 - Jean`` as a range and report a
            # range error instead of an unknown book.
            return (parser or ReferenceParser.standard).parse_book_detailed(
                value, language=language
            )
        parsed = self._parse_reference_detailed(f"{value} 1:1", language)
        if not isinstance(parsed.value, VerseRef):
            raise ParseVerseRefError(
                code="unknown_book",
                details=f"book token {value!r} did not match a known book",
            )
        return Parsed(parsed.value.book, parsed.metadata)

    def _parse_reference(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Reference:
        return self._parse_reference_detailed(value, language).value

    def _parse_reference_detailed(
        self,
        value: str,
        language: BibleLanguageEnum | str | None,
    ) -> Parsed[Reference]:
        parser = self.reference_parser
        if parser is None:
            return ReferenceParser.standard.parse_detailed(value, language=language)

        detailed_method = getattr(parser, "parse_detailed", None)
        if callable(detailed_method):
            parsed = cast(Callable[..., object], detailed_method)(
                value,
                language=language,
            )
            if not isinstance(parsed, Parsed):
                raise TypeError("reference_parser.parse_detailed() must return Parsed")
            return cast(Parsed[Reference], parsed)

        result_method = getattr(parser, "parse_result", None)
        if callable(result_method):
            result = cast(Callable[..., object], result_method)(
                value,
                language=language,
            )
            if not isinstance(result, ParseResult):
                raise TypeError(
                    "reference_parser.parse_result() must return ParseResult"
                )
            error = result.error_or_none
            if error is not None:
                raise error
            reference = result.value_or_none
            if reference is None:
                raise TypeError("successful reference parse must contain a value")
            metadata = result.metadata_or_none or ReferenceParseMetadata(
                normalize_for_parsing(value)
            )
            return Parsed(cast(Reference, reference), metadata)

        if callable(parser):
            reference = parser(
                value,
                language=language,
            )
            return Parsed(
                reference,
                ReferenceParseMetadata(normalize_for_parsing(value)),
            )

        parse_method = getattr(parser, "parse", None)
        if parse_method is None:
            parse_method = getattr(parser, "parse_reference", None)
        if not callable(parse_method):
            raise TypeError("reference_parser must be callable or provide parse()")
        reference = cast(Callable[..., Reference], parse_method)(
            value,
            language=language,
        )
        return Parsed(
            reference,
            ReferenceParseMetadata(normalize_for_parsing(value)),
        )

    @staticmethod
    def _parse_number(value: str, component: str) -> int:
        try:
            number = int(value)
        except ValueError as error:
            raise ParseVerseRefError(
                code="invalid_numeric_token",
                details=f"{component} token {value!r} is not an integer",
            ) from error
        if number <= 0:
            raise ParseVerseRefError(
                code="non_positive_numeric_token",
                details=f"{component} token {value!r} must be greater than zero",
            )
        if number > MAX_REFERENCE_NUMBER:
            raise ParseVerseRefError(
                code="numeric_token_out_of_range",
                details=(
                    f"{component} token {value!r} exceeds the sanity limit "
                    f"{MAX_REFERENCE_NUMBER}"
                ),
            )
        return number


_STANDARD_PASSAGE_PARSER = PassageParser()


def parse_passage(
    value: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> Passage:
    """Parse a rich passage with the shared standard parser."""

    return _STANDARD_PASSAGE_PARSER.parse(value, language=language)


def parse_passage_detailed(
    value: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> Parsed[Passage]:
    """Parse a rich passage and retain successful parse metadata."""

    return _STANDARD_PASSAGE_PARSER.parse_detailed(value, language=language)


def parse_passage_result(
    value: str,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
) -> ParseResult[Passage]:
    """Parse a rich passage into a non-throwing result value."""

    return _STANDARD_PASSAGE_PARSER.parse_result(value, language=language)


def format_passage(
    value: Passage,
    language: BibleLanguageEnum | str | None = BibleLanguageEnum.ENGLISH,
    book_name_style: str = "long",
    compact_ranges: bool = True,
) -> str:
    """Format a passage with localized book names.

    Unknown or not-yet-supported language packs fall back to English.  A short
    name is the shortest registered abbreviation; ties preserve table order.
    """

    if not isinstance(value, _PASSAGE_TYPES):
        raise TypeError("value must be a passage")
    if book_name_style not in {"long", "short"}:
        raise ValueError("book_name_style must be 'long' or 'short'")
    parsed_language = _normalize_format_language(language)

    from .formatting import BookNameStyle, ReferenceFormatter

    formatter = ReferenceFormatter(
        language=parsed_language,
        book_name_style=BookNameStyle(book_name_style),
        compact_ranges=compact_ranges,
    )

    def book_name(book: BibleBookEnum) -> str:
        return formatter.format_book_name(book)

    def format_verse(reference: VerseRef) -> str:
        return (
            f"{book_name(reference.book)} {reference.chapter}:{reference.verse_label}"
        )

    def format_reference(reference: Reference) -> str:
        if isinstance(reference, VerseRef):
            return format_verse(reference)
        start, end = reference.start, reference.end
        if not compact_ranges or start.book != end.book:
            return f"{format_verse(start)}-{format_verse(end)}"
        start_text = format_verse(start)
        if start.chapter == end.chapter:
            return f"{start_text}-{end.verse_label}"
        return f"{start_text}-{end.chapter}:{end.verse_label}"

    def format_relative(reference: Reference, anchor: VerseRef) -> str:
        start = _reference_start(reference)
        if start.book != anchor.book:
            return format_reference(reference)
        prefix = (
            start.verse_label
            if start.chapter == anchor.chapter
            else f"{start.chapter}:{start.verse_label}"
        )
        if isinstance(reference, VerseRef):
            return prefix
        end = reference.end
        if end.book != anchor.book:
            return format_reference(reference)
        suffix = (
            str(end.verse)
            if end.chapter == start.chapter
            else f"{end.chapter}:{end.verse_label}"
        )
        return f"{prefix}-{suffix}"

    def render(passage: Passage) -> str:
        if isinstance(passage, BookPassage):
            return book_name(passage.book)
        if isinstance(passage, ChapterPassage):
            start = f"{book_name(passage.book)} {passage.start_chapter}"
            return (
                start
                if passage.end_chapter is None
                else f"{start}-{passage.end_chapter}"
            )
        if isinstance(passage, VersePassage):
            if not compact_ranges or len(passage.selections) == 1:
                return ",".join(format_reference(item) for item in passage.selections)
            first = passage.selections[0]
            anchor = _reference_start(first)
            return ",".join(
                (
                    format_reference(first),
                    *(format_relative(item, anchor) for item in passage.selections[1:]),
                )
            )
        if isinstance(passage, PassageSequence):
            return "; ".join(render(item) for item in passage.passages)
        raise TypeError("value must be a passage")

    return render(value)


def _normalize_format_language(
    language: BibleLanguageEnum | str | None,
) -> BibleLanguageEnum:
    if language is None:
        return BibleLanguageEnum.ENGLISH
    if isinstance(language, BibleLanguageEnum):
        return language
    if isinstance(language, str):
        return BibleLanguageEnum.parse(language)
    raise TypeError("language must be a BibleLanguageEnum, string, or None")


def _book_from_wire(value: object) -> BibleBookEnum:
    if not isinstance(value, str) or not value.strip():
        raise TypeError("book must be a non-empty string")
    token = value.strip()
    try:
        return BibleBookEnum.from_abbreviation(token)
    except ValueError:
        normalized = token.casefold()
        for book in BibleBookEnum:
            if normalized in {book.name.casefold(), book.full_name.casefold()}:
                return book
    raise ValueError(f"unknown Bible book: {value!r}")


def _integer_from_wire(
    data: Mapping[str, object],
    primary_key: str,
    alternate_key: str,
) -> int:
    value = data.get(primary_key, data.get(alternate_key))
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{primary_key} must be an integer")
    return value


def _reference_to_dict(value: Reference) -> dict[str, object]:
    return value.to_dict()


def _reference_from_dict(value: object) -> Reference:
    if not isinstance(value, Mapping):
        raise TypeError("reference data must be a mapping")
    reference_type = value.get("type")
    if reference_type == "verse":
        subdivision = value.get("subdivision")
        if subdivision is not None and not isinstance(subdivision, str):
            raise TypeError("subdivision must be a string")
        verse_reference = VerseRef(
            _book_from_wire(value.get("book")),
            _integer_from_wire(value, "chapter", "chapter"),
            _integer_from_wire(value, "verse", "verse"),
            subdivision,
        )
        _validate_reference(verse_reference)
        return verse_reference
    if reference_type == "range":
        start = _reference_from_dict(value.get("start"))
        end = _reference_from_dict(value.get("end"))
        if not isinstance(start, VerseRef) or not isinstance(end, VerseRef):
            raise TypeError("range endpoints must be verse dictionaries")
        range_reference = VerseRangeRef(start, end)
        _validate_reference(range_reference)
        return range_reference
    raise ValueError(f"unknown reference type: {reference_type!r}")


__all__ = [
    "BookPassage",
    "ChapterPassage",
    "MAX_REFERENCE_NUMBER",
    "Passage",
    "PassageParser",
    "PassageSequence",
    "ReferenceParserLike",
    "VersePassage",
    "format_passage",
    "parse_passage",
    "parse_passage_detailed",
    "parse_passage_result",
    "passage_from_dict",
]
