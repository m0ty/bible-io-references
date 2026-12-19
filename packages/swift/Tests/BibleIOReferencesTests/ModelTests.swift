import BibleIOReferences
import Foundation
import XCTest

final class ModelTests: XCTestCase {
    private func verse(_ book: BibleBook, _ chapter: Int, _ verse: Int, _ subdivision: Character? = nil) -> VerseRef {
        try! VerseRef(book: book, chapter: chapter, verse: verse, subdivision: subdivision)
    }

    private func json<T: Encodable>(_ value: T) throws -> String {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        return String(decoding: try encoder.encode(value), as: UTF8.self)
    }

    private func decode<T: Decodable>(_ type: T.Type, _ text: String) throws -> T {
        try JSONDecoder().decode(type, from: Data(text.utf8))
    }

    func testBooksAreInCanonicalOrderWithTheirIdentifiers() {
        XCTAssertEqual(BibleBook.allCases.count, 83)
        XCTAssertEqual(BibleBook.allCases.first, .genesis)
        XCTAssertEqual(BibleBook.allCases.last, .fourthMaccabees)
        XCTAssertEqual(BibleBook.john.abbreviation, "jo")
        XCTAssertEqual(BibleBook.john.fullName, "John")
        XCTAssertEqual(BibleBook.firstCorinthians.osisIdentifier, "1Cor")
        XCTAssertEqual(BibleBook.firstCorinthians.usfmIdentifier, "1CO")
        XCTAssertEqual(BibleBook.firstSamuel.description, "1 Samuel")
        XCTAssertLessThan(BibleBook.genesis, .exodus)
        XCTAssertEqual(Set(BibleBook.allCases.map(\.abbreviation)).count, 83)
    }

    func testBooksResolveFromCodesAndIdentifiers() {
        XCTAssertEqual(BibleBook(abbreviation: "MT"), .matthew)
        XCTAssertEqual(BibleBook(abbreviation: "jon"), .jonah)
        XCTAssertEqual(BibleBook(abbreviation: "jn"), .jonah)
        XCTAssertEqual(BibleBook(abbreviation: "jo"), .john)
        XCTAssertEqual(BibleBook.legacyAbbreviations, ["jn": .jonah])
        XCTAssertNil(BibleBook(abbreviation: "John"))
        for book in BibleBook.allCases {
            XCTAssertEqual(BibleBook(abbreviation: book.abbreviation), book)
            XCTAssertEqual(BibleBook(osisIdentifier: book.osisIdentifier), book)
            XCTAssertEqual(BibleBook(usfmIdentifier: book.usfmIdentifier), book)
        }
        XCTAssertNil(BibleBook(osisIdentifier: "john"))
        XCTAssertNil(BibleBook(usfmIdentifier: "jhn"))
    }

    func testLanguagesResolveFromNamesCodesAndLocaleTags() {
        XCTAssertEqual(BibleLanguage("fr"), .french)
        XCTAssertEqual(BibleLanguage(" French "), .french)
        XCTAssertEqual(BibleLanguage("FRA"), .french)
        XCTAssertEqual(BibleLanguage("pt-BR"), .portuguese)
        XCTAssertEqual(BibleLanguage("fil"), .tagalog)
        XCTAssertEqual(BibleLanguage("all"), .auto)
        XCTAssertNil(BibleLanguage("klingon"))
        XCTAssertNil(BibleLanguage("  "))
        XCTAssertTrue(BibleLanguage.spanish.isParsingSupported)
        XCTAssertFalse(BibleLanguage.greek.isParsingSupported)
        XCTAssertEqual(BibleLanguage.tagalog.allAliases, ["tagalog", "tl", "tgl", "fil"])
        XCTAssertEqual(BookTerms.supportedParsingLanguages.count, 14)
        XCTAssertEqual(BookTerms.autoLanguagePrecedence.count, 12)
    }

