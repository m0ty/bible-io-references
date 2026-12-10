package io.github.m0ty.bibleio.references

/** Reading and writing of the stable JSON forms, without a JSON library. */
internal object Json {
    /** Writes a tree of maps, lists, strings, numbers, booleans and nulls as compact JSON. */
    fun write(value: Any?): String = StringBuilder().also { write(it, value) }.toString()

    /**
     * Reads JSON text into maps, lists, strings, [Long] or [Double] numbers,
     * booleans and nulls.
     *
     * @throws ReferenceFormatException when the text is not valid JSON.
     */
    fun read(text: String): Any? {
        val reader = Reader(text)
        try {
            reader.skipSpace()
            val value = reader.value(0)
            reader.skipSpace()
            if (reader.position != text.length) {
                throw reader.invalid()
            }
            return value
        } catch (error: StringIndexOutOfBoundsException) {
            throw ReferenceFormatException("The text is not valid JSON.", null, error)
        }
    }

    /** Reads JSON text that must hold an object. */
    fun readObject(
        text: String,
        component: String,
    ): Map<*, *> = requireObject(read(text), component)

    fun requireObject(
        value: Any?,
        component: String,
    ): Map<*, *> = value as? Map<*, *> ?: throw ReferenceFormatException("\"$component\" must be an object")

    fun objectProperty(
        json: Map<*, *>,
        name: String,
    ): Map<*, *> = json[name] as? Map<*, *> ?: throw ReferenceFormatException("\"$name\" must be an object")

    fun listProperty(
        json: Map<*, *>,
        name: String,
    ): List<*> = json[name] as? List<*> ?: throw ReferenceFormatException("\"$name\" must be an array")

    fun int(
        json: Map<*, *>,
        name: String,
    ): Int = intOrNull(json[name]) ?: throw ReferenceFormatException("\"$name\" must be an integer")

    /**
     * Reads a 32-bit integer. A map built by a JSON library may hold whole
     * numbers as floating point; text read by [read] never does.
     */
    fun intOrNull(value: Any?): Int? =
        when (value) {
            is Int -> value
            is Long -> if (value >= Int.MIN_VALUE && value <= Int.MAX_VALUE) value.toInt() else null
            is Short -> value.toInt()
            is Byte -> value.toInt()
            is WholeNumberHint -> null
            is Double -> if (value == Math.rint(value) && Math.abs(value) <= Int.MAX_VALUE) value.toInt() else null
            is Float -> intOrNull(value.toDouble())
            else -> null
        }

    fun book(json: Map<*, *>): BibleBook {
        val text = json["book"] as? String
        if (text == null || Text.isBlank(text)) {
            throw ReferenceFormatException("\"book\" must be a non-empty string")
        }
        return BibleBook.fromStoredName(text) ?: throw ReferenceFormatException("unknown Bible book: $text")
    }

    fun typeName(json: Map<*, *>): String? = json["type"]?.toString()

    /** Runs a checked constructor, reporting an invalid value as a format error. */
    inline fun <T> checked(create: () -> T): T {
        try {
            return create()
        } catch (error: ReferenceFormatException) {
            throw error
        } catch (error: IllegalArgumentException) {
            throw ReferenceFormatException(error.message ?: "invalid value", null, error)
        }
    }

    /**
     * A number that JSON text wrote with a fraction or an exponent. It is
     * never an integer, even when its value is whole.
     */
    class WholeNumberHint(
        @JvmField val value: Double,
    )

    private fun write(
        output: StringBuilder,
        value: Any?,
    ) {
        when (value) {
            null -> output.append("null")
            is Boolean -> output.append(if (value) "true" else "false")
            is Int -> output.append(value)
            is Long -> output.append(value)
            is String -> writeString(output, value)
            is Map<*, *> -> {
                output.append('{')
                var first = true
                for ((key, item) in value) {
                    if (!first) {
                        output.append(',')
                    }
                    first = false
                    writeString(output, key as String)
                    output.append(':')
                    write(output, item)
                }
                output.append('}')
            }
            is List<*> -> {
                output.append('[')
                for (index in value.indices) {
                    if (index > 0) {
                        output.append(',')
                    }
                    write(output, value[index])
                }
                output.append(']')
            }
            else -> throw IllegalStateException("cannot write ${value.javaClass}")
        }
    }

    private const val HEX = "0123456789abcdef"

    private fun writeString(
        output: StringBuilder,
        text: String,
    ) {
        output.append('"')
        for (index in text.indices) {
            val unit = text[index]
            when {
                unit == '"' || unit == '\\' -> output.append('\\').append(unit)
                unit == '\n' -> output.append("\\n")
                unit == '\r' -> output.append("\\r")
                unit == '\t' -> output.append("\\t")
                unit < ' ' || isLoneSurrogate(text, index) -> {
                    val code = unit.code
                    output
                        .append("\\u")
                        .append(HEX[code shr 12 and 0xf])
                        .append(HEX[code shr 8 and 0xf])
                        .append(HEX[code shr 4 and 0xf])
                        .append(HEX[code and 0xf])
                }
                // Book names in many scripts stay readable; the output is still valid JSON.
                else -> output.append(unit)
            }
        }
        output.append('"')
    }

