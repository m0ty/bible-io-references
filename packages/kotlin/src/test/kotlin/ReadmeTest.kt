package io.github.m0ty.bibleio.references

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame
import kotlin.test.assertTrue

/** The examples of README.md, so that they stay true. */
class ReadmeTest {
    @Test
    fun `quick start`() {
        val reference = Reference.parse("Jn 3:16-18")
        assertEquals("John 3:16-18", reference.toString())
        assertEquals("Juan 3:16-18", reference.format(BibleLanguage.SPANISH))
        assertEquals("John.3.16-John.3.18", reference.osisIdentifier)
        reference as VerseRangeRef
        assertEquals("John", reference.start.book.fullName)
        assertEquals(18, reference.end.verse)
    }

    @Test
    fun references() {
        val verse = VerseRef.parse("John 1:5a")
        assertSame(BibleBook.JOHN, verse.book)
        assertEquals(1, verse.chapter)
        assertEquals(5, verse.verse)
        assertEquals('a', verse.subdivision)
        assertEquals("John 21:25-Acts 1:2", VerseRangeRef.parse("John 21:25 – Acts 1:2").displayString)
        val built = VerseRef(BibleBook.PSALMS, 23, 1)
        assertTrue(built == VerseRef.parse("Ps 23:1"))
        assertTrue(built < VerseRef(BibleBook.PSALMS, 23, 2))
        assertEquals("Psalms 23:4b", built.withVerse(4).withSubdivision('b').toString())

        val result = Reference.parseDetailed("Jn 3:16")
        assertTrue(result.isSuccess)
        assertSame(BibleLanguage.ENGLISH, result.metadata?.detectedLanguage)
        assertEquals(true, result.metadata?.hasAmbiguity)
        assertEquals("unknown_book", Reference.parseDetailed("InvalidBook 3:16").errorCode?.codeName)
    }

    @Test
    fun passages() {
        val passage = Passage.parse("John 3:16,18-20; Acts 2; Jude 5")
        passage as PassageSequence
        assertEquals("John 3:16,18-20", (passage.passages[0] as VersePassage).toString())
        assertEquals("Acts 2", (passage.passages[1] as ChapterPassage).toString())
        assertEquals("Jude 1:5", (passage.passages[2] as VersePassage).toString())
        assertEquals("JHN 3:16,18-20; ACT 2; JUD 1:5", passage.usfmIdentifier)
        val described =
            when (passage as Passage) {
                is BookPassage -> "book"
                is ChapterPassage -> "chapter"
                is VersePassage -> "verses"
                is PassageSequence -> "sequence"
            }
        assertEquals("sequence", described)
    }

    @Test
    fun languages() {
        assertEquals("John 3:16", Reference.parse("Juan 3:16").toString())
        assertEquals("Jonah 1:1", Reference.parse("Jn 1:1", BibleLanguage.PORTUGUESE).toString())
        assertEquals("John 3:16", Reference.parse("יוחנן 3:16").toString())
        assertSame(BibleLanguage.PORTUGUESE, BibleLanguage.parse("pt-BR"))
        assertEquals("Juan", BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN)[0])

        val parser =
            ReferenceParser(
                aliases = mapOf("favorite" to BibleBook.JOHN),
                preferredLanguages = listOf(BibleLanguage.PORTUGUESE),
            )
        assertEquals("John 3:16", parser.parse("favorite 3:16").toString())
        assertEquals("Jonah 1:1", parser.parse("Jn 1:1").toString())
        assertSame(BibleBook.FIRST_CORINTHIANS, parser.parseBookOrNull("1 Cor"))
        assertSame(parser, PassageParser(parser).referenceParser)
    }

    @Test
    fun formatting() {
        val reference = Reference.parse("John 3:16-17")
        assertEquals("Jean 3:16-17", reference.format(BibleLanguage.FRENCH))
        assertEquals("Jn 3:16-17", reference.format(BibleLanguage.SPANISH, ReferenceBookNameStyle.SHORT))
        assertEquals("John 3:16-John 3:17", reference.format(compactRanges = false))
        assertEquals(
            "Johannes 3; Apostelgeschichte 2",
            ReferenceFormatter(BibleLanguage.GERMAN).format(Passage.parse("John 3; Acts 2")),
        )
    }

    @Test
    fun `json osis and usfm`() {
        val reference = Reference.parse("John 3:16-17")
        val json = reference.toJson()
        assertTrue(
            json.startsWith("""{"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},"end":{"""),
        )
        assertEquals(reference, Reference.fromJson(json))
        assertEquals(reference, Reference.fromMap(reference.toMap()))
        assertEquals("2 Corinthians 6:14-7:1", Reference.fromOsisIdentifier("2Cor.6.14-2Cor.7.1").toString())
        assertEquals(reference, Reference.fromUsfmIdentifier("JHN 3:16-17"))
    }

    @Test
    fun `finding references in text`() {
        val extractor = ReferenceExtractor()
        val lines =
            extractor.extract("Study John 3:16 and Acts 2:1-4 today.").map { match ->
                "${match.start}-${match.end}: ${match.sourceText} = ${match.passage}"
            }
        assertEquals(listOf("6-15: John 3:16 = John 3:16", "20-30: Acts 2:1-4 = Acts 2:1-4"), lines)
        val linked =
            extractor.linkifyMarkdown("See John 3:16.") {
                "https://example.org/${it.passage.osisIdentifier}"
            }
        assertEquals("See [John 3:16](https://example.org/John.3.16).", linked)
        assertEquals(
            "See <ref>John 3:16</ref>.",
            extractor.replaceMatches("See John 3:16.") { "<ref>${it.sourceText}</ref>" },
        )
    }

    @Test
    fun `verse labels and input normalization`() {
        val label = VerseLabel.parse("3–4")
        assertEquals("3–4", label.source)
        assertEquals("3-4", label.displayString)
        assertEquals("John 1:3-4", label.toReference(BibleBook.JOHN, 1).toString())
        assertEquals("John 3:16", ReferenceInputNormalizer.normalize("John ٣：١٦"))
    }
}