    func testBookTermsAreExposed() {
        XCTAssertEqual(BookTerms.names(.spanish, .john).first, "Juan")
        XCTAssertTrue(BookTerms.abbreviations(.spanish, .john).contains("Jn"))
        XCTAssertTrue(BookTerms.names(.english, .john).isEmpty)
        XCTAssertTrue(BookTerms.names(.greek, .john).isEmpty)
        XCTAssertTrue(BookTerms.englishAliases(.genesis).contains("Gen"))
    }

    func testVersesValidateAndCompare() throws {
        let psalm = verse(.psalms, 23, 1)
        XCTAssertEqual(psalm.description, "Psalms 23:1")
        XCTAssertEqual(psalm, try VerseRef.parse("Ps 23:1"))
        XCTAssertEqual(psalm.hashValue, try VerseRef.parse("Ps 23:1").hashValue)
        XCTAssertLessThan(psalm, verse(.psalms, 23, 2))
        XCTAssertLessThan(psalm, try psalm.with(subdivision: "a"))
        XCTAssertLessThan(try psalm.with(subdivision: "a"), try psalm.with(subdivision: "b"))
        XCTAssertLessThan(verse(.malachi, 4, 6), verse(.matthew, 1, 1))
        XCTAssertEqual(try psalm.with(verse: 4).with(subdivision: "b").displayString, "Psalms 23:4b")
        XCTAssertEqual(try psalm.with(book: .proverbs).with(chapter: 3).displayString, "Proverbs 3:1")
        XCTAssertEqual(try psalm.with(verse: 4).with(subdivision: "b").label, "4b")
        XCTAssertNotEqual(psalm, try psalm.with(subdivision: "a"))
        XCTAssertThrowsError(try VerseRef(book: .john, chapter: 0, verse: 1))
        XCTAssertThrowsError(try VerseRef(book: .john, chapter: 1, verse: 1000))
        XCTAssertThrowsError(try VerseRef(book: .john, chapter: 1000, verse: 1))
        XCTAssertThrowsError(try VerseRef(book: .john, chapter: 1, verse: 1, subdivision: "A"))
        XCTAssertThrowsError(try VerseRef(book: .john, chapter: 1, verse: 1, subdivision: "é"))
        XCTAssertEqual(
            try ["Acts 1:1", "John 1:5a", "John 1:5", "John 1:1"].map { try VerseRef.parse($0) }.sorted().map(
                \.description),
            ["John 1:1", "John 1:5", "John 1:5a", "Acts 1:1"]
        )
    }

    func testRangesValidateAndDisplay() throws {
        let start = verse(.john, 3, 16)
        let range = try VerseRangeRef(start: start, end: verse(.john, 3, 18))
        XCTAssertEqual(range.displayString, "John 3:16-18")
        XCTAssertEqual(range.osisIdentifier, "John.3.16-John.3.18")
        XCTAssertEqual(range.usfmIdentifier, "JHN 3:16-18")
        XCTAssertEqual(try range.with(end: verse(.john, 4, 1)).displayString, "John 3:16-4:1")
        XCTAssertEqual(try range.with(end: verse(.acts, 1, 2)).displayString, "John 3:16-Acts 1:2")
        XCTAssertEqual(try range.with(end: verse(.acts, 1, 2)).usfmIdentifier, "JHN-ACT 3:16-1:2")
        XCTAssertEqual(try range.with(start: verse(.john, 3, 1)).displayString, "John 3:1-18")
        XCTAssertEqual(range, try VerseRangeRef.parse("John 3:16-18"))
        XCTAssertThrowsError(try VerseRangeRef(start: start, end: start))
        XCTAssertThrowsError(try VerseRangeRef(start: start, end: verse(.john, 3, 15)))
    }

