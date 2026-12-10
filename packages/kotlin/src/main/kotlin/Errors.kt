package io.github.m0ty.bibleio.references

/**
 * Stable machine-readable codes for reference parsing failures.
 *
 * @property codeName The stable snake_case name, such as `unknown_book`,
 * shared with the other BibleIO References packages.
 */
public enum class ReferenceParseErrorCode(
    public val codeName: String,
) {
    /** The input is empty or only whitespace. */
    EMPTY_REFERENCE("empty_reference"),

    /** The input does not have the shape of a reference. */
    PATTERN_MISMATCH("pattern_mismatch"),

    /** The book name or abbreviation is not recognized. */
    UNKNOWN_BOOK("unknown_book"),

    /** A chapter or verse is not a valid number. */
    INVALID_NUMERIC_TOKEN("invalid_numeric_token"),

    /** A chapter or verse is zero or negative. */
    NON_POSITIVE_NUMERIC_TOKEN("non_positive_numeric_token"),

    /** A chapter or verse exceeds the broad sanity limits. */
    NUMERIC_TOKEN_OUT_OF_RANGE("numeric_token_out_of_range"),

    /** The book token is empty after normalization. */
    EMPTY_BOOK_TOKEN("empty_book_token"),

    /** Several books match under [ReferenceAmbiguityPolicy.REJECT]. */
    AMBIGUOUS_BOOK("ambiguous_book"),

    /** The selected language has no parser data. */
    UNSUPPORTED_LANGUAGE("unsupported_language"),

    /** A range within one book ends at or before its start. */
    SAME_BOOK_RANGE_NOT_ASCENDING("same_book_range_not_ascending"),

    /** A range across books ends at or before its start. */
    CROSS_BOOK_RANGE_NOT_ASCENDING("cross_book_range_not_ascending"),

    /** A required chapter or verse is missing. */
    MISSING_NUMERIC_TOKEN("missing_numeric_token"),
    ;

    /** Returns [codeName]. */
    override fun toString(): String = codeName
}

/**
 * Thrown when text cannot be parsed as a reference, passage or verse label.
 *
 * ```kotlin
 * try {
 *     Reference.parse("InvalidBook 3:16")
 * } catch (error: ReferenceParseException) {
 *     error.code     // ReferenceParseErrorCode.UNKNOWN_BOOK
 *     error.codeName // "unknown_book"
 * }
 * ```
 *
 * @property code The kind of failure.
 * @property details Human-readable details about the failure, when available.
 */
public class ReferenceParseException
    @JvmOverloads
    constructor(
        public val code: ReferenceParseErrorCode,
        public val details: String? = null,
    ) : IllegalArgumentException(if (details == null) code.codeName else "${code.codeName}: $details") {
        /** The stable snake_case name of [code], such as `unknown_book`. */
        public val codeName: String
            get() = code.codeName

        private companion object {
            private const val serialVersionUID = 1L
        }
    }

/**
 * Thrown for a malformed machine identifier (OSIS or USFM) or a JSON value
 * that does not have the shape written by `toJson`.
 *
 * @property identifier The offending identifier, when the failure concerns one.
 */
public class ReferenceFormatException
    @JvmOverloads
    constructor(
        message: String,
        public val identifier: String? = null,
        cause: Throwable? = null,
    ) : IllegalArgumentException(message, cause) {
        private companion object {
            private const val serialVersionUID = 1L
        }
    }

/**
 * A parse failure before it becomes an exception. The extractor rejects very
 * many candidates, and an exception records a stack trace when it is created.
 */
internal class ParseError(
    @JvmField val code: ReferenceParseErrorCode,
    @JvmField val details: String,
) {
    fun toException(): ReferenceParseException = ReferenceParseException(code, details)
}

/** Receives the failure of a helper that returns a plain value. */
internal class ErrorSink {
    @JvmField
    var error: ParseError? = null

    fun fail(
        code: ReferenceParseErrorCode,
        details: String,
    ) {
        error = ParseError(code, details)
    }
}
