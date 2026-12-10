package io.github.m0ty.bibleio.references

import java.util.Collections

/**
 * A complete passage expression: a whole book ([BookPassage]), one or more
 * chapters ([ChapterPassage]), a selection of verses ([VersePassage]), or a
 * sequence of those ([PassageSequence]).
 *
 * Passages are immutable values with structural equality.
 *
 * ```kotlin
 * val passage = Passage.parse("John 3:16,18-20; Acts 2")
 * if (passage is PassageSequence) {
 *     println(passage.passages.size) // 2
 * }
 * ```
 */
public sealed class Passage {
    /** A compact, canonical English form of this passage. */
    public abstract val displayString: String

    /**
     * The OSIS form, such as `John`, `John.3`, `John.3-John.4` or the
     * space-separated identifiers of every verse selection.
     */
    public abstract val osisIdentifier: String

    /**
     * The USFM form, such as `JHN`, `JHN 3-4` or `JHN 3:16,18-20`. Sequences
     * are separated by `; `.
     */
    public abstract val usfmIdentifier: String

    /**
     * Formats this passage with localized long or short book names.
     *
     * ```kotlin
     * Passage.parse("John 3:16,18").format(BibleLanguage.SPANISH) // "Juan 3:16,18"
     * ```
     *
     * @param language The output language. Defaults to English.
     * @param bookNameStyle Whether book names are written in long or short form.
     * @param compactRanges Whether repeated range components are omitted.
     */
    @JvmOverloads
    public fun format(
        language: BibleLanguage = BibleLanguage.ENGLISH,
        bookNameStyle: ReferenceBookNameStyle = ReferenceBookNameStyle.LONG,
        compactRanges: Boolean = true,
    ): String = ReferenceFormatter(language, bookNameStyle, compactRanges).format(this)

    /**
     * Converts this passage to its stable JSON form as a map of strings,
     * integers, lists and nested maps, for use with any JSON library.
     */
    public abstract fun toMap(): Map<String, Any?>

    /** Converts this passage to its stable JSON form. */
    public fun toJson(): String = Json.write(toMap())

    /** Returns [displayString]. */
    final override fun toString(): String = displayString

