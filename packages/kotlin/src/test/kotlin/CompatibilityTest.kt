package io.github.m0ty.bibleio.references

import org.junit.jupiter.api.DynamicTest
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.TestFactory
import java.io.File
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertSame
import kotlin.test.assertTrue

/** Runs every shared fixture under tests/fixtures against the public API. */
class CompatibilityTest {
    @Test
    fun `shared fixture collection is complete in a monorepo checkout`() {
        val fixtures = fixtures ?: return
        assertTrue(fixtures.size >= 580, "only ${fixtures.size} shared fixtures were found")
    }

    @TestFactory
    fun `shared fixtures`(): List<DynamicTest> =
        // A standalone source archive has no shared fixtures; native tests still run.
        (fixtures ?: emptyMap()).map { (id, fixture) -> DynamicTest.dynamicTest(id) { check(id, fixture) } }

    private fun check(
        id: String,
        fixture: Map<*, *>,
    ) {
        val code = fixture["expected_error"] as String?
        if (code == null) {
            val expected = fixture["expected"]
            val actual = normalize(execute(fixture))
            assertEquals(expected, actual, id)
            return
        }
        if (code == "invalid_identifier") {
            assertFailsWith<ReferenceFormatException>(id) { execute(fixture) }
            return
        }
        val error = assertFailsWith<ReferenceParseException>(id) { execute(fixture) }
        if (code != "invalid_reference") {
            assertEquals(code, error.codeName, id)
        }
    }

    // Values as the JSON reader produces them: whole numbers are Long.
    private fun normalize(value: Any?): Any? =
        when (value) {
            is Int -> value.toLong()
            is Map<*, *> -> value.entries.associate { it.key to normalize(it.value) }
            is List<*> -> value.map { normalize(it) }
            else -> value
        }

    private fun execute(fixture: Map<*, *>): Any? {
        val input = fixture["input"] as Map<*, *>
        val text = input["text"] as String
        val language = BibleLanguage.parse(input["language"] as String? ?: "auto")
        val aliases = LinkedHashMap<String, BibleBook>()
        (input["aliases"] as Map<*, *>?)?.forEach { (alias, book) ->
            aliases[alias as String] = BibleBook.fromAbbreviation(book as String)
        }
        val parser =
            ReferenceParser(
                aliases = aliases,
                ambiguityPolicy =
                    if (input["ambiguity"] == "reject") {
                        ReferenceAmbiguityPolicy.REJECT
                    } else {
                        ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY
                    },
            )
        when (fixture["operation"]) {
            "parse_reference" -> {
                val reference = parser.parse(text, language)
                // Check native wire round trips as well as normalized output.
                assertEquals(reference, Reference.fromJson(reference.toJson()))
                assertEquals(reference, Reference.fromMap(reference.toMap()))
                return mapOf(
                    "value" to reference.toMap(),
                    "display" to reference.displayString,
                    "osis" to reference.osisIdentifier,
                    "usfm" to reference.usfmIdentifier,
                )
            }
            "parse_passage" -> {
                val passage = PassageParser(parser).parse(text, language)
                assertEquals(passage, Passage.fromJson(passage.toJson()))
                assertEquals(passage, Passage.fromMap(passage.toMap()))
                return mapOf(
                    "value" to passage.toMap(),
                    "display" to passage.displayString,
                    "osis" to passage.osisIdentifier,
                    "usfm" to passage.usfmIdentifier,
                )
            }
            "format_reference" ->
                return parser.parse(text, language).format(
                    BibleLanguage.parse(input["output_language"] as String? ?: "en"),
                    if (input["style"] == "short") ReferenceBookNameStyle.SHORT else ReferenceBookNameStyle.LONG,
                    input["compact"] as Boolean? ?: true,
                )
            "book_lookup" -> {
                val book = parser.parseVerse("$text 1:1", language).book
                assertSame(book, parser.parseBookOrNull(text, language))
                return mapOf(
                    "code" to book.abbreviation,
                    "name" to book.fullName,
                    "osis" to book.osisIdentifier,
                    "usfm" to book.usfmIdentifier,
                )
            }
            "identifier" ->
                return (
                    if (input["format"] == "osis") {
                        Reference.fromOsisIdentifier(text)
                    } else {
                        Reference.fromUsfmIdentifier(text)
                    }
                ).toMap()
            "normalize" -> return ReferenceInputNormalizer.normalize(text)
            "extract" ->
                return ReferenceExtractor().extract(text).map {
                    mapOf("source" to it.sourceText, "value" to it.passage.toMap())
                }
            "verse_label" -> {
                val label = VerseLabel.parse(text)
                assertEquals(label, VerseLabel.fromJson(label.toJson()))
                assertEquals(label, VerseLabel.fromMap(label.toMap()))
                val chapter = (input["chapter"] as Long?)?.toInt() ?: 1
                return mapOf(
                    "value" to label.toMap(),
                    "display" to label.displayString,
                    "reference" to
                        label.toReference(BibleBook.fromAbbreviation(input["book"] as String? ?: "jo"), chapter).toMap(),
                )
            }
            else -> throw IllegalStateException("Unknown operation: ${fixture["operation"]}")
        }
    }

    private companion object {
        val fixtures: Map<String, Map<*, *>>? by lazy { load() }

        fun load(): Map<String, Map<*, *>>? {
            val root = repositoryRoot() ?: return null
            val directory = File(root, "tests/fixtures")
            check(directory.isDirectory) { "Shared fixtures missing from monorepo" }
            val result = LinkedHashMap<String, Map<*, *>>()
            for (file in directory.listFiles { candidate -> candidate.name.endsWith(".json") }!!.sortedBy { it.name }) {
                for (fixture in Json.read(file.readText(Charsets.UTF_8)) as List<*>) {
                    fixture as Map<*, *>
                    check(result.put(fixture["id"] as String, fixture) == null) { "duplicate ${fixture["id"]}" }
                }
            }
            check(result.isNotEmpty()) { "Shared fixture collection is empty" }
            return result
        }

        // The monorepo root is the nearest ancestor that holds spec/VERSION.
        fun repositoryRoot(): File? {
            var directory: File? = File("").absoluteFile
            while (directory != null) {
                if (File(directory, "spec/VERSION").isFile) {
                    return directory
                }
                directory = directory.parentFile
            }
            return null
        }
    }
}
