/// A reusable parser for whole books, chapters, verse lists and
/// semicolon-separated sequences of those.
///
/// A parser is immutable and safe to share between threads.
///
/// ```swift
/// try PassageParser().parse("John 3:16,18-20; Acts 2").displayString
/// // "John 3:16,18-20; Acts 2"
/// ```
public struct PassageParser: Sendable {
    /// The parser used for localized and caller-supplied book aliases.
    public let referenceParser: ReferenceParser
    private let singleChapterSet: Set<BibleBook>

    /// The books whose bare numbers are verses unless configured otherwise:
    /// Obadiah, Philemon, 2 John, 3 John and Jude.
    public static let defaultSingleChapterBooks: [BibleBook] = [.obadiah, .philemon, .secondJohn, .thirdJohn, .jude]

    /// The shared parser used by the static parsing entry points.
    public static let standard = PassageParser()

    /// Creates a passage parser.
    ///
    /// - Parameters:
    ///   - referenceParser: The parser for book aliases. Defaults to ``ReferenceParser/standard``.
    ///   - singleChapterBooks: Books in which a lone number is a verse of
    ///     chapter 1. Defaults to ``defaultSingleChapterBooks``.
    public init(
        referenceParser: ReferenceParser = .standard,
        singleChapterBooks: some Sequence<BibleBook> = PassageParser.defaultSingleChapterBooks
    ) {
        self.referenceParser = referenceParser
        singleChapterSet = Set(singleChapterBooks)
    }

    /// Books for which a bare number is interpreted as a verse in chapter
    /// one, in canonical order.
    public var singleChapterBooks: [BibleBook] { singleChapterSet.sorted() }

    /// Parses a passage expression.
    ///
    /// - Throws: ``ReferenceParseError`` when parsing fails.
    public func parse(_ text: String, language: BibleLanguage = .auto) throws -> Passage {
        try parseDetailed(text, language: language).get()
    }

    /// Parses a passage expression without throwing and keeps the failure or metadata.
    public func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<Passage> {
        ParseResult { try core(text.units, language) }
    }

    func core(_ text: Units, _ language: BibleLanguage) throws -> (Passage, ReferenceParseMetadata) {
        let normalized = ReferenceInputNormalizer.normalizeForParsing(text)
        try ParseSupport.checkNotEmpty(normalized)
        try referenceParser.validateLanguage(language)
        let segments = Self.split(normalized, 0x3b).map(Text.trim)
        if segments.contains(where: \.isEmpty) {
            throw Self.mismatch("passage sequence contains an empty expression")
        }
        var passages = [Passage]()
        var matches = [ReferenceBookTokenMatch]()
        for segment in segments {
            passages.append(try parseSegment(segment, language, &matches))
        }
        return (
            passages.count == 1 ? passages[0] : .sequence(PassageSequence(unchecked: passages)),
            ReferenceParser.metadata(normalized, matches)
        )
    }

