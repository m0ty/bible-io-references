/// A successfully parsed passage and its exact location in a source string.
public struct PassageMatch: Hashable, Sendable, CustomStringConvertible {
    /// The parsed passage.
    public let passage: Passage
    /// The UTF-16 offsets of the match in the source string.
    public let utf16Range: Range<Int>
    /// The location of the match in the source string. A match can begin or
    /// end inside a grapheme cluster (after a combining mark that the
    /// normalizer removes, for example), so slice the source's
    /// `unicodeScalars` with it rather than the string itself.
    public let range: Range<String.Index>
    /// The exact source text of the match.
    public let sourceText: String
    /// Metadata produced by the passage parser.
    public let metadata: ReferenceParseMetadata

    /// Creates a match. ``ReferenceExtractor`` builds these; tests may too.
    ///
    /// - Precondition: `utf16Range` lies within `source` on character boundaries.
    public init(passage: Passage, utf16Range: Range<Int>, in source: String, metadata: ReferenceParseMetadata) {
        let utf16 = source.utf16
        let start = utf16.index(utf16.startIndex, offsetBy: utf16Range.lowerBound)
        let end = utf16.index(start, offsetBy: utf16Range.count)
        self.passage = passage
        self.utf16Range = utf16Range
        range = start..<end
        // Slice by scalars: a match may begin or end inside a grapheme cluster,
        // and String's own subscript would round to a cluster boundary.
        sourceText = String(String.UnicodeScalarView(source.unicodeScalars[start..<end]))
        self.metadata = metadata
    }

    /// The source text with its UTF-16 offsets.
    public var description: String { "\(sourceText) [\(utf16Range.lowerBound), \(utf16Range.upperBound))" }
}

/// Finds parseable Bible passages embedded in arbitrary prose.
///
/// Extraction is parser-driven rather than tied to one language's book-name
/// pattern. Matches are returned from left to right, never overlap, and
/// prefer the longest parse that begins at a given source offset.
///
/// An extractor is immutable and safe to share between threads.
///
/// ```swift
/// let matches = ReferenceExtractor().extract(from: "Study John 3:16 and Acts 2:1-4 today.")
/// // matches[0].sourceText == "John 3:16", matches[1].sourceText == "Acts 2:1-4"
/// ```
public struct ReferenceExtractor: Sendable {
    /// The largest accepted look-behind or look-ahead bound.
    public static let maxLookAround = 4096

    /// Parser used to validate every candidate span.
    public let parser: PassageParser
    /// Whether whole-book passages without chapter or verse syntax are included.
    public let includeBareBooks: Bool
    /// Maximum number of UTF-16 code units searched before a numeric anchor.
    public let maxLookBehind: Int
    /// Maximum number of UTF-16 code units searched after a numeric anchor.
    public let maxLookAhead: Int

    /// Creates an extractor.
    ///
    /// - Precondition: `maxLookBehind` and `maxLookAhead` are between 1 and ``maxLookAround``.
    public init(
        parser: PassageParser = .standard, includeBareBooks: Bool = false, maxLookBehind: Int = 96,
        maxLookAhead: Int = 256
    ) {
        precondition((1...Self.maxLookAround).contains(maxLookBehind), "maxLookBehind must be between 1 and 4096")
        precondition((1...Self.maxLookAround).contains(maxLookAhead), "maxLookAhead must be between 1 and 4096")
        self.parser = parser
        self.includeBareBooks = includeBareBooks
        self.maxLookBehind = maxLookBehind
        self.maxLookAhead = maxLookAhead
    }

    /// Finds deterministic, non-overlapping passages in `source`.
    ///
    /// - Parameter language: The language of the book names; ``BibleLanguage/auto`` detects it.
    public func extract(from source: String, language: BibleLanguage = .auto) -> [PassageMatch] {
        let units = source.units
        if units.isEmpty {
            return []
        }
        let normalization = ReferenceInputNormalizer.detailed(units)
        // Line breaks and tabs act as plain spaces, as they do in the parsers.
        let searchText = ReferenceInputNormalizer.lineWhitespaceToSpace(normalization.normalized)
        var candidates = [Int: Candidate]()
        let search = Search(parser: parser, language: language)
        let anchors = Self.numericAnchors(searchText)
        let candidateStarts = numericCandidateStarts(searchText, anchors, search)

        var index = 0
        while index < anchors.count {
            let anchorStart = anchors[index]
            let anchorEnd = anchors[index + 1]
            searchWindow(
                searchText, normalization, max(anchorStart - maxLookBehind, 0), anchorStart, anchorEnd,
                min(anchorEnd + maxLookAhead, searchText.count), search, candidateStarts, &candidates
            )
            index += 2
        }

        if includeBareBooks {
            var starts = candidateStarts
            bareCandidateStarts(searchText, search, &starts)
            searchBarePassages(searchText, normalization, search, starts, &candidates)
        }

        let ordered = candidates.values.sorted {
            $0.start != $1.start ? $0.start < $1.start : $0.end > $1.end
        }
        var selected = [PassageMatch]()
        var consumedThrough = 0
        for candidate in ordered where candidate.start >= consumedThrough {
            selected.append(
                PassageMatch(
                    passage: candidate.passage, utf16Range: candidate.start..<candidate.end, in: source,
                    metadata: candidate.metadata))
            consumedThrough = candidate.end
        }
        return selected
    }

