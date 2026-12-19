/// A reference to a single Bible verse.
///
/// Verses are values ordered by book, chapter, verse and subdivision. They
/// describe a location; they do not check that the verse exists in a
/// particular edition.
///
/// ```swift
/// let verse = try VerseRef.parse("John 3:16")
/// verse.book.fullName // "John"
/// verse.chapter       // 3
/// verse.verse         // 16
/// ```
public struct VerseRef: Hashable, Comparable, Sendable, CustomStringConvertible {
    /// The Bible book containing this verse.
    public let book: BibleBook
    /// The chapter number, from 1 to ``Reference/maxChapterNumber``.
    public let chapter: Int
    /// The verse number within the chapter, from 1 to ``Reference/maxVerseNumber``.
    public let verse: Int
    /// An optional verse subdivision: one lowercase letter `a`-`z`, or `nil`.
    /// For `John 1:5a`, ``verse`` is `5` and the subdivision is `"a"`.
    public let subdivision: Character?

    /// Creates a verse reference.
    ///
    /// - Throws: ``ReferenceFormatError`` when a coordinate is out of range,
    ///   or the subdivision is not one lowercase letter `a`-`z`.
    public init(book: BibleBook, chapter: Int, verse: Int, subdivision: Character? = nil) throws {
        guard (1...Reference.maxChapterNumber).contains(chapter) else {
            throw ReferenceFormatError("chapter must be between 1 and \(Reference.maxChapterNumber): \(chapter)")
        }
        guard (1...Reference.maxVerseNumber).contains(verse) else {
            throw ReferenceFormatError("verse must be between 1 and \(Reference.maxVerseNumber): \(verse)")
        }
        if let subdivision, !VerseRef.isSubdivision(subdivision) {
            throw ReferenceFormatError("subdivision must be one lowercase letter a-z")
        }
        self.init(unchecked: book, chapter, verse, subdivision)
    }

    init(unchecked book: BibleBook, _ chapter: Int, _ verse: Int, _ subdivision: Character?) {
        self.book = book
        self.chapter = chapter
        self.verse = verse
        self.subdivision = subdivision
    }

    static func isSubdivision(_ value: Character) -> Bool {
        guard let ascii = value.asciiValue else { return false }
        return value.unicodeScalars.count == 1 && ascii >= 0x61 && ascii <= 0x7a
    }

    /// The verse number with its subdivision, such as `5` or `5a`.
    public var label: String {
        subdivision.map { "\(verse)\($0)" } ?? String(verse)
    }

    /// A human-readable English form, such as `John 3:16`.
    public var displayString: String { "\(book.fullName) \(chapter):\(label)" }

    /// The OSIS identifier, such as `John.3.16` or `John.1.5!a`.
    public var osisIdentifier: String {
        "\(book.osisIdentifier).\(chapter).\(verse)" + (subdivision.map { "!\($0)" } ?? "")
    }

    /// The USFM reference, such as `JHN 3:16` or `JHN 1:5a`.
    public var usfmIdentifier: String { "\(book.usfmIdentifier) \(chapter):\(label)" }

    /// Returns ``displayString``.
    public var description: String { displayString }

    /// Returns this verse in another book.
    public func with(book: BibleBook) -> VerseRef {
        VerseRef(unchecked: book, chapter, verse, subdivision)
    }

    /// Returns this verse in another chapter.
    public func with(chapter: Int) throws -> VerseRef {
        try VerseRef(book: book, chapter: chapter, verse: verse, subdivision: subdivision)
    }

    /// Returns another verse of this chapter, keeping the subdivision.
    public func with(verse: Int) throws -> VerseRef {
        try VerseRef(book: book, chapter: chapter, verse: verse, subdivision: subdivision)
    }

    /// Returns this verse with another subdivision, or with none for `nil`.
    public func with(subdivision: Character?) throws -> VerseRef {
        try VerseRef(book: book, chapter: chapter, verse: verse, subdivision: subdivision)
    }

