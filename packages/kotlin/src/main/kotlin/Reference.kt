package io.github.m0ty.bibleio.references

/**
 * A single verse ([VerseRef]) or a verse range ([VerseRangeRef]).
 *
 * References are immutable values with structural equality. They describe a
 * location; they do not check that the verse exists in a particular edition.
 *
 * ```kotlin
 * val reference = Reference.parse("John 3:16-17")
 * if (reference is VerseRangeRef) {
 *     println(reference.end.verse) // 17
 * }
 * ```
 */
public sealed class Reference {
    /** A human-readable English form of this reference. */
    public abstract val displayString: String

    /**
     * The OSIS identifier, such as `John.3.16`, `John.1.5!a` or
     * `2Cor.6.14-2Cor.7.1`. Ranges repeat both full endpoints.
     */
    public abstract val osisIdentifier: String

    /**
     * The USFM reference, such as `JHN 3:16`, `JHN 3:16-17` or `JHN 3:16-4:1`.
     *
     * For a range spanning books this package writes `JHN-ACT 21:25-1:2`.
     * USFM defines the `BOOK-BOOK` prefix for book ranges but no
     * coordinate-pair form for a cross-book verse range, so the two
     * coordinate groups are a documented, reversible extension.
     */
    public abstract val usfmIdentifier: String

    /** The verse itself, or the first verse of a range. */
    public abstract val start: VerseRef

    /**
     * Formats this reference with localized long or short book names.
     *
     * ```kotlin
     * Reference.parse("John 3:16").format(BibleLanguage.SPANISH) // "Juan 3:16"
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
     * Converts this reference to its stable JSON form as a map of strings,
     * integers and nested maps, for use with any JSON library.
     */
    public abstract fun toMap(): Map<String, Any?>

    /** Converts this reference to its stable JSON form. */
    public fun toJson(): String = Json.write(toMap())

    /** Returns [displayString]. */
    final override fun toString(): String = displayString

    /** Parsing and restoring of references. */
    public companion object {
        /** Largest chapter number accepted; a broad sanity limit, not an edition's count. */
        public const val MAX_CHAPTER_NUMBER: Int = 999

        /** Largest verse number accepted; see [MAX_CHAPTER_NUMBER]. */
        public const val MAX_VERSE_NUMBER: Int = 999

        /**
         * Parses a verse or a range, deciding which from the text.
         *
         * @param text Text such as `John 3:16` or `Jn 3:16-18`.
         * @param language The language of the book names; [BibleLanguage.AUTO] detects it.
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmStatic
        @JvmOverloads
        public fun parse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Reference = ReferenceParser.standard.parse(text, language)

        /** Parses a verse or range, returning `null` for invalid input. */
        @JvmStatic
        @JvmOverloads
        public fun parseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Reference? = ReferenceParser.standard.parseOrNull(text, language)

        /** Parses a verse or range into an explicit success or failure value. */
        @JvmStatic
        @JvmOverloads
        public fun parseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<Reference> = ReferenceParser.standard.parseDetailed(text, language)

        /**
         * Restores a reference from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): Reference = fromMap(Json.readObject(json, "reference"))

        /**
         * Restores a reference from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): Reference =
            when (val type = Json.typeName(json)) {
                "verse" -> VerseRef.fromMap(json)
                "range" -> VerseRangeRef.fromMap(json)
                else -> throw ReferenceFormatException("unknown reference type: $type")
            }

        /**
         * Parses a verse or full-endpoint range OSIS identifier.
         *
         * Supported shapes are `John.3.16` and `2Cor.6.14-2Cor.7.1`. A verse
         * may have a single lowercase subdivision after `!`, as in
         * `John.1.5!a`. The syntax and book identifiers are case-sensitive,
         * and surrounding whitespace is not accepted.
         *
         * @throws ReferenceFormatException when the input is malformed, names
         * an unknown book, has invalid coordinates, or is a non-ascending range.
         */
        @JvmStatic
        public fun fromOsisIdentifier(identifier: String): Reference = MachineIdentifiers.fromOsis(identifier)

        /**
         * Parses a USFM verse or range reference.
         *
         * Supported standard shapes are `JHN 3:16`, `JHN 3:16-17`, and
         * `JHN 3:16-4:1`, plus this package's reversible cross-book extension
         * `JHN-ACT 21:25-1:2`. A verse may have a single lowercase
         * subdivision, as in `JHN 1:5a`. Syntax and book identifiers are
         * case-sensitive.
         *
         * @throws ReferenceFormatException when the input is malformed, names
         * an unknown book, has invalid coordinates, or is a non-ascending range.
         */
        @JvmStatic
        public fun fromUsfmIdentifier(identifier: String): Reference = MachineIdentifiers.fromUsfm(identifier)
    }
}

