package io.github.m0ty.bibleio.references;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** The API as a Java caller writes it: static methods, overloads, getters and lambdas. */
class JavaApiTest {
    @Test
    void parsesWithStaticMethodsAndOverloads() {
        Reference reference = Reference.parse("Jn 3:16-18");
        assertEquals("John 3:16-18", reference.toString());
        assertEquals("Juan 3:16-18", reference.format(BibleLanguage.SPANISH));
        assertEquals("Jn 3:16-18", reference.format(BibleLanguage.SPANISH, ReferenceBookNameStyle.SHORT));
        assertEquals("John 3:16-John 3:18", reference.format(BibleLanguage.ENGLISH, ReferenceBookNameStyle.LONG, false));
        assertEquals("John 3:16-18", reference.format());
        assertEquals("John.3.16-John.3.18", reference.getOsisIdentifier());
        assertTrue(reference instanceof VerseRangeRef);
        VerseRangeRef range = (VerseRangeRef) reference;
        assertEquals("John", range.getStart().getBook().getFullName());
        assertEquals(18, range.getEnd().getVerse());

        VerseRef verse = VerseRef.parse("John 1:5a");
        assertSame(BibleBook.JOHN, verse.getBook());
        assertEquals(Character.valueOf('a'), verse.getSubdivision());
        assertNull(VerseRef.parse("John 1:5").getSubdivision());
        assertEquals("Jonah 1:1", Reference.parse("Jn 1:1", BibleLanguage.PORTUGUESE).toString());

        assertNull(Reference.parseOrNull("not a reference"));
        assertNull(Reference.parseOrNull(null));
        assertNull(VerseRef.parseOrNull("John 3:16-17", BibleLanguage.ENGLISH));
        ReferenceParseException error =
            assertThrows(ReferenceParseException.class, () -> Reference.parse("Nope 3:16"));
        assertSame(ReferenceParseErrorCode.UNKNOWN_BOOK, error.getCode());
        assertEquals("unknown_book", error.getCodeName());
    }

    @Test
    void buildsValuesWithConstructors() {
        VerseRef verse = new VerseRef(BibleBook.PSALMS, 23, 1);
        assertEquals(verse, VerseRef.parse("Ps 23:1"));
        assertTrue(verse.compareTo(new VerseRef(BibleBook.PSALMS, 23, 2)) < 0);
        assertEquals("Psalms 23:4b", verse.withVerse(4).withSubdivision('b').getDisplayString());
        assertEquals("Psalms 23:1a", new VerseRef(BibleBook.PSALMS, 23, 1, 'a').toString());
        assertThrows(IllegalArgumentException.class, () -> new VerseRef(BibleBook.PSALMS, 0, 1));
        assertEquals("John 3-4", new ChapterPassage(BibleBook.JOHN, 3, 4).toString());
        assertEquals("John 3", new ChapterPassage(BibleBook.JOHN, 3).toString());
        Passage passage =
            new PassageSequence(new VersePassage(verse, verse.withVerse(3)), new BookPassage(BibleBook.JUDE));
        assertEquals("Psalms 23:1,3; Jude", passage.getDisplayString());
        assertThrows(IllegalArgumentException.class, () -> new VersePassage(Collections.emptyList()));
        assertThrows(IllegalArgumentException.class, () -> new VersePassage(Arrays.asList(verse, null)));
        assertEquals(999, Reference.MAX_CHAPTER_NUMBER);
        assertEquals(4096, ReferenceExtractor.MAX_LOOK_AROUND);
    }

    @Test
    void readsDetailedResults() {
        ParseResult<Reference> result = Reference.parseDetailed("Jn 3:16");
        assertTrue(result.isSuccess());
        assertEquals("John 3:16", result.getValue().toString());
        assertSame(BibleLanguage.ENGLISH, result.getMetadata().getDetectedLanguage());
        assertTrue(result.getMetadata().hasAmbiguity());
        ParseResult<Passage> failure = Passage.parseDetailed("Nope 3");
        assertFalse(failure.isSuccess());
        assertSame(ReferenceParseErrorCode.UNKNOWN_BOOK, failure.getErrorCode());
        assertEquals("unknown_book", failure.getError().getCodeName());
        assertThrows(ReferenceParseException.class, failure::getOrThrow);
    }