    /// Replaces matches in one pass without scanning replacement text again.
    ///
    /// - Parameters:
    ///   - source: The text to search.
    ///   - language: The language of the book names; ``BibleLanguage/auto`` detects it.
    ///   - replacement: Returns the text that replaces a match.
    public func replaceMatches(
        in source: String, language: BibleLanguage = .auto, with replacement: (PassageMatch) throws -> String
    ) rethrows -> String {
        let matches = extract(from: source, language: language)
        if matches.isEmpty {
            return source
        }
        // Copy by scalars, so that a match inside a grapheme cluster is cut exactly.
        let scalars = source.unicodeScalars
        var output = String.UnicodeScalarView()
        var copiedThrough = scalars.startIndex
        for match in matches {
            output.append(contentsOf: scalars[copiedThrough..<match.range.lowerBound])
            output.append(contentsOf: try replacement(match).unicodeScalars)
            copiedThrough = match.range.upperBound
        }
        output.append(contentsOf: scalars[copiedThrough...])
        return String(output)
    }

    /// Replaces matches with Markdown links.
    ///
    /// ```swift
    /// extractor.linkifyMarkdown("See John 3:16.") { "https://example.org/\($0.passage.osisIdentifier)" }
    /// // "See [John 3:16](https://example.org/John.3.16)."
    /// ```
    ///
    /// - Parameters:
    ///   - source: The text to search.
    ///   - language: The language of the book names; ``BibleLanguage/auto`` detects it.
    ///   - label: Returns the link text for a match. Defaults to the matched source text.
    ///   - destination: Returns the link destination for a match.
    public func linkifyMarkdown(
        _ source: String, language: BibleLanguage = .auto, label: ((PassageMatch) throws -> String)? = nil,
        destination: (PassageMatch) throws -> String
    ) rethrows -> String {
        try replaceMatches(in: source, language: language) { match in
            let text = try label?(match) ?? match.sourceText
            var escaped = ""
            for character in text.unicodeScalars {
                if character == "\\" || character == "[" || character == "]" {
                    escaped.unicodeScalars.append("\\")
                }
                escaped.unicodeScalars.append(character)
            }
            var link = ""
            for character in try destination(match).unicodeScalars {
                switch character {
                case "(": link += "%28"
                case ")": link += "%29"
                default: link.unicodeScalars.append(character)
                }
            }
            return "[\(escaped)](\(link))"
        }
    }

    // MARK: - Search

    private struct Candidate {
        let passage: Passage
        let start: Int
        let end: Int
        let metadata: ReferenceParseMetadata
    }

    /// Parse results shared by every candidate span of one `extract` call.
    /// Overlapping search windows ask the parser about the same text many times.
    private final class Search {
        let parser: PassageParser
        let language: BibleLanguage
        private var results = [UnitKey: (Passage, ReferenceParseMetadata)?]()
        private var books = [UnitKey: Bool]()

        init(parser: PassageParser, language: BibleLanguage) {
            self.parser = parser
            self.language = language
        }

        func parse(_ candidate: Units) -> (Passage, ReferenceParseMetadata)? {
            if let cached = results[candidate] {
                return cached
            }
            let result = try? parser.core(candidate, language)
            results[candidate] = .some(result)
            return result
        }

        /// Whether `candidate` is exactly one book name or abbreviation.
        func isBook(_ candidate: Units) -> Bool {
            if let cached = books[candidate] {
                return cached
            }
            let result = parser.referenceParser.isBook(candidate, language)
            books[candidate] = result
            return result
        }
    }

