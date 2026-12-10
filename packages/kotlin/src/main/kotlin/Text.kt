package io.github.m0ty.bibleio.references

import java.util.Locale

/**
 * Whitespace and case helpers that match the reference implementation
 * exactly, independent of the default locale and of the platform's own
 * definition of whitespace.
 */
internal object Text {
    /** A regular-expression class for the whitespace the grammar skips. */
    const val SPACE_CLASS: String =
        """[\t\n\u000b\f\r    -     　﻿]"""

    /** A regular-expression class for any character except a line terminator. */
    const val ANY_CLASS: String = """[^\n\r  ]"""

    fun isSpace(value: Char): Boolean {
        if (value <= ' ') {
            return value == ' ' || (value >= '\t' && value <= '\r')
        }
        if (value < ' ') {
            return false
        }
        return value == ' ' ||
            value == ' ' ||
            (value >= ' ' && value <= ' ') ||
            value == ' ' ||
            value == ' ' ||
            value == ' ' ||
            value == ' ' ||
            value == '　' ||
            value == '﻿'
    }

    private fun isTrimmed(value: Char): Boolean = isSpace(value) || value == '\u0085'

    /** Removes leading and trailing whitespace, including U+0085. */
    fun trim(value: String): String {
        var start = 0
        var end = value.length
        while (start < end && isTrimmed(value[start])) {
            start++
        }
        while (end > start && isTrimmed(value[end - 1])) {
            end--
        }
        return if (start == 0 && end == value.length) value else value.substring(start, end)
    }

    /** Removes leading whitespace, including U+0085. */
    fun trimStart(value: String): String {
        var start = 0
        while (start < value.length && isTrimmed(value[start])) {
            start++
        }
        return if (start == 0) value else value.substring(start)
    }

    /** Replaces every run of whitespace with one space. */
    fun collapseWhitespace(value: String): String {
        var needed = false
        for (index in value.indices) {
            val current = value[index]
            if (isSpace(current) && (current != ' ' || (index + 1 < value.length && isSpace(value[index + 1])))) {
                needed = true
                break
            }
        }
        if (!needed) {
            return value
        }
        val builder = StringBuilder(value.length)
        var inRun = false
        for (current in value) {
            if (isSpace(current)) {
                if (!inRun) {
                    builder.append(' ')
                }
                inRun = true
            } else {
                builder.append(current)
                inRun = false
            }
        }
        return builder.toString()
    }

    /** Whether [value] is empty or only whitespace. */
    fun isBlank(value: String): Boolean {
        for (current in value) {
            if (!isTrimmed(current)) {
                return false
            }
        }
        return true
    }

    /** Lowercases without regard to the default locale. */
    fun toLower(value: String): String = value.lowercase(Locale.ROOT)

    fun isAsciiDigit(value: Char): Boolean = value in '0'..'9'

    fun isAsciiLetter(value: Char): Boolean = value in 'A'..'Z' || value in 'a'..'z'

    /** Returns [value] without any occurrence of [removed]; the same instance when there is none. */
    fun without(
        value: String,
        removed: Char,
    ): String = if (value.indexOf(removed) < 0) value else value.replace(removed.toString(), "")
}
