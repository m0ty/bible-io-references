package io.github.m0ty.bibleio.references

import java.util.regex.Matcher
import java.util.regex.Pattern

/** Parsing of OSIS and USFM reference identifiers. */
internal object MachineIdentifiers {
    private val osisReference: Pattern =
        Pattern.compile(
            """([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?""" +
                """(?:-([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?)?""",
        )

    private val usfmSameBookReference: Pattern =
        Pattern.compile("""([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?(?:-(?:([0-9]+):)?([0-9]+)([a-z])?)?""")

    private val usfmCrossBookReference: Pattern =
        Pattern.compile("""([A-Z1-4]{3})-([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?-([0-9]+):([0-9]+)([a-z])?""")

    fun fromOsis(identifier: String): Reference {
        val g = osisReference.matcher(identifier)
        if (!g.matches()) {
            throw ReferenceFormatException(
                "Invalid OSIS reference identifier; expected BOOK.CHAPTER.VERSE or " +
                    "BOOK.CHAPTER.VERSE-BOOK.CHAPTER.VERSE",
                identifier,
            )
        }
        val start = endpoint(identifier, "OSIS", g.group(1), g.group(2), g.group(3), g.group(4))
        if (g.group(5) == null) {
            return start
        }
        val end = endpoint(identifier, "OSIS", g.group(5), g.group(6), g.group(7), g.group(8))
        return checkedRange(start, end, identifier, "OSIS")
    }

    fun fromUsfm(identifier: String): Reference {
        val cross = usfmCrossBookReference.matcher(identifier)
        if (cross.matches()) {
            val start = endpoint(identifier, "USFM", cross.group(1), cross.group(3), cross.group(4), cross.group(5))
            val end = endpoint(identifier, "USFM", cross.group(2), cross.group(6), cross.group(7), cross.group(8))
            return checkedRange(start, end, identifier, "USFM")
        }
        val g: Matcher = usfmSameBookReference.matcher(identifier)
        if (!g.matches()) {
            throw ReferenceFormatException(
                "Invalid USFM reference identifier; expected BOOK CHAPTER:VERSE, " +
                    "BOOK CHAPTER:VERSE-VERSE, BOOK CHAPTER:VERSE-CHAPTER:VERSE, or " +
                    "BOOK-BOOK CHAPTER:VERSE-CHAPTER:VERSE",
                identifier,
            )
        }
        val book = g.group(1)
        val start = endpoint(identifier, "USFM", book, g.group(2), g.group(3), g.group(4))
        if (g.group(6) == null) {
            return start
        }
        val end = endpoint(identifier, "USFM", book, g.group(5) ?: g.group(2), g.group(6), g.group(7))
        return checkedRange(start, end, identifier, "USFM")
    }

    private fun endpoint(
        source: String,
        format: String,
        bookIdentifier: String,
        chapterToken: String,
        verseToken: String,
        subdivision: String?,
    ): VerseRef {
        val book =
            (
                if (format == "OSIS") {
                    BibleBook.fromOsisIdentifierOrNull(bookIdentifier)
                } else {
                    BibleBook.fromUsfmIdentifierOrNull(bookIdentifier)
                }
            ) ?: throw ReferenceFormatException(
                "Invalid $format reference identifier: unknown or non-canonical $format book identifier: " +
                    bookIdentifier,
                source,
            )
        val chapter = coordinate(chapterToken, Reference.MAX_CHAPTER_NUMBER)
        val verse = coordinate(verseToken, Reference.MAX_VERSE_NUMBER)
        if (chapter < 0 || verse < 0) {
            throw ReferenceFormatException(
                "Invalid $format reference identifier: chapter and verse must be between 1 and " +
                    "${Reference.MAX_CHAPTER_NUMBER}",
                source,
            )
        }
        return VerseRef(book, chapter, verse, subdivision?.get(0))
    }

    // Returns -1 for a number outside 1..maximum, however many digits it has.
    private fun coordinate(
        token: String,
        maximum: Int,
    ): Int {
        var value = 0
        for (digit in token) {
            value = value * 10 + (digit - '0')
            if (value > maximum) {
                return -1
            }
        }
        return if (value == 0) -1 else value
    }

    private fun checkedRange(
        start: VerseRef,
        end: VerseRef,
        source: String,
        format: String,
    ): VerseRangeRef {
        if (start >= end) {
            throw ReferenceFormatException("Invalid $format reference identifier: end must come after start", source)
        }
        return VerseRangeRef(start, end)
    }
}