    /// Returns, by offset, the starts whose leading text can name a Bible book.
    ///
    /// Every numeric passage accepted by the passage parser begins with a
    /// book token followed by a number. Checking that once per source offset
    /// keeps ordinary prose and bare numbers away from the full passage
    /// grammar. Starts that qualify are searched exhaustively, so
    /// longest-match and lookaround behavior are unaffected.
    private func numericCandidateStarts(_ searchText: Units, _ anchors: [Int], _ search: Search) -> [Bool] {
        var result = Array(repeating: false, count: searchText.count)
        let anchorCount = anchors.count / 2
        if anchorCount == 0 {
            return result
        }
        var firstAnchor = 0
        for start in searchText.indices {
            while firstAnchor < anchorCount && anchors[firstAnchor * 2] <= start {
                firstAnchor += 1
            }
            if firstAnchor == anchorCount {
                break
            }
            if !Self.canStartAt(searchText, start) {
                continue
            }
            for index in firstAnchor..<anchorCount {
                let anchorStart = anchors[index * 2]
                if anchorStart > start + maxLookBehind {
                    break
                }
                var bookPrefix = Text.trim(Array(searchText[start..<anchorStart]))
                if bookPrefix.isEmpty {
                    continue
                }
                // A bare book may open a sequence (`John; Acts 2`) when bare books
                // are included. Colons and commas never occur inside a book token,
                // so an earlier number was the only possible start of the numeric body.
                if let semicolon = Text.indexOf(bookPrefix, 0x3b) {
                    if !includeBareBooks {
                        break
                    }
                    bookPrefix = Text.trim(Array(bookPrefix[0..<semicolon]))
                }
                if bookPrefix.contains(0x3a) || bookPrefix.contains(0x2c) {
                    break
                }
                if search.isBook(bookPrefix) {
                    result[start] = true
                    break
                }
            }
        }
        return result
    }

    /// Marks in `result` the starts that have a complete whole-book prefix.
    private func bareCandidateStarts(_ searchText: Units, _ search: Search, _ result: inout [Bool]) {
        for start in searchText.indices {
            if result[start] || !Self.canStartAt(searchText, start) {
                continue
            }
            let maximumEnd = min(start + maxLookAhead, searchText.count)
            for end in (start + 1)...maximumEnd {
                let last = searchText[end - 1]
                if last == 0x3a || last == 0x2c || last == 0x3b {
                    break
                }
                if !Self.canEndAt(searchText, end) || !Self.hasSafeOuterBoundaries(searchText, start, end) {
                    continue
                }
                if search.isBook(Array(searchText[start..<end])) {
                    result[start] = true
                    break
                }
            }
        }
    }

    private func searchWindow(
        _ searchText: Units, _ normalization: ReferenceInputNormalization, _ minimumStart: Int,
        _ requiredStartBefore: Int, _ requiredEndAfter: Int, _ maximumEnd: Int, _ search: Search,
        _ candidateStarts: [Bool], _ output: inout [Int: Candidate]
    ) {
        var ends: [Int]?
        for start in minimumStart..<requiredStartBefore where candidateStarts[start] {
            if ends == nil {
                ends = (requiredEndAfter...maximumEnd).filter { Self.canNumericEndAt(searchText, $0) }
            }
            for end in ends!.reversed() {
                if end <= start || !Self.hasSafeOuterBoundaries(searchText, start, end) {
                    continue
                }
                if tryCandidate(searchText, start, end, normalization, search, &output) {
                    break
                }
            }
        }
    }

    private func searchBarePassages(
        _ searchText: Units, _ normalization: ReferenceInputNormalization, _ search: Search,
        _ candidateStarts: [Bool], _ output: inout [Int: Candidate]
    ) {
        for start in searchText.indices where candidateStarts[start] {
            let maximumEnd = min(start + maxLookAhead, searchText.count)
            for end in stride(from: maximumEnd, through: start + 1, by: -1) {
                if !Self.canEndAt(searchText, end) || !Self.hasSafeOuterBoundaries(searchText, start, end) {
                    continue
                }
                _ = tryCandidate(searchText, start, end, normalization, search, &output)
            }
        }
    }

