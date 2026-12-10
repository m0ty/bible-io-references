package io.github.m0ty.bibleio.references

import java.util.Collections

/** How a [ReferenceParser] resolves an alias that matches several books. */
public enum class ReferenceAmbiguityPolicy {
    /** Select the first candidate according to custom-alias and language priority. */
    PREFER_LANGUAGE_PRIORITY,

    /** Fail with [ReferenceParseErrorCode.AMBIGUOUS_BOOK] when distinct books match. */
    REJECT,
}

/**
 * A single possible interpretation of a parsed book token.
 *
 * @property book The book represented by this candidate.
 * @property alias The registered alias that produced this candidate.
 * @property language The alias language, or `null` for a language-neutral custom alias.
 * @property isCustom Whether this candidate came from caller-provided aliases.
 */
public class ReferenceBookCandidate(
    public val book: BibleBook,
    public val alias: String,
    public val language: BibleLanguage?,
    @get:JvmName("isCustom")
    public val isCustom: Boolean,
) {
    /** Whether [other] is a candidate with the same book, alias, language and origin. */
    override fun equals(other: Any?): Boolean =
        other is ReferenceBookCandidate &&
            book == other.book &&
            alias == other.alias &&
            language == other.language &&
            isCustom == other.isCustom

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = Hashing.combine(book.ordinal, alias.hashCode(), language?.ordinal ?: -1, if (isCustom) 1 else 0)

    /** Returns the alias and its book. */
    override fun toString(): String = "$alias -> ${book.fullName}"

    /** Returns this candidate as a map of JSON values. */
    public fun toMap(): Map<String, Any?> {
        val result = LinkedHashMap<String, Any?>()
        result["book"] = book.abbreviation
        result["alias"] = alias
        result["language"] = language?.code
        result["custom"] = isCustom
        return result
    }

    /** Returns a JSON object describing this candidate. */
    public fun toJson(): String = Json.write(toMap())
}

/**
 * Match information for one explicit book token in the source text.
 *
 * @property input The syntax-normalized book token, trimmed but otherwise unchanged.
 * @property selected The candidate chosen by the parser.
 */
public class ReferenceBookTokenMatch
    @JvmOverloads
    constructor(
        public val input: String,
        public val selected: ReferenceBookCandidate,
        alternatives: List<ReferenceBookCandidate> = emptyList(),
    ) {
        /** Other candidates that matched the same normalized token. */
        public val alternatives: List<ReferenceBookCandidate> = Collections.unmodifiableList(ArrayList(alternatives))

        /** The selected language, or `null` for a language-neutral custom alias. */
        public val detectedLanguage: BibleLanguage?
            get() = selected.language

        /** Whether the token could have selected a different book. */
        @get:JvmName("isAmbiguous")
        public val isAmbiguous: Boolean
            get() = alternatives.any { it.book != selected.book }

        /** Whether [other] is a match with the same input, selection and alternatives. */
        override fun equals(other: Any?): Boolean =
            other is ReferenceBookTokenMatch &&
                input == other.input &&
                selected == other.selected &&
                alternatives == other.alternatives

        /** A hash code consistent with [equals]. */
        override fun hashCode(): Int = Hashing.combine(input.hashCode(), selected.hashCode(), alternatives.size)

        /** Returns the token and the selected candidate. */
        override fun toString(): String = "\"$input\": $selected"

        /** Returns this match as a map of JSON values. */
        public fun toMap(): Map<String, Any?> {
            val result = LinkedHashMap<String, Any?>()
            result["input"] = input
            result["selected"] = selected.toMap()
            result["alternatives"] = alternatives.map { it.toMap() }
            return result
        }

        /** Returns a JSON object describing this match. */
        public fun toJson(): String = Json.write(toMap())
    }

/**
 * Metadata captured while a reference is parsed successfully.
 *
 * @property normalizedInput The Unicode-syntax-normalized, trimmed, whitespace-normalized source.
 */
