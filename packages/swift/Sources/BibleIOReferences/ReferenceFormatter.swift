/// How book names are written.
public enum ReferenceBookNameStyle: Sendable {
    /// A localized full name, such as `Juan`.
    case long
    /// A localized abbreviation, such as `Jn`.
    case short
}

/// Formats parsed references with localized book names.
///
/// Full names use the first registered name. Abbreviations use the shortest
/// registered term, with registration order breaking ties. Formatting falls
/// back to English when the language is ``BibleLanguage/auto`` or has no
/// registered data.
///
/// ```swift
/// let formatter = ReferenceFormatter(language: .spanish)
/// formatter.format(try Reference.parse("John 3:16")) // "Juan 3:16"
/// ```
public struct ReferenceFormatter: Hashable, Sendable {
    /// The requested output language.
    public var language: BibleLanguage
    /// Whether book names are written in long or short form.
    public var bookNameStyle: ReferenceBookNameStyle
    /// Whether repeated range components are omitted: a same-chapter range is
    /// `John 3:16-17` when compact and `John 3:16-John 3:17` otherwise.
    public var compactRanges: Bool

    /// Creates a formatter.
    public init(
        language: BibleLanguage = .english, bookNameStyle: ReferenceBookNameStyle = .long, compactRanges: Bool = true
    ) {
        self.language = language
        self.bookNameStyle = bookNameStyle
        self.compactRanges = compactRanges
    }

    /// Formats a verse or range.
    public func format(_ reference: Reference) -> String {
        switch reference {
        case .verse(let verse): return formatVerse(verse)
        case .range(let range): return formatRange(range)
        }
    }

    /// Formats a whole-book, chapter, verse-selection, or sequence passage.
    public func format(_ passage: Passage) -> String {
        switch passage {
        case .book(let book):
            return formatBookName(book)
        case .chapter(let chapter):
            let start = "\(formatBookName(chapter.book)) \(chapter.startChapter)"
            return chapter.endChapter.map { "\(start)-\($0)" } ?? start
        case .verses(let verses):
            return formatVersePassage(verses)
        case .sequence(let sequence):
            return sequence.passages.map(format).joined(separator: "; ")
        }
    }

    /// Returns the localized display name for `book`.
    public func formatBookName(_ book: BibleBook) -> String {
        let long = bookNameStyle == .long
        if language != .auto && language.isParsingSupported {
            let terms = long ? BookTerms.names(language, book) : BookTerms.abbreviations(language, book)
            var chosen: String?
            for term in terms where !Text.isBlank(term.units) {
                if long {
                    return term
                }
                if chosen == nil || term.utf16.count < chosen!.utf16.count {
                    chosen = term
                }
            }
            if let chosen {
                return chosen
            }
        }
        return long ? book.fullName : book.abbreviation
    }

    private func formatVerse(_ reference: VerseRef) -> String {
        "\(formatBookName(reference.book)) \(reference.chapter):\(reference.label)"
    }

    private func formatRange(_ reference: VerseRangeRef) -> String {
        let start = reference.start
        let end = reference.end
        if !compactRanges || start.book != end.book {
            return "\(formatVerse(start))-\(formatVerse(end))"
        }
        return start.chapter == end.chapter
            ? "\(formatVerse(start))-\(end.label)"
            : "\(formatVerse(start))-\(end.chapter):\(end.label)"
    }

    private func formatVersePassage(_ passage: VersePassage) -> String {
        let selections = passage.selections
        if !compactRanges || selections.count == 1 {
            return selections.map(format).joined(separator: ",")
        }
        let anchor = selections[0].start
        var output = format(selections[0])
        for selection in selections.dropFirst() {
            output += ","
            switch selection {
            case .range(let range): output += relativeRange(range, anchor)
            case .verse(let verse): output += relativeVerse(verse, anchor)
            }
        }
        return output
    }

    private func relativeVerse(_ verse: VerseRef, _ anchor: VerseRef) -> String {
        if verse.book != anchor.book {
            return formatVerse(verse)
        }
        return verse.chapter == anchor.chapter ? verse.label : "\(verse.chapter):\(verse.label)"
    }

    private func relativeRange(_ range: VerseRangeRef, _ anchor: VerseRef) -> String {
        let start = range.start
        let end = range.end
        if start.book != anchor.book || end.book != anchor.book {
            return formatRange(range)
        }
        let startText = start.chapter == anchor.chapter ? start.label : "\(start.chapter):\(start.label)"
        let endText = start.chapter == end.chapter ? end.label : "\(end.chapter):\(end.label)"
        return "\(startText)-\(endText)"
    }
}

extension Reference {
    /// Formats this reference with localized long or short book names.
    ///
    /// ```swift
    /// try Reference.parse("John 3:16").formatted(language: .spanish) // "Juan 3:16"
    /// ```
    public func formatted(
        language: BibleLanguage = .english, bookNameStyle: ReferenceBookNameStyle = .long, compactRanges: Bool = true
    ) -> String {
        ReferenceFormatter(language: language, bookNameStyle: bookNameStyle, compactRanges: compactRanges).format(self)
    }
}

extension Passage {
    /// Formats this passage with localized long or short book names.
    ///
    /// ```swift
    /// try Passage.parse("John 3:16,18").formatted(language: .spanish) // "Juan 3:16,18"
    /// ```
    public func formatted(
        language: BibleLanguage = .english, bookNameStyle: ReferenceBookNameStyle = .long, compactRanges: Bool = true
    ) -> String {
        ReferenceFormatter(language: language, bookNameStyle: bookNameStyle, compactRanges: compactRanges).format(self)
    }
}
