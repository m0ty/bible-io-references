package io.github.m0ty.bibleio.references

import java.util.Collections

/**
 * A half-open UTF-16 source span `[start, end)`.
 *
 * @property start Inclusive UTF-16 start offset.
 * @property end Exclusive UTF-16 end offset.
 */
public class ReferenceInputSpan(
    public val start: Int,
    public val end: Int,
) {
    /** Number of UTF-16 code units covered. */
    public val length: Int
        get() = end - start

    /** Whether [other] is a span covering the same offsets. */
    override fun equals(other: Any?): Boolean = other is ReferenceInputSpan && start == other.start && end == other.end

    /** A hash code consistent with [equals]. */
    override fun hashCode(): Int = Hashing.combine(start, end)

    /** Returns the span as `[start, end)`. */
    override fun toString(): String = "[$start, $end)"
}

/**
 * The normalized input and its UTF-16 mapping back to the original text.
 *
 * @property originalText The text as it was given.
 * @property normalizedText Syntax-normalized text. Letter case and whitespace runs are preserved.
 */
public class ReferenceInputNormalization internal constructor(
    public val originalText: String,
    public val normalizedText: String,
    private val starts: IntArray,
    private val ends: IntArray,
) {
    /** Whether normalization changed the input text. */
    @get:JvmName("isChanged")
    public val isChanged: Boolean
        get() = normalizedText != originalText

    /**
     * One original source span per UTF-16 code unit in [normalizedText].
     *
     * Both halves of a surrogate pair point to the complete original scalar.
     * Removed marks are attached to the nearest preceding emitted scalar, or
     * to the first scalar when they occur at the beginning of the input.
     */
    public val sourceSpans: List<ReferenceInputSpan>
        get() {
            val spans = ArrayList<ReferenceInputSpan>(starts.size)
            for (index in starts.indices) {
                spans.add(ReferenceInputSpan(starts[index], ends[index]))
            }
            return Collections.unmodifiableList(spans)
        }

    /**
     * Maps normalized UTF-16 `[start, end)` to its exact original source span.
     *
     * A non-empty span that includes a normalized surrogate code unit maps to
     * the complete source scalar. Removed controls and marks between selected
     * output characters are included in the returned span.
     *
     * @throws IndexOutOfBoundsException when the offsets are outside the
     * normalized text, or [end] is less than [start].
     */
    public fun mapNormalizedSpan(
        start: Int,
        end: Int,
    ): ReferenceInputSpan {
        val length = normalizedText.length
        if (start < 0 || start > length) {
            throw IndexOutOfBoundsException("start must be between 0 and $length: $start")
        }
        if (end < start || end > length) {
            throw IndexOutOfBoundsException("end must be between $start and $length: $end")
        }
        if (start < end) {
            return ReferenceInputSpan(starts[start], ends[end - 1])
        }
        if (starts.isEmpty()) {
            // The only normalized span is empty. When normalization removed the
            // complete input, preserving that source extent is more useful than
            // silently losing it (and makes full-input mapping lossless).
            return ReferenceInputSpan(0, originalText.length)
        }
        val offset = if (start == starts.size) ends[ends.size - 1] else starts[start]
        return ReferenceInputSpan(offset, offset)
    }

    /**
     * Returns the original source text represented by normalized `[start, end)`.
     *
     * @throws IndexOutOfBoundsException when the offsets are invalid.
     */
    public fun originalTextFor(
        start: Int,
        end: Int,
    ): String {
        val span = mapNormalizedSpan(start, end)
        return originalText.substring(span.start, span.end)
    }
}

/**
 * Dependency-free Unicode normalization for Bible-reference input.
 *
 * This is deliberately a small, reference-syntax-oriented normalization
 * rather than general Unicode NFKD normalization. It keeps letter case and
 * whitespace runs unchanged.
 */
