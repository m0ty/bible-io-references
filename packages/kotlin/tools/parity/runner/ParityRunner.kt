// Evaluates a parity corpus with this package and writes one JSON result per line.
//
// Usage: ./gradlew parity -Pcorpus=CORPUS -Presults=OUTPUT
//
// The corpus contains lone surrogates, so this tool carries a small JSON
// reader and writer of its own that keep them intact.
import io.github.m0ty.bibleio.references.BibleBook
import io.github.m0ty.bibleio.references.BibleLanguage
import io.github.m0ty.bibleio.references.ParseResult
import io.github.m0ty.bibleio.references.Passage
import io.github.m0ty.bibleio.references.PassageParser
import io.github.m0ty.bibleio.references.Reference
import io.github.m0ty.bibleio.references.ReferenceAmbiguityPolicy
import io.github.m0ty.bibleio.references.ReferenceBookNameStyle
import io.github.m0ty.bibleio.references.ReferenceExtractor
import io.github.m0ty.bibleio.references.ReferenceFormatException
import io.github.m0ty.bibleio.references.ReferenceInputNormalizer
import io.github.m0ty.bibleio.references.ReferenceParseException
import io.github.m0ty.bibleio.references.ReferenceParseMetadata
import io.github.m0ty.bibleio.references.ReferenceParser
import io.github.m0ty.bibleio.references.VerseLabel
import java.io.File

private val standard = ReferenceParser()
private val parsers = HashMap<String, ReferenceParser>()

fun main(args: Array<String>) {
    val lines = File(args[0]).readText(Charsets.UTF_8).split("\n").filter { it.isNotEmpty() }
    val output = StringBuilder()
    for (line in lines) {
        @Suppress("UNCHECKED_CAST")
        val case = MiniJson.parse(line) as Map<String, Any?>
        val result =
            try {
                evaluate(case)
            } catch (error: ReferenceParseException) {
                mapOf("error" to error.codeName)
            } catch (error: Exception) {
                mapOf("crash" to error.toString())
            }
        MiniJson.write(output, result)
        output.append('\n')
    }
    File(args[1]).writeText(output.toString(), Charsets.UTF_8)
    System.err.println("${lines.size} cases evaluated")
}

private fun table(source: Any?): Map<String, BibleBook> {
    val result = LinkedHashMap<String, BibleBook>()
    (source as? Map<*, *>)?.forEach { (alias, code) ->
        result[alias as String] = BibleBook.fromAbbreviation(code as String)
    }
    return result
}

private fun referenceParserFor(config: Any?): ReferenceParser {
    val settings = config as? Map<*, *> ?: return standard
    val key = StringBuilder().also { MiniJson.write(it, settings) }.toString()
    return parsers.getOrPut(key) {
        val localized = LinkedHashMap<BibleLanguage, Map<String, BibleBook>>()
        (settings["aliasesByLanguage"] as? Map<*, *>)?.forEach { (code, aliases) ->
            localized[BibleLanguage.parse(code as String)] = table(aliases)
        }
        ReferenceParser(
            aliases = table(settings["aliases"]),
            aliasesByLanguage = localized,
            preferredLanguages = (settings["preferred"] as? List<*>).orEmpty().map { BibleLanguage.parse(it as String) },
            ambiguityPolicy =
                if (settings["ambiguity"] == "reject") {
                    ReferenceAmbiguityPolicy.REJECT
                } else {
                    ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY
                },
        )
    }
}

private fun metadata(metadata: ReferenceParseMetadata): Any? = widen(metadata.toMap())

// Whole numbers are compared as the JSON reader produces them.
private fun widen(value: Any?): Any? =
    when (value) {
        is Int -> value.toLong()
        is Map<*, *> -> LinkedHashMap<Any?, Any?>().also { for ((key, item) in value) it[key] = widen(item) }
        is List<*> -> value.map { widen(it) }
        else -> value
    }

private fun referenceOutcome(result: ParseResult<Reference>): Any? {
    val value = result.value ?: return mapOf("error" to result.errorCode!!.codeName)
    return mapOf(
        "value" to MiniJson.parse(value.toJson()),
        "display" to value.toString(),
        "meta" to metadata(result.metadata!!),
    )
}