/**
 * A reference to a single Bible verse.
 *
 * ```kotlin
 * val verse = VerseRef.parse("John 3:16")
 * verse.book.fullName // "John"
 * verse.chapter       // 3
 * verse.verse         // 16
 * ```
 *
 * @property book The Bible book containing this verse.
 * @property chapter The chapter number, from 1 to [Reference.MAX_CHAPTER_NUMBER].
 * @property verse The verse number within the chapter, from 1 to [Reference.MAX_VERSE_NUMBER].
 * @property subdivision An optional verse subdivision: one lowercase letter
 * `a`-`z`, or `null`. For `John 1:5a`, [verse] is `5` and the subdivision is `'a'`.
 * @throws IllegalArgumentException when a coordinate is out of range, or the
 * subdivision is not a lowercase letter.
 */
public class VerseRef
    @JvmOverloads
    constructor(
        public val book: BibleBook,
        public val chapter: Int,
        public val verse: Int,
        public val subdivision: Char? = null,
    ) : Reference(),
        Comparable<VerseRef> {
        init {
            require(chapter in 1..MAX_CHAPTER_NUMBER) {
                "chapter must be between 1 and $MAX_CHAPTER_NUMBER: $chapter"
            }
            require(verse in 1..MAX_VERSE_NUMBER) { "verse must be between 1 and $MAX_VERSE_NUMBER: $verse" }
            require(subdivision == null || subdivision in 'a'..'z') {
                "subdivision must be one lowercase letter a-z"
            }
        }

        /** The verse number with its subdivision, such as `5` or `5a`. */
        public val label: String
            get() = if (subdivision == null) verse.toString() else verse.toString() + subdivision

        override val displayString: String
            get() = "${book.fullName} $chapter:$label"

        override val osisIdentifier: String
            get() = "${book.osisIdentifier}.$chapter.$verse" + (if (subdivision == null) "" else "!$subdivision")

        override val usfmIdentifier: String
            get() = "${book.usfmIdentifier} $chapter:$label"

        /** This verse. */
        override val start: VerseRef
            get() = this

        /** Returns this verse in another book. */
        public fun withBook(book: BibleBook): VerseRef = VerseRef(book, chapter, verse, subdivision)

        /** Returns this verse in another chapter. */
        public fun withChapter(chapter: Int): VerseRef = VerseRef(book, chapter, verse, subdivision)

        /** Returns another verse of this chapter, keeping the subdivision. */
        public fun withVerse(verse: Int): VerseRef = VerseRef(book, chapter, verse, subdivision)

        /** Returns this verse with another subdivision, or with none for `null`. */
        public fun withSubdivision(subdivision: Char?): VerseRef = VerseRef(book, chapter, verse, subdivision)

        /**
         * Orders verses by book, chapter, verse and subdivision. A whole
         * verse sorts before its subdivisions.
         */
        override fun compareTo(other: VerseRef): Int {
            if (book != other.book) {
                return book.ordinal.compareTo(other.book.ordinal)
            }
            if (chapter != other.chapter) {
                return chapter.compareTo(other.chapter)
            }
            if (verse != other.verse) {
                return verse.compareTo(other.verse)
            }
            return (subdivision?.code ?: 0).compareTo(other.subdivision?.code ?: 0)
        }

        /** Whether [other] is the same verse. */
        override fun equals(other: Any?): Boolean =
            other is VerseRef &&
                book == other.book &&
                chapter == other.chapter &&
                verse == other.verse &&
                subdivision == other.subdivision

        /** A hash code consistent with [equals]. */
        override fun hashCode(): Int = Hashing.combine(book.ordinal, chapter, verse, subdivision?.code ?: 0)

        override fun toMap(): Map<String, Any?> {
            val result = LinkedHashMap<String, Any?>()
            result["type"] = "verse"
            result["book"] = book.abbreviation
            result["chapter"] = chapter
            result["verse"] = verse
            if (subdivision != null) {
                result["subdivision"] = subdivision.toString()
            }
            return result
        }

        /** Parsing and restoring of single verses. */
        public companion object {
            /**
             * Parses a single verse such as `John 3:16`.
             *
             * @throws ReferenceParseException when parsing fails, including for a range.
             */
            @JvmStatic
            @JvmOverloads
            public fun parse(
                text: String,
                language: BibleLanguage = BibleLanguage.AUTO,
            ): VerseRef = ReferenceParser.standard.parseVerse(text, language)

            /** Parses a single verse, returning `null` for invalid input. */
            @JvmStatic
            @JvmOverloads
            public fun parseOrNull(
                text: String?,
                language: BibleLanguage = BibleLanguage.AUTO,
            ): VerseRef? = ReferenceParser.standard.parseVerseOrNull(text, language)

            /** Parses a single verse into an explicit success or failure value. */
            @JvmStatic
            @JvmOverloads
            public fun parseDetailed(
                text: String,
                language: BibleLanguage = BibleLanguage.AUTO,
            ): ParseResult<VerseRef> = ReferenceParser.standard.parseVerseDetailed(text, language)

            /**
             * Restores a verse from JSON text written by [toJson].
             *
             * @throws ReferenceFormatException when the value does not have that shape.
             */
            @JvmStatic
            public fun fromJson(json: String): VerseRef = fromMap(Json.readObject(json, "reference"))

            /**
             * Restores a verse from a map with the shape written by [toMap].
             *
             * @throws ReferenceFormatException when the value does not have that shape.
             */
            @JvmStatic
            public fun fromMap(json: Map<*, *>): VerseRef {
                val book = Json.book(json)
                val chapter = Json.int(json, "chapter")
                val verse = Json.int(json, "verse")
                var subdivision: Char? = null
                val value = json["subdivision"]
                if (value != null) {
                    val text =
                        value as? String
                            ?: (value as? Char)?.toString()
                            ?: throw ReferenceFormatException("\"subdivision\" must be a string or null")
                    if (text.length != 1) {
                        throw ReferenceFormatException("subdivision must be one lowercase letter a-z")
                    }
                    subdivision = text[0]
                }
                return Json.checked { VerseRef(book, chapter, verse, subdivision) }
            }
        }
    }

