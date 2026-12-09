import warnings
from collections.abc import Mapping
from enum import Enum
from types import MappingProxyType


class ParseBibleBookError(ValueError):
    """Error raised when parsing an unknown or unsupported abbreviation."""

    def __str__(self) -> str:
        """Return the human-friendly error message.

        Returns:
            str: A short description indicating the abbreviation was invalid.
        """
        return "invalid Bible book abbreviation"


class BibleBookEnum(Enum):
    """Enumeration of Bible books with abbreviations and standard names."""

    # --- Protestant (66) --- Generated from data/reference-data.json.
    Genesis = ("gn", "Genesis")
    Exodus = ("ex", "Exodus")
    Leviticus = ("lv", "Leviticus")
    Numbers = ("nm", "Numbers")
    Deuteronomy = ("dt", "Deuteronomy")
    Joshua = ("js", "Joshua")
    Judges = ("jud", "Judges")
    Ruth = ("rt", "Ruth")
    FirstSamuel = ("1sm", "1 Samuel")
    SecondSamuel = ("2sm", "2 Samuel")
    FirstKings = ("1kgs", "1 Kings")
    SecondKings = ("2kgs", "2 Kings")
    FirstChronicles = ("1ch", "1 Chronicles")
    SecondChronicles = ("2ch", "2 Chronicles")
    Ezra = ("ezr", "Ezra")
    Nehemiah = ("ne", "Nehemiah")
    Esther = ("et", "Esther")
    Job = ("job", "Job")
    Psalms = ("ps", "Psalms")
    Proverbs = ("prv", "Proverbs")
    Ecclesiastes = ("ec", "Ecclesiastes")
    SongOfSolomon = ("so", "Song of Solomon")
    Isaiah = ("is", "Isaiah")
    Jeremiah = ("jr", "Jeremiah")
    Lamentations = ("lm", "Lamentations")
    Ezekiel = ("ez", "Ezekiel")
    Daniel = ("dn", "Daniel")
    Hosea = ("ho", "Hosea")
    Joel = ("jl", "Joel")
    Amos = ("am", "Amos")
    Obadiah = ("ob", "Obadiah")
    Jonah = ("jon", "Jonah")
    Micah = ("mi", "Micah")
    Nahum = ("na", "Nahum")
    Habakkuk = ("hk", "Habakkuk")
    Zephaniah = ("zp", "Zephaniah")
    Haggai = ("hg", "Haggai")
    Zechariah = ("zc", "Zechariah")
    Malachi = ("ml", "Malachi")
    Matthew = ("mt", "Matthew")
    Mark = ("mk", "Mark")
    Luke = ("lk", "Luke")
    John = ("jo", "John")
    Acts = ("act", "Acts")
    Romans = ("rm", "Romans")
    FirstCorinthians = ("1co", "1 Corinthians")
    SecondCorinthians = ("2co", "2 Corinthians")
    Galatians = ("gl", "Galatians")
    Ephesians = ("eph", "Ephesians")
    Philippians = ("ph", "Philippians")
    Colossians = ("cl", "Colossians")
    FirstThessalonians = ("1ts", "1 Thessalonians")
    SecondThessalonians = ("2ts", "2 Thessalonians")
    FirstTimothy = ("1tm", "1 Timothy")
    SecondTimothy = ("2tm", "2 Timothy")
    Titus = ("tt", "Titus")
    Philemon = ("phm", "Philemon")
    Hebrews = ("hb", "Hebrews")
    James = ("jm", "James")
    FirstPeter = ("1pe", "1 Peter")
    SecondPeter = ("2pe", "2 Peter")
    FirstJohn = ("1jo", "1 John")
    SecondJohn = ("2jo", "2 John")
    ThirdJohn = ("3jo", "3 John")
    Jude = ("jd", "Jude")
    Revelation = ("re", "Revelation")
    Tobit = ("tb", "Tobit")
    Judith = ("jdt", "Judith")
    Wisdom = ("ws", "Wisdom")
    Sirach = ("sir", "Sirach")
    Baruch = ("bar", "Baruch")
    FirstMaccabees = ("1mc", "1 Maccabees")
    SecondMaccabees = ("2mc", "2 Maccabees")
    EstherAdditions = ("etg", "Esther (Greek)")
    DanielSongOfThree = ("dn3", "Daniel (Song of Three)")
    DanielSusanna = ("dns", "Daniel (Susanna)")
    DanielBelAndTheDragon = ("dnb", "Daniel (Bel and the Dragon)")
    FirstEsdras = ("1es", "1 Esdras")
    SecondEsdras = ("2es", "2 Esdras")
    PrayerOfManasseh = ("pmn", "Prayer of Manasseh")
    Psalm151 = ("ps151", "Psalm 151")
    ThirdMaccabees = ("3mc", "3 Maccabees")
    FourthMaccabees = ("4mc", "4 Maccabees")

    @property
    def full_name(self) -> str:
        """Return the standard English name for the Bible book.

        Returns:
            str: The full name associated with the enumeration member.
        """
        return self.value[1]

    @property
    def abbreviation(self) -> str:
        """Return the package's compact wire abbreviation."""
        return self.value[0]

    def as_str(self) -> str:
        """Return the compact abbreviation for the Bible book.

        .. deprecated:: Use :attr:`abbreviation` instead.
        """
        warnings.warn(
            "BibleBookEnum.as_str() is deprecated; use .abbreviation",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.abbreviation

    def __str__(self) -> str:
        """Return the abbreviation string representation.

        Returns:
            str: The short abbreviation used as the canonical string form.
        """
        return self.abbreviation

    @classmethod
    def from_abbreviation(cls, abbreviation: str) -> "BibleBookEnum":
        """Return the book for a compact abbreviation, ignoring case.

        Common codes include ``"gn"`` (Genesis), ``"mt"`` (Matthew), ``"jo"``
        (John) and ``"jon"`` (Jonah; the earlier code ``"jn"`` is still
        accepted, see :data:`LEGACY_BOOK_ABBREVIATIONS`).  Only compact codes
        are accepted here: use :meth:`parse` for names and OSIS/USFM codes, or
        :meth:`ReferenceParser.try_parse_book` for names as people type them.

        Raises:
            ParseBibleBookError: If ``abbreviation`` is not a known code.
        """
        book = cls.try_from_abbreviation(abbreviation)
        if book is None:
            raise ParseBibleBookError()
        return book

    @classmethod
    def try_from_abbreviation(cls, abbreviation: str) -> "BibleBookEnum | None":
        """Like :meth:`from_abbreviation`, but return ``None`` if unknown."""
        if not isinstance(abbreviation, str) or not abbreviation:
            return None
        return _ABBR_TO_BOOK.get(abbreviation.lower())

    @classmethod
    def from_str(cls, s: str) -> "BibleBookEnum":
        """Create an enum member from a compact abbreviation.

        .. deprecated:: Use :meth:`from_abbreviation` instead.
        """
        warnings.warn(
            "BibleBookEnum.from_str() is deprecated; use from_abbreviation()",
            DeprecationWarning,
            stacklevel=2,
        )
        return cls.from_abbreviation(s)

    @classmethod
    def parse(cls, value: str) -> "BibleBookEnum":
        """Parse a compact code, English name, enum name, OSIS, or USFM code.

        Compact package codes take precedence, so ``"JUD"`` resolves to
        Judges; strict USFM lookup remains available separately and resolves
        that identifier to Jude.
        """
        if not isinstance(value, str) or not value.strip():
            raise ParseBibleBookError()
        value = value.strip()
        try:
            return cls.from_abbreviation(value)
        except ParseBibleBookError:
            pass
        folded = value.casefold()
        for book in cls:
            if folded in {book.full_name.casefold(), book.name.casefold()}:
                return book
        try:
            from .identifiers import (
                book_from_osis_identifier,
                book_from_usfm_identifier,
            )

            try:
                return book_from_osis_identifier(value)
            except ValueError:
                return book_from_usfm_identifier(value)
        except (ImportError, ValueError) as error:
            raise ParseBibleBookError() from error

    @property
    def osis_identifier(self) -> str:
        """Return the strict OSIS book identifier."""
        from .identifiers import osis_book_identifier

        return osis_book_identifier(self)

    @property
    def usfm_identifier(self) -> str:
        """Return the strict USFM book identifier."""
        from .identifiers import usfm_book_identifier

        return usfm_book_identifier(self)


# Build a fast lookup (once) after the Enum is defined
_ABBR_TO_BOOK: dict[str, BibleBookEnum] = {b.abbreviation: b for b in BibleBookEnum}

# Compact codes from earlier releases that are still accepted when reading
# stored data. Jonah was "jn" before it became "jon"; typed "Jn" is John.
LEGACY_BOOK_ABBREVIATIONS: Mapping[str, BibleBookEnum] = MappingProxyType(
    {"jn": BibleBookEnum.Jonah}
)
_ABBR_TO_BOOK.update(LEGACY_BOOK_ABBREVIATIONS)


__all__ = ["BibleBookEnum", "LEGACY_BOOK_ABBREVIATIONS", "ParseBibleBookError"]
