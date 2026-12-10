package io.github.m0ty.bibleio.references

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotEquals
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

class ModelTest {
    @Test
    fun `books are in canonical order with their identifiers`() {
        assertEquals(83, BibleBook.entries.size)
        assertEquals(BibleBook.GENESIS, BibleBook.entries.first())
        assertEquals(BibleBook.FOURTH_MACCABEES, BibleBook.entries.last())
        assertEquals("jo", BibleBook.JOHN.abbreviation)
        assertEquals("John", BibleBook.JOHN.fullName)
        assertEquals("1Cor", BibleBook.FIRST_CORINTHIANS.osisIdentifier)
        assertEquals("1CO", BibleBook.FIRST_CORINTHIANS.usfmIdentifier)
        assertEquals("1 Samuel", BibleBook.FIRST_SAMUEL.toString())
        assertTrue(BibleBook.GENESIS < BibleBook.EXODUS)
        assertEquals(
            BibleBook.entries.size,
            BibleBook.entries
                .map { it.abbreviation }
                .toSet()
                .size,
        )
    }

    @Test
    fun `books resolve from codes and identifiers`() {
        assertSame(BibleBook.MATTHEW, BibleBook.fromAbbreviation("MT"))
        assertSame(BibleBook.JONAH, BibleBook.fromAbbreviation("jon"))
        assertSame(BibleBook.JONAH, BibleBook.fromAbbreviation("jn"))
        assertSame(BibleBook.JOHN, BibleBook.fromAbbreviation("jo"))
        assertEquals(mapOf("jn" to BibleBook.JONAH), BibleBook.legacyAbbreviations)
        assertNull(BibleBook.fromAbbreviationOrNull("John"))
        assertNull(BibleBook.fromAbbreviationOrNull(null))
        assertFailsWith<IllegalArgumentException> { BibleBook.fromAbbreviation("nope") }
        for (book in BibleBook.entries) {
            assertSame(book, BibleBook.fromAbbreviation(book.abbreviation))
            assertSame(book, BibleBook.fromOsisIdentifier(book.osisIdentifier))
            assertSame(book, BibleBook.fromUsfmIdentifier(book.usfmIdentifier))
        }
        assertNull(BibleBook.fromOsisIdentifierOrNull("john"))
        assertNull(BibleBook.fromUsfmIdentifierOrNull("jhn"))
        assertFailsWith<IllegalArgumentException> { BibleBook.fromOsisIdentifier("JHN") }
        assertFailsWith<IllegalArgumentException> { BibleBook.fromUsfmIdentifier("John") }
    }

    @Test
    fun `languages resolve from names codes and locale tags`() {
        assertSame(BibleLanguage.FRENCH, BibleLanguage.parse("fr"))
        assertSame(BibleLanguage.FRENCH, BibleLanguage.parse(" French "))
        assertSame(BibleLanguage.FRENCH, BibleLanguage.parse("FRA"))
        assertSame(BibleLanguage.PORTUGUESE, BibleLanguage.parse("pt-BR"))
        assertSame(BibleLanguage.TAGALOG, BibleLanguage.parse("fil"))
        assertSame(BibleLanguage.AUTO, BibleLanguage.parse("all"))
        assertNull(BibleLanguage.parseOrNull("klingon"))
        assertNull(BibleLanguage.parseOrNull(""))
        assertNull(BibleLanguage.parseOrNull(null))
        assertFailsWith<IllegalArgumentException> { BibleLanguage.parse("  ") }
        assertFailsWith<IllegalArgumentException> { BibleLanguage.parse("klingon") }
        assertTrue(BibleLanguage.SPANISH.isParsingSupported)
        assertFalse(BibleLanguage.GREEK.isParsingSupported)
        assertEquals(listOf("tagalog", "tl", "tgl", "fil"), BibleLanguage.TAGALOG.allAliases)
        assertEquals(14, BookTerms.supportedParsingLanguages.size)
        assertEquals(12, BookTerms.autoLanguagePrecedence.size)
    }

