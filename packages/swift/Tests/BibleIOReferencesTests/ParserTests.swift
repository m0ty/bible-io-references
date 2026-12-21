import BibleIOReferences
import Foundation
import XCTest

final class ParserTests: XCTestCase {
    private func code(_ text: String, _ language: BibleLanguage = .auto) -> ReferenceParseErrorCode? {
        Reference.parseDetailed(text, language: language).error?.code
    }

    private func display(_ text: String, _ language: BibleLanguage = .auto) throws -> String {
        try Reference.parse(text, language: language).displayString
    }

    func testReferencesParseInTheUsualSpellings() throws {
        XCTAssertEqual(try display("John 3:16"), "John 3:16")
        XCTAssertEqual(try display("  jn 3.16 "), "John 3:16")
        XCTAssertEqual(try display("JOHN３：１６"), "John 3:16")
        XCTAssertEqual(try display("Jn 3:16–18"), "John 3:16-18")
        XCTAssertEqual(try display("John 3:16-4:1"), "John 3:16-4:1")
        XCTAssertEqual(try display("John 21:25 — Acts 1:2"), "John 21:25-Acts 1:2")
        XCTAssertEqual(try display("John 1:5A"), "John 1:5a")
        XCTAssertEqual(try display("II Cor 1:1"), "2 Corinthians 1:1")
        XCTAssertEqual(try display("Second Corinthians 1:1"), "2 Corinthians 1:1")
        XCTAssertEqual(try display("2nd Cor. 1:1"), "2 Corinthians 1:1")
        XCTAssertEqual(try display("Ps 23:1"), "Psalms 23:1")
        XCTAssertEqual(try display("Jon 1:1"), "Jonah 1:1")
        XCTAssertEqual(try display("Jn 1:1"), "John 1:1")
        XCTAssertEqual(try Reference.parse("John 3:16"), .verse(try VerseRef(book: .john, chapter: 3, verse: 16)))
        guard case .range = try Reference.parse("John 3:16-17") else {
            return XCTFail("expected a range")
        }
    }

    func testLanguagesAreDetectedOrSelected() throws {
        XCTAssertEqual(try display("Juan 3:16"), "John 3:16")
        XCTAssertEqual(try display("יוחנן 3:16"), "John 3:16")
        XCTAssertEqual(try display("约翰福音 3:16"), "John 3:16")
        XCTAssertEqual(try display("Jn 1:1", .portuguese), "Jonah 1:1")
        XCTAssertEqual(code("Juan 3:16", .french), .unknownBook)
        XCTAssertEqual(code("John 3:16", .greek), .unsupportedLanguage)
        let result = Reference.parseDetailed("Juan 3:16")
        XCTAssertEqual(result.metadata?.detectedLanguage, .spanish)
        XCTAssertEqual(result.metadata?.normalizedInput, "Juan 3:16")
    }

    func testFailuresCarryStableCodes() {
        XCTAssertEqual(code("  "), .emptyReference)
        XCTAssertEqual(code("John"), .patternMismatch)
        XCTAssertEqual(code("Nope 3:16"), .unknownBook)
        XCTAssertEqual(code("John 0:1"), .nonPositiveNumericToken)
        XCTAssertEqual(code("John 1000:1"), .numericTokenOutOfRange)
        XCTAssertEqual(code("John 99999999999999999999:1"), .numericTokenOutOfRange)
        XCTAssertEqual(code("John 3:16-15"), .sameBookRangeNotAscending)
        XCTAssertEqual(code("John 3:16-Matthew 1:1"), .crossBookRangeNotAscending)
        XCTAssertThrowsError(try Reference.parse("Nope 3:16")) { error in
            let parseError = error as? ReferenceParseError
            XCTAssertEqual(parseError?.code, .unknownBook)
            XCTAssertEqual(parseError?.code.rawValue, "unknown_book")
            XCTAssertEqual(parseError?.description, "unknown_book: book token \"Nope\" did not match known books")
        }
        XCTAssertNil(try? VerseRef.parse("John 3:16-17"))
        XCTAssertNil(try? VerseRangeRef.parse("John 3:16"))
        XCTAssertEqual(ReferenceParseErrorCode.allCases.count, 12)
        XCTAssertEqual(ReferenceParseErrorCode.missingNumericToken.description, "missing_numeric_token")
    }

