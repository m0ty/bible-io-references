from enum import Enum
import re
import warnings


class BibleLanguageEnum(Enum):
    """Supported languages for localized parsing."""

    _code: str
    _identifier_prefix: str
    _aliases: tuple[str, ...]

    def __new__(
        cls,
        display_name: str,
        code: str,
        identifier_prefix: str,
        *aliases: str,
    ) -> "BibleLanguageEnum":
        obj = object.__new__(cls)
        obj._value_ = display_name
        obj._code = code
        obj._identifier_prefix = identifier_prefix
        obj._aliases = tuple(alias.casefold() for alias in aliases)
        return obj

    AUTO = ("Auto", "auto", "auto", "all", "global")
    ARABIC = ("Arabic", "ar", "arb")
    CHINESE = ("Chinese", "zh", "zho")
    ENGLISH = ("English", "en", "eng")
    ESPERANTO = ("Esperanto", "eo", "epo")
    FINNISH = ("Finnish", "fi", "fin")
    FRENCH = ("French", "fr", "fra")
    GERMAN = ("German", "de", "deu")
    GREEK = ("Greek", "el", "ell")
    HEBREW = ("Hebrew", "he", "heb")
    HINDI = ("Hindi", "hi", "hin")
    INDONESIAN = ("Indonesian", "id", "ind")
    KOREAN = ("Korean", "ko", "kor")
    PORTUGUESE = ("Portuguese", "pt", "por")
    ROMANIAN = ("Romanian", "ro", "ron")
    RUSSIAN = ("Russian", "ru", "rus")
    SPANISH = ("Spanish", "es", "spa")
    TAGALOG = ("Tagalog", "tl", "tgl", "fil")
    VIETNAMESE = ("Vietnamese", "vi", "vie")

    def __str__(self) -> str:
        return str(self.value)

    @property
    def code(self) -> str:
        return self._code

    @property
    def identifier_prefix(self) -> str:
        return self._identifier_prefix

    @property
    def aliases(self) -> tuple[str, ...]:
        return (
            self.name.casefold(),
            self.value.casefold(),
            self.code.casefold(),
            self.identifier_prefix.casefold(),
            *self._aliases,
        )

    @property
    def is_parsing_supported(self) -> bool:
        """Whether bundled book-name data is available for this language."""
        return self in SUPPORTED_PARSING_LANGUAGES

    @property
    def is_auto(self) -> bool:
        """Whether this member selects automatic language detection."""
        return self is BibleLanguageEnum.AUTO

    @classmethod
    def parse(cls, value: str) -> "BibleLanguageEnum":
        """Resolve a language name, code, or locale tag such as ``fr``,
        ``French``, ``fra`` or ``pt-BR``, ignoring case and surrounding
        whitespace.

        Raises:
            ValueError: If ``value`` is empty or names no known language.
        """
        if not isinstance(value, str) or not value.strip():
            raise ValueError("language must be a non-empty string")
        language = cls.try_parse(value)
        if language is None:
            raise ValueError(f"unknown language: {value!r}")
        return language

    @classmethod
    def try_parse(cls, value: str) -> "BibleLanguageEnum | None":
        """Like :meth:`parse`, but return ``None`` if empty or unknown."""
        if not isinstance(value, str):
            return None
        normalized = value.strip().casefold()
        if not normalized:
            return None
        identifier_prefix = re.split(r"[-_]", normalized, maxsplit=1)[0]
        for lang in cls:
            if normalized in lang.aliases:
                return lang
            locale_prefixes = {
                lang.code.casefold(),
                lang.identifier_prefix.casefold(),
                *(alias.casefold() for alias in lang._aliases),
            }
            if (
                identifier_prefix != normalized
                and lang is not cls.AUTO
                and identifier_prefix in locale_prefixes
            ):
                return lang
        return None

    @classmethod
    def from_str(cls, value: str) -> "BibleLanguageEnum":
        """Resolve a language name, code, or locale tag.

        .. deprecated:: Use :meth:`parse` instead.
        """
        warnings.warn(
            "BibleLanguageEnum.from_str() is deprecated; use parse()",
            DeprecationWarning,
            stacklevel=2,
        )
        return cls.parse(value)


SUPPORTED_PARSING_LANGUAGES: tuple[BibleLanguageEnum, ...] = (
    BibleLanguageEnum.AUTO,
    BibleLanguageEnum.ARABIC,
    BibleLanguageEnum.CHINESE,
    BibleLanguageEnum.ENGLISH,
    BibleLanguageEnum.FRENCH,
    BibleLanguageEnum.GERMAN,
    BibleLanguageEnum.HEBREW,
    BibleLanguageEnum.HINDI,
    BibleLanguageEnum.INDONESIAN,
    BibleLanguageEnum.KOREAN,
    BibleLanguageEnum.PORTUGUESE,
    BibleLanguageEnum.RUSSIAN,
    BibleLanguageEnum.SPANISH,
    BibleLanguageEnum.TAGALOG,
)

# Lowercase alias matching the sibling packages' registry spelling.
supported_parsing_languages = SUPPORTED_PARSING_LANGUAGES


__all__ = [
    "BibleLanguageEnum",
    "SUPPORTED_PARSING_LANGUAGES",
    "supported_parsing_languages",
]
