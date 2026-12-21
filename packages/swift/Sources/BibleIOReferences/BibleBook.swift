extension BibleBook: Comparable, CustomStringConvertible {
    /// The compact code, such as `gn`, `mt` or `jo`.
    public var abbreviation: String { Self.rows[rawValue].code }

    /// The English name, such as `Genesis` or `1 Samuel`.
    public var fullName: String { Self.rows[rawValue].name }

    /// The case-sensitive OSIS book identifier, such as `John` or `1Cor`.
    public var osisIdentifier: String { Self.rows[rawValue].osis }

    /// The case-sensitive USFM book identifier, such as `JHN` or `1CO`.
    public var usfmIdentifier: String { Self.rows[rawValue].usfm }

    /// The English name, such as `John`.
    public var description: String { fullName }

    /// Orders books canonically.
    public static func < (left: BibleBook, right: BibleBook) -> Bool {
        left.rawValue < right.rawValue
    }

    /// Compact codes written by earlier versions that now read differently.
    ///
    /// Jonah's code was `jn` before it became `jon`. As a stored code, such
    /// as a JSON `book` value or an ``init(abbreviation:)`` argument, `jn`
    /// still means Jonah so that existing data keeps loading. Typed text is
    /// different: the reference parsers read `Jn 3:16` as John.
    public static let legacyAbbreviations: [String: BibleBook] = ["jn": .jonah]

    /// Returns the book for a compact code, ignoring case.
    ///
    /// Only compact codes are accepted: `gn`, `mt`, `jo`, `jon` (Jonah; the
    /// earlier code `jn` is still accepted). Use
    /// ``ReferenceParser/parseBook(_:language:)`` for names and abbreviations
    /// as people type them.
    ///
    /// ```swift
    /// BibleBook(abbreviation: "mt") // .matthew
    /// ```
    public init?(abbreviation: String) {
        guard let book = Lookup.shared.byAbbreviation[Text.toLower(abbreviation.units)] else {
            return nil
        }
        self = book
    }

    /// Resolves an exact, case-sensitive OSIS book identifier such as `1Cor`.
    public init?(osisIdentifier: String) {
        guard let book = Lookup.shared.byOsis[osisIdentifier.units] else {
            return nil
        }
        self = book
    }

    /// Resolves an exact, case-sensitive USFM book identifier such as `1CO`.
    public init?(usfmIdentifier: String) {
        guard let book = Lookup.shared.byUsfm[usfmIdentifier.units] else {
            return nil
        }
        self = book
    }

    /// Reads a stored `book` value: a compact code, case name or English
    /// name, ignoring case and surrounding whitespace.
    static func fromStoredName(_ value: String) -> BibleBook? {
        Lookup.shared.byStoredName[Text.toLower(Text.trim(value.units))]
    }

    private struct Lookup: Sendable {
        static let shared = Lookup()

        let byAbbreviation: [UnitKey: BibleBook]
        let byOsis: [UnitKey: BibleBook]
        let byUsfm: [UnitKey: BibleBook]
        let byStoredName: [UnitKey: BibleBook]

        init() {
            var abbreviations = [UnitKey: BibleBook]()
            var osis = [UnitKey: BibleBook]()
            var usfm = [UnitKey: BibleBook]()
            var stored = [UnitKey: BibleBook]()
            for book in BibleBook.allCases {
                abbreviations[book.abbreviation.units] = book
                osis[book.osisIdentifier.units] = book
                usfm[book.usfmIdentifier.units] = book
            }
            // The first book in canonical order keeps a shared spelling.
            for book in BibleBook.allCases {
                for name in [book.abbreviation, BibleBook.rows[book.rawValue].member, book.fullName] {
                    let key = Text.toLower(name.units)
                    if stored[key] == nil {
                        stored[key] = book
                    }
                }
            }
            // Data stored by earlier versions keeps its meaning.
            for (code, book) in BibleBook.legacyAbbreviations {
                abbreviations[code.units] = book
                if stored[code.units] == nil {
                    stored[code.units] = book
                }
            }
            byAbbreviation = abbreviations
            byOsis = osis
            byUsfm = usfm
            byStoredName = stored
        }
    }
}