/**
 * A range of verses from [start] to [end], both included.
 *
 * ```kotlin
 * val range = VerseRangeRef.parse("John 3:16-18")
 * range.start.verse // 16
 * range.end.verse   // 18
 * ```
 *
 * @property start The first verse.
 * @property end The last verse, which comes after [start].
 * @throws IllegalArgumentException when [end] does not come after [start].
 */
public class VerseRangeRef(
    override val start: VerseRef,
    public val end: VerseRef,
) : Reference() {
    init {
        require(start < end) { "end must come after start" }
    }

    override val displayString: String
        get() {
            val head = start.displayString
            if (start.book != end.book) {
                return "$head-${end.displayString}"
            }
            return if (start.chapter == end.chapter) "$head-${end.label}" else "$head-${end.chapter}:${end.label}"
        }

    override val osisIdentifier: String
        get() = "${start.osisIdentifier}-${end.osisIdentifier}"

    override val usfmIdentifier: String
        get() {
            if (start.book != end.book) {
                return "${start.book.usfmIdentifier}-${end.book.usfmIdentifier} " +
                    "${start.chapter}:${start.label}-${end.chapter}:${end.label}"
            }
            val head = start.usfmIdentifier
            return if (start.chapter == end.chapter) "$head-${end.label}" else "$head-${end.chapter}:${end.label}"
        }

    /** Returns this range with another first verse. */
    public fun withStart(start: VerseRef): VerseRangeRef = VerseRangeRef(start, end)

    /** Returns this range with another last verse. */
    public fun withEnd(end: VerseRef): VerseRangeRef = VerseRangeRef(start, end)

    /** Whether [other] is the same range. */
    override fun equals(other: Any?): Boolean = other is VerseRangeRef && start == other.start && end == other.end

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = Hashing.combine(start.hashCode(), end.hashCode())

    override fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["type"] = "range"
        result["start"] = start.toMap()
        result["end"] = end.toMap()
        return result
    }

    /** Parsing and restoring of verse ranges. */
    public companion object {
        /**
         * Parses a verse range such as `John 3:16-18`.
         *
         * @throws ReferenceParseException when parsing fails, including for a single verse.
         */
        @JvmStatic
        @JvmOverloads
        public fun parse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRangeRef = ReferenceParser.standard.parseRange(text, language)

        /** Parses a verse range, returning `null` for invalid input. */
        @JvmStatic
        @JvmOverloads
        public fun parseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRangeRef? = ReferenceParser.standard.parseRangeOrNull(text, language)

        /** Parses a verse range into an explicit success or failure value. */
        @JvmStatic
        @JvmOverloads
        public fun parseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<VerseRangeRef> = ReferenceParser.standard.parseRangeDetailed(text, language)

        /**
         * Restores a range from JSON text written by [toJson].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromJson(json: String): VerseRangeRef = fromMap(Json.readObject(json, "reference"))

        /**
         * Restores a range from a map with the shape written by [toMap].
         *
         * @throws ReferenceFormatException when the value does not have that shape.
         */
        @JvmStatic
        public fun fromMap(json: Map<*, *>): VerseRangeRef {
            val start = VerseRef.fromMap(Json.objectProperty(json, "start"))
            val end = VerseRef.fromMap(Json.objectProperty(json, "end"))
            return Json.checked { VerseRangeRef(start, end) }
        }
    }
}
