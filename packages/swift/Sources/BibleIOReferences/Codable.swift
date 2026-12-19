// The stable JSON forms shared by every BibleIO References package.
//
// Verses are `{"type": "verse", "book": "jo", "chapter": 3, "verse": 16}`
// with `subdivision` only when present; ranges are `{"type": "range",
// "start": ..., "end": ...}`. Passages are `book`, `chapter`
// (`startChapter`, `endChapter`), `verses` (`selections`) and `sequence`
// (`passages`). Verse labels are `{"label": source}`. A `book` is read as a
// compact code, case name or English name, ignoring case, and Jonah's earlier
// code `jn` still reads as Jonah. Values that break a rule, such as chapter 0,
// fail with `DecodingError.dataCorrupted`.

private enum Keys: String, CodingKey {
    case type, book, chapter, verse, subdivision, start, end
    case startChapter, endChapter, selections, passages, label
    case input, selected, alternatives, alias, language, custom
    case normalizedInput, detectedLanguage, detectedLanguages, bookMatches
}

private func corrupted(_ decoder: Decoder, _ message: String) -> DecodingError {
    .dataCorrupted(DecodingError.Context(codingPath: decoder.codingPath, debugDescription: message))
}

private func checked<T>(_ decoder: Decoder, _ create: () throws -> T) throws -> T {
    do {
        return try create()
    } catch let error as ReferenceFormatError {
        throw corrupted(decoder, error.message)
    } catch let error as ReferenceParseError {
        throw corrupted(decoder, error.description)
    }
}

extension BibleBook: Codable {
    /// Writes the compact code, such as `"jo"`.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(abbreviation)
    }

    /// Reads a compact code, case name or English name, ignoring case.
    public init(from decoder: Decoder) throws {
        let text = try decoder.singleValueContainer().decode(String.self)
        guard let book = BibleBook.fromStoredName(text) else {
            throw corrupted(decoder, "unknown Bible book: \(text)")
        }
        self = book
    }

    fileprivate static func decode(from container: KeyedDecodingContainer<Keys>, _ decoder: Decoder) throws -> BibleBook
    {
        let text = try container.decode(String.self, forKey: .book)
        if Text.isBlank(text.units) {
            throw corrupted(decoder, "\"book\" must be a non-empty string")
        }
        guard let book = BibleBook.fromStoredName(text) else {
            throw corrupted(decoder, "unknown Bible book: \(text)")
        }
        return book
    }
}

extension VerseRef: Codable {
    /// Writes the stable JSON form of a verse.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode("verse", forKey: .type)
        try container.encode(book, forKey: .book)
        try container.encode(chapter, forKey: .chapter)
        try container.encode(verse, forKey: .verse)
        try container.encodeIfPresent(subdivision.map { String($0) }, forKey: .subdivision)
    }

    /// Reads the stable JSON form of a verse.
    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Keys.self)
        let book = try BibleBook.decode(from: container, decoder)
        let chapter = try container.decode(Int.self, forKey: .chapter)
        let verse = try container.decode(Int.self, forKey: .verse)
        var subdivision: Character?
        if let text = try container.decodeIfPresent(String.self, forKey: .subdivision) {
            guard text.utf16.count == 1, let letter = text.first else {
                throw corrupted(decoder, "subdivision must be one lowercase letter a-z")
            }
            subdivision = letter
        }
        self = try checked(decoder) {
            try VerseRef(book: book, chapter: chapter, verse: verse, subdivision: subdivision)
        }
    }
}

extension VerseRangeRef: Codable {
    /// Writes the stable JSON form of a range.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode("range", forKey: .type)
        try container.encode(start, forKey: .start)
        try container.encode(end, forKey: .end)
    }

    /// Reads the stable JSON form of a range.
    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Keys.self)
        let start = try container.decode(VerseRef.self, forKey: .start)
        let end = try container.decode(VerseRef.self, forKey: .end)
        self = try checked(decoder) { try VerseRangeRef(start: start, end: end) }
    }
}

extension Reference: Codable {
    /// Writes the stable JSON form of the verse or range.
    public func encode(to encoder: Encoder) throws {
        switch self {
        case .verse(let verse): try verse.encode(to: encoder)
        case .range(let range): try range.encode(to: encoder)
        }
    }

