/// Lookup of book names and abbreviations as people type them.
struct BookIndex: Sendable {
    private var candidatesByKey = [UnitKey: [ReferenceBookCandidate]]()
    private var longestAlias = 0

    /// The bundled names and abbreviations, registered once and shared by
    /// every parser.
    private static let bundled = BookIndex()

    private init() {
        let books = BibleBook.allCases
        for book in books {
            registerBundled(book.fullName, book, .english)
            registerBundled(book.abbreviation, book, .english)
        }
        for book in books {
            for alias in BookTerms.englishAliases(book) {
                registerBundled(alias, book, .english)
            }
        }
        for language in BibleLanguage.allCases where language != .auto && language != .english {
            for book in books {
                for alias in BookTerms.names(language, book) {
                    registerBundled(alias, book, language)
                }
            }
            for book in books {
                for alias in BookTerms.abbreviations(language, book) {
                    registerBundled(alias, book, language)
                }
            }
        }
    }

    /// The bundled terms followed by caller-provided aliases.
    init(aliases: [(String, BibleBook)], aliasesByLanguage: [(BibleLanguage, [(String, BibleBook)])]) throws {
        self = Self.bundled
        for (alias, book) in aliases {
            try register(alias, book, nil, true)
        }
        for (language, table) in aliasesByLanguage {
            for (alias, book) in table {
                try register(alias, book, language, true)
            }
        }
    }

    private mutating func registerBundled(_ alias: String, _ book: BibleBook, _ language: BibleLanguage) {
        // Bundled terms are never empty after normalization, or are skipped.
        try? register(alias, book, language, false)
    }

    /// A generous bound on the letters and digits a book token can contain.
    /// Doubling covers characters that grow when lowercased, and the constant
    /// covers spelled-out book numbers such as `fourth`.
    var longestTokenLength: Int { longestAlias * 2 + 8 }

    /// Returns the candidates for a book token that `explicitLanguage` allows
    /// (every candidate when it is `nil`).
    ///
    /// The spellings of the token are tried from the most to the least exact
    /// (as typed, without periods, without spaces); the first one with an
    /// accepted candidate wins.
    func lookup(_ input: Units, _ explicitLanguage: BibleLanguage?) -> [ReferenceBookCandidate] {
        let normalized = Self.normalizeAlias(input)
        if normalized.isEmpty {
            return []
        }
        let direct = lookupNormalized(normalized, explicitLanguage)
        if !direct.isEmpty {
            return direct
        }
        // `II Cor`, `2nd Cor`, and `Second Corinthians` all name `2 Cor`.
        guard let ordinal = Self.leadingOrdinal.matchesPrefix(normalized),
            let word = ordinal.group(1),
            let number = Self.leadingOrdinalNumbers[word]
        else {
            return []
        }
        return lookupNormalized(Text.digits(number) + [Text.space] + normalized[ordinal.end...], explicitLanguage)
    }

    private func lookupNormalized(_ normalized: Units, _ explicitLanguage: BibleLanguage?) -> [ReferenceBookCandidate] {
        var accepted = accept(candidatesByKey[normalized], explicitLanguage)
        if !accepted.isEmpty {
            return accepted
        }
        let withoutPeriods = Text.without(normalized, 0x2e)
        accepted = accept(candidatesByKey[withoutPeriods], explicitLanguage)
        if !accepted.isEmpty {
            return accepted
        }
        if !Self.endsWithSpacedNumber(withoutPeriods) {
            return accept(candidatesByKey[Text.without(withoutPeriods, Text.space)], explicitLanguage)
        }
        return accepted
    }

    private func accept(_ candidates: [ReferenceBookCandidate]?, _ explicitLanguage: BibleLanguage?)
        -> [ReferenceBookCandidate]
    {
        guard let candidates else { return [] }
        guard let explicitLanguage else { return candidates }
        return candidates.filter { $0.language == explicitLanguage || ($0.isCustom && $0.language == nil) }
    }

    private mutating func register(_ alias: String, _ book: BibleBook, _ language: BibleLanguage?, _ isCustom: Bool)
        throws
    {
        let normalized = Self.normalizeAlias(alias.units)
        if normalized.isEmpty {
            if isCustom {
                throw ReferenceFormatError("An alias must not be empty: \"\(alias)\"")
            }
            return
        }
        let candidate = ReferenceBookCandidate(book: book, alias: alias, language: language, isCustom: isCustom)
        let length = Self.significantLength(normalized, 0, normalized.count)
        if length > longestAlias {
            longestAlias = length
        }
        let withoutPeriods = Text.without(normalized, 0x2e)
        let compact = Text.without(withoutPeriods, Text.space)
        add(normalized, candidate)
        if withoutPeriods != normalized {
            add(withoutPeriods, candidate)
        }
        if compact != withoutPeriods {
            add(compact, candidate)
        }
    }

    private mutating func add(_ key: UnitKey, _ candidate: ReferenceBookCandidate) {
        var candidates = candidatesByKey[key] ?? []
        for existing in candidates
        where existing.book == candidate.book && existing.language == candidate.language
            && existing.isCustom == candidate.isCustom
        {
            return
        }
        candidates.append(candidate)
        candidatesByKey[key] = candidates
    }

    /// A spelled-out, ordinal, or Roman book number in front of a book name.
    private static let leadingOrdinal = Pattern(
        groups: 1,
        .group(
            1,
            .alternatives(
                ["first", "second", "third", "fourth", "1st", "2nd", "3rd", "4th", "iii", "ii", "iv", "i"]
                    .map { .literal($0) }
            )
        ),
        .optionalOne(.unit(0x2e)),
        .plus(.unit(Text.space)),
        .followedBy(.notSpace)
    )

    private static let leadingOrdinalNumbers: [UnitKey: Int] = [
        "first": 1, "1st": 1, "i": 1,
        "second": 2, "2nd": 2, "ii": 2,
        "third": 3, "3rd": 3, "iii": 3,
        "fourth": 4, "4th": 4, "iv": 4,
    ].reduce(into: [:]) { $0[$1.key.units] = $1.value }

    /// Counts the code units of `value` other than spaces and periods.
    static func significantLength(_ value: Units, _ start: Int, _ end: Int) -> Int {
        var count = 0
        for index in start..<end {
            let unit = value[index]
            if unit > 0x20 && unit != 0x2e {
                count += 1
            }
        }
        return count
    }

    private static func normalizeAlias(_ value: Units) -> Units {
        Text.toLower(Text.collapseWhitespace(Text.trim(ReferenceInputNormalizer.normalizeForParsing(value))))
    }

    // A token ending in whitespace and a number, such as `Ps 2`, reads as a
    // book followed by a chapter. It therefore matches only aliases spelled
    // with that space (`Psalm 151`), never a compact alias such as `PS2`
    // whose number is part of the name.
    private static func endsWithSpacedNumber(_ value: Units) -> Bool {
        var index = value.count
        while index > 0 && Text.isAsciiDigit(value[index - 1]) {
            index -= 1
        }
        return index < value.count && index > 0 && Text.isSpace(value[index - 1])
    }
}
