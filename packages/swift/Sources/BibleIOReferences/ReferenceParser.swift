/// A configurable, reusable Bible-reference parser.
///
/// Custom aliases are language-neutral and intentionally outrank bundled
/// aliases. Aliases by language add localized aliases that are considered
/// only in auto mode or when that language is explicitly selected.
///
/// A parser is immutable and safe to share between threads.
///
/// ```swift
/// let parser = try ReferenceParser(aliases: ["favorite": .john])
/// try parser.parse("favorite 3:16").displayString // "John 3:16"
/// ```
public final class ReferenceParser: Sendable {
    /// Language-neutral aliases that override bundled aliases.
    public let aliases: [String: BibleBook]
    /// Caller-provided aliases scoped to a concrete language.
    public let aliasesByLanguage: [BibleLanguage: [String: BibleBook]]
    /// Languages moved ahead of the default auto-detection order.
    public let preferredLanguages: [BibleLanguage]
    /// The configured collision policy.
    public let ambiguityPolicy: ReferenceAmbiguityPolicy

    // The rank of every language by raw value; see `rank`.
    private let languageRanks: [Int]
    private let bookIndex: BookIndex

    /// The shared parser with the bundled aliases, used by the static
    /// parsing entry points such as ``Reference/parse(_:language:)``.
    public static let standard = ReferenceParser()

    /// Creates a parser with the bundled aliases only.
    public convenience init() {
        // The bundled data always registers.
        try! self.init(aliases: [:])
    }

    /// Creates a parser.
    ///
    /// Aliases are registered in the order of their code units, so that the
    /// result never depends on dictionary order.
    ///
    /// - Parameters:
    ///   - aliases: Language-neutral aliases. They outrank the bundled aliases.
    ///   - aliasesByLanguage: Aliases scoped to one language. They are
    ///     considered only in auto mode or when that language is selected.
    ///   - preferredLanguages: Languages tried first in auto mode.
    ///   - ambiguityPolicy: What happens when an alias names several books.
    /// - Throws: ``ReferenceFormatError`` when ``BibleLanguage/auto`` is used
    ///   as an alias language or a preferred language, or an alias is empty.
    public init(
        aliases: [String: BibleBook] = [:],
        aliasesByLanguage: [BibleLanguage: [String: BibleBook]] = [:],
        preferredLanguages: [BibleLanguage] = [],
        ambiguityPolicy: ReferenceAmbiguityPolicy = .preferLanguagePriority
    ) throws {
        if aliasesByLanguage[.auto] != nil {
            throw ReferenceFormatError("aliasesByLanguage: auto is not a concrete language.")
        }
        var preferred = [BibleLanguage]()
        for language in preferredLanguages {
            if language == .auto {
                throw ReferenceFormatError("preferredLanguages: auto is not a concrete language.")
            }
            if !preferred.contains(language) {
                preferred.append(language)
            }
        }
        self.aliases = aliases
        self.aliasesByLanguage = aliasesByLanguage
        self.preferredLanguages = preferred
        self.ambiguityPolicy = ambiguityPolicy

        var priority = preferred
        for language in [BibleLanguage.english] + BookTerms.autoLanguagePrecedence + BookTerms.supportedParsingLanguages
        where language != .auto && !priority.contains(language) {
            priority.append(language)
        }
        var ranks = Array(repeating: priority.count, count: BibleLanguage.allCases.count)
        for (index, language) in priority.enumerated() {
            ranks[language.rawValue] = index
        }
        languageRanks = ranks
        bookIndex = try BookIndex(
            aliases: Self.ordered(aliases),
            aliasesByLanguage: aliasesByLanguage.keys.sorted { $0.rawValue < $1.rawValue }.map {
                ($0, Self.ordered(aliasesByLanguage[$0]!))
            }
        )
    }

    private static func ordered(_ table: [String: BibleBook]) -> [(String, BibleBook)] {
        table.map { ($0.key, $0.value) }.sorted { $0.0.utf16.lexicographicallyPrecedes($1.0.utf16) }
    }

    var longestTokenLength: Int { bookIndex.longestTokenLength }

    // MARK: - Public parsing

    /// Parses a verse or range.
    ///
    /// - Throws: ``ReferenceParseError`` when parsing fails.
    public func parse(_ text: String, language: BibleLanguage = .auto) throws -> Reference {
        try parseDetailed(text, language: language).get()
    }

    /// Parses a verse or range without throwing.
    public func parseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<Reference> {
        ParseResult { try referenceCore(text.units, language) }
    }

    /// Parses a single verse.
    ///
    /// - Throws: ``ReferenceParseError`` when parsing fails, also for a range.
    public func parseVerse(_ text: String, language: BibleLanguage = .auto) throws -> VerseRef {
        try parseVerseDetailed(text, language: language).get()
    }

    /// Parses a single verse without throwing.
    public func parseVerseDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<VerseRef> {
        ParseResult { try verseCore(text.units, language, nil) }
    }