    private func tryCandidate(
        _ searchText: Units, _ start: Int, _ end: Int, _ normalization: ReferenceInputNormalization,
        _ search: Search, _ output: inout [Int: Candidate]
    ) -> Bool {
        let normalizedCandidate = Array(searchText[start..<end])
        guard let normalizedResult = search.parse(normalizedCandidate) else {
            return false
        }
        let (normalizedPassage, normalizedMetadata) = normalizedResult
        var lastPassage = normalizedPassage
        if case .sequence(let sequence) = normalizedPassage {
            lastPassage = sequence.passages[sequence.passages.count - 1]
        }
        var isChapter = false
        if case .chapter = lastPassage {
            isChapter = true
        }
        if Self.canNumericEndAt(searchText, end)
            && (Self.hasNumericContinuation(searchText, end, isChapter)
                || hasCrossBookContinuation(searchText, end, search))
        {
            return false
        }
        if !includeBareBooks
            && (Self.containsBareBook(normalizedPassage) || !normalizedCandidate.contains(where: Self.isReferenceDigit))
        {
            return false
        }

        var passage = normalizedPassage
        var metadata = normalizedMetadata
        let mapped = normalization.mapNormalizedRange(start..<end)
        let original = normalization.original
        var originalStart = mapped.lowerBound
        var originalEnd = mapped.upperBound
        while originalStart < originalEnd && ReferenceInputNormalizer.isBidiControl(UInt32(original[originalStart])) {
            originalStart += 1
        }
        while originalEnd > originalStart && ReferenceInputNormalizer.isBidiControl(UInt32(original[originalEnd - 1])) {
            originalEnd -= 1
        }
        let key = originalStart << 32 | originalEnd
        if output[key] != nil {
            return true
        }
        let sourceText = Array(original[originalStart..<originalEnd])
        if let originalResult = search.parse(sourceText) {
            (passage, metadata) = originalResult
        }
        if Self.looksLikeCommonWord(metadata, search.language) {
            return false
        }
        output[key] = Candidate(passage: passage, start: originalStart, end: originalEnd, metadata: metadata)
        return true
    }

    private static let crossBookContinuation = Pattern(
        groups: 1,
        .star(.space), .literal("-"), .star(.space), .group(1, .lazyPlus(.any)), .star(.space), .plus(.digit),
        .star(.space), .one(.colonOrPeriod), .star(.space), .one(.digit)
    )

    private func hasCrossBookContinuation(_ source: Units, _ end: Int, _ search: Search) -> Bool {
        guard
            let match = Self.crossBookContinuation.matchesPrefix(
                source, from: end, to: min(end + maxLookAhead, source.count))
        else {
            return false
        }
        return search.isBook(match.group(1)!)
    }

    // MARK: - Boundaries

    private static let commonAutoLanguageWords: Set<UnitKey> = ["am", "at", "is", "so"].reduce(into: []) {
        $0.insert($1.units)
    }

    private static let edgeDelimiters: Set<UInt16> = Set(".,!?;:()[]{}<>\"'".utf16)

    /// Returns the start and end offsets of every run of digits, flattened.
    private static func numericAnchors(_ source: Units) -> [Int] {
        var anchors = [Int]()
        var index = 0
        while index < source.count {
            if !isReferenceDigit(source[index]) {
                index += 1
                continue
            }
            let start = index
            repeat {
                index += 1
            } while index < source.count && isReferenceDigit(source[index])
            anchors.append(start)
            anchors.append(index)
        }
        return anchors
    }

    private static func containsBareBook(_ passage: Passage) -> Bool {
        switch passage {
        case .book: return true
        case .sequence(let sequence): return sequence.passages.contains(where: containsBareBook)
        default: return false
        }
    }

    private static func isReferenceDigit(_ unit: UInt16) -> Bool {
        (0x30...0x39).contains(unit) || (0x0660...0x0669).contains(unit) || (0x06f0...0x06f9).contains(unit)
            || (0xff10...0xff19).contains(unit)
    }

    private static func canStartAt(_ source: Units, _ index: Int) -> Bool {
        if index < 0 || index >= source.count {
            return false
        }
        if splitsSurrogatePair(source, index) || isEdgeDelimiter(source[index]) {
            return false
        }
        return index == 0 || !formsWordContinuation(source, index)
    }

    private static func canEndAt(_ source: Units, _ index: Int) -> Bool {
        if index <= 0 || index > source.count {
            return false
        }
        if index < source.count && splitsSurrogatePair(source, index) {
            return false
        }
        return !isEdgeDelimiter(source[index - 1])
    }

    private static func canNumericEndAt(_ source: Units, _ index: Int) -> Bool {
        if !canEndAt(source, index) {
            return false
        }
        let last = source[index - 1]
        return isReferenceDigit(last) || (index >= 2 && Text.isAsciiLetter(last) && isReferenceDigit(source[index - 2]))
    }

    // Keep a malformed verse or range endpoint from being extracted as a shorter
    // chapter or verse reference, for example "John 1" from "John 1:5abc".
    private static func hasNumericContinuation(_ source: Units, _ index: Int, _ allowSpacedPeriod: Bool) -> Bool {
        var next = index
        while next < source.count && source[next] <= 0x20 {
            next += 1
        }
        if next == source.count {
            return false
        }
        let separator = source[next]
        if separator != 0x3a && separator != 0x2e && separator != 0x2d {
            return false
        }
        next += 1
        // A period followed by whitespace can end a sentence before another number.
        if separator == 0x2e && !allowSpacedPeriod && next < source.count && source[next] <= 0x20 {
            return false
        }
        while next < source.count && source[next] <= 0x20 {
            next += 1
        }
        return next < source.count && isReferenceDigit(source[next])
    }

