package io.github.m0ty.bibleio.references

import java.util.Locale
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

class ParserTest {
    private fun code(text: String): ReferenceParseErrorCode? = Reference.parseDetailed(text).errorCode

    @Test
    fun `references parse in the usual spellings`() {
        assertEquals("John 3:16", Reference.parse("John 3:16").toString())
        assertEquals("John 3:16", Reference.parse("  jn 3.16 ").toString())
        assertEquals("John 3:16", Reference.parse("JOHN３：１６").toString())
        assertEquals("John 3:16-18", Reference.parse("Jn 3:16–18").toString())
        assertEquals("John 3:16-4:1", Reference.parse("John 3:16-4:1").toString())
        assertEquals("John 21:25-Acts 1:2", Reference.parse("John 21:25 — Acts 1:2").toString())
        assertEquals("John 1:5a", Reference.parse("John 1:5A").toString())
        assertEquals("2 Corinthians 1:1", Reference.parse("II Cor 1:1").toString())
        assertEquals("2 Corinthians 1:1", Reference.parse("Second Corinthians 1:1").toString())
        assertEquals("2 Corinthians 1:1", Reference.parse("2nd Cor. 1:1").toString())
        assertEquals("Psalms 23:1", Reference.parse("Ps 23:1").toString())
        assertEquals("Jonah 1:1", Reference.parse("Jon 1:1").toString())
        assertEquals("John 1:1", Reference.parse("Jn 1:1").toString())
        assertTrue(Reference.parse("John 3:16") is VerseRef)
        assertTrue(Reference.parse("John 3:16-17") is VerseRangeRef)
    }

    @Test
    fun `languages are detected or selected`() {
        assertEquals("John 3:16", Reference.parse("Juan 3:16").toString())
        assertEquals("John 3:16", Reference.parse("יוחנן 3:16").toString())
        assertEquals("John 3:16", Reference.parse("约翰福音 3:16").toString())
        assertEquals("Jonah 1:1", Reference.parse("Jn 1:1", BibleLanguage.PORTUGUESE).toString())
        assertEquals(ReferenceParseErrorCode.UNKNOWN_BOOK, Reference.parseDetailed("Juan 3:16", BibleLanguage.FRENCH).errorCode)
        assertEquals(
            ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE,
            Reference.parseDetailed("John 3:16", BibleLanguage.GREEK).errorCode,
        )
        val result = Reference.parseDetailed("Juan 3:16")
        assertSame(BibleLanguage.SPANISH, result.metadata!!.detectedLanguage)
        assertEquals("Juan 3:16", result.metadata!!.normalizedInput)
    }

    @Test
    fun `failures carry stable codes`() {
        assertEquals(ReferenceParseErrorCode.EMPTY_REFERENCE, code("  "))
        assertEquals(ReferenceParseErrorCode.PATTERN_MISMATCH, code("John"))
        assertEquals(ReferenceParseErrorCode.UNKNOWN_BOOK, code("Nope 3:16"))
        assertEquals(ReferenceParseErrorCode.NON_POSITIVE_NUMERIC_TOKEN, code("John 0:1"))
        assertEquals(ReferenceParseErrorCode.NUMERIC_TOKEN_OUT_OF_RANGE, code("John 1000:1"))
        assertEquals(ReferenceParseErrorCode.NUMERIC_TOKEN_OUT_OF_RANGE, code("John 99999999999999999999:1"))
        assertEquals(ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING, code("John 3:16-15"))
        assertEquals(ReferenceParseErrorCode.CROSS_BOOK_RANGE_NOT_ASCENDING, code("John 3:16-Matthew 1:1"))
        val error = assertFailsWith<ReferenceParseException> { Reference.parse("Nope 3:16") }
        assertEquals(ReferenceParseErrorCode.UNKNOWN_BOOK, error.code)
        assertEquals("unknown_book", error.codeName)
        assertEquals("unknown_book: book token \"Nope\" did not match known books", error.message)
        assertTrue((error as Any) is IllegalArgumentException)
        assertNull(Reference.parseOrNull("Nope 3:16"))
        assertNull(Reference.parseOrNull(null))
        assertNull(VerseRef.parseOrNull("John 3:16-17"))
        assertNull(VerseRangeRef.parseOrNull("John 3:16"))
        assertEquals(12, ReferenceParseErrorCode.entries.size)
        assertEquals("missing_numeric_token", ReferenceParseErrorCode.MISSING_NUMERIC_TOKEN.toString())
    }

