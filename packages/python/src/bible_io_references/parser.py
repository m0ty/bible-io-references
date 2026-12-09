"""Reusable, configurable parsing for Bible verse references."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Callable, Generic, Iterable, Mapping, TypeVar

from .bible_book_enums import BibleBookEnum
from .language_enums import BibleLanguageEnum
from .languages import BOOK_ABBREVIATIONS_BY_LANGUAGE, BOOK_NAMES_BY_LANGUAGE
from .languages.english import BOOK_ALIASES as ENGLISH_BOOK_ALIASES
from .normalization import normalize_for_parsing, normalize_reference_input
from .references import (
    MAX_CHAPTER_NUMBER,
    MAX_VERSE_NUMBER,
    ParseVerseRefError,
    Reference,
    ReferenceParseErrorCode,
    VerseRangeRef,
    VerseRef,
)


AUTO_LANGUAGE_PRECEDENCE: tuple[str, ...] = (
    "ar",
    "zh",
    "fr",
    "de",
    "he",
    "hi",
    "id",
    "ko",
    "pt",
    "ru",
    "es",
    "tl",
)


class ReferenceAmbiguityPolicy(str, Enum):
    """How a parser handles aliases that identify distinct books."""

    PREFER_LANGUAGE_PRIORITY = "prefer_language_priority"
    REJECT = "reject"

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class ReferenceBookCandidate:
    """One possible interpretation of a parsed book token."""

    book: BibleBookEnum
    alias: str
    language: BibleLanguageEnum | None
    is_custom: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "book": self.book.abbreviation,
            "alias": self.alias,
            "language": None if self.language is None else self.language.code,
            "custom": self.is_custom,
        }


@dataclass(frozen=True, slots=True)
class ReferenceBookTokenMatch:
    """Resolution details for one explicit source book token."""

    input: str
    selected: ReferenceBookCandidate
    alternatives: tuple[ReferenceBookCandidate, ...] = ()

    @property
    def detected_language(self) -> BibleLanguageEnum | None:
        return self.selected.language

    @property
    def is_ambiguous(self) -> bool:
        return any(
            candidate.book != self.selected.book for candidate in self.alternatives
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "input": self.input,
            "selected": self.selected.to_dict(),
            "alternatives": [candidate.to_dict() for candidate in self.alternatives],
        }


@dataclass(frozen=True, slots=True)
class ReferenceParseMetadata:
    """Normalization and book-resolution metadata for a successful parse."""

    normalized_input: str
    book_matches: tuple[ReferenceBookTokenMatch, ...] = ()

    @property
    def detected_languages(self) -> tuple[BibleLanguageEnum, ...]:
        result: list[BibleLanguageEnum] = []
        for match in self.book_matches:
            language = match.detected_language
            if language is not None and language not in result:
                result.append(language)
        return tuple(result)

    @property
    def detected_language(self) -> BibleLanguageEnum | None:
        languages = self.detected_languages
        return languages[0] if len(languages) == 1 else None

    @property
    def alternate_matches(self) -> tuple[ReferenceBookCandidate, ...]:
        return tuple(
            candidate for match in self.book_matches for candidate in match.alternatives
        )

    @property
    def has_ambiguity(self) -> bool:
        return any(match.is_ambiguous for match in self.book_matches)

    def to_dict(self) -> dict[str, object]:
        return {
            "normalizedInput": self.normalized_input,
            "detectedLanguage": (
                None if self.detected_language is None else self.detected_language.code
            ),
            "detectedLanguages": [
                language.code for language in self.detected_languages
            ],
            "bookMatches": [match.to_dict() for match in self.book_matches],
        }


T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Parsed(Generic[T]):
    """A successfully parsed value paired with detection metadata."""

    value: T
    metadata: ReferenceParseMetadata


class ParseResult(Generic[T]):
    """Base class for non-throwing parse results."""

    @property
    def is_success(self) -> bool:
        raise NotImplementedError

    @property
    def value_or_none(self) -> T | None:
        raise NotImplementedError

    @property
    def error_or_none(self) -> ParseVerseRefError | None:
        raise NotImplementedError

    @property
    def metadata_or_none(self) -> ReferenceParseMetadata | None:
        raise NotImplementedError

    # Dart-compatible spellings are useful when porting applications.
    value_or_null = value_or_none
    error_or_null = error_or_none
    metadata_or_null = metadata_or_none


@dataclass(frozen=True, slots=True)
class ParseSuccess(ParseResult[T]):
    """A successful non-throwing parse."""

    value: T
    metadata: ReferenceParseMetadata = ReferenceParseMetadata("")

    @property
    def is_success(self) -> bool:
        return True

    @property
    def value_or_none(self) -> T:
        return self.value

    @property
    def error_or_none(self) -> None:
        return None

    @property
    def metadata_or_none(self) -> ReferenceParseMetadata:
        return self.metadata

    value_or_null = value_or_none
    error_or_null = error_or_none
    metadata_or_null = metadata_or_none


@dataclass(frozen=True, slots=True)
class ParseFailure(ParseResult[T]):
    """A failed non-throwing parse."""

    error: ParseVerseRefError

    @property
    def is_success(self) -> bool:
        return False

    @property
    def value_or_none(self) -> None:
        return None

    @property
    def error_or_none(self) -> ParseVerseRefError:
        return self.error

    @property
    def metadata_or_none(self) -> None:
        return None

    value_or_null = value_or_none
    error_or_null = error_or_none
    metadata_or_null = metadata_or_none


# The chapter starts a whole number (``(?<![0-9])``).  A match that began
# inside a number would also match from its first digit, which is tried
# earlier, so this only spares the lazy book group from backtracking through
# every digit of a long number.
_VERSE_PATTERN = re.compile(
    r"^(?P<book>.+?)(?<![0-9])(?P<chapter>[0-9]+)\s*[:.]\s*(?P<verse>[0-9]+[a-zA-Z]?)$"
)
_RANGE_PATTERN = re.compile(
    r"^(?P<book>.+?)(?<![0-9])(?P<chapter>[0-9]+)\s*[:.]\s*(?P<verse>[0-9]+[a-zA-Z]?)\s*"
    r"-\s*(?P<end>.+)$"
)
_CHAPTER_VERSE_PATTERN = re.compile(
    r"^(?P<chapter>[0-9]+)\s*[:.]\s*(?P<verse>[0-9]+[a-zA-Z]?)$"
)
_BOOK_CHAPTER_VERSE_PATTERN = re.compile(
    r"^(?P<book>.+?)(?<![0-9])(?P<chapter>[0-9]+)\s*[:.]\s*(?P<verse>[0-9]+[a-zA-Z]?)$"
)
_ASCII_DIGITS = re.compile(r"^[0-9]+[a-zA-Z]?$")
_CHAPTER_VERSE_SEARCH = re.compile(r"[0-9]\s*[:.]\s*[0-9]")


def _fullmatch_reference(pattern: re.Pattern[str], value: str) -> re.Match[str] | None:
    """Match a pattern that needs ``chapter:verse``, failing fast without one.

    The patterns' lazy book group backtracks through every digit of a long
    number, so input without a chapter and verse is rejected before trying.
    """

    if _CHAPTER_VERSE_SEARCH.search(value) is None:
        return None
    return pattern.fullmatch(value)


def _alias_keys(value: str) -> tuple[str, ...]:
    normalized = " ".join(normalize_reference_input(value).split()).casefold()
    without_periods = normalized.replace(".", "")
    keys = (normalized, without_periods, without_periods.replace(" ", ""))
    return tuple(dict.fromkeys(key for key in keys if key))


# A spelled-out, ordinal, or Roman book number in front of a book name.
_LEADING_ORDINAL = re.compile(
    r"^(first|second|third|fourth|1st|2nd|3rd|4th|iii|ii|iv|i)\.? +(?=[^ ])"
)
_LEADING_ORDINAL_NUMBERS = {
    "first": 1,
    "1st": 1,
    "i": 1,
    "second": 2,
    "2nd": 2,
    "ii": 2,
    "third": 3,
    "3rd": 3,
    "iii": 3,
    "fourth": 4,
    "4th": 4,
    "iv": 4,
}
_TRAILING_SPACED_NUMBER = re.compile(r"\s[0-9]+$")


def _lookup_keys(value: str) -> tuple[str, ...]:
    """Return the keys tried when resolving a book token typed by a user.

    A token ending in whitespace and a number, such as ``Ps 2``, reads as a
    book followed by a chapter.  It therefore matches only aliases spelled
    with that space (``Psalm 151``), never a compact alias such as ``PS2``
    whose number is part of the name.
    """

    normalized = " ".join(normalize_reference_input(value).split()).casefold()
    without_periods = normalized.replace(".", "")
    keys = [normalized, without_periods]
    if _TRAILING_SPACED_NUMBER.search(without_periods) is None:
        keys.append(without_periods.replace(" ", ""))
    return tuple(dict.fromkeys(key for key in keys if key))


def _canonical_book_index(book: BibleBookEnum) -> int:
    return _BOOK_INDEX[book]


_BOOK_INDEX = {book: index for index, book in enumerate(BibleBookEnum)}


def _normalize_language(
    language: BibleLanguageEnum | str | None,
) -> BibleLanguageEnum:
    if language is None:
        return BibleLanguageEnum.AUTO
    if isinstance(language, BibleLanguageEnum):
        return language
    if isinstance(language, str):
        return BibleLanguageEnum.parse(language)
    raise ValueError("language must be a BibleLanguageEnum, string, or None")


def _parse_number(token: str, component: str, maximum: int) -> int:
    try:
        value = int(token)
    except ValueError as error:
        raise ParseVerseRefError(
            code=ReferenceParseErrorCode.INVALID_NUMERIC_TOKEN,
            details=f"{component} token {token!r} is not an integer",
        ) from error
    if value <= 0:
        raise ParseVerseRefError(
            code=ReferenceParseErrorCode.NON_POSITIVE_NUMERIC_TOKEN,
            details=f"{component} must be greater than zero",
        )
    if value > maximum:
        raise ParseVerseRefError(
            code=ReferenceParseErrorCode.NUMERIC_TOKEN_OUT_OF_RANGE,
            details=f"{component} {value} exceeds the sanity limit {maximum}",
        )
    return value


class ReferenceParser:
    """Immutable, reusable reference parser with caller-supplied aliases."""

    standard: "ReferenceParser"

    def __init__(
        self,
        *,
        aliases: Mapping[str, BibleBookEnum] | None = None,
        aliases_by_language: Mapping[
            BibleLanguageEnum | str, Mapping[str, BibleBookEnum]
        ]
        | None = None,
        preferred_languages: Iterable[BibleLanguageEnum | str] = (),
        ambiguity_policy: ReferenceAmbiguityPolicy | str = (
            ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY
        ),
    ) -> None:
        self._aliases = self._validate_aliases(aliases or {})
        self._aliases_by_language = self._validate_localized_aliases(
            aliases_by_language or {}
        )
        self._preferred_languages = self._validate_preferred_languages(
            preferred_languages
        )
        self._ambiguity_policy = ReferenceAmbiguityPolicy(ambiguity_policy)
        self._language_priority = self._build_language_priority()
        self._candidates_by_key = self._build_candidate_index()
        # A generous bound on the letters and digits a book token can hold:
        # doubling covers characters that grow when case-folded, and the
        # constant covers spelled-out book numbers such as ``fourth``.
        self._longest_book_token_length = (
            max(
                (
                    sum(1 for c in key if c > " " and c != ".")
                    for key in self._candidates_by_key
                ),
                default=0,
            )
            * 2
            + 8
        )

    @property
    def aliases(self) -> Mapping[str, BibleBookEnum]:
        return self._aliases

    @property
    def aliases_by_language(
        self,
    ) -> Mapping[BibleLanguageEnum, Mapping[str, BibleBookEnum]]:
        return self._aliases_by_language

    @property
    def preferred_languages(self) -> tuple[BibleLanguageEnum, ...]:
        return self._preferred_languages

    @property
    def ambiguity_policy(self) -> ReferenceAmbiguityPolicy:
        return self._ambiguity_policy

    @staticmethod
    def _validate_aliases(
        aliases: Mapping[str, BibleBookEnum],
    ) -> Mapping[str, BibleBookEnum]:
        result: dict[str, BibleBookEnum] = {}
        for alias, book in aliases.items():
            if not isinstance(alias, str) or not _alias_keys(alias):
                raise ValueError("custom aliases must contain a book token")
            if not isinstance(book, BibleBookEnum):
                raise TypeError("custom alias values must be BibleBookEnum members")
            result[alias] = book
        return MappingProxyType(result)

    @classmethod
    def _validate_localized_aliases(
        cls,
        aliases: Mapping[BibleLanguageEnum | str, Mapping[str, BibleBookEnum]],
    ) -> Mapping[BibleLanguageEnum, Mapping[str, BibleBookEnum]]:
        result: dict[BibleLanguageEnum, Mapping[str, BibleBookEnum]] = {}
        for raw_language, language_aliases in aliases.items():
            language = _normalize_language(raw_language)
            if language is BibleLanguageEnum.AUTO:
                raise ValueError("language-specific aliases cannot use auto mode")
            result[language] = cls._validate_aliases(language_aliases)
        return MappingProxyType(result)

    @staticmethod
    def _validate_preferred_languages(
        languages: Iterable[BibleLanguageEnum | str],
    ) -> tuple[BibleLanguageEnum, ...]:
        result: list[BibleLanguageEnum] = []
        for raw_language in languages:
            language = _normalize_language(raw_language)
            if language is BibleLanguageEnum.AUTO:
                raise ValueError("preferred languages must be concrete languages")
            if language not in result:
                result.append(language)
        return tuple(result)

    def _build_language_priority(self) -> tuple[BibleLanguageEnum, ...]:
        result: list[BibleLanguageEnum] = []

        def add(language: BibleLanguageEnum) -> None:
            if language is not BibleLanguageEnum.AUTO and language not in result:
                result.append(language)

        for language in self._preferred_languages:
            add(language)
        add(BibleLanguageEnum.ENGLISH)
        for code in AUTO_LANGUAGE_PRECEDENCE:
            add(BibleLanguageEnum.parse(code))
        for language in BibleLanguageEnum:
            if language.is_parsing_supported:
                add(language)
        for language in self._aliases_by_language:
            add(language)
        return tuple(result)

    def _build_candidate_index(self) -> dict[str, tuple[ReferenceBookCandidate, ...]]:
        index: dict[str, list[ReferenceBookCandidate]] = {}

        def register(
            alias: str,
            book: BibleBookEnum,
            language: BibleLanguageEnum | None,
            *,
            custom: bool = False,
        ) -> None:
            candidate = ReferenceBookCandidate(book, alias, language, custom)
            for key in _alias_keys(alias):
                candidates = index.setdefault(key, [])
                identity = (book, language, custom)
                if all(
                    (item.book, item.language, item.is_custom) != identity
                    for item in candidates
                ):
                    candidates.append(candidate)

        for book in BibleBookEnum:
            register(book.full_name, book, BibleLanguageEnum.ENGLISH)
            register(book.abbreviation, book, BibleLanguageEnum.ENGLISH)
        for book, terms in ENGLISH_BOOK_ALIASES.items():
            for term in terms:
                register(term, book, BibleLanguageEnum.ENGLISH)
        for language in BibleLanguageEnum:
            if language in (BibleLanguageEnum.AUTO, BibleLanguageEnum.ENGLISH):
                continue
            names = BOOK_NAMES_BY_LANGUAGE.get(language.code, {})
            abbreviations = BOOK_ABBREVIATIONS_BY_LANGUAGE.get(language.code, {})
            for book, terms in names.items():
                for term in terms:
                    register(term, book, language)
            for book, terms in abbreviations.items():
                for term in terms:
                    register(term, book, language)
        for alias, book in self._aliases.items():
            register(alias, book, None, custom=True)
        for language, aliases in self._aliases_by_language.items():
            for alias, book in aliases.items():
                register(alias, book, language, custom=True)
        return {key: tuple(candidates) for key, candidates in index.items()}

    def _validate_language(self, language: BibleLanguageEnum) -> None:
        if language in (BibleLanguageEnum.AUTO, BibleLanguageEnum.ENGLISH):
            return
        if language.is_parsing_supported or language in self._aliases_by_language:
            return
        raise ParseVerseRefError(
            code=ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE,
            details=f"unsupported language code: {language.code}",
        )

    def _candidates_for_keys(
        self,
        keys: tuple[str, ...],
        language: BibleLanguageEnum,
    ) -> tuple[ReferenceBookCandidate, ...]:
        for key in keys:
            key_candidates = self._candidates_by_key.get(key, ())
            if language is not BibleLanguageEnum.AUTO:
                key_candidates = tuple(
                    candidate
                    for candidate in key_candidates
                    if candidate.language is language
                    or (candidate.is_custom and candidate.language is None)
                )
            if key_candidates:
                return key_candidates
        return ()

    def _resolve_book(
        self,
        token: str,
        language: BibleLanguageEnum,
    ) -> ReferenceBookTokenMatch:
        display_token = token.strip()
        keys = _lookup_keys(display_token)
        if not keys:
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.EMPTY_BOOK_TOKEN,
                details="book token is empty after normalization",
            )
        candidates = self._candidates_for_keys(keys, language)
        if not candidates:
            # ``II Cor``, ``2nd Cor`` and ``Second Corinthians`` name ``2 Cor``.
            ordinal = _LEADING_ORDINAL.match(keys[0])
            if ordinal is not None:
                number = _LEADING_ORDINAL_NUMBERS[ordinal[1]]
                candidates = self._candidates_for_keys(
                    _lookup_keys(f"{number} {keys[0][ordinal.end() :]}"),
                    language,
                )
        if not candidates:
            target = (
                "known books"
                if language is BibleLanguageEnum.AUTO
                else (f"language {language.code}")
            )
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.UNKNOWN_BOOK,
                details=f"book token {display_token!r} did not match {target}",
            )

        def rank(candidate: ReferenceBookCandidate) -> tuple[int, int, int]:
            custom_rank = 0 if candidate.is_custom else 1
            if candidate.language is None:
                language_rank = -1
            else:
                try:
                    language_rank = self._language_priority.index(candidate.language)
                except ValueError:
                    language_rank = len(self._language_priority)
            return (custom_rank, language_rank, _canonical_book_index(candidate.book))

        ordered = tuple(sorted(candidates, key=rank))
        custom_candidates = tuple(item for item in ordered if item.is_custom)
        ambiguity_pool = custom_candidates or ordered
        distinct_books = {candidate.book for candidate in ambiguity_pool}
        if (
            self._ambiguity_policy is ReferenceAmbiguityPolicy.REJECT
            and len(distinct_books) > 1
        ):
            descriptions = ", ".join(
                f"{candidate.book.full_name} "
                f"({candidate.language.code if candidate.language else 'custom'})"
                for candidate in ambiguity_pool
            )
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.AMBIGUOUS_BOOK,
                details=f"book token {display_token!r} is ambiguous: {descriptions}",
            )
        return ReferenceBookTokenMatch(display_token, ordered[0], ordered[1:])

    @staticmethod
    def _checked_input(ref: str) -> str:
        if not isinstance(ref, str):
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.INVALID_REFERENCE_TYPE,
                details=f"reference must be a string, got {type(ref).__name__}",
            )
        normalized = normalize_for_parsing(ref)
        if not normalized:
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.EMPTY_REFERENCE,
                details="reference must not be empty",
            )
        return normalized

    def parse_detailed(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[Reference]:
        normalized = self._checked_input(ref)
        if _fullmatch_reference(_RANGE_PATTERN, normalized):
            parsed_range = self._parse_range_normalized(
                normalized, _normalize_language(language)
            )
            return Parsed(parsed_range.value, parsed_range.metadata)
        parsed_verse = self._parse_verse_normalized(
            normalized, _normalize_language(language)
        )
        return Parsed(parsed_verse.value, parsed_verse.metadata)

    def parse(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Reference:
        return self.parse_detailed(ref, language=language).value

    def try_parse(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Reference | None:
        try:
            return self.parse(ref, language=language)
        except (ParseVerseRefError, ValueError):
            return None

    def parse_result(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[Reference]:
        return self._capture(lambda: self.parse_detailed(ref, language=language))

    def parse_verse_detailed(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[VerseRef]:
        normalized = self._checked_input(ref)
        return self._parse_verse_normalized(normalized, _normalize_language(language))

    def parse_verse(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> VerseRef:
        return self.parse_verse_detailed(ref, language=language).value

    def try_parse_verse(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> VerseRef | None:
        try:
            return self.parse_verse(ref, language=language)
        except (ParseVerseRefError, ValueError):
            return None

    def parse_verse_result(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[VerseRef]:
        return self._capture(lambda: self.parse_verse_detailed(ref, language=language))

    def parse_range_detailed(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[VerseRangeRef]:
        normalized = self._checked_input(ref)
        return self._parse_range_normalized(normalized, _normalize_language(language))

    def parse_range(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> VerseRangeRef:
        return self.parse_range_detailed(ref, language=language).value

    def try_parse_range(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> VerseRangeRef | None:
        try:
            return self.parse_range(ref, language=language)
        except (ParseVerseRefError, ValueError):
            return None

    def parse_range_result(
        self,
        ref: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[VerseRangeRef]:
        return self._capture(lambda: self.parse_range_detailed(ref, language=language))

    def parse_book_detailed(
        self,
        token: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> Parsed[BibleBookEnum]:
        normalized = self._checked_input(token)
        parsed_language = _normalize_language(language)
        self._validate_language(parsed_language)
        match = self._resolve_book(normalized, parsed_language)
        return Parsed(
            match.selected.book,
            ReferenceParseMetadata(normalized, (match,)),
        )

    def parse_book(
        self,
        token: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> BibleBookEnum:
        return self.parse_book_detailed(token, language=language).value

    def try_parse_book(
        self,
        token: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> BibleBookEnum | None:
        """Resolve a book name or abbreviation on its own, such as ``1 Cor``.

        Returns ``None`` when ``token`` matches no book for ``language``, is
        ambiguous under :attr:`ReferenceAmbiguityPolicy.REJECT`, or
        ``language`` is unknown or unsupported.
        """

        try:
            return self.parse_book(token, language=language)
        except (ParseVerseRefError, ValueError):
            return None

    def parse_book_result(
        self,
        token: str,
        language: BibleLanguageEnum | str | None = BibleLanguageEnum.AUTO,
    ) -> ParseResult[BibleBookEnum]:
        """Resolve a book token without raising, keeping its metadata."""

        return self._capture(lambda: self.parse_book_detailed(token, language=language))

    def _parse_verse_normalized(
        self,
        normalized: str,
        language: BibleLanguageEnum,
    ) -> Parsed[VerseRef]:
        self._validate_language(language)
        if _fullmatch_reference(_RANGE_PATTERN, normalized):
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.PATTERN_MISMATCH,
                details="expected a single verse, found range syntax",
            )
        match = _fullmatch_reference(_VERSE_PATTERN, normalized)
        if match is None:
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.PATTERN_MISMATCH,
                details=f"reference {normalized!r} does not match expected format",
            )
        chapter = _parse_number(match.group("chapter"), "chapter", MAX_CHAPTER_NUMBER)
        verse, subdivision = _parse_verse_token(match.group("verse"), "verse")
        book_match = self._resolve_book(match.group("book"), language)
        return Parsed(
            VerseRef(book_match.selected.book, chapter, verse, subdivision),
            ReferenceParseMetadata(normalized, (book_match,)),
        )

    def _parse_range_normalized(
        self,
        normalized: str,
        language: BibleLanguageEnum,
    ) -> Parsed[VerseRangeRef]:
        self._validate_language(language)
        match = _fullmatch_reference(_RANGE_PATTERN, normalized)
        if match is None:
            raise ParseVerseRefError(
                code=ReferenceParseErrorCode.PATTERN_MISMATCH,
                details=f"reference {normalized!r} does not match expected range format",
            )
        start_chapter = _parse_number(
            match.group("chapter"), "start chapter", MAX_CHAPTER_NUMBER
        )
        start_verse, start_subdivision = _parse_verse_token(
            match.group("verse"), "start verse"
        )
        start_match = self._resolve_book(match.group("book"), language)
        start = VerseRef(
            start_match.selected.book, start_chapter, start_verse, start_subdivision
        )
        end_expression = match.group("end").strip()
        book_matches = [start_match]

        if _ASCII_DIGITS.fullmatch(end_expression):
            end_book = start.book
            end_chapter = start.chapter
            end_verse_token = end_expression
        else:
            coordinate_match = _CHAPTER_VERSE_PATTERN.fullmatch(end_expression)
            if coordinate_match is not None:
                end_book = start.book
                end_chapter = _parse_number(
                    coordinate_match.group("chapter"),
                    "end chapter",
                    MAX_CHAPTER_NUMBER,
                )
                end_verse_token = coordinate_match.group("verse")
            else:
                endpoint_match = _fullmatch_reference(
                    _BOOK_CHAPTER_VERSE_PATTERN, end_expression
                )
                if endpoint_match is None:
                    raise ParseVerseRefError(
                        code=ReferenceParseErrorCode.PATTERN_MISMATCH,
                        details=f"range end {end_expression!r} does not match expected format",
                    )
                end_match = self._resolve_book(endpoint_match.group("book"), language)
                book_matches.append(end_match)
                end_book = end_match.selected.book
                end_chapter = _parse_number(
                    endpoint_match.group("chapter"),
                    "end chapter",
                    MAX_CHAPTER_NUMBER,
                )
                end_verse_token = endpoint_match.group("verse")
        end_verse, end_subdivision = _parse_verse_token(end_verse_token, "end verse")
        end = VerseRef(end_book, end_chapter, end_verse, end_subdivision)
        if start >= end:
            code = (
                ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING
                if start.book is end.book
                else ReferenceParseErrorCode.CROSS_BOOK_RANGE_NOT_ASCENDING
            )
            raise ParseVerseRefError(
                code=code,
                details=f"range end {end} must come after start {start}",
            )
        return Parsed(
            VerseRangeRef(start, end),
            ReferenceParseMetadata(normalized, tuple(book_matches)),
        )

    @staticmethod
    def _capture(operation: Callable[[], Parsed[T]]) -> ParseResult[T]:
        try:
            parsed = operation()
        except ParseVerseRefError as error:
            return ParseFailure(error)
        except ValueError as error:
            return ParseFailure(
                ParseVerseRefError(
                    code=ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE,
                    details=str(error),
                )
            )
        return ParseSuccess(parsed.value, parsed.metadata)


ReferenceParser.standard = ReferenceParser()


def _build_auto_collisions() -> dict[str, tuple[BibleBookEnum, ...]]:
    """Return collisions between language packs used by AUTO mode.

    Deliberate ambiguities inside one concrete language are exposed through
    parse metadata and the language-table audit instead of this cross-language
    compatibility registry.
    """
    result: dict[str, tuple[BibleBookEnum, ...]] = {}
    parser = ReferenceParser.standard
    for key, candidates in parser._candidates_by_key.items():
        if any(candidate.is_custom for candidate in candidates):
            continue
        languages = {
            candidate.language
            for candidate in candidates
            if candidate.language is not None
        }
        if len(languages) <= 1:
            continue
        books = tuple(
            sorted({item.book for item in candidates}, key=_canonical_book_index)
        )
        if len(books) > 1:
            result[key] = books
    return dict(sorted(result.items()))


AUTO_LANGUAGE_COLLISIONS: Mapping[str, tuple[BibleBookEnum, ...]] = MappingProxyType(
    _build_auto_collisions()
)


__all__ = [
    "AUTO_LANGUAGE_COLLISIONS",
    "AUTO_LANGUAGE_PRECEDENCE",
    "ParseFailure",
    "ParseResult",
    "ParseSuccess",
    "Parsed",
    "ReferenceAmbiguityPolicy",
    "ReferenceBookCandidate",
    "ReferenceBookTokenMatch",
    "ReferenceParseMetadata",
    "ReferenceParser",
]


def _parse_verse_token(token: str, component: str = "verse") -> tuple[int, str | None]:
    match = re.fullmatch(r"([0-9]+)([a-zA-Z]?)", token)
    if match is None:
        raise ParseVerseRefError(code=ReferenceParseErrorCode.PATTERN_MISMATCH)
    return (
        _parse_number(match[1], component, MAX_VERSE_NUMBER),
        match[2].lower() or None,
    )