    private static func hasSafeOuterBoundaries(_ source: Units, _ start: Int, _ end: Int) -> Bool {
        if start > 0 && formsWordContinuation(source, start) {
            return false
        }
        return !(end < source.count && formsWordContinuation(source, end))
    }

    private static func looksLikeCommonWord(_ metadata: ReferenceParseMetadata, _ language: BibleLanguage) -> Bool {
        let isAuto = language == .auto
        for match in metadata.bookMatches {
            let book = match.selected.book
            let token = Text.trimStart(match.input.units)
            if isAuto {
                let compactToken = Text.without(Text.without(Text.toLower(token), Text.space), 0x2e)
                if commonAutoLanguageWords.contains(compactToken) {
                    return true
                }
            }
            var firstAsciiLetterIsLowercase = false
            var asciiLetterCount = 0
            var isSimpleAsciiAlias = true
            for unit in token {
                if (0x41...0x5a).contains(unit) {
                    asciiLetterCount += 1
                } else if (0x61...0x7a).contains(unit) {
                    if asciiLetterCount == 0 {
                        firstAsciiLetterIsLowercase = true
                    }
                    asciiLetterCount += 1
                } else if unit != Text.space && unit != 0x2e && !isReferenceDigit(unit) {
                    isSimpleAsciiAlias = false
                }
            }
            if !firstAsciiLetterIsLowercase {
                continue
            }
            if book == .mark || book == .job {
                return true
            }
            if isAuto && isSimpleAsciiAlias && asciiLetterCount <= 3 {
                return true
            }
        }
        return false
    }

    /// Whether the characters before and at `index` belong to one word, so
    /// that a match may neither start nor end between them.
    ///
    /// Letters, marks and numbers of every script count, so `sus` is not
    /// found inside `Jésus`. Chinese, Japanese and Korean text is written
    /// without spaces, so a character of those scripts never continues a word.
    private static func formsWordContinuation(_ source: Units, _ index: Int) -> Bool {
        let left = Text.codePoint(source, before: index)
        let right = Text.codePoint(source, at: index)
        if isEastAsian(left) || isEastAsian(right) {
            return false
        }
        return isWordCodePoint(left) && isWordCodePoint(right)
    }

    private static func isWordCodePoint(_ codePoint: UInt32) -> Bool {
        if codePoint < 0x80 {
            let unit = UInt16(codePoint)
            return Text.isAsciiDigit(unit) || Text.isAsciiLetter(unit) || unit == 0x5f
        }
        // An unpaired surrogate is not a character of any script.
        if (0xd800...0xdfff).contains(codePoint) {
            return false
        }
        // Binary search over start and end pairs.
        var low = 0
        var high = wordCharacterRanges.count / 2 - 1
        while low <= high {
            let middle = (low + high) / 2
            if codePoint < wordCharacterRanges[middle * 2] {
                high = middle - 1
            } else if codePoint > wordCharacterRanges[middle * 2 + 1] {
                low = middle + 1
            } else {
                return true
            }
        }
        return false
    }

    private static func isEastAsian(_ codePoint: UInt32) -> Bool {
        (0x1100...0x11ff).contains(codePoint) || (0x2e80...0x2fff).contains(codePoint)
            || (0x3040...0x30ff).contains(codePoint) || (0x3130...0x318f).contains(codePoint)
            || (0x3400...0x4dbf).contains(codePoint) || (0x4e00...0x9fff).contains(codePoint)
            || (0xac00...0xd7af).contains(codePoint) || (0xf900...0xfaff).contains(codePoint)
            || (0x20000...0x2fa1f).contains(codePoint)
    }

    /// Whether `index` lies between the two code units of one character. An
    /// unpaired surrogate is a character of its own.
    private static func splitsSurrogatePair(_ source: Units, _ index: Int) -> Bool {
        index > 0 && Text.isLowSurrogate(source[index]) && Text.isHighSurrogate(source[index - 1])
    }

    private static func isEdgeDelimiter(_ unit: UInt16) -> Bool {
        if unit <= 0x20 || unit == 0x7f {
            return true
        }
        if unit < 0x80 {
            return edgeDelimiters.contains(unit)
        }
        return unit == 0x200e || unit == 0x200f || (0x202a...0x202e).contains(unit) || (0x2066...0x2069).contains(unit)
    }
}