    private func parseSegment(
        _ input: Units, _ language: BibleLanguage, _ matches: inout [ReferenceBookTokenMatch]
    ) throws -> Passage {
        let parser = referenceParser
        do {
            let wholeBook = try parser.resolveBookToken(input, language)
            matches.append(wholeBook)
            return .book(wholeBook.selected.book)
        } catch let failure as ParseFailure where failure.code == .unknownBook {
            // Not a whole book; read the coordinates below.
        }
        let split = try splitBookAndBody(input, language)
        let match = split.match
        let body = split.body
        let book = match.selected.book
        let isSingleChapterBook = singleChapterSet.contains(book)
        let maximum = isSingleChapterBook ? Reference.maxVerseNumber : Reference.maxChapterNumber
        let component = isSingleChapterBook ? "verse" : "chapter"

        if let chapter = Self.chapterPattern.matches(body) {
            let number = try ParseSupport.number(chapter.group(1)!, component, maximum)
            matches.append(match)
            return isSingleChapterBook
                ? .verses(VersePassage(.verse(VerseRef(unchecked: book, 1, number, nil))))
                : .chapter(ChapterPassage(unchecked: book, number, nil))
        }

        if let chapterRange = Self.chapterRangePattern.matches(body) {
            let start = try ParseSupport.number(chapterRange.group(1)!, "start \(component)", maximum)
            let end = try ParseSupport.number(chapterRange.group(2)!, "end \(component)", maximum)
            if end <= start {
                throw ParseFailure(.sameBookRangeNotAscending, "end \(component) must come after start \(component)")
            }
            matches.append(match)
            if isSingleChapterBook {
                let range = VerseRangeRef(
                    unchecked: VerseRef(unchecked: book, 1, start, nil), VerseRef(unchecked: book, 1, end, nil))
                return .verses(VersePassage(.range(range)))
            }
            return .chapter(ChapterPassage(unchecked: book, start, end))
        }

        if isSingleChapterBook && Self.bareVersePattern.matches(body) != nil {
            let selection = try Self.parseVerseSelection(body, book, 1)
            matches.append(match)
            return .verses(VersePassage(selection))
        }

        if body.contains(0x2c) {
            let value = try Self.parseVerseList(book, body)
            matches.append(match)
            return value
        }

        let (value, metadata) = try parser.referenceCore(split.bookToken + [Text.space] + body, language)
        matches.append(contentsOf: metadata.bookMatches)
        return .verses(VersePassage(value))
    }

    private struct Split {
        let bookToken: Units
        let body: Units
        let match: ReferenceBookTokenMatch
    }

    private func splitBookAndBody(_ input: Units, _ language: BibleLanguage) throws -> Split {
        let parser = referenceParser
        var lastUnknownBook: ParseFailure?

        // A book token ends before a whole number: splitting `Ps 23` into
        // `Ps 2` and `3` would read a chapter digit as part of the book name.
        var digitStarts = [Int]()
        if input.count > 1 {
            for index in 1..<input.count where Text.isAsciiDigit(input[index]) && !Text.isAsciiDigit(input[index - 1]) {
                digitStarts.append(index)
            }
        }

        // A book token never contains reference-list punctuation, so a split to
        // the right of the first colon or comma cannot succeed. Only the leftmost
        // split that is ruled out is still resolved, and only to report the same
        // error as before.
        let firstDelimiter = input.firstIndex { $0 == 0x3a || $0 == 0x2c }
        // Nor is it longer than every known alias, which keeps long runs of
        // numbers from resolving one ever-longer prefix per number.
        let longestToken = parser.longestTokenLength
        var leftmostRuledOut = -1
        var viable = digitStarts.count
        var significant = 0
        var scanned = 0
        for (index, position) in digitStarts.enumerated() {
            significant += BookIndex.significantLength(input, scanned, position)
            scanned = position
            if (firstDelimiter.map { position > $0 } ?? false) || significant > longestToken {
                viable = index
                leftmostRuledOut = position
                break
            }
        }

        // Returns the split, nil when it merely does not apply, or throws a fatal error.
        func trySplit(_ position: Int) throws -> Split? {
            let token = Text.trim(Array(input[0..<position]))
            let rest = Text.trim(Array(input[position...]))
            if token.isEmpty || rest.isEmpty || !Text.isAsciiDigit(rest[0]) {
                return nil
            }
            do {
                return Split(bookToken: token, body: rest, match: try parser.resolveBookToken(token, language))
            } catch let failure as ParseFailure where failure.code == .unknownBook {
                lastUnknownBook = failure
                return nil
            }
        }

        for index in stride(from: viable - 1, through: 0, by: -1) {
            if let split = try trySplit(digitStarts[index]) {
                return split
            }
        }
        if lastUnknownBook == nil && leftmostRuledOut >= 0, let split = try trySplit(leftmostRuledOut) {
            return split
        }
        if lastUnknownBook == nil && !input.isEmpty && Text.isAsciiDigit(input[0]) {
            // Input that opens with a number has no book token at all. Keep
            // reporting its first digit as the unknown book.
            if let split = try trySplit(1) {
                return split
            }
        }
        throw lastUnknownBook ?? Self.mismatch("passage \"\(String(units: input))\" does not match expected format")
    }