    @Test
    void configuresParsersWithTheBuilder() {
        ReferenceParser parser =
            ReferenceParser.builder()
                .alias("favorite", BibleBook.JOHN)
                .preferLanguage(BibleLanguage.PORTUGUESE)
                .ambiguityPolicy(ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY)
                .build();
        assertEquals("John 3:16", parser.parse("favorite 3:16").toString());
        assertEquals("Jonah 1:1", parser.parse("Jn 1:1").toString());
        assertSame(BibleBook.FIRST_CORINTHIANS, parser.parseBookOrNull("1 Cor"));
        assertSame(BibleBook.JOHN, parser.parseBookOrNull("Juan", BibleLanguage.SPANISH));
        PassageParser passages = new PassageParser(parser);
        assertEquals("John 3", passages.parse("favorite 3").toString());
        assertEquals("John 3:16", new ReferenceParser().parse("John 3:16").toString());
        assertSame(ReferenceParser.getStandard(), PassageParser.getStandard().getReferenceParser());
        assertEquals(5, PassageParser.getDefaultSingleChapterBooks().size());
    }

    @Test
    void extractsAndReplacesWithLambdas() {
        ReferenceExtractor extractor = new ReferenceExtractor();
        List<PassageMatch> matches = extractor.extract("Study John 3:16 and Acts 2:1-4 today.");
        assertEquals(2, matches.size());
        assertEquals("John 3:16", matches.get(0).getSourceText());
        assertEquals(6, matches.get(0).getStart());
        assertEquals(
            "See [John 3:16](https://example.org/John.3.16).",
            extractor.linkifyMarkdown(
                "See John 3:16.", match -> "https://example.org/" + match.getPassage().getOsisIdentifier()));
        assertEquals(
            "See <John 3:16>.",
            extractor.replaceMatches("See John 3:16.", match -> "<" + match.getPassage() + ">"));
        assertEquals(
            "[Jn](x)",
            extractor.linkifyMarkdown("John 3:16", BibleLanguage.ENGLISH, match -> "Jn", match -> "x"));
        ReferenceExtractor bare = new ReferenceExtractor(PassageParser.getStandard(), true);
        assertEquals(2, bare.extract("Genesis and Exodus 3", BibleLanguage.ENGLISH).size());
        assertTrue(bare.isIncludeBareBooks());
    }

    @Test
    void exchangesJsonAndMaps() {
        Reference reference = Reference.parse("John 3:16");
        String json = reference.toJson();
        assertEquals("{\"type\":\"verse\",\"book\":\"jo\",\"chapter\":3,\"verse\":16}", json);
        assertEquals(reference, Reference.fromJson(json));
        Map<String, Object> map = reference.toMap();
        assertEquals(3, map.get("chapter"));
        assertEquals(reference, Reference.fromMap(map));
        assertEquals(reference, VerseRef.fromMap(map));
        assertThrows(ReferenceFormatException.class, () -> Reference.fromJson("{}"));
        assertEquals(reference, Reference.fromOsisIdentifier("John.3.16"));
        assertEquals(reference, Reference.fromUsfmIdentifier("JHN 3:16"));
        assertEquals("3-4", VerseLabel.parse("3–4").getDisplayString());
        assertTrue(VerseLabel.parse("3–4").isCombined());
    }

    @Test
    void looksUpBooksLanguagesAndTerms() {
        assertSame(BibleBook.MATTHEW, BibleBook.fromAbbreviation("mt"));
        assertNull(BibleBook.fromAbbreviationOrNull("nope"));
        assertSame(BibleBook.JONAH, BibleBook.getLegacyAbbreviations().get("jn"));
        assertEquals(83, BibleBook.values().length);
        assertSame(BibleLanguage.PORTUGUESE, BibleLanguage.parse("pt-BR"));
        assertNull(BibleLanguage.parseOrNull("klingon"));
        assertTrue(BibleLanguage.SPANISH.isParsingSupported());
        assertEquals("es", BibleLanguage.SPANISH.getCode());
        assertEquals("Juan", BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN).get(0));
        assertTrue(BookTerms.getSupportedParsingLanguages().contains(BibleLanguage.ENGLISH));
        assertEquals("John 3:16", ReferenceInputNormalizer.normalize("John 3：16"));
        assertTrue(ReferenceInputNormalizer.normalizeDetailed("John 3：16").isChanged());
        assertEquals("Johannes", new ReferenceFormatter(BibleLanguage.GERMAN).formatBookName(BibleBook.JOHN));
    }
}
