import BibleIOReferences
import Foundation
import XCTest

/// Runs every shared fixture under tests/fixtures against the public API.
///
/// A source checkout outside the monorepo has no shared fixtures; the native
/// tests still run there.
final class CompatibilityTests: XCTestCase {
    func testSharedFixtures() throws {
        guard let root = Self.repositoryRoot() else {
            throw XCTSkip("shared fixtures need a monorepo checkout")
        }
        let directory = root.appendingPathComponent("tests/fixtures")
        let files = try FileManager.default.contentsOfDirectory(atPath: directory.path)
            .filter { $0.hasSuffix(".json") }.sorted()
        var seen = Set<String>()
        var failures = [String]()
        for file in files {
            let data = try Data(contentsOf: directory.appendingPathComponent(file))
            let fixtures = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [[String: Any]])
            for fixture in fixtures {
                let id = fixture["id"] as! String
                XCTAssertTrue(seen.insert(id).inserted, "duplicate fixture \(id)")
                if let failure = check(fixture) {
                    failures.append("\(id): \(failure)")
                }
            }
        }
        XCTAssertGreaterThanOrEqual(seen.count, 580, "only \(seen.count) shared fixtures were found")
        XCTAssertEqual(failures, [], "\(failures.count) of \(seen.count) shared fixtures failed")
        print("\(seen.count - failures.count) of \(seen.count) shared fixtures passed")
    }

    /// Returns a description of the failure, or nil when the fixture passes.
    private func check(_ fixture: [String: Any]) -> String? {
        let expectedError = fixture["expected_error"] as? String
        do {
            let actual = try execute(fixture)
            if let expectedError {
                return "expected error \(expectedError), got \(canonical(actual))"
            }
            let expected = canonical(fixture["expected"]!)
            let got = canonical(actual)
            return expected == got ? nil : "expected \(expected), got \(got)"
        } catch let error as ReferenceParseError {
            guard let expectedError, expectedError != "invalid_identifier" else {
                return "unexpected \(error)"
            }
            if expectedError != "invalid_reference" && expectedError != error.code.rawValue {
                return "expected error \(expectedError), got \(error.code.rawValue)"
            }
            return nil
        } catch is ReferenceFormatError {
            return expectedError == "invalid_identifier" ? nil : "unexpected format error"
        } catch {
            return "unexpected \(error)"
        }
    }

    private func json<T: Encodable>(_ value: T) throws -> Any {
        try JSONSerialization.jsonObject(with: JSONEncoder().encode(value), options: [.fragmentsAllowed])
    }

    private func roundTrip<T: Codable & Equatable>(_ value: T) throws {
        let decoded = try JSONDecoder().decode(T.self, from: JSONEncoder().encode(value))
        if decoded != value {
            throw ReferenceFormatError("JSON round trip changed \(value)")
        }
    }

    private func execute(_ fixture: [String: Any]) throws -> Any {
        let input = fixture["input"] as! [String: Any]
        let text = input["text"] as! String
        let language = BibleLanguage(input["language"] as? String ?? "auto")!
        var aliases = [String: BibleBook]()
        for (alias, code) in input["aliases"] as? [String: String] ?? [:] {
            aliases[alias] = BibleBook(abbreviation: code)!
        }
        let parser = try ReferenceParser(
            aliases: aliases,
            ambiguityPolicy: input["ambiguity"] as? String == "reject" ? .reject : .preferLanguagePriority
        )
        switch fixture["operation"] as! String {
        case "parse_reference":
            let reference = try parser.parse(text, language: language)
            try roundTrip(reference)
            return [
                "value": try json(reference), "display": reference.displayString,
                "osis": reference.osisIdentifier, "usfm": reference.usfmIdentifier,
            ]
        case "parse_passage":
            let passage = try PassageParser(referenceParser: parser).parse(text, language: language)
            try roundTrip(passage)
            return [
                "value": try json(passage), "display": passage.displayString,
                "osis": passage.osisIdentifier, "usfm": passage.usfmIdentifier,
            ]
        case "format_reference":
            return try parser.parse(text, language: language).formatted(
                language: BibleLanguage(input["output_language"] as? String ?? "en")!,
                bookNameStyle: input["style"] as? String == "short" ? .short : .long,
                compactRanges: input["compact"] as? Bool ?? true
            )
        case "book_lookup":
            let book = try parser.parseVerse("\(text) 1:1", language: language).book
            if parser.parseBook(text, language: language) != book {
                throw ReferenceFormatError("parseBook disagrees")
            }
            return [
                "code": book.abbreviation, "name": book.fullName, "osis": book.osisIdentifier,
                "usfm": book.usfmIdentifier,
            ]
        case "identifier":
            let reference =
                input["format"] as? String == "osis"
                ? try Reference(osisIdentifier: text) : try Reference(usfmIdentifier: text)
            return try json(reference)
        case "normalize":
            return ReferenceInputNormalizer.normalize(text)
        case "extract":
            return try ReferenceExtractor().extract(from: text).map {
                ["source": $0.sourceText, "value": try json($0.passage)] as [String: Any]
            }
        case "verse_label":
            let label = try VerseLabel.parse(text)
            try roundTrip(label)
            let book = BibleBook(abbreviation: input["book"] as? String ?? "jo")!
            let chapter = input["chapter"] as? Int ?? 1
            return [
                "value": try json(label), "display": label.displayString,
                "reference": try json(try label.reference(in: book, chapter: chapter)),
            ]
        case let operation:
            throw ReferenceFormatError("unknown operation \(operation)")
        }
    }

    private func canonical(_ value: Any) -> String {
        let data = try! JSONSerialization.data(withJSONObject: value, options: [.sortedKeys, .fragmentsAllowed])
        return String(decoding: data, as: UTF8.self)
    }

    /// The monorepo root is the nearest ancestor that holds spec/VERSION.
    static func repositoryRoot() -> URL? {
        var directory = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
        while directory.path != "/" && !directory.path.isEmpty {
            if FileManager.default.fileExists(atPath: directory.appendingPathComponent("spec/VERSION").path) {
                return directory
            }
            directory.deleteLastPathComponent()
        }
        return nil
    }
}