    func testDetailedResultsExplainThemselves() throws {
        let result = Reference.parseDetailed("Jn 3:16")
        XCTAssertTrue(result.isSuccess)
        XCTAssertEqual(result.value, .verse(try VerseRef(book: .john, chapter: 3, verse: 16)))
        XCTAssertEqual(try result.get(), result.value)
        XCTAssertNil(result.error)
        let metadata = try XCTUnwrap(result.metadata)
        XCTAssertEqual(metadata.detectedLanguage, .english)
        XCTAssertTrue(metadata.hasAmbiguity)
        XCTAssertTrue(metadata.alternateMatches.contains { $0.book == .jonah && $0.language == .portuguese })
        XCTAssertEqual(metadata.bookMatches.map(\.input), ["Jn"])
        XCTAssertFalse(metadata.bookMatches[0].selected.isCustom)
        XCTAssertEqual(metadata, Reference.parseDetailed("Jn 3:16").metadata)

        let failure = Reference.parseDetailed("Nope 3:16")
        XCTAssertFalse(failure.isSuccess)
        XCTAssertNil(failure.value)
        XCTAssertNil(failure.metadata)
        XCTAssertEqual(failure.error?.code, .unknownBook)
        XCTAssertThrowsError(try failure.get())
    }

    func testCustomParsersAddAliasesAndPreferences() throws {
        let parser = try ReferenceParser(
            aliases: ["favorite": .john],
            aliasesByLanguage: [.greek: ["Ιωάννης": .john]],
            preferredLanguages: [.portuguese]
        )
        XCTAssertEqual(try parser.parse("Favorite 3:16").displayString, "John 3:16")
        XCTAssertEqual(try parser.parse("Jn 1:1").displayString, "Jonah 1:1")
        XCTAssertEqual(try parser.parse("Ιωάννης 1:1", language: .greek).displayString, "John 1:1")
        XCTAssertEqual(try parser.parse("ιωάννης 1:1").displayString, "John 1:1")
        XCTAssertEqual(parser.parseBook("1 Cor"), .firstCorinthians)
        XCTAssertNil(parser.parseBook("1 Cor 3"))
        XCTAssertEqual(parser.aliases, ["favorite": .john])
        XCTAssertEqual(parser.preferredLanguages, [.portuguese])
        let metadata = try XCTUnwrap(parser.parseDetailed("favorite 3:16").metadata)
        XCTAssertTrue(metadata.bookMatches[0].selected.isCustom)
        XCTAssertNil(metadata.detectedLanguage)

        let strict = try ReferenceParser(ambiguityPolicy: .reject)
        XCTAssertEqual(strict.parseDetailed("Jn 3:16").error?.code, .ambiguousBook)
        XCTAssertEqual(try strict.parse("John 3:16").displayString, "John 3:16")

        XCTAssertThrowsError(try ReferenceParser(aliases: ["  ": .john]))
        XCTAssertThrowsError(try ReferenceParser(preferredLanguages: [.auto]))
        XCTAssertThrowsError(try ReferenceParser(aliasesByLanguage: [.auto: ["x": .john]]))
    }

