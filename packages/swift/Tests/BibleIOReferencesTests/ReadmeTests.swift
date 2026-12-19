import BibleIOReferences
import Foundation
import XCTest

/// The examples of README.md, with the values its comments show.
final class ReadmeTests: XCTestCase {
    func testQuickStart() throws {
        let reference = try Reference.parse("Jn 3:16-18")
        XCTAssertEqual("\(reference)", "John 3:16-18")
        XCTAssertEqual(reference.formatted(language: .spanish), "Juan 3:16-18")
        XCTAssertEqual(reference.osisIdentifier, "John.3.16-John.3.18")
        guard case .range(let range) = reference else {
            return XCTFail("expected a range")
        }
        XCTAssertEqual(range.start.book.fullName, "John")
        XCTAssertEqual(range.end.verse, 18)
        XCTAssertNil(try? Reference.parse("not a reference"))
    }

    func testReferences() throws {
        let verse = try VerseRef.parse("John 1:5a")
        XCTAssertEqual(verse.book, .john)
        XCTAssertEqual(verse.chapter, 1)
        XCTAssertEqual(verse.verse, 5)
        XCTAssertEqual(verse.subdivision, "a")
        XCTAssertEqual(try VerseRangeRef.parse("John 21:25 – Acts 1:2").displayString, "John 21:25-Acts 1:2")
        let built = try VerseRef(book: .psalms, chapter: 23, verse: 1)
        XCTAssertTrue(built == (try VerseRef.parse("Ps 23:1")))
        XCTAssertTrue(built < (try VerseRef(book: .psalms, chapter: 23, verse: 2)))
        XCTAssertEqual(try built.with(verse: 4).with(subdivision: "b").description, "Psalms 23:4b")

        switch Reference.parseDetailed("Jn 3:16") {
        case .success(let reference, let metadata):
            XCTAssertEqual(reference.description, "John 3:16")
            XCTAssertEqual(metadata.detectedLanguage, .english)
            XCTAssertTrue(metadata.hasAmbiguity)
        case .failure(let error):
            XCTFail("\(error)")
        }
        XCTAssertEqual(Reference.parseDetailed("Nope 3:16").error?.code.rawValue, "unknown_book")
    }

    func testPassagesAndLanguages() throws {
        let passage = try Passage.parse("John 3:16,18-20; Acts 2; Jude 5")
        guard case .sequence(let sequence) = passage else {
            return XCTFail("expected a sequence")
        }
        XCTAssertEqual(sequence.passages.map(\.description), ["John 3:16,18-20", "Acts 2", "Jude 1:5"])
        XCTAssertEqual(passage.usfmIdentifier, "JHN 3:16,18-20; ACT 2; JUD 1:5")

        XCTAssertEqual(try Reference.parse("Juan 3:16").description, "John 3:16")
        XCTAssertEqual(try Reference.parse("Jn 1:1", language: .portuguese).description, "Jonah 1:1")
        XCTAssertEqual(try Reference.parse("יוחנן 3:16").description, "John 3:16")
        XCTAssertEqual(BibleLanguage("pt-BR"), .portuguese)
        XCTAssertEqual(BookTerms.names(.spanish, .john), ["Juan"])

        let parser = try ReferenceParser(aliases: ["favorite": .john], preferredLanguages: [.portuguese])
        XCTAssertEqual(try parser.parse("favorite 3:16").description, "John 3:16")
        XCTAssertEqual(try parser.parse("Jn 1:1").description, "Jonah 1:1")
        XCTAssertEqual(parser.parseBook("1 Cor"), .firstCorinthians)
        XCTAssertEqual(try PassageParser(referenceParser: parser).parse("favorite 3").description, "John 3")
    }

    func testFormattingAndJSON() throws {
        let reference = try Reference.parse("John 3:16-17")
        XCTAssertEqual(reference.formatted(language: .french), "Jean 3:16-17")
        XCTAssertEqual(reference.formatted(language: .spanish, bookNameStyle: .short), "Jn 3:16-17")
        XCTAssertEqual(reference.formatted(compactRanges: false), "John 3:16-John 3:17")
        let formatter = ReferenceFormatter(language: .german)
        XCTAssertEqual(formatter.format(try Passage.parse("John 3; Acts 2")), "Johannes 3; Apostelgeschichte 2")

        let data = try JSONEncoder().encode(reference)
        let object = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        XCTAssertEqual(object["type"] as? String, "range")
        XCTAssertEqual(try JSONDecoder().decode(Reference.self, from: data), reference)
        XCTAssertEqual(try Reference(osisIdentifier: "2Cor.6.14-2Cor.7.1").description, "2 Corinthians 6:14-7:1")
        XCTAssertEqual(try Reference(usfmIdentifier: "JHN 3:16-17").description, "John 3:16-17")
    }

    func testFindingReferencesInText() {
        let extractor = ReferenceExtractor()
        let text = "Study John 3:16 and Acts 2:1-4 today."
        let lines = extractor.extract(from: text).map { "\($0.utf16Range): \($0.sourceText) = \($0.passage)" }
        XCTAssertEqual(lines, ["6..<15: John 3:16 = John 3:16", "20..<30: Acts 2:1-4 = Acts 2:1-4"])
        let linked = extractor.linkifyMarkdown("See John 3:16.") {
            "https://example.org/\($0.passage.osisIdentifier)"
        }
        XCTAssertEqual(linked, "See [John 3:16](https://example.org/John.3.16).")
        XCTAssertEqual(
            extractor.replaceMatches(in: text) { "<ref>\($0.sourceText)</ref>" },
            "Study <ref>John 3:16</ref> and <ref>Acts 2:1-4</ref> today.")
        let match = extractor.extract(from: text)[0]
        let range = NSRange(location: match.utf16Range.lowerBound, length: match.utf16Range.count)
        XCTAssertEqual((text as NSString).substring(with: range), "John 3:16")
    }

    func testVerseLabelsAndNormalization() throws {
        let label = try VerseLabel.parse("3–4")
        XCTAssertEqual(label.source, "3–4")
        XCTAssertEqual(label.displayString, "3-4")
        XCTAssertEqual(try label.reference(in: .john, chapter: 1).description, "John 1:3-4")
        XCTAssertEqual(ReferenceInputNormalizer.normalize("John ٣：١٦"), "John 3:16")
    }
}
