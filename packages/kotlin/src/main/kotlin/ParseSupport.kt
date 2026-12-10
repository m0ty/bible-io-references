package io.github.m0ty.bibleio.references

/**
 * Shared helpers for the parsers. They report an error through an [ErrorSink]
 * instead of throwing it, because the extractor rejects very many candidates.
 */
internal object ParseSupport {
    private const val INT64_MAX = "9223372036854775807"

    /** The value returned with a failure. */
    const val FAILED: Int = -1

    fun emptyError(reference: String): ParseError? =
        if (Text.isBlank(reference)) {
            ParseError(ReferenceParseErrorCode.EMPTY_REFERENCE, "reference must not be empty")
        } else {
            null
        }

    /** Parses and broadly validates a chapter or verse number; [FAILED] reports through [sink]. */
    fun number(
        value: String,
        component: String,
        maximum: Int,
        sink: ErrorSink,
    ): Int {
        if (!isInteger(value)) {
            sink.fail(
                ReferenceParseErrorCode.INVALID_NUMERIC_TOKEN,
                "$component token \"$value\" is not an integer",
            )
            return FAILED
        }
        var result = 0L
        for (digit in value) {
            result = result * 10 + (digit - '0')
            if (result > maximum) {
                sink.fail(
                    ReferenceParseErrorCode.NUMERIC_TOKEN_OUT_OF_RANGE,
                    "$component token \"$value\" exceeds the sanity limit $maximum",
                )
                return FAILED
            }
        }
        if (result <= 0) {
            sink.fail(
                ReferenceParseErrorCode.NON_POSITIVE_NUMERIC_TOKEN,
                "$component token \"$value\" must be greater than zero",
            )
            return FAILED
        }
        return result.toInt()
    }

    /**
     * Parses a verse number with an optional subdivision letter, such as
     * `16` or `16A`. The result packs both: see [verseOf] and [letterOf].
     */
    fun verseToken(
        token: String,
        component: String,
        sink: ErrorSink,
    ): Int {
        var digits = 0
        while (digits < token.length && Text.isAsciiDigit(token[digits])) {
            digits++
        }
        val hasLetter = digits == token.length - 1 && Text.isAsciiLetter(token[digits])
        if (digits == 0 || (digits != token.length && !hasLetter)) {
            sink.fail(
                ReferenceParseErrorCode.PATTERN_MISMATCH,
                "$component token \"$token\" must be a number with an optional letter a-z",
            )
            return FAILED
        }
        val verse = number(token.substring(0, digits), component, Reference.MAX_VERSE_NUMBER, sink)
        if (verse == FAILED) {
            return FAILED
        }
        val letter = if (hasLetter) (token[digits].code or 0x20) else 0
        return (verse shl 8) or letter
    }

    fun verseOf(packed: Int): Int = packed shr 8

    fun letterOf(packed: Int): Char? = if (packed and 0xff == 0) null else (packed and 0xff).toChar()

    /**
     * Whether [value] is a run of ASCII digits that fits in 64 bits, which is
     * what the reference implementation accepts as an integer.
     */
    private fun isInteger(value: String): Boolean {
        if (value.isEmpty()) {
            return false
        }
        for (unit in value) {
            if (!Text.isAsciiDigit(unit)) {
                return false
            }
        }
        var first = 0
        while (first < value.length - 1 && value[first] == '0') {
            first++
        }
        val length = value.length - first
        return length < INT64_MAX.length ||
            (length == INT64_MAX.length && value.substring(first) <= INT64_MAX)
    }
}

internal object Hashing {
    fun combine(
        first: Int,
        second: Int,
    ): Int = (first * 397) xor second

    fun combine(
        first: Int,
        second: Int,
        third: Int,
    ): Int = combine(combine(first, second), third)

    fun combine(
        first: Int,
        second: Int,
        third: Int,
        fourth: Int,
    ): Int = combine(combine(first, second, third), fourth)
}