public object ReferenceInputNormalizer {
    /**
     * Returns [input] with common compatibility characters normalized.
     *
     * Fullwidth forms and Arabic-Indic digits become ASCII; dash, colon,
     * comma, semicolon and space variants become their ASCII forms; and
     * combining marks, vocalization marks and invisible direction controls
     * are removed.
     *
     * ```kotlin
     * ReferenceInputNormalizer.normalize("John ٣：١٦") // "John 3:16"
     * ```
     */
    @JvmStatic
    public fun normalize(input: String): String = if (isAlreadyNormalized(input)) input else normalizeDetailed(input).normalizedText

    /**
     * Normalizes [input] for parsing: surrounding whitespace is removed and
     * every other whitespace character becomes a plain space, so the grammar
     * only ever sees U+0020.
     */
    internal fun normalizeForParsing(input: String): String = Text.trim(lineWhitespaceToSpace(normalize(input)))

    /** Replaces tabs, line breaks and the other whitespace that normalization keeps. */
    internal fun lineWhitespaceToSpace(value: String): String {
        var first = -1
        for (index in value.indices) {
            if (isLineWhitespace(value[index])) {
                first = index
                break
            }
        }
        if (first < 0) {
            return value
        }
        val buffer = value.toCharArray()
        for (index in first until buffer.size) {
            if (isLineWhitespace(buffer[index])) {
                buffer[index] = ' '
            }
        }
        return String(buffer)
    }

    private fun isLineWhitespace(value: Char): Boolean = value in '\t'..'\r' || value == '\u0085' || value == '\u2028' || value == '\u2029'

    /**
     * Normalizes [input] and keeps the UTF-16 source span of every output
     * code unit, so that a position in the normalized text can be mapped back.
     */
    @JvmStatic
    public fun normalizeDetailed(input: String): ReferenceInputNormalization {
        val output = StringBuilder(input.length)
        var starts = IntArray(input.length)
        var ends = IntArray(input.length)
        var count = 0
        var pendingRemovedStart = -1
        var lastEmissionStart = 0
        var offset = 0
        while (offset < input.length) {
            val value = codePointAt(input, offset)
            val sourceEnd = offset + (if (value > 0xffff) 2 else 1)
            if (isRemoved(value)) {
                if (count == 0) {
                    if (pendingRemovedStart < 0) {
                        pendingRemovedStart = offset
                    }
                } else {
                    for (index in lastEmissionStart until count) {
                        ends[index] = sourceEnd
                    }
                }
                offset = sourceEnd
                continue
            }
            val normalized = normalizeCodePoint(value)
            val sourceStart = if (pendingRemovedStart >= 0) pendingRemovedStart else offset
            pendingRemovedStart = -1
            lastEmissionStart = count
            val units = if (normalized > 0xffff) 2 else 1
            if (count + units > starts.size) {
                starts = starts.copyOf(starts.size * 2 + 2)
                ends = ends.copyOf(ends.size * 2 + 2)
            }
            if (units == 2) {
                val scalar = normalized - 0x10000
                output.append((0xd800 + (scalar shr 10)).toChar())
                output.append((0xdc00 + (scalar and 0x3ff)).toChar())
            } else {
                output.append(normalized.toChar())
            }
            repeat(units) {
                starts[count] = sourceStart
                ends[count] = sourceEnd
                count++
            }
            offset = sourceEnd
        }
        return ReferenceInputNormalization(input, output.toString(), starts.copyOf(count), ends.copyOf(count))
    }

    internal fun isBidiControl(value: Int): Boolean =
        value == 0x061c ||
            value == 0x200e ||
            value == 0x200f ||
            (value in 0x202a..0x202e) ||
            (value in 0x2066..0x206f)

    /**
     * Whether normalization would return [input] unchanged. Most input is
     * plain text, and parsers normalize every candidate, so this avoids
     * building source spans that the caller would then discard.
     */
    private fun isAlreadyNormalized(input: String): Boolean {
        var offset = 0
        while (offset < input.length) {
            // ASCII is never removed or replaced.
            if (input[offset].code < 0x80) {
                offset++
                continue
            }
            val value = codePointAt(input, offset)
            if (isRemoved(value) || normalizeCodePoint(value) != value) {
                return false
            }
            offset += if (value > 0xffff) 2 else 1
        }
        return true
    }