    private fun isLoneSurrogate(
        text: String,
        index: Int,
    ): Boolean {
        val code = text[index].code
        if (code in 0xd800..0xdbff) {
            return index + 1 >= text.length || text[index + 1].code !in 0xdc00..0xdfff
        }
        if (code in 0xdc00..0xdfff) {
            return index == 0 || text[index - 1].code !in 0xd800..0xdbff
        }
        return false
    }

    private class Reader(
        private val text: String,
    ) {
        @JvmField
        var position = 0

        fun invalid(): ReferenceFormatException = ReferenceFormatException("The text is not valid JSON (at offset $position).")

        fun skipSpace() {
            while (position < text.length) {
                val unit = text[position]
                if (unit != ' ' && unit != '\n' && unit != '\r' && unit != '\t') {
                    break
                }
                position++
            }
        }

        fun value(depth: Int): Any? {
            if (depth > MAX_DEPTH) {
                throw ReferenceFormatException("The JSON text is nested too deeply.")
            }
            return when (val current = text[position]) {
                '{' -> readObject(depth)
                '[' -> readArray(depth)
                '"' -> readString()
                't' -> literal("true", true)
                'f' -> literal("false", false)
                'n' -> literal("null", null)
                else -> if (current == '-' || Text.isAsciiDigit(current)) readNumber() else throw invalid()
            }
        }

        private fun readObject(depth: Int): Map<String, Any?> {
            val result = LinkedHashMap<String, Any?>()
            position++
            skipSpace()
            if (text[position] == '}') {
                position++
                return result
            }
            while (true) {
                skipSpace()
                if (text[position] != '"') {
                    throw invalid()
                }
                val key = readString()
                skipSpace()
                if (text[position] != ':') {
                    throw invalid()
                }
                position++
                skipSpace()
                result[key] = value(depth + 1)
                skipSpace()
                val next = text[position++]
                if (next == '}') {
                    return result
                }
                if (next != ',') {
                    position--
                    throw invalid()
                }
            }
        }

        private fun readArray(depth: Int): List<Any?> {
            val result = ArrayList<Any?>()
            position++
            skipSpace()
            if (text[position] == ']') {
                position++
                return result
            }
            while (true) {
                skipSpace()
                result.add(value(depth + 1))
                skipSpace()
                val next = text[position++]
                if (next == ']') {
                    return result
                }
                if (next != ',') {
                    position--
                    throw invalid()
                }
            }
        }

        private fun literal(
            word: String,
            value: Any?,
        ): Any? {
            if (!text.startsWith(word, position)) {
                throw invalid()
            }
            position += word.length
            return value
        }

        private fun readNumber(): Any {
            val start = position
            if (text[position] == '-') {
                position++
            }
            val integerStart = position
            while (position < text.length && Text.isAsciiDigit(text[position])) {
                position++
            }
            val integerDigits = position - integerStart
            if (integerDigits == 0 || (integerDigits > 1 && text[integerStart] == '0')) {
                throw invalid()
            }
            var isInteger = true
            if (position < text.length && text[position] == '.') {
                isInteger = false
                position++
                val fraction = position
                while (position < text.length && Text.isAsciiDigit(text[position])) {
                    position++
                }
                if (position == fraction) {
                    throw invalid()
                }
            }
            if (position < text.length && (text[position] == 'e' || text[position] == 'E')) {
                isInteger = false
                position++
                if (position < text.length && (text[position] == '+' || text[position] == '-')) {
                    position++
                }
                val exponent = position
                while (position < text.length && Text.isAsciiDigit(text[position])) {
                    position++
                }
                if (position == exponent) {
                    throw invalid()
                }
            }
            val token = text.substring(start, position)
            if (isInteger && integerDigits <= 18) {
                return token.toLong()
            }
            return WholeNumberHint(token.toDouble())
        }

        private fun readString(): String {
            val result = StringBuilder()
            position++
            while (true) {
                val current = text[position++]
                if (current == '"') {
                    return result.toString()
                }
                if (current < ' ') {
                    position--
                    throw invalid()
                }
                if (current != '\\') {
                    result.append(current)
                    continue
                }
                when (val escape = text[position++]) {
                    '"', '\\', '/' -> result.append(escape)
                    'n' -> result.append('\n')
                    't' -> result.append('\t')
                    'r' -> result.append('\r')
                    'b' -> result.append('\b')
                    'f' -> result.append('\u000c')
                    'u' -> {
                        var code = 0
                        repeat(4) {
                            val digit = Character.digit(text[position++], 16)
                            if (digit < 0) {
                                position--
                                throw invalid()
                            }
                            code = code * 16 + digit
                        }
                        result.append(code.toChar())
                    }
                    else -> {
                        position--
                        throw invalid()
                    }
                }
            }
        }
    }

    private const val MAX_DEPTH = 256
}