    func testPassagesValidateDisplayAndCompare() throws {
        XCTAssertEqual(Passage.book(.john).displayString, "John")
        let chapters = Passage.chapter(try ChapterPassage(book: .john, startChapter: 3, endChapter: 4))
        XCTAssertEqual(chapters.displayString, "John 3-4")
        XCTAssertEqual(chapters.osisIdentifier, "John.3-John.4")
        XCTAssertEqual(Passage.chapter(try ChapterPassage(book: .john, startChapter: 3)).usfmIdentifier, "JHN 3")
        XCTAssertThrowsError(try ChapterPassage(book: .john, startChapter: 3, endChapter: 3))
        XCTAssertThrowsError(try ChapterPassage(book: .john, startChapter: 0))
        XCTAssertThrowsError(try VersePassage(selections: []))
        XCTAssertThrowsError(try PassageSequence(passages: []))
        let verses = Passage.verses(
            try VersePassage(selections: [.verse(verse(.john, 3, 16)), .range(try VerseRangeRef.parse("John 3:18-20"))])
        )
        XCTAssertEqual(verses.displayString, "John 3:16,18-20")
        XCTAssertEqual(verses.usfmIdentifier, "JHN 3:16,18-20")
        XCTAssertEqual(verses.osisIdentifier, "John.3.16 John.3.18-John.3.20")
        let sequence = Passage.sequence(
            try PassageSequence(passages: [verses, .chapter(try ChapterPassage(book: .acts, startChapter: 2))]))
        XCTAssertEqual(sequence.description, "John 3:16,18-20; Acts 2")
        XCTAssertEqual(sequence, try Passage.parse("John 3:16,18-20; Acts 2"))
        XCTAssertEqual(sequence.hashValue, try Passage.parse("John 3:16,18-20; Acts 2").hashValue)
        XCTAssertNotEqual(Passage.book(.john), .chapter(try ChapterPassage(book: .john, startChapter: 1)))
    }

