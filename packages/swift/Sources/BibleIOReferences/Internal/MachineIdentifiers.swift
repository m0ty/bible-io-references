/// Parsing of OSIS and USFM reference identifiers.
enum MachineIdentifiers {
    private static let digits = PatternNode.plus(.digit)
    private static let usfmBook = PatternNode.repeated(.usfmBookCharacter, min: 3, max: 3, lazy: false)

    // ([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?(?:-([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?)?
    private static let osisReference: Pattern = {
        func endpoint(_ first: Int) -> [PatternNode] {
            [
                .group(first, .plus(.letterOrDigit)), .literal("."), .group(first + 1, digits), .literal("."),
                .group(first + 2, digits),
                .optional(.sequence([.literal("!"), .group(first + 3, .one(.lowercaseLetter))])),
            ]
        }
        return Pattern(groups: 8, .sequence(endpoint(1)), .optional(.sequence([.literal("-")] + endpoint(5))))
    }()

    // ([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?(?:-(?:([0-9]+):)?([0-9]+)([a-z])?)?
    private static let usfmSameBookReference = Pattern(
        groups: 7,
        .group(1, usfmBook), .literal(" "), .group(2, digits), .literal(":"), .group(3, digits),
        .optional(.group(4, .one(.lowercaseLetter))),
        .optional(
            .sequence([
                .literal("-"), .optional(.sequence([.group(5, digits), .literal(":")])), .group(6, digits),
                .optional(.group(7, .one(.lowercaseLetter))),
            ]))
    )

    // ([A-Z1-4]{3})-([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?-([0-9]+):([0-9]+)([a-z])?
    private static let usfmCrossBookReference = Pattern(
        groups: 8,
        .group(1, usfmBook), .literal("-"), .group(2, usfmBook), .literal(" "), .group(3, digits), .literal(":"),
        .group(4, digits), .optional(.group(5, .one(.lowercaseLetter))), .literal("-"), .group(6, digits),
        .literal(":"), .group(7, digits), .optional(.group(8, .one(.lowercaseLetter)))
    )

    static func fromOsis(_ identifier: String) throws -> Reference {
        guard let g = osisReference.matches(identifier.units) else {
            throw ReferenceFormatError(
                "Invalid OSIS reference identifier; expected BOOK.CHAPTER.VERSE or "
                    + "BOOK.CHAPTER.VERSE-BOOK.CHAPTER.VERSE",
                identifier: identifier
            )
        }
        let start = try endpoint(identifier, "OSIS", g.group(1)!, g.group(2)!, g.group(3)!, g.group(4))
        guard let endBook = g.group(5) else {
            return .verse(start)
        }
        let end = try endpoint(identifier, "OSIS", endBook, g.group(6)!, g.group(7)!, g.group(8))
        return try checkedRange(start, end, identifier, "OSIS")
    }

    static func fromUsfm(_ identifier: String) throws -> Reference {
        let units = identifier.units
        if let cross = usfmCrossBookReference.matches(units) {
            let start = try endpoint(
                identifier, "USFM", cross.group(1)!, cross.group(3)!, cross.group(4)!, cross.group(5))
            let end = try endpoint(
                identifier, "USFM", cross.group(2)!, cross.group(6)!, cross.group(7)!, cross.group(8))
            return try checkedRange(start, end, identifier, "USFM")
        }
        guard let g = usfmSameBookReference.matches(units) else {
            throw ReferenceFormatError(
                "Invalid USFM reference identifier; expected BOOK CHAPTER:VERSE, "
                    + "BOOK CHAPTER:VERSE-VERSE, BOOK CHAPTER:VERSE-CHAPTER:VERSE, or "
                    + "BOOK-BOOK CHAPTER:VERSE-CHAPTER:VERSE",
                identifier: identifier
            )
        }
        let book = g.group(1)!
        let start = try endpoint(identifier, "USFM", book, g.group(2)!, g.group(3)!, g.group(4))
        guard let endVerse = g.group(6) else {
            return .verse(start)
        }
        let end = try endpoint(identifier, "USFM", book, g.group(5) ?? g.group(2)!, endVerse, g.group(7))
        return try checkedRange(start, end, identifier, "USFM")
    }

    private static func endpoint(
        _ source: String, _ format: String, _ bookIdentifier: Units, _ chapterToken: Units, _ verseToken: Units,
        _ subdivision: Units?
    ) throws -> VerseRef {
        let name = String(units: bookIdentifier)
        let found = format == "OSIS" ? BibleBook(osisIdentifier: name) : BibleBook(usfmIdentifier: name)
        guard let book = found else {
            throw ReferenceFormatError(
                "Invalid \(format) reference identifier: unknown or non-canonical \(format) book identifier: \(name)",
                identifier: source
            )
        }
        guard let chapter = coordinate(chapterToken, Reference.maxChapterNumber),
            let verse = coordinate(verseToken, Reference.maxVerseNumber)
        else {
            throw ReferenceFormatError(
                "Invalid \(format) reference identifier: chapter and verse must be between 1 and "
                    + "\(Reference.maxChapterNumber)",
                identifier: source
            )
        }
        let letter = subdivision.map { Character(Unicode.Scalar(UInt8($0[0]))) }
        return VerseRef(unchecked: book, chapter, verse, letter)
    }

    // Returns nil for a number outside 1...maximum, however many digits it has.
    private static func coordinate(_ token: Units, _ maximum: Int) -> Int? {
        var value = 0
        for digit in token {
            value = value * 10 + Int(digit - 0x30)
            if value > maximum {
                return nil
            }
        }
        return value == 0 ? nil : value
    }

    private static func checkedRange(
        _ start: VerseRef, _ end: VerseRef, _ source: String, _ format: String
    ) throws -> Reference {
        if start >= end {
            throw ReferenceFormatError(
                "Invalid \(format) reference identifier: end must come after start", identifier: source)
        }
        return .range(VerseRangeRef(unchecked: start, end))
    }
}