    /// Parses a verse range.
    ///
    /// - Throws: ``ReferenceParseError`` when parsing fails, also for a single verse.
    public func parseRange(_ text: String, language: BibleLanguage = .auto) throws -> VerseRangeRef {
        try parseRangeDetailed(text, language: language).get()
    }

    /// Parses a verse range without throwing.
    public func parseRangeDetailed(_ text: String, language: BibleLanguage = .auto) -> ParseResult<VerseRangeRef> {
        ParseResult { try rangeCore(text.units, language, nil, nil) }
    }

    /// Resolves a book name or abbreviation on its own, such as `1 Cor`.
    ///
    /// Returns `nil` when `name` matches no book for the language, is
    /// ambiguous under ``ReferenceAmbiguityPolicy/reject``, or the language
    /// is unsupported.
    public func parseBook(_ name: String, language: BibleLanguage = .auto) -> BibleBook? {
        guard (try? validateLanguage(language)) != nil else { return nil }
        return (try? resolveBookToken(name.units, language))?.selected.book
    }

    // MARK: - Internals

    func isBook(_ name: Units, _ language: BibleLanguage) -> Bool {
        guard (try? validateLanguage(language)) != nil else { return false }
        return (try? resolveBookToken(name, language)) != nil
    }

    func validateLanguage(_ language: BibleLanguage) throws {
        if language == .auto || language.isParsingSupported || aliasesByLanguage[language] != nil {
            return
        }
        throw ParseFailure(.unsupportedLanguage, "unsupported language code: \(language.code)")
    }

    func referenceCore(_ text: Units, _ language: BibleLanguage) throws -> (Reference, ReferenceParseMetadata) {
        let normalized = ReferenceInputNormalizer.normalizeForParsing(text)
        try ParseSupport.checkNotEmpty(normalized)
        // Hand the normalized text and range match on, so neither is redone.
        if let match = Self.flexibleRangePattern.matches(normalized) {
            let (range, metadata) = try rangeCore(text, language, normalized, match)
            return (.range(range), metadata)
        }
        let (verse, metadata) = try verseCore(text, language, normalized)
        return (.verse(verse), metadata)
    }

    /// Returns the match for a book token.
    func resolveBookToken(_ input: Units, _ language: BibleLanguage) throws -> ReferenceBookTokenMatch {
        let explicitLanguage: BibleLanguage? = language == .auto ? nil : language
        var filtered = bookIndex.lookup(input, explicitLanguage)
        if filtered.isEmpty {
            let scope = explicitLanguage.map { "language \($0.code)" } ?? "known books"
            throw ParseFailure(.unknownBook, "book token \"\(String(units: input))\" did not match \(scope)")
        }
        if filtered.count > 1 {
            sortByPriority(&filtered)
            if ambiguityPolicy == .reject {
                var pool = filtered.filter(\.isCustom)
                if pool.isEmpty {
                    pool = filtered
                }
                if pool.contains(where: { $0.book != pool[0].book }) {
                    var descriptions = [String]()
                    for candidate in pool {
                        let description = "\(candidate.book.fullName) (\(candidate.language?.code ?? "custom"))"
                        if !descriptions.contains(description) {
                            descriptions.append(description)
                        }
                    }
                    throw ParseFailure(
                        .ambiguousBook,
                        "book token \"\(String(units: input))\" is ambiguous: \(descriptions.joined(separator: ", "))"
                    )
                }
            }
        }
        let selected = filtered[0]
        return ReferenceBookTokenMatch(
            input: String(units: Text.collapseWhitespace(Text.trim(input))),
            selected: selected,
            alternatives: filtered.filter { $0 != selected }
        )
    }

    private func rank(_ candidate: ReferenceBookCandidate) -> Int {
        candidate.language.map { languageRanks[$0.rawValue] } ?? -1
    }

    private func comparePriority(_ left: ReferenceBookCandidate, _ right: ReferenceBookCandidate) -> Int {
        let custom = (left.isCustom ? 0 : 1) - (right.isCustom ? 0 : 1)
        if custom != 0 {
            return custom
        }
        let rank = rank(left) - rank(right)
        return rank != 0 ? rank : left.book.rawValue - right.book.rawValue
    }

    // An insertion sort: stable, and the lists are short.
    private func sortByPriority(_ candidates: inout [ReferenceBookCandidate]) {
        for index in 1..<candidates.count {
            let current = candidates[index]
            var position = index - 1
            while position >= 0 && comparePriority(candidates[position], current) > 0 {
                candidates[position + 1] = candidates[position]
                position -= 1
            }
            candidates[position + 1] = current
        }
    }

    private func verseCore(
        _ text: Units, _ language: BibleLanguage, _ normalizedText: Units?
    ) throws -> (VerseRef, ReferenceParseMetadata) {
        let normalized = normalizedText ?? ReferenceInputNormalizer.normalizeForParsing(text)
        try ParseSupport.checkNotEmpty(normalized)
        try validateLanguage(language)
        if Self.flexibleRangePattern.matches(normalized) != nil {
            throw ParseFailure(.patternMismatch, "expected a single verse, found range syntax")
        }
        guard let match = Self.versePattern.matches(normalized) else {
            throw ParseFailure(.patternMismatch, "reference \"\(String(units: text))\" does not match expected format")
        }
        let chapter = try ParseSupport.number(match.group(2)!, "chapter", Reference.maxChapterNumber)
        let verse = try ParseSupport.verseToken(match.group(3)!, "verse")
        let bookMatch = try resolveBookToken(match.group(1)!, language)
        let value = VerseRef(unchecked: bookMatch.selected.book, chapter, verse.verse, verse.subdivision)
        return (value, Self.metadata(normalized, [bookMatch]))
    }