    // MARK: - Grammar

    private static let spaces = ReferenceParser.spaces
    private static let verseToken = ReferenceParser.verseToken

    private static let chapterPattern = Pattern(groups: 1, .group(1, .plus(.digit)))

    private static let chapterRangePattern = Pattern(
        groups: 2,
        .group(1, .plus(.digit)), spaces, .one(.dash), spaces, .group(2, .plus(.digit))
    )

    private static let verseListPattern = Pattern(
        groups: 2,
        .group(1, .plus(.digit)), spaces, .one(.colonOrPeriod), spaces, .group(2, .plus(.any))
    )

    // (?:([0-9]+)S*[:.]S*)?(VERSE)(?:S*DASH S*(?:([0-9]+)S*[:.]S*)?(VERSE))?
    private static let verseSelectionPattern = Pattern(
        groups: 4,
        .optional(.sequence([.group(1, .plus(.digit)), spaces, .one(.colonOrPeriod), spaces])),
        .group(2, verseToken),
        .optional(
            .sequence([
                spaces, .one(.dash), spaces,
                .optional(.sequence([.group(3, .plus(.digit)), spaces, .one(.colonOrPeriod), spaces])),
                .group(4, verseToken),
            ]))
    )

    private static let bareVersePattern = Pattern(
        groups: 0,
        verseToken, .optional(.sequence([spaces, .one(.dash), spaces, verseToken]))
    )

    private static func mismatch(_ details: String) -> ParseFailure {
        ParseFailure(.patternMismatch, details)
    }

    /// Splits on every separator, keeping empty parts.
    private static func split(_ value: Units, _ separator: UInt16) -> [Units] {
        value.split(separator: separator, omittingEmptySubsequences: false).map(Array.init)
    }

    private static func parseVerseList(_ book: BibleBook, _ body: Units) throws -> Passage {
        guard let bodyMatch = verseListPattern.matches(body) else {
            throw mismatch("verse list \"\(String(units: body))\" does not match expected format")
        }
        let chapter = try ParseSupport.number(bodyMatch.group(1)!, "chapter", Reference.maxChapterNumber)
        let tokens = split(bodyMatch.group(2)!, 0x2c).map(Text.trim)
        if tokens.contains(where: \.isEmpty) {
            throw mismatch("verse list contains an empty selection")
        }
        return .verses(VersePassage(unchecked: try tokens.map { try parseVerseSelection($0, book, chapter) }))
    }

    private static func parseVerseSelection(_ input: Units, _ book: BibleBook, _ defaultChapter: Int) throws
        -> Reference
    {
        guard let match = verseSelectionPattern.matches(input) else {
            throw mismatch("verse selection \"\(String(units: input))\" does not match expected format")
        }
        var startChapter = defaultChapter
        if let chapter = match.group(1) {
            startChapter = try ParseSupport.number(chapter, "start chapter", Reference.maxChapterNumber)
        }
        let startVerse = try ParseSupport.verseToken(match.group(2)!, "start verse")
        let start = VerseRef(unchecked: book, startChapter, startVerse.verse, startVerse.subdivision)
        guard let endToken = match.group(4) else {
            return .verse(start)
        }
        var endChapter = startChapter
        if let chapter = match.group(3) {
            endChapter = try ParseSupport.number(chapter, "end chapter", Reference.maxChapterNumber)
        }
        let endVerse = try ParseSupport.verseToken(endToken, "end verse")
        let end = VerseRef(unchecked: book, endChapter, endVerse.verse, endVerse.subdivision)
        if start >= end {
            throw ParseFailure(.sameBookRangeNotAscending, "end reference must come after start reference")
        }
        return .range(VerseRangeRef(unchecked: start, end))
    }
}
