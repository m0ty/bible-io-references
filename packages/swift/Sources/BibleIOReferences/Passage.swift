/// A passage covering one chapter or an inclusive range of chapters.
public struct ChapterPassage: Hashable, Sendable {
    /// The book.
    public let book: BibleBook
    /// The first chapter.
    public let startChapter: Int
    /// The last chapter, inclusive, or `nil` for a single chapter.
    public let endChapter: Int?

    /// Creates a chapter passage.
    ///
    /// - Throws: ``ReferenceFormatError`` when a chapter is out of range, or
    ///   `endChapter` does not come after `startChapter`.
    public init(book: BibleBook, startChapter: Int, endChapter: Int? = nil) throws {
        let limit = Reference.maxChapterNumber
        guard (1...limit).contains(startChapter) else {
            throw ReferenceFormatError("startChapter must be between 1 and \(limit): \(startChapter)")
        }
        if let endChapter {
            guard (1...limit).contains(endChapter) else {
                throw ReferenceFormatError("endChapter must be between 1 and \(limit): \(endChapter)")
            }
            guard endChapter > startChapter else {
                throw ReferenceFormatError("endChapter must come after startChapter")
            }
        }
        self.init(unchecked: book, startChapter, endChapter)
    }

    init(unchecked book: BibleBook, _ startChapter: Int, _ endChapter: Int?) {
        self.book = book
        self.startChapter = startChapter
        self.endChapter = endChapter
    }
}

/// One or more verse references belonging to one passage expression.
public struct VersePassage: Hashable, Sendable {
    /// The verses and ranges, in source order; never empty.
    public let selections: [Reference]

    /// Creates a verse passage.
    ///
    /// - Throws: ``ReferenceFormatError`` when no selection is given.
    public init(selections: [Reference]) throws {
        guard !selections.isEmpty else {
            throw ReferenceFormatError("selections must contain at least one reference")
        }
        self.selections = selections
    }

    /// Creates a verse passage of one verse or range.
    public init(_ selection: Reference) {
        selections = [selection]
    }

    init(unchecked selections: [Reference]) {
        self.selections = selections
    }
}

/// A source-ordered sequence of passage expressions.
public struct PassageSequence: Hashable, Sendable {
    /// The passages, in source order; never empty.
    public let passages: [Passage]

    /// Creates a sequence.
    ///
    /// - Throws: ``ReferenceFormatError`` when no passage is given.
    public init(passages: [Passage]) throws {
        guard !passages.isEmpty else {
            throw ReferenceFormatError("passages must contain at least one passage")
        }
        self.passages = passages
    }

    init(unchecked passages: [Passage]) {
        self.passages = passages
    }
}

/// A complete passage expression: a whole book, one or more chapters, a
/// selection of verses, or a sequence of those.
///
/// ```swift
/// let passage = try Passage.parse("John 3:16,18-20; Acts 2")
/// if case .sequence(let sequence) = passage {
///     print(sequence.passages.count) // 2
/// }
/// ```
public enum Passage: Hashable, Sendable, CustomStringConvertible {
    /// An entire book, such as `John`.
    case book(BibleBook)
    /// One chapter or a range of chapters, such as `John 3` or `John 3-4`.
    case chapter(ChapterPassage)
    /// Verses and verse ranges, such as `John 3:16,18-20`.
    case verses(VersePassage)
    /// Several passages separated by semicolons, such as `John 3; Acts 2`.
    case sequence(PassageSequence)

    /// A compact, canonical English form of this passage.
    public var displayString: String {
        switch self {
        case .book(let book):
            return book.fullName
        case .chapter(let chapter):
            let start = "\(chapter.book.fullName) \(chapter.startChapter)"
            return chapter.endChapter.map { "\(start)-\($0)" } ?? start
        case .verses(let verses):
            let first = verses.selections[0]
            let anchor = first.start
            var output = first.displayString
            for selection in verses.selections.dropFirst() {
                output += "," + Self.compactSelection(selection, anchor)
            }
            return output
        case .sequence(let sequence):
            return sequence.passages.map(\.displayString).joined(separator: "; ")
        }
    }

    /// The OSIS form, such as `John`, `John.3`, `John.3-John.4` or the
    /// space-separated identifiers of every verse selection.
    public var osisIdentifier: String {
        switch self {
        case .book(let book):
            return book.osisIdentifier
        case .chapter(let chapter):
            let start = "\(chapter.book.osisIdentifier).\(chapter.startChapter)"
            return chapter.endChapter.map { "\(start)-\(chapter.book.osisIdentifier).\($0)" } ?? start
        case .verses(let verses):
            return verses.selections.map(\.osisIdentifier).joined(separator: " ")
        case .sequence(let sequence):
            return sequence.passages.map(\.osisIdentifier).joined(separator: " ")
        }
    }

    /// The USFM form, such as `JHN`, `JHN 3-4` or `JHN 3:16,18-20`.
    /// Selections in the first selection's book and chapter use compact
    /// comma notation; others are written in full. Sequences are separated
    /// by `; `.
    public var usfmIdentifier: String {
        switch self {
        case .book(let book):
            return book.usfmIdentifier
        case .chapter(let chapter):
            let start = "\(chapter.book.usfmIdentifier) \(chapter.startChapter)"
            return chapter.endChapter.map { "\(start)-\($0)" } ?? start
        case .verses(let verses):
            let first = verses.selections[0]
            let anchor = first.start
            var output = first.usfmIdentifier
            for selection in verses.selections.dropFirst() {
                output += "," + Self.compactUsfmSelection(selection, anchor)
            }
            return output
        case .sequence(let sequence):
            return sequence.passages.map(\.usfmIdentifier).joined(separator: "; ")
        }
    }

    /// Returns ``displayString``.
    public var description: String { displayString }

    /// Parses a passage expression.
    ///
    /// - Parameters:
    ///   - text: Text such as `John 3` or `John 3:16,18-20; Acts 2`.
    ///   - language: The language of the book names; ``BibleLanguage/auto`` detects it.
    /// - Throws: ``ReferenceParseError`` when parsing fails.
    public static func parse(_ text: String, language: BibleLanguage = .auto) throws -> Passage {
        try PassageParser.standard.parse(text, language: language)
    }

    /// Parses a passage into an explicit success or failure value.
    public static func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<Passage> {
        PassageParser.standard.parseDetailed(text, language: language)
    }

    private static func compactSelection(_ reference: Reference, _ anchor: VerseRef) -> String {
        let start = reference.start
        if start.book != anchor.book {
            return reference.displayString
        }
        let prefix = start.chapter == anchor.chapter ? start.label : "\(start.chapter):\(start.label)"
        guard case .range(let range) = reference else {
            return prefix
        }
        let end = range.end
        if end.book != start.book {
            return "\(prefix)-\(end.displayString)"
        }
        return end.chapter == start.chapter ? "\(prefix)-\(end.label)" : "\(prefix)-\(end.chapter):\(end.label)"
    }

    private static func compactUsfmSelection(_ selection: Reference, _ anchor: VerseRef) -> String {
        switch selection {
        case .verse(let verse) where verse.book == anchor.book && verse.chapter == anchor.chapter:
            return verse.label
        case .range(let range)
        where range.start.book == anchor.book && range.end.book == anchor.book
            && range.start.chapter == anchor.chapter && range.end.chapter == anchor.chapter:
            return "\(range.start.label)-\(range.end.label)"
        default:
            return selection.usfmIdentifier
        }
    }
}