    @Test
    fun `detailed results explain themselves`() {
        val result = Reference.parseDetailed("Jn 3:16")
        assertTrue(result.isSuccess)
        assertEquals(VerseRef(BibleBook.JOHN, 3, 16), result.value)
        assertEquals(result.value, result.getOrThrow())
        assertNull(result.error)
        val metadata = result.metadata!!
        assertSame(BibleLanguage.ENGLISH, metadata.detectedLanguage)
        assertTrue(metadata.hasAmbiguity)
        assertTrue(metadata.alternateMatches.any { it.book == BibleBook.JONAH && it.language == BibleLanguage.PORTUGUESE })
        assertEquals("Jn", metadata.bookMatches.single().input)
        assertFalse(
            metadata.bookMatches
                .single()
                .selected.isCustom,
        )
        assertTrue(metadata.toJson().startsWith("""{"normalizedInput":"Jn 3:16","detectedLanguage":"en","""))
        assertEquals(metadata, Reference.parseDetailed("Jn 3:16").metadata)

        val failure = Reference.parseDetailed("Nope 3:16")
        assertFalse(failure.isSuccess)
        assertNull(failure.value)
        assertNull(failure.getOrNull())
        assertNull(failure.metadata)
        assertEquals("unknown_book", failure.error!!.codeName)
        assertFailsWith<ReferenceParseException> { failure.getOrThrow() }
    }

    @Test
    fun `custom parsers add aliases and preferences`() {
        val parser =
            ReferenceParser(
                aliases = mapOf("favorite" to BibleBook.JOHN),
                aliasesByLanguage = mapOf(BibleLanguage.GREEK to mapOf("Ιωάννης" to BibleBook.JOHN)),
                preferredLanguages = listOf(BibleLanguage.PORTUGUESE),
            )
        assertEquals("John 3:16", parser.parse("Favorite 3:16").toString())
        assertEquals("Jonah 1:1", parser.parse("Jn 1:1").toString())
        assertEquals("John 1:1", parser.parse("Ιωάννης 1:1", BibleLanguage.GREEK).toString())
        assertEquals("John 1:1", parser.parse("ιωάννης 1:1").toString())
        assertSame(BibleBook.FIRST_CORINTHIANS, parser.parseBookOrNull("1 Cor"))
        assertNull(parser.parseBookOrNull("1 Cor 3"))
        assertNull(parser.parseBookOrNull(null))
        assertEquals(mapOf("favorite" to BibleBook.JOHN), parser.aliases)
        assertEquals(listOf(BibleLanguage.PORTUGUESE), parser.preferredLanguages)
        assertTrue(
            parser
                .parseDetailed("favorite 3:16")
                .metadata!!
                .bookMatches[0]
                .selected.isCustom,
        )
        assertNull(parser.parseDetailed("favorite 3:16").metadata!!.detectedLanguage)

        val strict = ReferenceParser(ambiguityPolicy = ReferenceAmbiguityPolicy.REJECT)
        assertEquals(ReferenceParseErrorCode.AMBIGUOUS_BOOK, strict.parseDetailed("Jn 3:16").errorCode)
        assertEquals("John 3:16", strict.parse("John 3:16").toString())

        val built =
            ReferenceParser
                .builder()
                .alias("favorite", BibleBook.JOHN)
                .alias(BibleLanguage.GREEK, "Ιωάννης", BibleBook.JOHN)
                .aliases(mapOf("other" to BibleBook.ACTS))
                .preferLanguage(BibleLanguage.PORTUGUESE)
                .ambiguityPolicy(ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY)
                .build()
        assertEquals(parser.aliasesByLanguage, built.aliasesByLanguage)
        assertEquals("Acts 2:1", built.parse("other 2:1").toString())

        assertFailsWith<IllegalArgumentException> { ReferenceParser(aliases = mapOf("  " to BibleBook.JOHN)) }
        assertFailsWith<IllegalArgumentException> { ReferenceParser(preferredLanguages = listOf(BibleLanguage.AUTO)) }
        assertFailsWith<IllegalArgumentException> {
            ReferenceParser(aliasesByLanguage = mapOf(BibleLanguage.AUTO to mapOf("x" to BibleBook.JOHN)))
        }
    }

    @Test
    fun `a parser does not see later changes to its configuration`() {
        val aliases = mutableMapOf("favorite" to BibleBook.JOHN)
        val parser = ReferenceParser(aliases)
        aliases["other"] = BibleBook.ACTS
        assertNull(parser.parseOrNull("other 1:1"))
        assertEquals(1, parser.aliases.size)
    }

