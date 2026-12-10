package io.github.m0ty.bibleio.references

import java.util.Collections
import java.util.regex.Pattern

/**
 * A successfully parsed passage and its exact location in a source string.
 *
 * [ReferenceExtractor] builds these; tests may too.
 *
 * @property passage The parsed passage.
 * @property start Inclusive UTF-16 offset in the original source string.
 * @property end Exclusive UTF-16 offset in the original source string.
 * @property sourceText The exact substring at `[start, end)` in the original source.
 * @property metadata Metadata produced by the passage parser.
 */
public class PassageMatch(
    public val passage: Passage,
    public val start: Int,
    public val end: Int,
    public val sourceText: String,
    public val metadata: ReferenceParseMetadata,
) {
    /** Number of UTF-16 code units covered by the match. */
    public val length: Int
        get() = end - start

    /** Whether [other] is a match of the same passage at the same place. */
    override fun equals(other: Any?): Boolean =
        other is PassageMatch &&
            passage == other.passage &&
            start == other.start &&
            end == other.end &&
            sourceText == other.sourceText &&
            metadata == other.metadata

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = Hashing.combine(passage.hashCode(), start, end)

    /** Returns [sourceText] with its offsets. */
    override fun toString(): String = "$sourceText [$start, $end)"
}

/**
 * Turns a match into text: a replacement, a link destination or a link label.
 *
 * Kotlin and Java callers can both pass a lambda.
 */
public fun interface PassageTransform {
    /** Returns the text for [match]. */
    public fun apply(match: PassageMatch): String
}

/**
 * Finds parseable Bible passages embedded in arbitrary prose.
 *
 * Extraction is parser-driven rather than tied to one language's book-name
 * regular expression. Matches are returned from left to right, never
 * overlap, and prefer the longest parse that begins at a given source offset.
 *
 * An extractor is immutable after construction and safe to share between threads.
 *
 * ```kotlin
 * val matches = ReferenceExtractor().extract("Study John 3:16 and Acts 2:1-4 today.")
 * // matches[0].sourceText == "John 3:16", matches[1].sourceText == "Acts 2:1-4"
 * ```
 *
 * @property parser Parser used to validate every candidate span. Defaults to [PassageParser.standard].
 * @property includeBareBooks Whether whole-book passages without chapter or verse syntax are included.
 * @property maxLookBehind Maximum number of UTF-16 code units searched before a numeric anchor.
 * @property maxLookAhead Maximum number of UTF-16 code units searched after a numeric anchor.
 * @throws IllegalArgumentException when a look-around bound is not between 1 and [MAX_LOOK_AROUND].
 */
