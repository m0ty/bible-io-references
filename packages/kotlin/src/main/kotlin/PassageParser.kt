package io.github.m0ty.bibleio.references

import java.util.Collections
import java.util.EnumSet
import java.util.regex.Pattern

/**
 * A reusable parser for whole books, chapters, verse lists and
 * semicolon-separated sequences of those.
 *
 * A parser is immutable after construction and safe to share between threads.
 *
 * ```kotlin
 * PassageParser().parse("John 3:16,18-20; Acts 2").displayString
 * // "John 3:16,18-20; Acts 2"
 * ```
 *
 * @property referenceParser The parser used for localized and caller-supplied
 * book aliases. Defaults to [ReferenceParser.standard].
 * @param singleChapterBooks Books in which a lone number is a verse of
 * chapter 1. Defaults to [defaultSingleChapterBooks].
 */
public class PassageParser
    @JvmOverloads
    constructor(
        public val referenceParser: ReferenceParser = ReferenceParser.standard,
        singleChapterBooks: Collection<BibleBook> = defaultSingleChapterBooks,
    ) {
        private val singleChapterSet: Set<BibleBook> =
            EnumSet.noneOf(BibleBook::class.java).also { it.addAll(singleChapterBooks) }

        /**
         * Books for which a bare number is interpreted as a verse in chapter
         * one, in canonical order.
         */
        public val singleChapterBooks: List<BibleBook> = Collections.unmodifiableList(ArrayList(singleChapterSet))

        /**
         * Parses a passage expression.
         *
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmOverloads
        public fun parse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Passage = core(text, language).getOrThrow()

        /** Parses a passage expression, returning `null` on failure. */
        @JvmOverloads
        public fun parseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Passage? = if (text == null) null else core(text, language).value

        /** Parses a passage expression without throwing and keeps the failure or metadata. */
        @JvmOverloads
        public fun parseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<Passage> = core(text, language)

        private fun core(
            text: String,
            language: BibleLanguage,
        ): ParseResult<Passage> {
            val normalized = ReferenceInputNormalizer.normalizeForParsing(text)
            (ParseSupport.emptyError(normalized) ?: referenceParser.validateLanguage(language))?.let {
                return ParseResult(it)
            }
            val segments = split(normalized, ';')
            for (index in segments.indices) {
                segments[index] = Text.trim(segments[index])
                if (segments[index].isEmpty()) {
                    return ParseResult(mismatch("passage sequence contains an empty expression"))
                }
            }
            val sink = ErrorSink()
            val passages = ArrayList<Passage>(segments.size)
            val matches = ArrayList<ReferenceBookTokenMatch>(segments.size)
            for (segment in segments) {
                passages.add(parseSegment(segment, language, matches, sink) ?: return ParseResult(sink.error!!))
            }
            return ParseResult(
                if (passages.size == 1) passages[0] else PassageSequence(passages),
                ReferenceParser.metadataFor(normalized, matches),
            )
        }

        private fun parseSegment(
            input: String,
            language: BibleLanguage,
            matches: MutableList<ReferenceBookTokenMatch>,
            sink: ErrorSink,
        ): Passage? {
            val parser = referenceParser
            val wholeBook = parser.resolveBookToken(input, language, sink)
            if (wholeBook != null) {
                matches.add(wholeBook)
                return BookPassage(wholeBook.selected.book)
            }
            if (sink.error!!.code != ReferenceParseErrorCode.UNKNOWN_BOOK) {
                return null
            }
            val split = splitBookAndBody(input, language, sink) ?: return null
            val match = split.match
            val body = split.body
            val book = match.selected.book
            val isSingleChapterBook = singleChapterSet.contains(book)
            val maximum = if (isSingleChapterBook) Reference.MAX_VERSE_NUMBER else Reference.MAX_CHAPTER_NUMBER
            val component = if (isSingleChapterBook) "verse" else "chapter"

            val chapter = chapterPattern.matcher(body)
            if (chapter.matches()) {
                val number = ParseSupport.number(chapter.group(1), component, maximum, sink)
                if (number == ParseSupport.FAILED) {
                    return null
                }
                matches.add(match)
                return if (isSingleChapterBook) VersePassage(VerseRef(book, 1, number)) else ChapterPassage(book, number)
            }

            val chapterRange = chapterRangePattern.matcher(body)
            if (chapterRange.matches()) {
                val start = ParseSupport.number(chapterRange.group(1), "start $component", maximum, sink)
                if (start == ParseSupport.FAILED) {
                    return null
                }
                val end = ParseSupport.number(chapterRange.group(2), "end $component", maximum, sink)
                if (end == ParseSupport.FAILED) {
                    return null
                }
                if (end <= start) {
                    sink.fail(
                        ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING,
                        "end $component must come after start $component",
                    )
                    return null
                }
                matches.add(match)
                return if (isSingleChapterBook) {
                    VersePassage(VerseRangeRef(VerseRef(book, 1, start), VerseRef(book, 1, end)))
                } else {
                    ChapterPassage(book, start, end)
                }
            }

            if (isSingleChapterBook && bareVersePattern.matcher(body).matches()) {
                val selection = parseVerseSelection(body, book, 1, sink) ?: return null
                matches.add(match)
                return VersePassage(selection)
            }

            if (body.indexOf(',') >= 0) {
                val value = parseVerseList(book, body, sink) ?: return null
                matches.add(match)
                return value
            }

            val parsed = parser.referenceCore("${split.bookToken} $body", language)
            val value = parsed.value
            if (value == null) {
                sink.error = parsed.parseError
                return null
            }
            matches.addAll(parsed.metadata!!.bookMatches)
            return VersePassage(value)
        }

        private class Split(
            @JvmField val bookToken: String,
            @JvmField val body: String,
            @JvmField val match: ReferenceBookTokenMatch,
        )

        private fun splitBookAndBody(
            input: String,
            language: BibleLanguage,
            sink: ErrorSink,
        ): Split? {
            val parser = referenceParser
            var lastUnknownBook: ParseError? = null

            // A book token ends before a whole number: splitting `Ps 23` into
            // `Ps 2` and `3` would read a chapter digit as part of the book name.
            val digitStarts = ArrayList<Int>()
            for (index in 1 until input.length) {
                if (Text.isAsciiDigit(input[index]) && !Text.isAsciiDigit(input[index - 1])) {
                    digitStarts.add(index)
                }
            }

            // A book token never contains reference-list punctuation, so a split to
            // the right of the first colon or comma cannot succeed. Only the leftmost
            // split that is ruled out is still resolved, and only to report the same
            // error as before.
            val firstDelimiter = input.indexOfAny(delimiters)
            // Nor is it longer than every known alias, which keeps long runs of
            // numbers from resolving one ever-longer prefix per number.
            val longestToken = parser.longestTokenLength
            var leftmostRuledOut = -1
            var viable = digitStarts.size
            var significant = 0
            var scanned = 0
            for (index in digitStarts.indices) {
                val position = digitStarts[index]
                significant += BookIndex.significantLength(input, scanned, position)
                scanned = position
                if ((firstDelimiter >= 0 && position > firstDelimiter) || significant > longestToken) {
                    viable = index
                    leftmostRuledOut = position
                    break
                }
            }

            // Returns the split, or null with `sink.error` set for a fatal error
            // and cleared when the split merely does not apply.
            fun trySplit(position: Int): Split? {
                sink.error = null
                val token = Text.trim(input.substring(0, position))
                val rest = Text.trim(input.substring(position))
                if (token.isEmpty() || rest.isEmpty() || !Text.isAsciiDigit(rest[0])) {
                    return null
                }
                val found = parser.resolveBookToken(token, language, sink)
                if (found != null) {
                    return Split(token, rest, found)
                }
                if (sink.error!!.code == ReferenceParseErrorCode.UNKNOWN_BOOK) {
                    lastUnknownBook = sink.error
                    sink.error = null
                }
                return null
            }

            for (index in viable - 1 downTo 0) {
                trySplit(digitStarts[index])?.let { return it }
                if (sink.error != null) {
                    return null
                }
            }
            if (lastUnknownBook == null && leftmostRuledOut >= 0) {
                trySplit(leftmostRuledOut)?.let { return it }
                if (sink.error != null) {
                    return null
                }
            }
            if (lastUnknownBook == null && input.isNotEmpty() && Text.isAsciiDigit(input[0])) {
                // Input that opens with a number has no book token at all. Keep
                // reporting its first digit as the unknown book.
                trySplit(1)?.let { return it }
                if (sink.error != null) {
                    return null
                }
            }
            sink.error = lastUnknownBook ?: mismatch("passage \"$input\" does not match expected format")
            return null
        }

        /** The shared parser and its defaults. */
        public companion object {
            private const val S = Text.SPACE_CLASS
            private const val ANY = Text.ANY_CLASS
            private const val DASH = """[-–—―]"""
            private const val VERSE_TOKEN = "[0-9]+[a-zA-Z]?"

            private val delimiters = charArrayOf(':', ',')

            private val chapterPattern: Pattern = Pattern.compile("([0-9]+)")

            private val chapterRangePattern: Pattern = Pattern.compile("([0-9]+)$S*$DASH$S*([0-9]+)")

            private val verseListPattern: Pattern = Pattern.compile("([0-9]+)$S*[:.]$S*($ANY+)")

            private val verseSelectionPattern: Pattern =
                Pattern.compile(
                    "(?:([0-9]+)$S*[:.]$S*)?($VERSE_TOKEN)(?:$S*$DASH$S*(?:([0-9]+)$S*[:.]$S*)?($VERSE_TOKEN))?",
                )

            private val bareVersePattern: Pattern = Pattern.compile("$VERSE_TOKEN(?:$S*$DASH$S*$VERSE_TOKEN)?")

            /**
             * The books whose bare numbers are verses unless configured
             * otherwise: Obadiah, Philemon, 2 John, 3 John and Jude.
             */
            @JvmStatic
            public val defaultSingleChapterBooks: List<BibleBook> =
                Collections.unmodifiableList(
                    listOf(
                        BibleBook.OBADIAH,
                        BibleBook.PHILEMON,
                        BibleBook.SECOND_JOHN,
                        BibleBook.THIRD_JOHN,
                        BibleBook.JUDE,
                    ),
                )

            private val standardParser: PassageParser by lazy { PassageParser() }

            /** The shared parser used by the static parsing entry points. */
            @JvmStatic
            public val standard: PassageParser
                get() = standardParser

            private fun mismatch(details: String): ParseError = ParseError(ReferenceParseErrorCode.PATTERN_MISMATCH, details)

            /** Splits on every [separator], keeping empty parts, as the reference implementation does. */
            private fun split(
                value: String,
                separator: Char,
            ): Array<String> {
                val parts = ArrayList<String>()
                var start = 0
                while (true) {
                    val next = value.indexOf(separator, start)
                    if (next < 0) {
                        parts.add(value.substring(start))
                        return parts.toTypedArray()
                    }
                    parts.add(value.substring(start, next))
                    start = next + 1
                }
            }

            private fun parseVerseList(
                book: BibleBook,
                body: String,
                sink: ErrorSink,
            ): Passage? {
                val bodyMatch = verseListPattern.matcher(body)
                if (!bodyMatch.matches()) {
                    sink.error = mismatch("verse list \"$body\" does not match expected format")
                    return null
                }
                val chapter = ParseSupport.number(bodyMatch.group(1), "chapter", Reference.MAX_CHAPTER_NUMBER, sink)
                if (chapter == ParseSupport.FAILED) {
                    return null
                }
                val tokens = split(bodyMatch.group(2), ',')
                for (index in tokens.indices) {
                    tokens[index] = Text.trim(tokens[index])
                    if (tokens[index].isEmpty()) {
                        sink.error = mismatch("verse list contains an empty selection")
                        return null
                    }
                }
                val selections = ArrayList<Reference>(tokens.size)
                for (token in tokens) {
                    selections.add(parseVerseSelection(token, book, chapter, sink) ?: return null)
                }
                return VersePassage(selections)
            }

            private fun parseVerseSelection(
                input: String,
                book: BibleBook,
                defaultChapter: Int,
                sink: ErrorSink,
            ): Reference? {
                val match = verseSelectionPattern.matcher(input)
                if (!match.matches()) {
                    sink.error = mismatch("verse selection \"$input\" does not match expected format")
                    return null
                }
                var startChapter = defaultChapter
                match.group(1)?.let {
                    startChapter = ParseSupport.number(it, "start chapter", Reference.MAX_CHAPTER_NUMBER, sink)
                }
                if (startChapter == ParseSupport.FAILED) {
                    return null
                }
                val startVerse = ParseSupport.verseToken(match.group(2), "start verse", sink)
                if (startVerse == ParseSupport.FAILED) {
                    return null
                }
                val start =
                    VerseRef(book, startChapter, ParseSupport.verseOf(startVerse), ParseSupport.letterOf(startVerse))
                val endToken = match.group(4) ?: return start
                var endChapter = startChapter
                match.group(3)?.let {
                    endChapter = ParseSupport.number(it, "end chapter", Reference.MAX_CHAPTER_NUMBER, sink)
                }
                if (endChapter == ParseSupport.FAILED) {
                    return null
                }
                val endVerse = ParseSupport.verseToken(endToken, "end verse", sink)
                if (endVerse == ParseSupport.FAILED) {
                    return null
                }
                val end = VerseRef(book, endChapter, ParseSupport.verseOf(endVerse), ParseSupport.letterOf(endVerse))
                if (start >= end) {
                    sink.fail(
                        ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING,
                        "end reference must come after start reference",
                    )
                    return null
                }
                return VerseRangeRef(start, end)
            }
        }
    }