public class ReferenceParseMetadata
    @JvmOverloads
    constructor(
        public val normalizedInput: String,
        bookMatches: List<ReferenceBookTokenMatch> = emptyList(),
    ) {
        /** Matches for each explicit book token in source order. */
        public val bookMatches: List<ReferenceBookTokenMatch> = Collections.unmodifiableList(ArrayList(bookMatches))

        /** Every distinct language selected for explicit book tokens, in source order. */
        public val detectedLanguages: List<BibleLanguage>
            get() {
                val languages = ArrayList<BibleLanguage>()
                for (match in bookMatches) {
                    val language = match.detectedLanguage
                    if (language != null && !languages.contains(language)) {
                        languages.add(language)
                    }
                }
                return Collections.unmodifiableList(languages)
            }

        /** The one detected language, or `null` for mixed or language-neutral matches. */
        public val detectedLanguage: BibleLanguage?
            get() = detectedLanguages.singleOrNull()

        /** All non-selected book candidates in source order. */
        public val alternateMatches: List<ReferenceBookCandidate>
            get() = Collections.unmodifiableList(bookMatches.flatMap { it.alternatives })

        /** Whether any explicit token matched more than one distinct book. */
        @get:JvmName("hasAmbiguity")
        public val hasAmbiguity: Boolean
            get() = bookMatches.any { it.isAmbiguous }

        /** Whether [other] is metadata with the same normalized input and book matches. */
        override fun equals(other: Any?): Boolean =
            other is ReferenceParseMetadata &&
                normalizedInput == other.normalizedInput &&
                bookMatches == other.bookMatches

        /** A hash code consistent with [equals]. */
        override fun hashCode(): Int = Hashing.combine(normalizedInput.hashCode(), bookMatches.size)

        /** Returns [normalizedInput]. */
        override fun toString(): String = normalizedInput

        /** Returns this metadata as a map of JSON values. */
        public fun toMap(): Map<String, Any?> {
            val result = LinkedHashMap<String, Any?>()
            result["normalizedInput"] = normalizedInput
            result["detectedLanguage"] = detectedLanguage?.code
            result["detectedLanguages"] = detectedLanguages.map { it.code }
            result["bookMatches"] = bookMatches.map { it.toMap() }
            return result
        }

        /** Returns a JSON object describing this metadata. */
        public fun toJson(): String = Json.write(toMap())

        /** Shared instances. */
        public companion object {
            /** Empty metadata, for results that were not produced by a parser. */
            @JvmField
            public val EMPTY: ReferenceParseMetadata = ReferenceParseMetadata("")
        }
    }

/**
 * The result of a non-throwing parse: either a value with its metadata, or
 * the error that explains the failure.
 *
 * ```kotlin
 * val result = Reference.parseDetailed(input)
 * if (result.isSuccess) {
 *     show(result.value)
 * } else {
 *     report(result.errorCode)
 * }
 * ```
 *
 * @param T The kind of value parsed.
 * @property value The parsed value, or `null` after a failure.
 * @property metadata Information about normalization, language detection, and
 * book matching, or `null` after a failure.
 */
public class ParseResult<out T : Any> private constructor(
    public val value: T?,
    public val metadata: ReferenceParseMetadata?,
    private val failure: ParseError?,
) {
    internal constructor(value: T, metadata: ReferenceParseMetadata) : this(value, metadata, null)

    internal constructor(failure: ParseError) : this(null, null, failure)

    /** Whether parsing succeeded. */
    @get:JvmName("isSuccess")
    public val isSuccess: Boolean
        get() = failure == null

    /** The kind of failure, or `null` after a success. */
    public val errorCode: ReferenceParseErrorCode?
        get() = failure?.code

    /** Why parsing failed, or `null` after a success. */
    public val error: ReferenceParseException?
        get() = failure?.toException()

    /**
     * Returns the value, or throws the parse error.
     *
     * @throws ReferenceParseException when parsing failed.
     */
    public fun getOrThrow(): T = value ?: throw failure!!.toException()

    /** Returns the value, or `null` when parsing failed. */
    public fun getOrNull(): T? = value

    /** Returns the value or the error. */
    override fun toString(): String = value?.toString() ?: failure!!.toException().message!!

    internal val parseError: ParseError?
        get() = failure
}
