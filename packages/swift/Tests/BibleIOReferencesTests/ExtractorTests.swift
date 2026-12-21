import BibleIOReferences
import Foundation
import XCTest

final class ExtractorTests: XCTestCase {
    private let extractor = ReferenceExtractor()

    private func sources(_ text: String, _ language: BibleLanguage = .auto) -> [String] {
        extractor.extract(from: text, language: language).map(\.sourceText)
    }

    func testFindsReferencesInProseWithExactOffsets() {
        let text = "Study John 3:16 and Acts 2:1-4 today."
        let matches = extractor.extract(from: text)
        XCTAssertEqual(matches.map(\.sourceText), ["John 3:16", "Acts 2:1-4"])
        for match in matches {
            XCTAssertEqual(String(String.UnicodeScalarView(text.unicodeScalars[match.range])), match.sourceText)
            let utf16 = Array(text.utf16)[match.utf16Range]
            XCTAssertEqual(String(decoding: utf16, as: UTF16.self), match.sourceText)
        }
        XCTAssertEqual(matches[0].utf16Range, 6..<15)
        XCTAssertEqual(matches[0].passage.description, "John 3:16")
        XCTAssertEqual(matches[0].description, "John 3:16 [6, 15)")
        XCTAssertEqual(matches, extractor.extract(from: text))
        XCTAssertTrue(extractor.extract(from: "").isEmpty)
        XCTAssertTrue(extractor.extract(from: "Nothing to see here, 42 times.").isEmpty)
    }

    func testPrefersTheLongestPassageAndSkipsCommonWords() {
        XCTAssertEqual(sources("Read John 3:16,18-20; Acts 2 now"), ["John 3:16,18-20; Acts 2"])
        XCTAssertEqual(sources("(1 Cor 13:4-7)"), ["1 Cor 13:4-7"])
        XCTAssertEqual(sources("I am 3 years old and it is 4:30 so mark 5 items"), [])
        XCTAssertEqual(sources("Read Mark 5 items"), ["Mark 5"])
        XCTAssertEqual(sources("John 1:5abc"), [])
        XCTAssertEqual(sources("See John 3. Four people came."), ["John 3"])
    }

    func testHandlesOtherScriptsAndUnicodeSyntax() {
        XCTAssertEqual(sources("Lee Juan 3:16 hoy"), ["Juan 3:16"])
        XCTAssertEqual(sources("请读 约翰福音 3:16"), ["约翰福音 3:16"])
        XCTAssertEqual(sources("See John ٣：١٦."), ["John ٣：١٦"])
        XCTAssertEqual(sources("Jésus 3:16"), [])
        // Offsets are UTF-16 units; an emoji counts two.
        let text = "😀 John 3:16 😀 Acts 2:1"
        let matches = extractor.extract(from: text)
        XCTAssertEqual(matches.map(\.utf16Range.lowerBound), [3, 16])
        XCTAssertEqual(matches.map { String(text[$0.range]) }, ["John 3:16", "Acts 2:1"])
        XCTAssertEqual(sources("Juan 3:16 and Jean 3:17", .french), ["Jean 3:17"])
        // Characters that Swift combines into one are still separate units.
        // A mark at the very start belongs to the first character, as in every package.
        XCTAssertEqual(sources("\u{301}John 3:16"), ["\u{301}John 3:16"])
        XCTAssertEqual(sources("John 3:16\u{301}"), ["John 3:16\u{301}"])
    }

    func testBareBooksAreOptIn() {
        let bare = ReferenceExtractor(includeBareBooks: true)
        XCTAssertEqual(bare.extract(from: "Genesis and Exodus 3").map(\.sourceText), ["Genesis", "Exodus 3"])
        XCTAssertEqual(sources("Genesis and Exodus 3"), ["Exodus 3"])
        XCTAssertTrue(bare.includeBareBooks)
    }

    func testLookAroundBounds() {
        XCTAssertEqual(extractor.maxLookBehind, 96)
        XCTAssertEqual(extractor.maxLookAhead, 256)
        let narrow = ReferenceExtractor(maxLookBehind: 5, maxLookAhead: 4)
        XCTAssertEqual(narrow.extract(from: "John 3:16").map(\.sourceText), ["John 3:16"])
        XCTAssertEqual(narrow.extract(from: "Song of Solomon 1:1").map(\.sourceText), [])
    }

    func testReplacesAndLinksMatches() {
        XCTAssertEqual(
            extractor.replaceMatches(in: "See John 3:16 and Acts 2.") { "<\($0.passage)>" },
            "See <John 3:16> and <Acts 2>.")
        XCTAssertEqual(extractor.replaceMatches(in: "no references") { _ in "x" }, "no references")
        XCTAssertEqual(
            extractor.linkifyMarkdown("See John 3:16.") { "https://example.org/\($0.passage.osisIdentifier)" },
            "See [John 3:16](https://example.org/John.3.16).")
        XCTAssertEqual(
            extractor.linkifyMarkdown(
                "John 3:16", label: { _ in "[Jn]" }, destination: { _ in "https://example.org/a(b)" }),
            #"[\[Jn\]](https://example.org/a%28b%29)"#)
        XCTAssertEqual(
            extractor.linkifyMarkdown("Juan 3:16 Jean 3:17", language: .french) { _ in "x" }, "Juan 3:16 [Jean 3:17](x)"
        )
        XCTAssertEqual(extractor.replaceMatches(in: "😀 John 3:16 😀") { _ in "x" }, "😀 x 😀")
    }

    func testCustomParsersDriveExtraction() throws {
        let parser = PassageParser(referenceParser: try ReferenceParser(aliases: ["favorite": .john]))
        let custom = ReferenceExtractor(parser: parser)
        XCTAssertEqual(custom.extract(from: "My Favorite 3:16 verse").map(\.sourceText), ["Favorite 3:16"])
    }

    func testLargeDocumentsAreSearchedInReasonableTime() {
        let paragraph = "In the beginning the reader opened John 3:16 and then Acts 2:1-4, counting 12 pages. "
        let text = String(repeating: paragraph, count: 400)
        let started = Date()
        XCTAssertEqual(extractor.extract(from: text).count, 800)
        XCTAssertLessThan(Date().timeIntervalSince(started), 20)
    }
}