    @Test
    fun `passages parse`() {
        assertEquals(BookPassage(BibleBook.JOHN), Passage.parse("John"))
        assertEquals(ChapterPassage(BibleBook.JOHN, 3), Passage.parse("John 3"))
        assertEquals(ChapterPassage(BibleBook.JOHN, 3, 4), Passage.parse("John 3-4"))
        assertEquals("Psalms 23", Passage.parse("Ps 23").toString())
        assertEquals("Psalm 151 1", Passage.parse("Psalm 151 1").toString())
        assertEquals("Jude 1:5", Passage.parse("Jude 5").toString())
        assertEquals("Jude 1:5-7", Passage.parse("Jude 5-7").toString())
        assertEquals("John 3:16,18-20,4:1", Passage.parse("John 3:16, 18-20, 4:1").toString())
        val sequence = Passage.parse("John 3:16,18-20; Acts 2; Jude 5") as PassageSequence
        assertTrue(sequence.passages[0] is VersePassage)
        assertTrue(sequence.passages[1] is ChapterPassage)
        assertEquals("JHN 3:16,18-20; ACT 2; JUD 1:5", sequence.usfmIdentifier)
        assertEquals(ReferenceParseErrorCode.PATTERN_MISMATCH, Passage.parseDetailed("John 3;").errorCode)
        assertEquals(ReferenceParseErrorCode.UNKNOWN_BOOK, Passage.parseDetailed("Nope 3").errorCode)
        assertEquals(ReferenceParseErrorCode.PATTERN_MISMATCH, Passage.parseDetailed("3").errorCode)
        assertEquals(ReferenceParseErrorCode.UNKNOWN_BOOK, Passage.parseDetailed("3 Nope 4").errorCode)
        assertEquals(ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING, Passage.parseDetailed("John 4-3").errorCode)
        assertNull(Passage.parseOrNull("???"))
        assertNull(Passage.parseOrNull(null))
        assertFailsWith<ReferenceParseException> { Passage.parse("") }
    }

    @Test
    fun `single chapter books can be configured`() {
        assertEquals(
            listOf(BibleBook.OBADIAH, BibleBook.PHILEMON, BibleBook.SECOND_JOHN, BibleBook.THIRD_JOHN, BibleBook.JUDE),
            PassageParser.standard.singleChapterBooks,
        )
        val parser = PassageParser(singleChapterBooks = listOf(BibleBook.JOHN, BibleBook.GENESIS))
        assertEquals(listOf(BibleBook.GENESIS, BibleBook.JOHN), parser.singleChapterBooks)
        assertEquals("John 1:5", parser.parse("John 5").toString())
        assertEquals("Jude 5", parser.parse("Jude 5").toString())
        val custom = PassageParser(ReferenceParser(aliases = mapOf("favorite" to BibleBook.JOHN)))
        assertEquals("John 3", custom.parse("favorite 3").toString())
        assertSame(ReferenceParser.standard, PassageParser().referenceParser)
    }

    @Test
    fun `results do not depend on the default locale`() {
        val saved = Locale.getDefault()
        try {
            Locale.setDefault(Locale.forLanguageTag("tr-TR"))
            assertEquals("Isaiah 1:1", Reference.parse("ISAIAH 1:1").toString())
            assertEquals("Titus 1:1", Reference.parse("TITUS 1:1").toString())
            assertSame(BibleLanguage.INDONESIAN, BibleLanguage.parse("ID"))
            assertSame(BibleBook.ISAIAH, BibleBook.fromAbbreviation("IS"))
            Locale.setDefault(Locale.forLanguageTag("ar-SA"))
            assertEquals("Psalms 119:105", Reference.parse("Ps 119:105").toString())
            assertEquals("JHN 3:16", VerseRef(BibleBook.JOHN, 3, 16).usfmIdentifier)
            assertEquals("""{"type":"chapter","book":"jo","startChapter":3,"endChapter":null}""", Passage.parse("John 3").toJson())
        } finally {
            Locale.setDefault(saved)
        }
    }

    @Test
    fun `parsers are safe to share between threads`() {
        val inputs = listOf("John 3:16", "Juan 3:16-18", "Ps 23", "Nope 1:1", "Jude 5; Acts 2:1-4", "יוחנן 3:16")
        val expected = inputs.map { Passage.parseDetailed(it).toString() }
        val pool = Executors.newFixedThreadPool(8)
        try {
            val tasks =
                (0 until 8).map {
                    Callable {
                        repeat(200) {
                            assertEquals(expected, inputs.map { input -> Passage.parseDetailed(input).toString() })
                        }
                        true
                    }
                }
            assertTrue(pool.invokeAll(tasks).all { it.get() })
        } finally {
            pool.shutdown()
        }
    }

    @Test
    fun `long and hostile input is handled quickly`() {
        val started = System.nanoTime()
        assertNull(Passage.parseOrNull("1 ".repeat(20_000)))
        assertNull(Reference.parseOrNull("a".repeat(50_000) + " 3:16"))
        assertNull(Passage.parseOrNull("John " + "3:16,".repeat(10_000)))
        assertTrue(System.nanoTime() - started < 20_000_000_000L)
    }
}
