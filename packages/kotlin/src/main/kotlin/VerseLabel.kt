package io.github.m0ty.bibleio.references

import java.util.regex.Pattern

/**
 * The verse label of one text entry in a Bible translation.
 *
 * A source may store combined verses under a label such as `3-4`, or divide
 * a verse into entries such as `5a` and `5b`. This model preserves that exact
 * [source] while exposing normalized verse numbers and subdivision letters.
 * It describes one source entry; an ordinary [VerseRangeRef] describes only
 * the range and does not imply that its verses share a text entry.
 *
 * Labels contain a verse number, optionally followed by one letter `a`-`z`,
 * and an optional ascending endpoint in the same chapter. Uppercase letters
 * and the Unicode syntax accepted by [ReferenceInputNormalizer.normalize] are
 * accepted.
 *
 * Labels are equal when their exact [source] spelling is equal, as the shared
 * specification requires, so `5a`, `5A` and ` 5a` are three different labels.
 * Compare [displayString] to ask whether two labels name the same verses.
 *
 * ```kotlin
 * val label = VerseLabel.parse("3–4")
 * label.source                          // "3–4"
 * label.displayString                   // "3-4"
 * label.toReference(BibleBook.JOHN, 1)  // John 1:3-4
 * ```
 *
 * @property source The exact source label, including whitespace, case, digits, and dashes.
 * @property startVerse The verse number at the start of this entry, starting at 1.
 * @property startSubdivision The lowercase starting subdivision letter, or `null` for a whole verse.
 * @property endVerse The ending verse number for a combined entry, or `null` for one verse.
 * @property endSubdivision The lowercase ending subdivision letter, or `null` for a whole verse.
 */
public class VerseLabel private constructor(
    public val source: String,
    public val startVerse: Int,
    public val startSubdivision: Char?,
    public val endVerse: Int?,
    public val endSubdivision: Char?,
) {
    /** Whether this source entry combines a range of verses or subdivisions. */
    @get:JvmName("isCombined")
    public val isCombined: Boolean
        get() = endVerse != null

    /** The label with ASCII numbers, lowercase subdivisions, and a hyphen. */
    public val displayString: String
        get() {
            val start = startVerse.toString() + (startSubdivision ?: "")
            return if (endVerse == null) start else "$start-$endVerse${endSubdivision ?: ""}"
        }

    /**
     * Creates the location covered by this entry in a book and chapter: a
     * [VerseRangeRef] for a combined label and a [VerseRef] otherwise.
     *
     * The reference uses normalized spelling; keep this label alongside the
     * text entry to preserve its original source spelling.
     *
     * @throws IllegalArgumentException when the chapter is out of range.
     */
    public fun toReference(
        book: BibleBook,
        chapter: Int,
    ): Reference {
        val start = VerseRef(book, chapter, startVerse, startSubdivision)
        return if (endVerse == null) start else VerseRangeRef(start, VerseRef(book, chapter, endVerse, endSubdivision))
    }

    /** Returns the exact source label as a map of JSON values. */
    public fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["label"] = source
        return result
    }

    /** Serializes the exact source label without expanding a combined entry. */
    public fun toJson(): String = Json.write(toMap())

    /** Whether [other] is a label with the same exact [source] spelling. */
    override fun equals(other: Any?): Boolean = other is VerseLabel && source == other.source

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = source.hashCode()

    /** Returns [displayString]. */
    override fun toString(): String = displayString

    /** Parsing and restoring of labels. */
    public companion object {
        private val labelPattern: Pattern =
            Pattern.compile("([0-9]+[a-zA-Z]?)(?:${Text.SPACE_CLASS}*-${Text.SPACE_CLASS}*([0-9]+[a-zA-Z]?))?")

        /**
         * Parses one source label, retaining its exact original spelling.
         *
         * @throws ReferenceParseException when the syntax, a number, or the range order is invalid.
         */
        @JvmStatic
        public fun parse(label: String): VerseLabel = parseDetailed(label).getOrThrow()

        /** Parses a label, returning `null` for invalid input. */
        @JvmStatic
        public fun parseOrNull(label: String?): VerseLabel? = if (label == null) null else parseDetailed(label).value

        /** Parses a label into an explicit success or failure value. */
        @JvmStatic
        public fun parseDetailed(label: String): ParseResult<VerseLabel> {
            val normalized = Text.collapseWhitespace(Text.trim(ReferenceInputNormalizer.normalizeForParsing(label)))
            if (normalized.isEmpty()) {
                return fail(ReferenceParseErrorCode.EMPTY_REFERENCE, "verse label is empty")
            }
            val match = labelPattern.matcher(normalized)
            if (!match.matches()) {
                return fail(
                    ReferenceParseErrorCode.PATTERN_MISMATCH,
                    "expected a verse label such as 3-4, 5a, or 5a-5b",
                )
            }
            val sink = ErrorSink()
            val start = ParseSupport.verseToken(match.group(1), "verse", sink)
            if (start == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val startVerse = ParseSupport.verseOf(start)
            val startSubdivision = ParseSupport.letterOf(start)
            var endVerse: Int? = null
            var endSubdivision: Char? = null
            val endToken = match.group(2)
            if (endToken != null) {
                val end = ParseSupport.verseToken(endToken, "end verse", sink)
                if (end == ParseSupport.FAILED) {
                    return ParseResult(sink.error!!)
                }
                endVerse = ParseSupport.verseOf(end)
                endSubdivision = ParseSupport.letterOf(end)
                // The packed form orders by verse, then by subdivision.
                if (start >= end) {
                    return fail(
                        ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING,
                        "verse label end must come after its start",
                    )
                }
            }
            return ParseResult(
                VerseLabel(label, startVerse, startSubdivision, endVerse, endSubdivision),
                ReferenceParseMetadata(normalized),
            )
        }

        /**
         * Restores a source label from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value is not an object with a string `label`.
         * @throws ReferenceParseException when the label is invalid.
         */
        @JvmStatic
        public fun fromJson(json: String): VerseLabel = fromJsonValue(Json.read(json))

        /**
         * Restores a source label from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the map has no string `label`.
         * @throws ReferenceParseException when the label is invalid.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): VerseLabel = fromJsonValue(json)

        private fun fromJsonValue(json: Any?): VerseLabel {
            val label = (json as? Map<*, *>)?.get("label") as? String
            return parse(label ?: throw ReferenceFormatException("label must be a string"))
        }

        private fun fail(
            code: ReferenceParseErrorCode,
            details: String,
        ): ParseResult<VerseLabel> = ParseResult(ParseError(code, details))
    }
}