    // A lone surrogate is returned as its own code unit.
    private fun codePointAt(
        input: String,
        offset: Int,
    ): Int {
        val first = input[offset].code
        if (first in 0xd800..0xdbff && offset + 1 < input.length) {
            val second = input[offset + 1].code
            if (second in 0xdc00..0xdfff) {
                return 0x10000 + ((first - 0xd800) shl 10) + second - 0xdc00
            }
        }
        return first
    }

    private fun normalizeCodePoint(value: Int): Int {
        // Fullwidth ASCII forms.
        if (value in 0xff01..0xff5e) {
            return value - 0xfee0
        }
        // Arabic-Indic and Eastern Arabic/Persian digits.
        if (value in 0x0660..0x0669) {
            return 0x30 + value - 0x0660
        }
        if (value in 0x06f0..0x06f9) {
            return 0x30 + value - 0x06f0
        }
        if (isComma(value)) {
            return ','.code
        }
        if (isSemicolon(value)) {
            return ';'.code
        }
        if (isColon(value)) {
            return ':'.code
        }
        if (isDash(value)) {
            return '-'.code
        }
        return if (isSpace(value)) ' '.code else value
    }

    private fun isComma(value: Int): Boolean =
        value == 0x060c ||
            value == 0x3001 ||
            value == 0xfe10 ||
            value == 0xfe11 ||
            value == 0xfe50 ||
            value == 0xfe51 ||
            value == 0xff64

    private fun isSemicolon(value: Int): Boolean = value == 0x061b || value == 0xfe14 || value == 0xfe54

    private fun isColon(value: Int): Boolean = value == 0x2236 || value == 0xfe13 || value == 0xfe55

    private fun isDash(value: Int): Boolean =
        value == 0x05be ||
            (value in 0x2010..0x2015) ||
            value == 0x2212 ||
            value == 0x2e3a ||
            value == 0x2e3b ||
            value == 0xfe58 ||
            value == 0xfe63

    private fun isSpace(value: Int): Boolean =
        value == 0x00a0 ||
            value == 0x1680 ||
            (value in 0x2000..0x200a) ||
            value == 0x202f ||
            value == 0x205f ||
            value == 0x3000

    private fun isRemoved(value: Int): Boolean =
        isBidiControl(value) ||
            isInvisibleFormat(value) ||
            isVariationSelector(value) ||
            isCombiningDiacritic(value) ||
            isHebrewMark(value) ||
            isArabicMark(value)

    private fun isInvisibleFormat(value: Int): Boolean =
        value == 0x00ad ||
            value == 0x180e ||
            (value in 0x200b..0x200d) ||
            value == 0x2060 ||
            value == 0xfeff

    private fun isVariationSelector(value: Int): Boolean = (value in 0xfe00..0xfe0f) || (value in 0xe0100..0xe01ef)

    private fun isCombiningDiacritic(value: Int): Boolean =
        (value in 0x0300..0x036f) ||
            (value in 0x1dc0..0x1dff) ||
            (value in 0x20d0..0x20ff) ||
            (value in 0xfe20..0xfe2f)

    private fun isHebrewMark(value: Int): Boolean =
        (value in 0x0591..0x05bd) ||
            value == 0x05bf ||
            (value in 0x05c1..0x05c2) ||
            (value in 0x05c4..0x05c5) ||
            value == 0x05c7

    private fun isArabicMark(value: Int): Boolean =
        (value in 0x0610..0x061a) ||
            (value in 0x064b..0x065f) ||
            value == 0x0670 ||
            (value in 0x06d6..0x06dc) ||
            (value in 0x06df..0x06e4) ||
            (value in 0x06e7..0x06e8) ||
            (value in 0x06ea..0x06ed) ||
            (value in 0x08d3..0x08e1) ||
            (value in 0x08e3..0x08ff)
}