    /// Orders verses by book, chapter, verse and subdivision. A whole verse
    /// sorts before its subdivisions.
    public static func < (left: VerseRef, right: VerseRef) -> Bool {
        if left.book != right.book {
            return left.book < right.book
        }
        if left.chapter != right.chapter {
            return left.chapter < right.chapter
        }
        if left.verse != right.verse {
            return left.verse < right.verse
        }
        return (left.subdivision?.asciiValue ?? 0) < (right.subdivision?.asciiValue ?? 0)
    }

    /// Parses a single verse such as `John 3:16`.
    ///
    /// - Parameter language: The language of the book names; ``BibleLanguage/auto`` detects it.
    /// - Throws: ``ReferenceParseError``, also when the text is a range.
    public static func parse(_ text: String, language: BibleLanguage = .auto) throws -> VerseRef {
        try ReferenceParser.standard.parseVerse(text, language: language)
    }

    /// Parses a single verse into an explicit success or failure value.
    public static func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<VerseRef> {
        ReferenceParser.standard.parseVerseDetailed(text, language: language)
    }
}

/// A range of verses from ``start`` to ``end``, both included.
///
/// ```swift
/// let range = try VerseRangeRef.parse("John 3:16-18")
/// range.start.verse // 16
/// range.end.verse   // 18
/// ```
public struct VerseRangeRef: Hashable, Sendable, CustomStringConvertible {
    /// The first verse.
    public let start: VerseRef
    /// The last verse, which comes after ``start``.
    public let end: VerseRef

    /// Creates a range.
    ///
    /// - Throws: ``ReferenceFormatError`` when `end` does not come after `start`.
    public init(start: VerseRef, end: VerseRef) throws {
        guard start < end else {
            throw ReferenceFormatError("end must come after start")
        }
        self.start = start
        self.end = end
    }

    init(unchecked start: VerseRef, _ end: VerseRef) {
        self.start = start
        self.end = end
    }

    /// A human-readable English form, such as `John 3:16-18`.
    public var displayString: String {
        let head = start.displayString
        if start.book != end.book {
            return "\(head)-\(end.displayString)"
        }
        return start.chapter == end.chapter ? "\(head)-\(end.label)" : "\(head)-\(end.chapter):\(end.label)"
    }

    /// The OSIS identifier, which repeats both full endpoints, such as
    /// `2Cor.6.14-2Cor.7.1`.
    public var osisIdentifier: String { "\(start.osisIdentifier)-\(end.osisIdentifier)" }

    /// The USFM reference, such as `JHN 3:16-17` or `JHN 3:16-4:1`.
    ///
    /// For a range spanning books this package writes `JHN-ACT 21:25-1:2`.
    /// USFM defines the `BOOK-BOOK` prefix for book ranges but no
    /// coordinate-pair form for a cross-book verse range, so the two
    /// coordinate groups are a documented, reversible extension.
    public var usfmIdentifier: String {
        if start.book != end.book {
            return "\(start.book.usfmIdentifier)-\(end.book.usfmIdentifier) "
                + "\(start.chapter):\(start.label)-\(end.chapter):\(end.label)"
        }
        let head = start.usfmIdentifier
        return start.chapter == end.chapter ? "\(head)-\(end.label)" : "\(head)-\(end.chapter):\(end.label)"
    }

    /// Returns ``displayString``.
    public var description: String { displayString }

    /// Returns this range with another first verse.
    public func with(start: VerseRef) throws -> VerseRangeRef {
        try VerseRangeRef(start: start, end: end)
    }

    /// Returns this range with another last verse.
    public func with(end: VerseRef) throws -> VerseRangeRef {
        try VerseRangeRef(start: start, end: end)
    }

    /// Parses a verse range such as `John 3:16-18`.
    ///
    /// - Throws: ``ReferenceParseError``, also when the text is a single verse.
    public static func parse(_ text: String, language: BibleLanguage = .auto) throws -> VerseRangeRef {
        try ReferenceParser.standard.parseRange(text, language: language)
    }

    /// Parses a verse range into an explicit success or failure value.
    public static func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<VerseRangeRef> {
        ReferenceParser.standard.parseRangeDetailed(text, language: language)
    }
}

