/// The verse label of one text entry in a Bible translation.
///
/// A source may store combined verses under a label such as `3-4`, or divide
/// a verse into entries such as `5a` and `5b`. This model preserves that exact
/// ``source`` while exposing normalized verse numbers and subdivision letters.
/// It describes one source entry; an ordinary ``VerseRangeRef`` describes only
/// the range and does not imply that its verses share a text entry.
///
/// Labels contain a verse number, optionally followed by one letter `a`-`z`,
/// and an optional ascending endpoint in the same chapter. Uppercase letters
/// and the Unicode syntax accepted by ``ReferenceInputNormalizer/normalize(_:)``
/// are accepted.
///
/// Labels are equal when their exact ``source`` spelling is equal, as the
/// shared specification requires, so `5a`, `5A` and ` 5a` are three different
/// labels. Compare ``displayString`` to ask whether two labels name the same
/// verses.
///
/// ```swift
/// let label = try VerseLabel.parse("3–4")
/// label.source                       // "3–4"
/// label.displayString                // "3-4"
/// try label.reference(in: .john, chapter: 1) // John 1:3-4
/// ```
public struct VerseLabel: Hashable, Sendable, CustomStringConvertible {
    /// The exact source label, including whitespace, case, digits, and dashes.
    public let source: String
    /// The verse number at the start of this entry, starting at 1.
    public let startVerse: Int
    /// The lowercase starting subdivision letter, or `nil` for a whole verse.
    public let startSubdivision: Character?
    /// The ending verse number for a combined entry, or `nil` for one verse.
    public let endVerse: Int?
    /// The lowercase ending subdivision letter, or `nil` for a whole verse.
    public let endSubdivision: Character?

    private let sourceUnits: Units

    private init(_ source: Units, _ start: ParseSupport.VerseToken, _ end: ParseSupport.VerseToken?) {
        sourceUnits = source
        self.source = String(units: source)
        startVerse = start.verse
        startSubdivision = start.subdivision
        endVerse = end?.verse
        endSubdivision = end?.subdivision
    }

    /// Whether this source entry combines a range of verses or subdivisions.
    public var isCombined: Bool { endVerse != nil }

    /// The label with ASCII numbers, lowercase subdivisions, and a hyphen.
    public var displayString: String {
        let start = "\(startVerse)" + (startSubdivision.map { String($0) } ?? "")
        guard let endVerse else { return start }
        return "\(start)-\(endVerse)" + (endSubdivision.map { String($0) } ?? "")
    }

    /// Returns ``displayString``.
    public var description: String { displayString }

    /// Creates the location covered by this entry in a book and chapter: a
    /// range for a combined label and a verse otherwise.
    ///
    /// The reference uses normalized spelling; keep this label alongside the
    /// text entry to preserve its original source spelling.
    ///
    /// - Throws: ``ReferenceFormatError`` when the chapter is out of range.
    public func reference(in book: BibleBook, chapter: Int) throws -> Reference {
        let start = try VerseRef(book: book, chapter: chapter, verse: startVerse, subdivision: startSubdivision)
        guard let endVerse else { return .verse(start) }
        let end = VerseRef(unchecked: book, chapter, endVerse, endSubdivision)
        return .range(VerseRangeRef(unchecked: start, end))
    }

    /// Whether `other` has the same exact ``source`` spelling.
    public static func == (left: VerseLabel, right: VerseLabel) -> Bool {
        left.sourceUnits == right.sourceUnits
    }

    /// Hashes the exact source spelling.
    public func hash(into hasher: inout Hasher) {
        hasher.combine(sourceUnits)
    }

    private static let labelPattern = Pattern(
        groups: 2,
        .group(1, ReferenceParser.verseToken),
        .optional(
            .sequence([
                ReferenceParser.spaces, .literal("-"), ReferenceParser.spaces, .group(2, ReferenceParser.verseToken),
            ])
        )
    )

    /// Parses one source label, retaining its exact original spelling.
    ///
    /// - Throws: ``ReferenceParseError`` when the syntax, a number, or the
    ///   range order is invalid.
    public static func parse(_ label: String) throws -> VerseLabel {
        try parseDetailed(label).get()
    }

    /// Parses a label into an explicit success or failure value.
    public static func parseDetailed(_ label: String) -> ParseResult<VerseLabel> {
        ParseResult { try core(label.units) }
    }

    private static func core(_ label: Units) throws -> (VerseLabel, ReferenceParseMetadata) {
        let normalized = Text.collapseWhitespace(Text.trim(ReferenceInputNormalizer.normalizeForParsing(label)))
        if normalized.isEmpty {
            throw ParseFailure(.emptyReference, "verse label is empty")
        }
        guard let match = labelPattern.matches(normalized) else {
            throw ParseFailure(.patternMismatch, "expected a verse label such as 3-4, 5a, or 5a-5b")
        }
        let start = try ParseSupport.verseToken(match.group(1)!, "verse")
        var end: ParseSupport.VerseToken?
        if let endToken = match.group(2) {
            let token = try ParseSupport.verseToken(endToken, "end verse")
            if start >= token {
                throw ParseFailure(.sameBookRangeNotAscending, "verse label end must come after its start")
            }
            end = token
        }
        return (VerseLabel(label, start, end), ReferenceParseMetadata(normalizedInput: String(units: normalized)))
    }
}