public class ReferenceExtractor
    @JvmOverloads
    constructor(
        public val parser: PassageParser = PassageParser.standard,
        @get:JvmName("isIncludeBareBooks")
        public val includeBareBooks: Boolean = false,
        public val maxLookBehind: Int = 96,
        public val maxLookAhead: Int = 256,
    ) {
        init {
            require(maxLookBehind in 1..MAX_LOOK_AROUND) {
                "maxLookBehind must be between 1 and $MAX_LOOK_AROUND: $maxLookBehind"
            }
            require(maxLookAhead in 1..MAX_LOOK_AROUND) {
                "maxLookAhead must be between 1 and $MAX_LOOK_AROUND: $maxLookAhead"
            }
        }

        /**
         * Finds deterministic, non-overlapping passages in [source].
         *
         * @param source The text to search.
         * @param language The language of the book names; [BibleLanguage.AUTO] detects it.
         */
        @JvmOverloads
        public fun extract(
            source: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): List<PassageMatch> {
            if (source.isEmpty()) {
                return emptyList()
            }
            val normalization = ReferenceInputNormalizer.normalizeDetailed(source)
            // Line breaks and tabs act as plain spaces, as they do in the parsers.
            val searchText = ReferenceInputNormalizer.lineWhitespaceToSpace(normalization.normalizedText)
            val candidates = HashMap<Long, PassageMatch>()
            val search = Search(parser, language)
            val anchors = numericAnchors(searchText)
            val candidateStarts = numericCandidateStarts(searchText, anchors, search)

            var index = 0
            while (index < anchors.size) {
                val anchorStart = anchors[index]
                val anchorEnd = anchors[index + 1]
                searchWindow(
                    searchText,
                    normalization,
                    Math.max(anchorStart - maxLookBehind, 0),
                    anchorStart,
                    anchorEnd,
                    Math.min(anchorEnd + maxLookAhead, searchText.length),
                    search,
                    candidateStarts,
                    candidates,
                )
                index += 2
            }

            if (includeBareBooks) {
                val starts = candidateStarts.copyOf()
                bareCandidateStarts(searchText, search, starts)
                searchBarePassages(searchText, normalization, search, starts, candidates)
            }

            val ordered = ArrayList(candidates.values)
            Collections.sort(ordered) { left, right ->
                if (left.start != right.start) left.start.compareTo(right.start) else right.end.compareTo(left.end)
            }
            val selected = ArrayList<PassageMatch>()
            var consumedThrough = 0
            for (candidate in ordered) {
                if (candidate.start < consumedThrough) {
                    continue
                }
                selected.add(candidate)
                consumedThrough = candidate.end
            }
            return Collections.unmodifiableList(selected)
        }

        /**
         * Replaces matches in one pass without scanning replacement text again.
         *
         * @param source The text to search.
         * @param language The language of the book names; [BibleLanguage.AUTO] detects it.
         * @param replacement Returns the text that replaces a match.
         */
        @JvmOverloads
        public fun replaceMatches(
            source: String,
            language: BibleLanguage = BibleLanguage.AUTO,
            replacement: PassageTransform,
        ): String {
            val matches = extract(source, language)
            if (matches.isEmpty()) {
                return source
            }
            val output = StringBuilder(source.length + matches.size * 16)
            var copiedThrough = 0
            for (match in matches) {
                output.append(source, copiedThrough, match.start)
                output.append(replacement.apply(match))
                copiedThrough = match.end
            }
            return output.append(source, copiedThrough, source.length).toString()
        }

        /**
         * Replaces matches with Markdown links.
         *
         * ```kotlin
         * extractor.linkifyMarkdown("See John 3:16.") { "https://example.org/${it.passage.osisIdentifier}" }
         * // "See [John 3:16](https://example.org/John.3.16)."
         * ```
         *
         * @param source The text to search.
         * @param language The language of the book names; [BibleLanguage.AUTO] detects it.
         * @param labelBuilder Returns the link text for a match. Defaults to the matched source text.
         * @param uriBuilder Returns the link destination for a match.
         */
        @JvmOverloads
        public fun linkifyMarkdown(
            source: String,
            language: BibleLanguage = BibleLanguage.AUTO,
            labelBuilder: PassageTransform? = null,
            uriBuilder: PassageTransform,
        ): String =
            replaceMatches(source, language) { match ->
                val label =
                    (labelBuilder?.apply(match) ?: match.sourceText)
                        .replace("\\", "\\\\")
                        .replace("[", "\\[")
                        .replace("]", "\\]")
                val destination = uriBuilder.apply(match).replace("(", "%28").replace(")", "%29")
                "[$label]($destination)"
            }

        /**
         * Returns, by offset, the starts whose leading text can name a Bible book.
         *
         * Every numeric passage accepted by the passage parser begins with a
         * book token followed by a number. Checking that once per source
         * offset keeps ordinary prose and bare numbers away from the full
         * passage grammar, which would otherwise run for every start and end
         * around every number. Starts that qualify are searched exhaustively,
         * so longest-match and lookaround behavior are unaffected.
         */
        private fun numericCandidateStarts(
            searchText: String,
            anchors: IntArray,
            search: Search,
        ): BooleanArray {
            val result = BooleanArray(searchText.length)
            val anchorCount = anchors.size / 2
            if (anchorCount == 0) {
                return result
            }
            var firstAnchor = 0
            for (start in searchText.indices) {
                while (firstAnchor < anchorCount && anchors[firstAnchor * 2] <= start) {
                    firstAnchor++
                }
                if (firstAnchor == anchorCount) {
                    break
                }
                if (!canStartAt(searchText, start)) {
                    continue
                }
                for (index in firstAnchor until anchorCount) {
                    val anchorStart = anchors[index * 2]
                    if (anchorStart > start + maxLookBehind) {
                        break
                    }
                    var bookPrefix = Text.trim(searchText.substring(start, anchorStart))
                    if (bookPrefix.isEmpty()) {
                        continue
                    }
                    // A bare book may open a sequence (`John; Acts 2`) when bare books
                    // are included. Colons and commas never occur inside a book token, so
                    // an earlier number was the only possible start of the numeric body.
                    val semicolon = bookPrefix.indexOf(';')
                    if (semicolon >= 0) {
                        if (!includeBareBooks) {
                            break
                        }
                        bookPrefix = Text.trim(bookPrefix.substring(0, semicolon))
                    }
                    if (bookPrefix.indexOf(':') >= 0 || bookPrefix.indexOf(',') >= 0) {
                        break
                    }
                    if (search.isBook(bookPrefix)) {
                        result[start] = true
                        break
                    }
                }
            }
            return result
        }

        /** Marks in [result] the starts that have a complete whole-book prefix. */
        private fun bareCandidateStarts(
            searchText: String,
            search: Search,
            result: BooleanArray,
        ) {
            for (start in searchText.indices) {
                if (result[start] || !canStartAt(searchText, start)) {
                    continue
                }
                val maximumEnd = Math.min(start + maxLookAhead, searchText.length)
                for (end in start + 1..maximumEnd) {
                    val last = searchText[end - 1]
                    if (last == ':' || last == ',' || last == ';') {
                        break
                    }
                    if (!canEndAt(searchText, end) || !hasSafeOuterBoundaries(searchText, start, end)) {
                        continue
                    }
                    if (search.isBook(searchText.substring(start, end))) {
                        result[start] = true
                        break
                    }
                }
            }
        }

        private fun searchWindow(
            searchText: String,
            normalization: ReferenceInputNormalization,
            minimumStart: Int,
            requiredStartBefore: Int,
            requiredEndAfter: Int,
            maximumEnd: Int,
            search: Search,
            candidateStarts: BooleanArray,
            output: MutableMap<Long, PassageMatch>,
        ) {
            var ends: IntArray? = null
            var endCount = 0
            for (start in minimumStart until requiredStartBefore) {
                if (!candidateStarts[start]) {
                    continue
                }
                if (ends == null) {
                    ends = IntArray(maximumEnd - requiredEndAfter + 1)
                    for (index in requiredEndAfter..maximumEnd) {
                        if (canNumericEndAt(searchText, index)) {
                            ends[endCount++] = index
                        }
                    }
                }
                for (index in endCount - 1 downTo 0) {
                    val end = ends[index]
                    if (end <= start || !hasSafeOuterBoundaries(searchText, start, end)) {
                        continue
                    }
                    if (tryCandidate(searchText, start, end, normalization, search, output)) {
                        break
                    }
                }
            }
        }

        private fun searchBarePassages(
            searchText: String,
            normalization: ReferenceInputNormalization,
            search: Search,
            candidateStarts: BooleanArray,
            output: MutableMap<Long, PassageMatch>,
        ) {
            for (start in searchText.indices) {
                if (!candidateStarts[start]) {
                    continue
                }
                val maximumEnd = Math.min(start + maxLookAhead, searchText.length)
                for (end in maximumEnd downTo start + 1) {
                    if (!canEndAt(searchText, end) || !hasSafeOuterBoundaries(searchText, start, end)) {
                        continue
                    }
                    tryCandidate(searchText, start, end, normalization, search, output)
                }
            }
        }

        private fun tryCandidate(
            searchText: String,
            start: Int,
            end: Int,
            normalization: ReferenceInputNormalization,
            search: Search,
            output: MutableMap<Long, PassageMatch>,
        ): Boolean {
            val normalizedCandidate = searchText.substring(start, end)
            val normalizedResult = search.parse(normalizedCandidate)
            val normalizedPassage = normalizedResult.value ?: return false
            val lastPassage =
                if (normalizedPassage is PassageSequence) normalizedPassage.passages.last() else normalizedPassage
            if (canNumericEndAt(searchText, end) &&
                (
                    hasNumericContinuation(searchText, end, lastPassage is ChapterPassage) ||
                        hasCrossBookContinuation(searchText, end, search)
                )
            ) {
                return false
            }
            if (!includeBareBooks &&
                (containsBareBook(normalizedPassage) || !containsReferenceNumber(normalizedCandidate))
            ) {
                return false
            }

            var passage: Passage = normalizedPassage
            var metadata = normalizedResult.metadata!!
            val mapped = normalization.mapNormalizedSpan(start, end)
            val original = normalization.originalText
            var originalStart = mapped.start
            var originalEnd = mapped.end
            while (originalStart < originalEnd && ReferenceInputNormalizer.isBidiControl(original[originalStart].code)) {
                originalStart++
            }
            while (originalEnd > originalStart &&
                ReferenceInputNormalizer.isBidiControl(original[originalEnd - 1].code)
            ) {
                originalEnd--
            }
            val key = (originalStart.toLong() shl 32) or originalEnd.toLong()
            if (output.containsKey(key)) {
                return true
            }
            val sourceText = original.substring(originalStart, originalEnd)
            val originalResult = search.parse(sourceText)
            val originalPassage = originalResult.value
            if (originalPassage != null) {
                passage = originalPassage
                metadata = originalResult.metadata!!
            }
            if (looksLikeCommonWord(metadata, search.language)) {
                return false
            }
            output[key] = PassageMatch(passage, originalStart, originalEnd, sourceText, metadata)
            return true
        }

        private fun hasCrossBookContinuation(
            source: String,
            end: Int,
            search: Search,
        ): Boolean {
            val match = crossBookContinuation.matcher(source)
            match.region(end, Math.min(end + maxLookAhead, source.length))
            return match.lookingAt() && search.isBook(match.group(1))
        }

        /**
         * Parse results shared by every candidate span of one `extract` call.
         * Overlapping search windows ask the parser about the same text many times.
         */
        private class Search(
            private val parser: PassageParser,
            @JvmField val language: BibleLanguage,
        ) {
            private val results = HashMap<String, ParseResult<Passage>>()
            private val books = HashMap<String, Boolean>()

            fun parse(candidate: String): ParseResult<Passage> = results.getOrPut(candidate) { parser.parseDetailed(candidate, language) }

            /** Whether [candidate] is exactly one book name or abbreviation. */
            fun isBook(candidate: String): Boolean =
                books.getOrPut(candidate) { parser.referenceParser.parseBookOrNull(candidate, language) != null }
        }

        /** Limits. */
        public companion object {
            /** The largest accepted look-behind or look-ahead bound. */
            public const val MAX_LOOK_AROUND: Int = 4096

            private const val S = Text.SPACE_CLASS

            private val crossBookContinuation: Pattern =
                Pattern.compile("$S*-$S*(${Text.ANY_CLASS}+?)$S*[0-9]+$S*[:.]$S*[0-9]")

            private val commonAutoLanguageWords: Set<String> = hashSetOf("am", "at", "is", "so")

            private const val EDGE_DELIMITERS = ".,!?;:()[]{}<>\"'"

            /** Returns the start and end offsets of every run of digits, flattened. */
            private fun numericAnchors(source: String): IntArray {
                var anchors = IntArray(16)
                var count = 0
                var index = 0
                while (index < source.length) {
                    if (!isReferenceDigit(source[index])) {
                        index++
                        continue
                    }
                    val start = index
                    do {
                        index++
                    } while (index < source.length && isReferenceDigit(source[index]))
                    if (count + 2 > anchors.size) {
                        anchors = anchors.copyOf(anchors.size * 2)
                    }
                    anchors[count++] = start
                    anchors[count++] = index
                }
                return anchors.copyOf(count)
            }

            private fun containsReferenceNumber(value: String): Boolean {
                for (unit in value) {
                    if (isReferenceDigit(unit)) {
                        return true
                    }
                }
                return false
            }

            private fun containsBareBook(passage: Passage): Boolean =
                passage is BookPassage ||
                    (passage is PassageSequence && passage.passages.any { containsBareBook(it) })

            private fun isReferenceDigit(unit: Char): Boolean =
                (unit in '0'..'9') ||
                    (unit in '٠'..'٩') ||
                    (unit in '۰'..'۹') ||
                    (unit in '０'..'９')

            private fun isLowSurrogate(unit: Char): Boolean = unit in '\udc00'..'\udfff'

            private fun canStartAt(
                source: String,
                index: Int,
            ): Boolean {
                if (index < 0 || index >= source.length) {
                    return false
                }
                val current = source[index]
                if (splitsSurrogatePair(source, index) || isEdgeDelimiter(current)) {
                    return false
                }
                return index == 0 || !formsWordContinuation(source, index)
            }

            private fun canEndAt(
                source: String,
                index: Int,
            ): Boolean {
                if (index <= 0 || index > source.length) {
                    return false
                }
                if (index < source.length && splitsSurrogatePair(source, index)) {
                    return false
                }
                return !isEdgeDelimiter(source[index - 1])
            }

            private fun canNumericEndAt(
                source: String,
                index: Int,
            ): Boolean {
                if (!canEndAt(source, index)) {
                    return false
                }
                val last = source[index - 1]
                return isReferenceDigit(last) ||
                    (index >= 2 && Text.isAsciiLetter(last) && isReferenceDigit(source[index - 2]))
            }

            // Keep a malformed verse or range endpoint from being extracted as a shorter
            // chapter or verse reference, for example "John 1" from "John 1:5abc".
            private fun hasNumericContinuation(
                source: String,
                index: Int,
                allowSpacedPeriod: Boolean,
            ): Boolean {
                var next = index
                while (next < source.length && source[next] <= ' ') {
                    next++
                }
                if (next == source.length) {
                    return false
                }
                val separator = source[next]
                if (separator != ':' && separator != '.' && separator != '-') {
                    return false
                }
                next++
                // A period followed by whitespace can end a sentence before another number.
                if (separator == '.' && !allowSpacedPeriod && next < source.length && source[next] <= ' ') {
                    return false
                }
                while (next < source.length && source[next] <= ' ') {
                    next++
                }
                return next < source.length && isReferenceDigit(source[next])
            }

            private fun hasSafeOuterBoundaries(
                source: String,
                start: Int,
                end: Int,
            ): Boolean {
                if (start > 0 && formsWordContinuation(source, start)) {
                    return false
                }
                return !(end < source.length && formsWordContinuation(source, end))
            }

            private fun looksLikeCommonWord(
                metadata: ReferenceParseMetadata,
                language: BibleLanguage,
            ): Boolean {
                val isAuto = language == BibleLanguage.AUTO
                for (match in metadata.bookMatches) {
                    val book = match.selected.book
                    val token = Text.trimStart(match.input)
                    if (isAuto) {
                        val compactToken = Text.without(Text.without(Text.toLower(token), ' '), '.')
                        if (commonAutoLanguageWords.contains(compactToken)) {
                            return true
                        }
                    }
                    var firstAsciiLetterIsLowercase = false
                    var asciiLetterCount = 0
                    var isSimpleAsciiAlias = true
                    for (unit in token) {
                        if (unit in 'A'..'Z') {
                            asciiLetterCount++
                        } else if (unit in 'a'..'z') {
                            if (asciiLetterCount == 0) {
                                firstAsciiLetterIsLowercase = true
                            }
                            asciiLetterCount++
                        } else if (unit != ' ' && unit != '.' && !isReferenceDigit(unit)) {
                            isSimpleAsciiAlias = false
                        }
                    }
                    if (!firstAsciiLetterIsLowercase) {
                        continue
                    }
                    if (book == BibleBook.MARK || book == BibleBook.JOB) {
                        return true
                    }
                    if (isAuto && isSimpleAsciiAlias && asciiLetterCount <= 3) {
                        return true
                    }
                }
                return false
            }

            /**
             * Whether the characters before and at [index] belong to one word,
             * so that a match may neither start nor end between them.
             *
             * Letters, marks and numbers of every script count, so `sus` is not found
             * inside `Jésus`. Chinese, Japanese and Korean text is written
             * without spaces, so a character of those scripts never continues
             * a word.
             */
            private fun formsWordContinuation(
                source: String,
                index: Int,
            ): Boolean {
                val left = Character.codePointBefore(source, index)
                val right = Character.codePointAt(source, index)
                if (isEastAsian(left) || isEastAsian(right)) {
                    return false
                }
                return isWordCodePoint(left) && isWordCodePoint(right)
            }

            private fun isWordCodePoint(codePoint: Int): Boolean {
                if (codePoint < 0x80) {
                    val unit = codePoint.toChar()
                    return Text.isAsciiDigit(unit) || Text.isAsciiLetter(unit) || unit == '_'
                }
                // An unpaired surrogate is not a character of any script.
                if (codePoint in 0xd800..0xdfff) {
                    return false
                }
                if (Character.isLetter(codePoint)) {
                    return true
                }
                val type = Character.getType(codePoint)
                return type == Character.NON_SPACING_MARK.toInt() ||
                    type == Character.COMBINING_SPACING_MARK.toInt() ||
                    type == Character.ENCLOSING_MARK.toInt() ||
                    type == Character.DECIMAL_DIGIT_NUMBER.toInt() ||
                    type == Character.LETTER_NUMBER.toInt() ||
                    type == Character.OTHER_NUMBER.toInt()
            }

            private fun isEastAsian(codePoint: Int): Boolean =
                codePoint in 0x1100..0x11ff ||
                    codePoint in 0x2e80..0x2fff ||
                    codePoint in 0x3040..0x30ff ||
                    codePoint in 0x3130..0x318f ||
                    codePoint in 0x3400..0x4dbf ||
                    codePoint in 0x4e00..0x9fff ||
                    codePoint in 0xac00..0xd7af ||
                    codePoint in 0xf900..0xfaff ||
                    codePoint in 0x20000..0x2fa1f

            /**
             * Whether [index] lies between the two code units of one
             * character. An unpaired surrogate is a character of its own.
             */
            private fun splitsSurrogatePair(
                source: String,
                index: Int,
            ): Boolean = index > 0 && Character.isLowSurrogate(source[index]) && Character.isHighSurrogate(source[index - 1])

            private fun isEdgeDelimiter(unit: Char): Boolean {
                if (unit <= ' ' || unit == '\u007f') {
                    return true
                }
                if (unit < '\u0080') {
                    return EDGE_DELIMITERS.indexOf(unit) >= 0
                }
                return unit == '‎' ||
                    unit == '‏' ||
                    (unit in '‪'..'‮') ||
                    (unit in '⁦'..'⁩')
            }
        }
    }