    func testJSONRoundTripsAndHasTheSharedShape() throws {
        let subdivided = verse(.john, 1, 5, "a")
        XCTAssertEqual(try json(subdivided), #"{"book":"jo","chapter":1,"subdivision":"a","type":"verse","verse":5}"#)
        XCTAssertEqual(try decode(VerseRef.self, try json(subdivided)), subdivided)
        XCTAssertEqual(
            try decode(
                Reference.self, #" { "verse" : 5, "book":"JOHN", "chapter":1,"subdivision":"a", "type":"verse" } "#),
            .verse(subdivided))
        let range = try VerseRangeRef.parse("John 3:16-18")
        XCTAssertEqual(
            try json(range),
            #"{"end":{"book":"jo","chapter":3,"type":"verse","verse":18},"#
                + #""start":{"book":"jo","chapter":3,"type":"verse","verse":16},"type":"range"}"#)
        XCTAssertEqual(try decode(VerseRangeRef.self, try json(range)), range)
        XCTAssertEqual(
            try json(Passage.chapter(try ChapterPassage(book: .john, startChapter: 3))),
            #"{"book":"jo","endChapter":null,"startChapter":3,"type":"chapter"}"#)
        for text in ["John", "John 3", "John 3-4", "John 3:16,18-20", "John 3:16; Acts 2; Jude 5"] {
            let passage = try Passage.parse(text)
            XCTAssertEqual(try decode(Passage.self, try json(passage)), passage, text)
        }
        XCTAssertEqual(try decode(Passage.self, #"{"type":"book","book":"jo"}"#), .book(.john))
        XCTAssertEqual(
            try decode(Passage.self, #"{"type":"chapter","book":"jo","startChapter":3}"#),
            .chapter(try ChapterPassage(book: .john, startChapter: 3)))
        XCTAssertEqual(try json([BibleBook.john]), #"["jo"]"#)
        let metadata = try XCTUnwrap(Reference.parseDetailed("Jn 3:16").metadata)
        XCTAssertTrue(try json(metadata).contains(#""detectedLanguage":"en","detectedLanguages":["en"]"#))
    }

    func testStoredBooksKeepLoading() throws {
        func book(_ name: String) throws -> BibleBook {
            try decode(VerseRef.self, #"{"book":"\#(name)","chapter":1,"verse":1}"#).book
        }
        XCTAssertEqual(try book("jn"), .jonah)
        XCTAssertEqual(try book("jon"), .jonah)
        XCTAssertEqual(try book("jo"), .john)
        XCTAssertEqual(try book("firstSamuel"), .firstSamuel)
        XCTAssertEqual(try book("FIRSTSAMUEL"), .firstSamuel)
        XCTAssertEqual(try book(" 1 Samuel "), .firstSamuel)
        XCTAssertEqual(try decode(BibleBook.self, #""Genesis""#), .genesis)
        XCTAssertThrowsError(try book("nope"))
    }

    func testMalformedJSONIsADecodingError() {
        let bad = [
            "", "nope", "[]", "{",
            #"{"type":"verse"}"#,
            #"{"type":"verse","book":"jo","chapter":"3","verse":16}"#,
            #"{"type":"verse","book":"jo","chapter":3,"verse":16,"subdivision":"ab"}"#,
            #"{"type":"verse","book":"jo","chapter":3,"verse":16,"subdivision":"A"}"#,
            #"{"type":"verse","book":"jo","chapter":0,"verse":16}"#,
            #"{"type":"verse","book":" ","chapter":1,"verse":16}"#,
            #"{"type":"other"}"#,
            #"{"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16}}"#,
            #"{"type":"range","start":{"type":"verse","book":"jo","chapter":3,"verse":16},"end":{"type":"verse","book":"jo","chapter":3,"verse":16}}"#,
        ]
        for text in bad {
            XCTAssertThrowsError(try decode(Reference.self, text), text)
        }
        XCTAssertThrowsError(try decode(Passage.self, #"{"type":"verses","selections":[]}"#))
        XCTAssertThrowsError(try decode(Passage.self, #"{"type":"verses","selections":[1]}"#))
        XCTAssertThrowsError(
            try decode(Passage.self, #"{"type":"chapter","book":"jo","startChapter":4,"endChapter":3}"#))
        XCTAssertThrowsError(try decode(VerseLabel.self, #"{"label":3}"#))
        XCTAssertThrowsError(try decode(VerseLabel.self, #"{"label":"x"}"#))
    }

    func testIdentifiersParseStrictly() throws {
        XCTAssertEqual(try Reference(osisIdentifier: "John.1.5!a"), .verse(verse(.john, 1, 5, "a")))
        XCTAssertEqual(try Reference(osisIdentifier: "2Cor.6.14-2Cor.7.1").description, "2 Corinthians 6:14-7:1")
        XCTAssertEqual(try Reference(usfmIdentifier: "JHN 3:16-4:1").description, "John 3:16-4:1")
        XCTAssertEqual(try Reference(usfmIdentifier: "JHN-ACT 21:25-1:2").description, "John 21:25-Acts 1:2")
        for bad in ["john.3.16", "John.3.16 ", "John.0.1", "John.3.16-John.3.16", "John.3", "Nope.1.1", "John.1000.1"] {
            XCTAssertThrowsError(try Reference(osisIdentifier: bad), bad) { error in
                XCTAssertEqual((error as? ReferenceFormatError)?.identifier, bad)
            }
        }
        for bad in ["jhn 3:16", "JHN 3:16-15", "JHN 3", "XXX 1:1", "JHN 3:16\n"] {
            XCTAssertThrowsError(try Reference(usfmIdentifier: bad), bad)
        }
        for book in BibleBook.allCases {
            let reference = Reference.verse(verse(book, 2, 3, "c"))
            XCTAssertEqual(try Reference(osisIdentifier: reference.osisIdentifier), reference)
            XCTAssertEqual(try Reference(usfmIdentifier: reference.usfmIdentifier), reference)
        }
    }

    func testVerseLabelsKeepTheirSource() throws {
        let label = try VerseLabel.parse(" 3–4A ")
        XCTAssertEqual(label.source, " 3–4A ")
        XCTAssertEqual(label.displayString, "3-4a")
        XCTAssertTrue(label.isCombined)
        XCTAssertEqual(label.startVerse, 3)
        XCTAssertEqual(label.endVerse, 4)
        XCTAssertEqual(label.endSubdivision, "a")
        XCTAssertEqual(try label.reference(in: .john, chapter: 1).description, "John 1:3-4a")
        XCTAssertThrowsError(try label.reference(in: .john, chapter: 0))
        XCTAssertEqual(try json(label), #"{"label":" 3–4A "}"#)
        XCTAssertEqual(try decode(VerseLabel.self, try json(label)), label)
        XCTAssertNotEqual(try VerseLabel.parse("5a"), try VerseLabel.parse("5A"))
        XCTAssertEqual(try VerseLabel.parse("5a"), try VerseLabel.parse("5a"))
        XCTAssertFalse(try VerseLabel.parse("5a").isCombined)
        XCTAssertNil(try? VerseLabel.parse("x"))
        XCTAssertEqual(VerseLabel.parseDetailed(" ").error?.code, .emptyReference)
        XCTAssertEqual(VerseLabel.parseDetailed("5b-5a").error?.code, .sameBookRangeNotAscending)
        XCTAssertEqual(VerseLabel.parseDetailed("0").error?.code, .nonPositiveNumericToken)
        XCTAssertEqual(VerseLabel.parseDetailed("1000").error?.code, .numericTokenOutOfRange)
    }

    func testFormattingIsLocalized() throws {
        let reference = try Reference.parse("John 3:16-17")
        XCTAssertEqual(reference.formatted(language: .french), "Jean 3:16-17")
        XCTAssertEqual(reference.formatted(language: .spanish, bookNameStyle: .short), "Jn 3:16-17")
        XCTAssertEqual(reference.formatted(compactRanges: false), "John 3:16-John 3:17")
        XCTAssertEqual(reference.formatted(bookNameStyle: .short), "jo 3:16-17")
        XCTAssertEqual(reference.formatted(language: .greek), "John 3:16-17")
        XCTAssertEqual(reference.formatted(language: .auto), "John 3:16-17")
        let formatter = ReferenceFormatter(language: .german)
        XCTAssertEqual(formatter.format(try Passage.parse("John 3; Acts 2")), "Johannes 3; Apostelgeschichte 2")
        XCTAssertEqual(formatter.formatBookName(.john), "Johannes")
        XCTAssertEqual(try Passage.parse("John 3:16,18-20,4:1").formatted(language: .spanish), "Juan 3:16,18-20,4:1")
        XCTAssertEqual(ReferenceFormatter().language, .english)
        XCTAssertTrue(ReferenceFormatter().compactRanges)
    }

    func testNormalizationMapsBackToTheSource() {
        XCTAssertEqual(ReferenceInputNormalizer.normalize("John ٣：١٦"), "John 3:16")
        let detailed = ReferenceInputNormalizer.normalizeDetailed("\u{200f}Jo\u{301}hn 3：16")
        XCTAssertEqual(detailed.normalizedText, "John 3:16")
        XCTAssertTrue(detailed.isChanged)
        XCTAssertEqual(detailed.sourceSpans[0], 0..<2)
        XCTAssertEqual(detailed.mapNormalizedRange(1..<2), 2..<4)
        XCTAssertEqual(detailed.originalText(for: 0..<4), "\u{200f}Jo\u{301}hn")
        XCTAssertEqual(detailed.mapNormalizedRange(9..<9), 11..<11)
        let removed = ReferenceInputNormalizer.normalizeDetailed("\u{200f}\u{200f}")
        XCTAssertEqual(removed.normalizedText, "")
        XCTAssertEqual(removed.mapNormalizedRange(0..<0), 0..<2)
        // Both halves of a surrogate pair map to the whole character.
        let emoji = ReferenceInputNormalizer.normalizeDetailed("😀\u{301}1")
        XCTAssertEqual(emoji.sourceSpans, [0..<3, 0..<3, 3..<4])
        // Decomposed accents are removed, so they never reach a book lookup.
        XCTAssertEqual(ReferenceInputNormalizer.normalize("Ge\u{301}nesis"), "Genesis")
    }
}