    @Test
    fun `book terms are exposed and cannot be modified`() {
        assertEquals("Juan", BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN).first())
        assertTrue("Jn" in BookTerms.abbreviations(BibleLanguage.SPANISH, BibleBook.JOHN))
        assertTrue(BookTerms.names(BibleLanguage.ENGLISH, BibleBook.JOHN).isEmpty())
        assertTrue(BookTerms.names(BibleLanguage.GREEK, BibleBook.JOHN).isEmpty())
        assertTrue("Gen" in BookTerms.englishAliases(BibleBook.GENESIS))
        @Suppress("UNCHECKED_CAST")
        val names = BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN) as MutableList<String>
        assertFailsWith<UnsupportedOperationException> { names.add("x") }
    }

    @Test
    fun `verses validate and compare`() {
        val verse = VerseRef(BibleBook.PSALMS, 23, 1)
        assertEquals("Psalms 23:1", verse.toString())
        assertEquals(verse, VerseRef.parse("Ps 23:1"))
        assertEquals(verse.hashCode(), VerseRef.parse("Ps 23:1").hashCode())
        assertTrue(verse < VerseRef(BibleBook.PSALMS, 23, 2))
        assertTrue(verse < verse.withSubdivision('a'))
        assertTrue(verse.withSubdivision('a') < verse.withSubdivision('b'))
        assertTrue(VerseRef(BibleBook.MALACHI, 4, 6) < VerseRef(BibleBook.MATTHEW, 1, 1))
        assertEquals("Psalms 23:4b", verse.withVerse(4).withSubdivision('b').displayString)
        assertEquals("Proverbs 3:1", verse.withBook(BibleBook.PROVERBS).withChapter(3).displayString)
        assertEquals("4b", verse.withVerse(4).withSubdivision('b').label)
        assertSame(verse, verse.start)
        assertNotEquals<Reference>(verse, verse.withSubdivision('a'))
        assertFailsWith<IllegalArgumentException> { VerseRef(BibleBook.JOHN, 0, 1) }
        assertFailsWith<IllegalArgumentException> { VerseRef(BibleBook.JOHN, 1, 1000) }
        assertFailsWith<IllegalArgumentException> { VerseRef(BibleBook.JOHN, 1000, 1) }
        assertFailsWith<IllegalArgumentException> { VerseRef(BibleBook.JOHN, 1, 1, 'A') }
        assertEquals(
            listOf("John 1:1", "John 1:5", "John 1:5a", "Acts 1:1"),
            listOf("Acts 1:1", "John 1:5a", "John 1:5", "John 1:1").map { VerseRef.parse(it) }.sorted().map { it.toString() },
        )
    }

    @Test
    fun `ranges validate and display`() {
        val start = VerseRef(BibleBook.JOHN, 3, 16)
        val range = VerseRangeRef(start, VerseRef(BibleBook.JOHN, 3, 18))
        assertEquals("John 3:16-18", range.displayString)
        assertEquals("John.3.16-John.3.18", range.osisIdentifier)
        assertEquals("JHN 3:16-18", range.usfmIdentifier)
        assertEquals("John 3:16-4:1", range.withEnd(VerseRef(BibleBook.JOHN, 4, 1)).displayString)
        assertEquals("John 3:16-Acts 1:2", range.withEnd(VerseRef(BibleBook.ACTS, 1, 2)).displayString)
        assertEquals("JHN-ACT 3:16-1:2", range.withEnd(VerseRef(BibleBook.ACTS, 1, 2)).usfmIdentifier)
        assertEquals("John 3:1-18", range.withStart(VerseRef(BibleBook.JOHN, 3, 1)).displayString)
        assertEquals(range, VerseRangeRef.parse("John 3:16-18"))
        assertFailsWith<IllegalArgumentException> { VerseRangeRef(start, start) }
        assertFailsWith<IllegalArgumentException> { VerseRangeRef(start, VerseRef(BibleBook.JOHN, 3, 15)) }
    }

    @Test
    fun `passages validate display and compare`() {
        assertEquals("John", BookPassage(BibleBook.JOHN).displayString)
        assertEquals("John 3-4", ChapterPassage(BibleBook.JOHN, 3, 4).displayString)
        assertEquals("John.3-John.4", ChapterPassage(BibleBook.JOHN, 3, 4).osisIdentifier)
        assertEquals("JHN 3", ChapterPassage(BibleBook.JOHN, 3).usfmIdentifier)
        assertFailsWith<IllegalArgumentException> { ChapterPassage(BibleBook.JOHN, 3, 3) }
        assertFailsWith<IllegalArgumentException> { ChapterPassage(BibleBook.JOHN, 0) }
        assertFailsWith<IllegalArgumentException> { VersePassage(emptyList()) }
        assertFailsWith<IllegalArgumentException> { PassageSequence(emptyList()) }
        val verses = VersePassage(VerseRef(BibleBook.JOHN, 3, 16), VerseRangeRef.parse("John 3:18-20"))
        assertEquals("John 3:16,18-20", verses.displayString)
        assertEquals("JHN 3:16,18-20", verses.usfmIdentifier)
        assertEquals("John.3.16 John.3.18-John.3.20", verses.osisIdentifier)
        val sequence = PassageSequence(verses, ChapterPassage(BibleBook.ACTS, 2))
        assertEquals("John 3:16,18-20; Acts 2", sequence.toString())
        assertEquals(sequence, Passage.parse("John 3:16,18-20; Acts 2"))
        assertEquals(sequence.hashCode(), Passage.parse("John 3:16,18-20; Acts 2").hashCode())
        assertNotEquals<Passage>(BookPassage(BibleBook.JOHN), ChapterPassage(BibleBook.JOHN, 1))
        @Suppress("UNCHECKED_CAST")
        val passages = sequence.passages as MutableList<Passage>
        assertFailsWith<UnsupportedOperationException> { passages.clear() }
    }

    @Test
    fun `a passage keeps its own copy of the list it was given`() {
        val list = mutableListOf<Reference>(VerseRef(BibleBook.JOHN, 3, 16))
        val passage = VersePassage(list)
        list.add(VerseRef(BibleBook.JOHN, 3, 17))
        assertEquals(1, passage.selections.size)
    }

    @Test
    fun `json round trips and has the shared shape`() {
        val verse = VerseRef(BibleBook.JOHN, 1, 5, 'a')
        assertEquals("""{"type":"verse","book":"jo","chapter":1,"verse":5,"subdivision":"a"}""", verse.toJson())
        assertEquals(verse, VerseRef.fromJson(verse.toJson()))
        assertEquals(verse, Reference.fromJson(""" { "verse" : 5, "book":"JOHN", "chapter":1,"subdivision":"a", "type":"verse" } """))
        val range = VerseRangeRef.parse("John 3:16-18")
        assertEquals(
            """{"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},""" +
                """"end":{"type":"verse","book":"jo","chapter":3,"verse":18}}""",
            range.toJson(),
        )
        assertEquals(range, VerseRangeRef.fromJson(range.toJson()))
        assertEquals("""{"type":"chapter","book":"jo","startChapter":3,"endChapter":null}""", ChapterPassage(BibleBook.JOHN, 3).toJson())
        for (text in listOf("John", "John 3", "John 3-4", "John 3:16,18-20", "John 3:16; Acts 2; Jude 5")) {
            val passage = Passage.parse(text)
            assertEquals(passage, Passage.fromJson(passage.toJson()), text)
            assertEquals(passage, Passage.fromMap(passage.toMap()), text)
        }
        assertEquals(BookPassage(BibleBook.JOHN), BookPassage.fromJson("""{"type":"book","book":"jo"}"""))
        assertEquals(
            ChapterPassage(BibleBook.JOHN, 3, 4),
            ChapterPassage.fromMap(
                mapOf(
                    "book" to "jo",
                    "startChapter" to 3,
                    "endChapter" to 4,
                ),
            ),
        )
    }

    @Test
    fun `stored books keep loading`() {
        fun book(name: String) = VerseRef.fromMap(mapOf("book" to name, "chapter" to 1, "verse" to 1)).book
        assertSame(BibleBook.JONAH, book("jn"))
        assertSame(BibleBook.JONAH, book("jon"))
        assertSame(BibleBook.JOHN, book("jo"))
        assertSame(BibleBook.FIRST_SAMUEL, book("firstSamuel"))
        assertSame(BibleBook.FIRST_SAMUEL, book("FIRST_SAMUEL"))
        assertSame(BibleBook.FIRST_SAMUEL, book(" 1 Samuel "))
        assertFailsWith<ReferenceFormatException> { book("nope") }
    }

    @Test
    fun `maps from json libraries are accepted`() {
        // Gson reads untyped numbers as Double; org.json as Integer or Long.
        val verse = VerseRef.fromMap(mapOf("book" to "jo", "chapter" to 3.0, "verse" to 16L, "subdivision" to 'a'))
        assertEquals(VerseRef(BibleBook.JOHN, 3, 16, 'a'), verse)
        assertFailsWith<ReferenceFormatException> { VerseRef.fromMap(mapOf("book" to "jo", "chapter" to 3.5, "verse" to 1)) }
    }

    @Test
    fun `malformed json is a format error`() {
        val bad =
            listOf(
                "",
                "nope",
                "[]",
                "{",
                """{"type":"verse"}""",
                """{"type":"verse","book":"jo","chapter":"3","verse":16}""",
                """{"type":"verse","book":"jo","chapter":3.0,"verse":16}""",
                """{"type":"verse","book":"jo","chapter":3,"verse":16,"subdivision":"ab"}""",
                """{"type":"verse","book":"jo","chapter":3,"verse":16,"subdivision":"A"}""",
                """{"type":"verse","book":"jo","chapter":0,"verse":16}""",
                """{"type":"verse","book":"jo","chapter":3,"verse":16} x""",
                """{"type":"verse","book":"jo","chapter":3,"verse":16,}""",
                """{"type":"other"}""",
                """{"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16}}""",
            )
        for (text in bad) {
            assertFailsWith<ReferenceFormatException>(text) { Reference.fromJson(text) }
        }
        assertFailsWith<ReferenceFormatException> { Passage.fromJson("""{"type":"verses","selections":[]}""") }
        assertFailsWith<ReferenceFormatException> { Passage.fromJson("""{"type":"verses","selections":[1]}""") }
        assertFailsWith<ReferenceFormatException> { Passage.fromJson("""{"type":"chapter","book":"jo","startChapter":4,"endChapter":3}""") }
        assertFailsWith<ReferenceFormatException> { VerseLabel.fromJson("""{"label":3}""") }
        assertFailsWith<ReferenceFormatException> { Reference.fromJson("[".repeat(100_000)) }
    }

    @Test
    fun `json strings are escaped and read back`() {
        val candidate = ReferenceBookCandidate(BibleBook.JOHN, "a\"b\\c\n\u0001\ud800é😀", null, true)
        val json = candidate.toJson()
        assertEquals("""{"book":"jo","alias":"a\"b\\c\n\u0001\ud800é😀","language":null,"custom":true}""", json)
        assertEquals(candidate.alias, (Json.read(json) as Map<*, *>)["alias"])
        assertEquals(listOf(1L, -2L, true, false, null, "é/"), Json.read("""[1, -2, true, false, null, "é\/"]"""))
    }

    @Test
    fun `identifiers parse strictly`() {
        assertEquals(VerseRef(BibleBook.JOHN, 1, 5, 'a'), Reference.fromOsisIdentifier("John.1.5!a"))
        assertEquals("2 Corinthians 6:14-7:1", Reference.fromOsisIdentifier("2Cor.6.14-2Cor.7.1").toString())
        assertEquals("John 3:16-4:1", Reference.fromUsfmIdentifier("JHN 3:16-4:1").toString())
        assertEquals("John 21:25-Acts 1:2", Reference.fromUsfmIdentifier("JHN-ACT 21:25-1:2").toString())
        for (bad in listOf("john.3.16", "John.3.16 ", "John.0.1", "John.3.16-John.3.16", "John.3", "Nope.1.1", "John.1000.1")) {
            val error = assertFailsWith<ReferenceFormatException>(bad) { Reference.fromOsisIdentifier(bad) }
            assertEquals(bad, error.identifier)
        }
        for (bad in listOf("jhn 3:16", "JHN 3:16-15", "JHN 3", "XXX 1:1", "JHN 3:16\n")) {
            assertFailsWith<ReferenceFormatException>(bad) { Reference.fromUsfmIdentifier(bad) }
        }
        for (book in BibleBook.entries) {
            val verse = VerseRef(book, 2, 3, 'c')
            assertEquals(verse, Reference.fromOsisIdentifier(verse.osisIdentifier))
            assertEquals(verse, Reference.fromUsfmIdentifier(verse.usfmIdentifier))
        }
    }

    @Test
    fun `verse labels keep their source`() {
        val label = VerseLabel.parse(" 3–4A ")
        assertEquals(" 3–4A ", label.source)
        assertEquals("3-4a", label.displayString)
        assertTrue(label.isCombined)
        assertEquals(3, label.startVerse)
        assertEquals(4, label.endVerse)
        assertEquals('a', label.endSubdivision)
        assertEquals("John 1:3-4a", label.toReference(BibleBook.JOHN, 1).toString())
        assertEquals("""{"label":" 3–4A "}""", label.toJson())
        assertNotEquals(VerseLabel.parse("5a"), VerseLabel.parse("5A"))
        assertEquals(VerseLabel.parse("5a"), VerseLabel.parse("5a"))
        assertFalse(VerseLabel.parse("5a").isCombined)
        assertNull(VerseLabel.parseOrNull("x"))
        assertNull(VerseLabel.parseOrNull(null))
        assertEquals(ReferenceParseErrorCode.EMPTY_REFERENCE, VerseLabel.parseDetailed(" ").errorCode)
        assertEquals(ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING, VerseLabel.parseDetailed("5b-5a").errorCode)
        assertEquals(ReferenceParseErrorCode.NON_POSITIVE_NUMERIC_TOKEN, VerseLabel.parseDetailed("0").errorCode)
        assertEquals(ReferenceParseErrorCode.NUMERIC_TOKEN_OUT_OF_RANGE, VerseLabel.parseDetailed("1000").errorCode)
    }

    @Test
    fun `formatting is localized`() {
        val reference = Reference.parse("John 3:16-17")
        assertEquals("Jean 3:16-17", reference.format(BibleLanguage.FRENCH))
        assertEquals("Jn 3:16-17", reference.format(BibleLanguage.SPANISH, ReferenceBookNameStyle.SHORT))
        assertEquals("John 3:16-John 3:17", reference.format(compactRanges = false))
        assertEquals("jo 3:16-17", reference.format(bookNameStyle = ReferenceBookNameStyle.SHORT))
        assertEquals("John 3:16-17", reference.format(BibleLanguage.GREEK))
        assertEquals("John 3:16-17", reference.format(BibleLanguage.AUTO))
        val formatter = ReferenceFormatter(BibleLanguage.GERMAN)
        assertEquals("Johannes 3; Apostelgeschichte 2", formatter.format(Passage.parse("John 3; Acts 2")))
        assertEquals("Johannes", formatter.formatBookName(BibleBook.JOHN))
        assertEquals("Juan 3:16,18-20,4:1", Passage.parse("John 3:16,18-20,4:1").format(BibleLanguage.SPANISH))
        assertEquals(BibleLanguage.ENGLISH, ReferenceFormatter().language)
        assertTrue(ReferenceFormatter().compactRanges)
    }

    @Test
    fun `normalization maps back to the source`() {
        assertEquals("John 3:16", ReferenceInputNormalizer.normalize("John ٣：١٦"))
        val plain = "John 3:16"
        assertSame(plain, ReferenceInputNormalizer.normalize(plain))
        val detailed = ReferenceInputNormalizer.normalizeDetailed("‏Jóhn 3：16")
        assertEquals("John 3:16", detailed.normalizedText)
        assertTrue(detailed.isChanged)
        assertEquals(ReferenceInputSpan(0, 2), detailed.sourceSpans[0])
        assertEquals(ReferenceInputSpan(2, 4), detailed.mapNormalizedSpan(1, 2))
        assertEquals("Jóhn", detailed.originalTextFor(0, 4).trimStart('‏'))
        assertEquals(2, detailed.mapNormalizedSpan(0, 1).length)
        assertEquals("[0, 2)", detailed.mapNormalizedSpan(0, 1).toString())
        assertFailsWith<IndexOutOfBoundsException> { detailed.mapNormalizedSpan(-1, 2) }
        assertFailsWith<IndexOutOfBoundsException> { detailed.mapNormalizedSpan(3, 2) }
        assertFailsWith<IndexOutOfBoundsException> { detailed.mapNormalizedSpan(0, 99) }
        val removed = ReferenceInputNormalizer.normalizeDetailed("‏‏")
        assertEquals("", removed.normalizedText)
        assertEquals(ReferenceInputSpan(0, 2), removed.mapNormalizedSpan(0, 0))
    }
}
