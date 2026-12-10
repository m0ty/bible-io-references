package io.github.m0ty.bibleio.references

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertTrue

class ExtractorTest {
    private val extractor = ReferenceExtractor()

    private fun sources(
        text: String,
        language: BibleLanguage = BibleLanguage.AUTO,
    ): List<String> = extractor.extract(text, language).map { it.sourceText }

    @Test
    fun `finds references in prose with exact offsets`() {
        val text = "Study John 3:16 and Acts 2:1-4 today."
        val matches = extractor.extract(text)
        assertEquals(listOf("John 3:16", "Acts 2:1-4"), matches.map { it.sourceText })
        for (match in matches) {
            assertEquals(match.sourceText, text.substring(match.start, match.end))
            assertEquals(match.end - match.start, match.length)
        }
        assertEquals(6, matches[0].start)
        assertEquals("John 3:16", matches[0].passage.toString())
        assertEquals("John 3:16 [6, 15)", matches[0].toString())
        assertEquals(matches, extractor.extract(text))
        assertTrue(extractor.extract("").isEmpty())
        assertTrue(extractor.extract("Nothing to see here, 42 times.").isEmpty())
    }

    @Test
    fun `prefers the longest passage and skips common words`() {
        assertEquals(listOf("John 3:16,18-20; Acts 2"), sources("Read John 3:16,18-20; Acts 2 now"))
        assertEquals(listOf("1 Cor 13:4-7"), sources("(1 Cor 13:4-7)"))
        assertEquals(emptyList(), sources("I am 3 years old and it is 4:30 so mark 5 items"))
        assertEquals(listOf("Mark 5"), sources("Read Mark 5 items"))
        assertEquals(emptyList(), sources("John 1:5abc"))
        assertEquals(listOf("John 3"), sources("See John 3. Four people came."))
    }

    @Test
    fun `handles other scripts and unicode syntax`() {
        assertEquals(listOf("Juan 3:16"), sources("Lee Juan 3:16 hoy"))
        assertEquals(listOf("约翰福音 3:16"), sources("请读 约翰福音 3:16"))
        assertEquals(listOf("John ٣：١٦"), sources("See John ٣：١٦."))
        val text = "😀 John 3:16 😀 Acts 2:1"
        val matches = extractor.extract(text)
        assertEquals(listOf(3, 16), matches.map { it.start })
        assertEquals(listOf("Jean 3:17"), sources("Juan 3:16 and Jean 3:17", BibleLanguage.FRENCH))
    }

    @Test
    fun `bare books are opt in`() {
        val bare = ReferenceExtractor(includeBareBooks = true)
        assertEquals(listOf("Genesis", "Exodus 3"), bare.extract("Genesis and Exodus 3").map { it.sourceText })
        assertEquals(listOf("Exodus 3"), sources("Genesis and Exodus 3"))
        assertTrue(bare.includeBareBooks)
    }

    @Test
    fun `look around bounds are validated`() {
        assertEquals(96, extractor.maxLookBehind)
        assertEquals(256, extractor.maxLookAhead)
        assertFailsWith<IllegalArgumentException> { ReferenceExtractor(maxLookBehind = 0) }
        assertFailsWith<IllegalArgumentException> { ReferenceExtractor(maxLookAhead = ReferenceExtractor.MAX_LOOK_AROUND + 1) }
        val narrow = ReferenceExtractor(maxLookBehind = 5, maxLookAhead = 4)
        assertEquals(listOf("John 3:16"), narrow.extract("John 3:16").map { it.sourceText })
        assertEquals(emptyList(), narrow.extract("Song of Solomon 1:1").map { it.sourceText })
    }

    @Test
    fun `replaces and links matches`() {
        assertEquals(
            "See <John 3:16> and <Acts 2>.",
            extractor.replaceMatches("See John 3:16 and Acts 2.") { "<${it.passage}>" },
        )
        assertEquals("no references", extractor.replaceMatches("no references") { "x" })
        assertEquals(
            "See [John 3:16](https://example.org/John.3.16).",
            extractor.linkifyMarkdown("See John 3:16.") { "https://example.org/${it.passage.osisIdentifier}" },
        )
        assertEquals(
            "[\\[Jn\\]](https://example.org/a%28b%29)",
            extractor.linkifyMarkdown(
                "John 3:16",
                labelBuilder = { "[Jn]" },
                uriBuilder = { "https://example.org/a(b)" },
            ),
        )
        assertEquals(
            "Juan 3:16 [Jean 3:17](x)",
            extractor.linkifyMarkdown("Juan 3:16 Jean 3:17", BibleLanguage.FRENCH) { "x" },
        )
    }

    @Test
    fun `custom parsers drive extraction`() {
        val parser = PassageParser(ReferenceParser(aliases = mapOf("favorite" to BibleBook.JOHN)))
        val custom = ReferenceExtractor(parser)
        assertEquals(listOf("Favorite 3:16"), custom.extract("My Favorite 3:16 verse").map { it.sourceText })
        assertEquals(parser, custom.parser)
    }

    @Test
    fun `large documents are searched in reasonable time`() {
        val paragraph = "In the beginning the reader opened John 3:16 and then Acts 2:1-4, counting 12 pages. "
        val text = paragraph.repeat(400)
        val started = System.nanoTime()
        val matches = extractor.extract(text)
        assertEquals(800, matches.size)
        assertTrue(System.nanoTime() - started < 20_000_000_000L)
    }
}