/// A single verse or a verse range.
///
/// ```swift
/// let reference = try Reference.parse("John 3:16-17")
/// if case .range(let range) = reference {
///     print(range.end.verse) // 17
/// }
/// ```
public enum Reference: Hashable, Sendable, CustomStringConvertible {
    /// A single verse.
    case verse(VerseRef)
    /// A range of verses.
    case range(VerseRangeRef)

    /// Largest chapter number accepted; a broad sanity limit, not an edition's count.
    public static let maxChapterNumber = 999

    /// Largest verse number accepted; see ``maxChapterNumber``.
    public static let maxVerseNumber = 999

    /// A human-readable English form of this reference.
    public var displayString: String {
        switch self {
        case .verse(let verse): return verse.displayString
        case .range(let range): return range.displayString
        }
    }

    /// The OSIS identifier, such as `John.3.16`, `John.1.5!a` or
    /// `2Cor.6.14-2Cor.7.1`. Ranges repeat both full endpoints.
    public var osisIdentifier: String {
        switch self {
        case .verse(let verse): return verse.osisIdentifier
        case .range(let range): return range.osisIdentifier
        }
    }

    /// The USFM reference, such as `JHN 3:16`, `JHN 3:16-17` or
    /// `JHN-ACT 21:25-1:2`; see ``VerseRangeRef/usfmIdentifier``.
    public var usfmIdentifier: String {
        switch self {
        case .verse(let verse): return verse.usfmIdentifier
        case .range(let range): return range.usfmIdentifier
        }
    }

    /// The verse itself, or the first verse of a range.
    public var start: VerseRef {
        switch self {
        case .verse(let verse): return verse
        case .range(let range): return range.start
        }
    }

    /// The verse itself, or the last verse of a range.
    public var end: VerseRef {
        switch self {
        case .verse(let verse): return verse
        case .range(let range): return range.end
        }
    }

    /// Returns ``displayString``.
    public var description: String { displayString }

    /// Parses a verse or a range, deciding which from the text.
    ///
    /// - Parameters:
    ///   - text: Text such as `John 3:16` or `Jn 3:16-18`.
    ///   - language: The language of the book names; ``BibleLanguage/auto`` detects it.
    /// - Throws: ``ReferenceParseError`` when parsing fails.
    public static func parse(_ text: String, language: BibleLanguage = .auto) throws -> Reference {
        try ReferenceParser.standard.parse(text, language: language)
    }

    /// Parses a verse or range into an explicit success or failure value.
    public static func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<Reference> {
        ReferenceParser.standard.parseDetailed(text, language: language)
    }

    /// Parses a verse or full-endpoint range OSIS identifier.
    ///
    /// Supported shapes are `John.3.16` and `2Cor.6.14-2Cor.7.1`. A verse may
    /// have a single lowercase subdivision after `!`, as in `John.1.5!a`. The
    /// syntax and book identifiers are case-sensitive, and surrounding
    /// whitespace is not accepted.
    ///
    /// - Throws: ``ReferenceFormatError`` when the input is malformed, names
    ///   an unknown book, has invalid coordinates, or is a non-ascending range.
    public init(osisIdentifier: String) throws {
        self = try MachineIdentifiers.fromOsis(osisIdentifier)
    }

    /// Parses a USFM verse or range reference.
    ///
    /// Supported standard shapes are `JHN 3:16`, `JHN 3:16-17` and
    /// `JHN 3:16-4:1`, plus this package's reversible cross-book extension
    /// `JHN-ACT 21:25-1:2`. A verse may have a single lowercase subdivision,
    /// as in `JHN 1:5a`. Syntax and book identifiers are case-sensitive.
    ///
    /// - Throws: ``ReferenceFormatError`` when the input is malformed, names
    ///   an unknown book, has invalid coordinates, or is a non-ascending range.
    public init(usfmIdentifier: String) throws {
        self = try MachineIdentifiers.fromUsfm(usfmIdentifier)
    }
}