    private func rangeCore(
        _ text: Units, _ language: BibleLanguage, _ normalizedText: Units?, _ normalizedMatch: PatternMatch?
    ) throws -> (VerseRangeRef, ReferenceParseMetadata) {
        let normalized = normalizedText ?? ReferenceInputNormalizer.normalizeForParsing(text)
        try ParseSupport.checkNotEmpty(normalized)
        try validateLanguage(language)
        guard let match = normalizedMatch ?? Self.flexibleRangePattern.matches(normalized) else {
            throw ParseFailure(
                .patternMismatch, "reference \"\(String(units: text))\" does not match expected range format")
        }
        let startChapter = try ParseSupport.number(match.group(2)!, "start chapter", Reference.maxChapterNumber)
        let startVerse = try ParseSupport.verseToken(match.group(3)!, "start verse")
        let startMatch = try resolveBookToken(match.group(1)!, language)
        let startBook = startMatch.selected.book
        var matches = [startMatch]

        let endExpression = Text.trim(match.group(4)!)
        var endBook = startBook
        var endChapter = startChapter
        let endVerseToken: Units
        if let end = Self.sameChapterRangeEnd.matches(endExpression) {
            endVerseToken = end.group(1)!
        } else if let end = Self.crossChapterRangeEnd.matches(endExpression) {
            endChapter = try ParseSupport.number(end.group(1)!, "end chapter", Reference.maxChapterNumber)
            endVerseToken = end.group(2)!
        } else if let end = Self.crossBookRangeEnd.matches(endExpression) {
            let endMatch = try resolveBookToken(end.group(1)!, language)
            endBook = endMatch.selected.book
            matches.append(endMatch)
            endChapter = try ParseSupport.number(end.group(2)!, "end chapter", Reference.maxChapterNumber)
            endVerseToken = end.group(3)!
        } else {
            throw ParseFailure(
                .patternMismatch,
                "range end \"\(String(units: endExpression))\" does not match expected format"
            )
        }
        let endVerse = try ParseSupport.verseToken(endVerseToken, "end verse")
        let startRef = VerseRef(unchecked: startBook, startChapter, startVerse.verse, startVerse.subdivision)
        let endRef = VerseRef(unchecked: endBook, endChapter, endVerse.verse, endVerse.subdivision)
        if startRef >= endRef {
            throw ParseFailure(
                startBook == endBook ? .sameBookRangeNotAscending : .crossBookRangeNotAscending,
                "end reference must come after start reference"
            )
        }
        return (VerseRangeRef(unchecked: startRef, endRef), Self.metadata(normalized, matches))
    }

    // MARK: - Grammar

    static let verseToken = PatternNode.sequence([.plus(.digit), .optionalOne(.asciiLetter)])
    static let spaces = PatternNode.star(.space)

    // S*(ANY+?)S*(?<![0-9])([0-9]+)S*[:.]S*(VERSE)S*
    private static let versePattern = Pattern(
        groups: 3,
        spaces, .group(1, .lazyPlus(.any)), spaces, .notPrecededBy(.digit), .group(2, .plus(.digit)),
        spaces, .one(.colonOrPeriod), spaces, .group(3, verseToken), spaces
    )

    // S*(ANY+?)S*(?<![0-9])([0-9]+)S*[:.]S*(VERSE)S*DASH S*(ANY+?)S*
    private static let flexibleRangePattern = Pattern(
        groups: 4,
        spaces, .group(1, .lazyPlus(.any)), spaces, .notPrecededBy(.digit), .group(2, .plus(.digit)),
        spaces, .one(.colonOrPeriod), spaces, .group(3, verseToken), spaces, .one(.dash), spaces,
        .group(4, .lazyPlus(.any)), spaces
    )

    private static let sameChapterRangeEnd = Pattern(groups: 1, .group(1, verseToken))

    private static let crossChapterRangeEnd = Pattern(
        groups: 2,
        .group(1, .plus(.digit)), spaces, .one(.colonOrPeriod), spaces, .group(2, verseToken)
    )

    private static let crossBookRangeEnd = Pattern(
        groups: 3,
        .group(1, .lazyPlus(.any)), spaces, .notPrecededBy(.digit), .group(2, .plus(.digit)),
        spaces, .one(.colonOrPeriod), spaces, .group(3, verseToken)
    )

    static func metadata(_ input: Units, _ matches: [ReferenceBookTokenMatch]) -> ReferenceParseMetadata {
        ReferenceParseMetadata(
            normalizedInput: String(units: Text.collapseWhitespace(Text.trim(input))),
            bookMatches: matches
        )
    }
}