    /// Reads a verse or a range, as its `type` says.
    public init(from decoder: Decoder) throws {
        let type = try decoder.container(keyedBy: Keys.self).decodeIfPresent(String.self, forKey: .type)
        switch type {
        case "verse": self = .verse(try VerseRef(from: decoder))
        case "range": self = .range(try VerseRangeRef(from: decoder))
        default: throw corrupted(decoder, "unknown reference type: \(type ?? "null")")
        }
    }
}

extension Passage: Codable {
    /// Writes the stable JSON form of the passage.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        switch self {
        case .book(let book):
            try container.encode("book", forKey: .type)
            try container.encode(book, forKey: .book)
        case .chapter(let chapter):
            try container.encode("chapter", forKey: .type)
            try container.encode(chapter.book, forKey: .book)
            try container.encode(chapter.startChapter, forKey: .startChapter)
            if let end = chapter.endChapter {
                try container.encode(end, forKey: .endChapter)
            } else {
                try container.encodeNil(forKey: .endChapter)
            }
        case .verses(let verses):
            try container.encode("verses", forKey: .type)
            try container.encode(verses.selections, forKey: .selections)
        case .sequence(let sequence):
            try container.encode("sequence", forKey: .type)
            try container.encode(sequence.passages, forKey: .passages)
        }
    }

    /// Reads a passage, as its `type` says.
    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: Keys.self)
        let type = try container.decodeIfPresent(String.self, forKey: .type)
        switch type {
        case "book":
            self = .book(try BibleBook.decode(from: container, decoder))
        case "chapter":
            let end = try container.decodeIfPresent(Int.self, forKey: .endChapter)
            let book = try BibleBook.decode(from: container, decoder)
            let start = try container.decode(Int.self, forKey: .startChapter)
            self = .chapter(
                try checked(decoder) { try ChapterPassage(book: book, startChapter: start, endChapter: end) })
        case "verses":
            let selections = try container.decode([Reference].self, forKey: .selections)
            self = .verses(try checked(decoder) { try VersePassage(selections: selections) })
        case "sequence":
            let passages = try container.decode([Passage].self, forKey: .passages)
            self = .sequence(try checked(decoder) { try PassageSequence(passages: passages) })
        default:
            throw corrupted(decoder, "unknown passage type: \(type ?? "null")")
        }
    }
}

extension VerseLabel: Codable {
    /// Writes the exact source label as `{"label": source}`, without
    /// expanding a combined entry.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode(source, forKey: .label)
    }

    /// Reads `{"label": source}` and parses the label.
    public init(from decoder: Decoder) throws {
        let label = try decoder.container(keyedBy: Keys.self).decode(String.self, forKey: .label)
        self = try checked(decoder) { try VerseLabel.parse(label) }
    }
}

extension ReferenceBookCandidate: Encodable {
    /// Writes `book`, `alias`, `language` (a code or null) and `custom`.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode(book, forKey: .book)
        try container.encode(alias, forKey: .alias)
        if let language {
            try container.encode(language.code, forKey: .language)
        } else {
            try container.encodeNil(forKey: .language)
        }
        try container.encode(isCustom, forKey: .custom)
    }
}

extension ReferenceBookTokenMatch: Encodable {
    /// Writes `input`, `selected` and `alternatives`.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode(input, forKey: .input)
        try container.encode(selected, forKey: .selected)
        try container.encode(alternatives, forKey: .alternatives)
    }
}

extension ReferenceParseMetadata: Encodable {
    /// Writes `normalizedInput`, `detectedLanguage` (a code or null),
    /// `detectedLanguages` and `bookMatches`.
    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: Keys.self)
        try container.encode(normalizedInput, forKey: .normalizedInput)
        if let language = detectedLanguage {
            try container.encode(language.code, forKey: .detectedLanguage)
        } else {
            try container.encodeNil(forKey: .detectedLanguage)
        }
        try container.encode(detectedLanguages.map(\.code), forKey: .detectedLanguages)
        try container.encode(bookMatches, forKey: .bookMatches)
    }
}