private fun evaluate(c: Map<String, Any?>): Any? {
    val text = c["text"] as String
    val named = (c["language"] as String?)?.let { BibleLanguage.parse(it) }
    val language = named ?: BibleLanguage.AUTO
    val parser = referenceParserFor(c["config"])
    when (val op = c["op"] as String) {
        "ref" -> return referenceOutcome(parser.parseDetailed(text, language))
        "verse" -> return referenceOutcome(parser.parseVerseDetailed(text, language))
        "range" -> return referenceOutcome(parser.parseRangeDetailed(text, language))
        "book" -> return parser.parseBookOrNull(text, language)?.abbreviation
        "passage" -> {
            val single = (c["single"] as List<*>?)?.map { BibleBook.fromAbbreviation(it as String) }
            val passageParser = if (single == null) PassageParser(parser) else PassageParser(parser, single)
            val result = passageParser.parseDetailed(text, language)
            val value = result.value ?: return mapOf("error" to result.errorCode!!.codeName)
            val passage = passageParser.parse(text, language)
            check(Passage.fromJson(passage.toJson()) == passage) { "JSON round trip" }
            check(Passage.fromMap(passage.toMap()) == passage) { "map round trip" }
            return mapOf(
                "value" to MiniJson.parse(value.toJson()),
                "display" to value.toString(),
                "meta" to metadata(result.metadata!!),
                "osis" to passage.osisIdentifier,
                "usfm" to passage.usfmIdentifier,
            )
        }
        "extract" -> {
            val passageParser = PassageParser(parser)
            val bare = c["bare"] as Boolean
            val behind = c["behind"] as Long?
            val extractor =
                if (behind == null) {
                    ReferenceExtractor(passageParser, bare)
                } else {
                    ReferenceExtractor(passageParser, bare, behind.toInt(), (c["ahead"] as Long).toInt())
                }
            return extractor.extract(text, language).map { match ->
                mapOf(
                    "start" to match.start.toLong(),
                    "end" to match.end.toLong(),
                    "source" to match.sourceText,
                    "value" to MiniJson.parse(match.passage.toJson()),
                    "meta" to metadata(match.metadata),
                )
            }
        }
        "format" ->
            return Passage.parse(text).format(
                named ?: BibleLanguage.ENGLISH,
                if (c["style"] == "short") ReferenceBookNameStyle.SHORT else ReferenceBookNameStyle.LONG,
                c["compact"] as Boolean,
            )
        "lang" -> return BibleLanguage.parseOrNull(text)?.code
        "norm" -> {
            val detailed = ReferenceInputNormalizer.normalizeDetailed(text)
            return mapOf(
                "text" to detailed.normalizedText,
                "spans" to detailed.sourceSpans.map { listOf(it.start.toLong(), it.end.toLong()) },
            )
        }
        "osis", "usfm" ->
            return try {
                MiniJson.parse(
                    (if (op == "osis") Reference.fromOsisIdentifier(text) else Reference.fromUsfmIdentifier(text))
                        .toJson(),
                )
            } catch (error: ReferenceFormatException) {
                mapOf("error" to "format")
            }
        "label" -> {
            val result = VerseLabel.parseDetailed(text)
            val label = result.value ?: return mapOf("error" to result.errorCode!!.codeName)
            return mapOf(
                "display" to label.displayString,
                "combined" to label.isCombined,
                "reference" to MiniJson.parse(label.toReference(BibleBook.JOHN, 1).toJson()),
                "normalized" to result.metadata!!.normalizedInput,
            )
        }
        else -> throw IllegalStateException("unknown op $op")
    }
}

/** A JSON reader and writer that keep lone surrogates intact. */
private object MiniJson {
    private const val HEX = "0123456789abcdef"

    fun parse(text: String): Any? = Reader(text).value()

    fun write(
        output: StringBuilder,
        value: Any?,
    ) {
        when (value) {
            null -> output.append("null")
            is Boolean -> output.append(if (value) "true" else "false")
            is Long -> output.append(value)
            is String -> {
                output.append('"')
                for (unit in value) {
                    if (unit == '"' || unit == '\\') {
                        output.append('\\').append(unit)
                    } else if (unit < ' ' || unit > '~') {
                        val code = unit.code
                        output.append("\\u")
                        for (shift in intArrayOf(12, 8, 4, 0)) {
                            output.append(HEX[code shr shift and 0xf])
                        }
                    } else {
                        output.append(unit)
                    }
                }
                output.append('"')
            }
            is Map<*, *> -> {
                output.append('{')
                var first = true
                for ((key, item) in value) {
                    if (!first) {
                        output.append(',')
                    }
                    first = false
                    write(output, key as String)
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

    private class Reader(
        private val text: String,
    ) {
        private var position = 0

        private fun skipSpace() {
            while (position < text.length && text[position].isWhitespace()) {
                position++
            }
        }

        fun value(): Any? {
            skipSpace()
            val current = text[position]
            if (current == '{') {
                val map = LinkedHashMap<String, Any?>()
                position++
                skipSpace()
                while (text[position] != '}') {
                    val key = string()
                    skipSpace()
                    position++
                    map[key] = value()
                    skipSpace()
                    if (text[position] == ',') {
                        position++
                        skipSpace()
                    }
                }
                position++
                return map
            }
            if (current == '[') {
                val list = ArrayList<Any?>()
                position++
                skipSpace()
                while (text[position] != ']') {
                    list.add(value())
                    skipSpace()
                    if (text[position] == ',') {
                        position++
                    }
                    skipSpace()
                }
                position++
                return list
            }
            if (current == '"') {
                return string()
            }
            for ((literal, result) in listOf("true" to true, "false" to false, "null" to null)) {
                if (text.startsWith(literal, position)) {
                    position += literal.length
                    return result
                }
            }
            val start = position
            while (position < text.length && (text[position] in '0'..'9' || text[position] == '-')) {
                position++
            }
            return text.substring(start, position).toLong()
        }

        private fun string(): String {
            val result = StringBuilder()
            position++
            while (text[position] != '"') {
                val current = text[position++]
                if (current != '\\') {
                    result.append(current)
                    continue
                }
                when (val escape = text[position++]) {
                    'u' -> {
                        result.append(text.substring(position, position + 4).toInt(16).toChar())
                        position += 4
                    }
                    'n' -> result.append('\n')
                    't' -> result.append('\t')
                    'r' -> result.append('\r')
                    'b' -> result.append('\b')
                    'f' -> result.append('\u000c')
                    else -> result.append(escape)
                }
            }
            position++
            return result.toString()
        }
    }
}