    /** Parsing and restoring of passages. */
    public companion object {
        /**
         * Parses a passage expression.
         *
         * @param text Text such as `John 3` or `John 3:16,18-20; Acts 2`.
         * @param language The language of the book names; [BibleLanguage.AUTO] detects it.
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmStatic
        @JvmOverloads
        public fun parse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Passage = PassageParser.standard.parse(text, language)

        /** Parses a passage, returning `null` for invalid input. */
        @JvmStatic
        @JvmOverloads
        public fun parseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Passage? = PassageParser.standard.parseOrNull(text, language)

        /** Parses a passage into an explicit success or failure value. */
        @JvmStatic
        @JvmOverloads
        public fun parseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<Passage> = PassageParser.standard.parseDetailed(text, language)

        /**
         * Restores a passage from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): Passage = fromMap(Json.readObject(json, "passage"))

        /**
         * Restores a passage from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): Passage =
            when (val type = Json.typeName(json)) {
                "book" -> BookPassage.fromMap(json)
                "chapter" -> ChapterPassage.fromMap(json)
                "verses" -> VersePassage.fromMap(json)
                "sequence" -> PassageSequence.fromMap(json)
                else -> throw ReferenceFormatException("unknown passage type: $type")
            }
    }
}

/**
 * A passage covering an entire Bible book.
 *
 * @property book The book.
 */
public class BookPassage(
    public val book: BibleBook,
) : Passage() {
    override val displayString: String
        get() = book.fullName

    override val osisIdentifier: String
        get() = book.osisIdentifier

    override val usfmIdentifier: String
        get() = book.usfmIdentifier

    /** Whether [other] is a passage covering the same book. */
    override fun equals(other: Any?): Boolean = other is BookPassage && book == other.book

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = book.ordinal

    override fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["type"] = "book"
        result["book"] = book.abbreviation
        return result
    }

    /** Restoring of book passages. */
    public companion object {
        /**
         * Restores a book passage from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): BookPassage = fromMap(Json.readObject(json, "passage"))

        /**
         * Restores a book passage from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): BookPassage = BookPassage(Json.book(json))
    }
}

/**
 * A passage covering one chapter or an inclusive range of chapters.
 *
 * @property book The book.
 * @property startChapter The first chapter.
 * @property endChapter The last chapter, inclusive, or `null` for a single chapter.
 * @throws IllegalArgumentException when a chapter is out of range, or
 * [endChapter] does not come after [startChapter].
 */
public class ChapterPassage
    @JvmOverloads
    constructor(
        public val book: BibleBook,
        public val startChapter: Int,
        public val endChapter: Int? = null,
    ) : Passage() {
        init {
            require(startChapter in 1..Reference.MAX_CHAPTER_NUMBER) {
                "startChapter must be between 1 and ${Reference.MAX_CHAPTER_NUMBER}: $startChapter"
            }
            if (endChapter != null) {
                require(endChapter in 1..Reference.MAX_CHAPTER_NUMBER) {
                    "endChapter must be between 1 and ${Reference.MAX_CHAPTER_NUMBER}: $endChapter"
                }
                require(endChapter > startChapter) { "endChapter must come after startChapter" }
            }
        }

        override val displayString: String
            get() {
                val start = "${book.fullName} $startChapter"
                return if (endChapter == null) start else "$start-$endChapter"
            }

        override val osisIdentifier: String
            get() {
                val start = "${book.osisIdentifier}.$startChapter"
                return if (endChapter == null) start else "$start-${book.osisIdentifier}.$endChapter"
            }

        override val usfmIdentifier: String
            get() {
                val start = "${book.usfmIdentifier} $startChapter"
                return if (endChapter == null) start else "$start-$endChapter"
            }

        /** Whether [other] is a passage covering the same chapters. */
        override fun equals(other: Any?): Boolean =
            other is ChapterPassage &&
                book == other.book &&
                startChapter == other.startChapter &&
                endChapter == other.endChapter

        /** A hash code consistent with [equals]. */
        override fun hashCode(): Int = Hashing.combine(book.ordinal, startChapter, endChapter ?: 0)

        override fun toMap(): Map<String, Any?> {
            val result = LinkedHashMap<String, Any?>()
            result["type"] = "chapter"
            result["book"] = book.abbreviation
            result["startChapter"] = startChapter
            result["endChapter"] = endChapter
            return result
        }

        /** Restoring of chapter passages. */
        public companion object {
            /**
             * Restores a chapter passage from JSON text written by [toJson].
             *
             * @throws ReferenceFormatException when the value does not have that shape.
             */
            @JvmStatic
            public fun fromJson(json: String): ChapterPassage = fromMap(Json.readObject(json, "passage"))

            /**
             * Restores a chapter passage from a map with the shape written by [toMap].
             *
             * @throws ReferenceFormatException when the value does not have that shape.
             */
            @JvmStatic
            public fun fromMap(json: Map<*, *>): ChapterPassage {
                var end: Int? = null
                val value = json["endChapter"]
                if (value != null) {
                    end = Json.intOrNull(value)
                        ?: throw ReferenceFormatException("\"endChapter\" must be an integer or null")
                }
                val book = Json.book(json)
                val start = Json.int(json, "startChapter")
                return Json.checked { ChapterPassage(book, start, end) }
            }
        }
    }

/**
 * One or more verse references belonging to one passage expression.
 *
 * @throws IllegalArgumentException when no selection is given.
 */
public class VersePassage(
    selections: List<Reference>,
) : Passage() {
    /** Creates a verse passage from the given verses and ranges. */
    public constructor(vararg selections: Reference) : this(selections.asList())

    /** The verses and ranges, in source order. */
    public val selections: List<Reference> = Collections.unmodifiableList(ArrayList(selections))

    init {
        require(this.selections.isNotEmpty()) { "selections must contain at least one reference" }
        for (selection in this.selections) {
            // A Java caller can pass null.
            requireNotNull<Any>(selection) { "selections must not contain null" }
        }
    }

    override val displayString: String
        get() {
            val first = selections[0]
            val anchor = first.start
            val output = StringBuilder(first.displayString)
            for (index in 1 until selections.size) {
                output.append(',').append(compactSelection(selections[index], anchor))
            }
            return output.toString()
        }

    override val osisIdentifier: String
        get() = selections.joinToString(" ") { it.osisIdentifier }

    /**
     * The USFM form. Selections in the first selection's book and chapter use
     * compact comma notation, such as `JHN 3:16,18-20`; others are written in
     * full.
     */
    override val usfmIdentifier: String
        get() {
            val first = selections[0]
            val anchor = first.start
            val output = StringBuilder(first.usfmIdentifier)
            for (index in 1 until selections.size) {
                output.append(',').append(compactUsfmSelection(selections[index], anchor))
            }
            return output.toString()
        }

    /** Whether [other] is a passage with the same selections in the same order. */
    override fun equals(other: Any?): Boolean = other is VersePassage && selections == other.selections

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = selections.hashCode()

    override fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["type"] = "verses"
        result["selections"] = selections.map { it.toMap() }
        return result
    }

    /** Restoring of verse passages. */
    public companion object {
        /**
         * Restores a verse passage from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): VersePassage = fromMap(Json.readObject(json, "passage"))

        /**
         * Restores a verse passage from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): VersePassage {
            val selections =
                Json.listProperty(json, "selections").map { Reference.fromMap(Json.requireObject(it, "selection")) }
            return Json.checked { VersePassage(selections) }
        }

        private fun compactSelection(
            reference: Reference,
            anchor: VerseRef,
        ): String {
            val start = reference.start
            if (start.book != anchor.book) {
                return reference.displayString
            }
            val prefix = if (start.chapter == anchor.chapter) start.label else "${start.chapter}:${start.label}"
            if (reference !is VerseRangeRef) {
                return prefix
            }
            val end = reference.end
            if (end.book != start.book) {
                return "$prefix-${end.displayString}"
            }
            return if (end.chapter == start.chapter) "$prefix-${end.label}" else "$prefix-${end.chapter}:${end.label}"
        }

        private fun compactUsfmSelection(
            selection: Reference,
            anchor: VerseRef,
        ): String {
            when (selection) {
                is VerseRef ->
                    if (selection.book == anchor.book && selection.chapter == anchor.chapter) {
                        return selection.label
                    }
                is VerseRangeRef ->
                    if (selection.start.book == anchor.book &&
                        selection.end.book == anchor.book &&
                        selection.start.chapter == anchor.chapter &&
                        selection.end.chapter == anchor.chapter
                    ) {
                        return "${selection.start.label}-${selection.end.label}"
                    }
            }
            return selection.usfmIdentifier
        }
    }
}

/**
 * A source-ordered sequence of passage expressions.
 *
 * @throws IllegalArgumentException when no passage is given.
 */
public class PassageSequence(
    passages: List<Passage>,
) : Passage() {
    /** Creates a sequence from the given passages. */
    public constructor(vararg passages: Passage) : this(passages.asList())

    /** The passages, in source order. */
    public val passages: List<Passage> = Collections.unmodifiableList(ArrayList(passages))

    init {
        require(this.passages.isNotEmpty()) { "passages must contain at least one passage" }
        for (passage in this.passages) {
            // A Java caller can pass null.
            requireNotNull<Any>(passage) { "passages must not contain null" }
        }
    }

    override val displayString: String
        get() = passages.joinToString("; ") { it.displayString }

    override val osisIdentifier: String
        get() = passages.joinToString(" ") { it.osisIdentifier }

    override val usfmIdentifier: String
        get() = passages.joinToString("; ") { it.usfmIdentifier }

    /** Whether [other] is a sequence of the same passages in the same order. */
    override fun equals(other: Any?): Boolean = other is PassageSequence && passages == other.passages

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = passages.hashCode()

    override fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["type"] = "sequence"
        result["passages"] = passages.map { it.toMap() }
        return result
    }

    /** Restoring of sequences. */
    public companion object {
        /**
         * Restores a sequence from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): PassageSequence = fromMap(Json.readObject(json, "passage"))

        /**
         * Restores a sequence from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): PassageSequence {
            val passages =
                Json.listProperty(json, "passages").map { Passage.fromMap(Json.requireObject(it, "passage")) }
            return Json.checked { PassageSequence(passages) }
        }
    }
}