    func testPassagesParse() throws {
        XCTAssertEqual(try Passage.parse("John"), .book(.john))
        XCTAssertEqual(try Passage.parse("John 3"), .chapter(try ChapterPassage(book: .john, startChapter: 3)))
        XCTAssertEqual(
            try Passage.parse("John 3-4"), .chapter(try ChapterPassage(book: .john, startChapter: 3, endChapter: 4)))
        XCTAssertEqual(try Passage.parse("Ps 23").displayString, "Psalms 23")
        XCTAssertEqual(try Passage.parse("Psalm 151 1").displayString, "Psalm 151 1")
        XCTAssertEqual(try Passage.parse("Jude 5").displayString, "Jude 1:5")
        XCTAssertEqual(try Passage.parse("Jude 5-7").displayString, "Jude 1:5-7")
        XCTAssertEqual(try Passage.parse("John 3:16, 18-20, 4:1").displayString, "John 3:16,18-20,4:1")
        guard case .sequence(let sequence) = try Passage.parse("John 3:16,18-20; Acts 2; Jude 5") else {
            return XCTFail("expected a sequence")
        }
        guard case .verses = sequence.passages[0], case .chapter = sequence.passages[1] else {
            return XCTFail("unexpected passages \(sequence.passages)")
        }
        XCTAssertEqual(Passage.sequence(sequence).usfmIdentifier, "JHN 3:16,18-20; ACT 2; JUD 1:5")
        XCTAssertEqual(Passage.parseDetailed("John 3;").error?.code, .patternMismatch)
        XCTAssertEqual(Passage.parseDetailed("Nope 3").error?.code, .unknownBook)
        XCTAssertEqual(Passage.parseDetailed("3").error?.code, .patternMismatch)
        XCTAssertEqual(Passage.parseDetailed("3 Nope 4").error?.code, .unknownBook)
        XCTAssertEqual(Passage.parseDetailed("John 4-3").error?.code, .sameBookRangeNotAscending)
        XCTAssertNil(try? Passage.parse("???"))
        XCTAssertThrowsError(try Passage.parse(""))
    }

    func testSingleChapterBooksCanBeConfigured() throws {
        XCTAssertEqual(
            PassageParser.standard.singleChapterBooks, [.obadiah, .philemon, .secondJohn, .thirdJohn, .jude])
        let parser = PassageParser(singleChapterBooks: [.john, .genesis])
        XCTAssertEqual(parser.singleChapterBooks, [.genesis, .john])
        XCTAssertEqual(try parser.parse("John 5").displayString, "John 1:5")
        XCTAssertEqual(try parser.parse("Jude 5").displayString, "Jude 5")
        let custom = PassageParser(referenceParser: try ReferenceParser(aliases: ["favorite": .john]))
        XCTAssertEqual(try custom.parse("favorite 3").displayString, "John 3")
        XCTAssertTrue(PassageParser().referenceParser === ReferenceParser.standard)
    }

    func testCaseFoldingIsLocaleIndependent() throws {
        XCTAssertEqual(try display("ISAIAH 1:1"), "Isaiah 1:1")
        XCTAssertEqual(try display("TITUS 1:1"), "Titus 1:1")
        XCTAssertEqual(BibleLanguage("ID"), .indonesian)
        XCTAssertEqual(BibleBook(abbreviation: "IS"), .isaiah)
    }

    func testParsersAreSafeToShareBetweenThreads() {
        let inputs = ["John 3:16", "Juan 3:16-18", "Ps 23", "Nope 1:1", "Jude 5; Acts 2:1-4", "יוחנן 3:16"]
        let expected = inputs.map { "\(Passage.parseDetailed($0))" }
        let lock = NSLock()
        var failures = 0
        DispatchQueue.concurrentPerform(iterations: 8) { _ in
            for _ in 0..<100 where inputs.map({ "\(Passage.parseDetailed($0))" }) != expected {
                lock.lock()
                failures += 1
                lock.unlock()
            }
        }
        XCTAssertEqual(failures, 0)
    }

    func testLongAndHostileInputIsHandledQuickly() {
        let started = Date()
        XCTAssertNil(try? Passage.parse(String(repeating: "1 ", count: 20_000)))
        XCTAssertNil(try? Reference.parse(String(repeating: "a", count: 50_000) + " 3:16"))
        XCTAssertNil(try? Passage.parse("John " + String(repeating: "3:16,", count: 10_000)))
        XCTAssertLessThan(Date().timeIntervalSince(started), 20)
    }
}
