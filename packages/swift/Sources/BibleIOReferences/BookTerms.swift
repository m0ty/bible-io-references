/// The bundled book names and abbreviations of every language pack.
///
/// ```swift
/// BookTerms.names(.spanish, .john)         // ["Juan"]
/// BookTerms.abbreviations(.spanish, .john) // ["Jn", ...]
/// ```
public enum BookTerms {
    private static let tables: [BibleLanguage: (names: [[String]], abbreviations: [[String]])] = [
        .arabic: (ArabicTerms.names, ArabicTerms.abbreviations),
        .chinese: (ChineseTerms.names, ChineseTerms.abbreviations),
        .hebrew: (HebrewTerms.names, HebrewTerms.abbreviations),
        .hindi: (HindiTerms.names, HindiTerms.abbreviations),
        .indonesian: (IndonesianTerms.names, IndonesianTerms.abbreviations),
        .korean: (KoreanTerms.names, KoreanTerms.abbreviations),
        .tagalog: (TagalogTerms.names, TagalogTerms.abbreviations),
        .spanish: (SpanishTerms.names, SpanishTerms.abbreviations),
        .french: (FrenchTerms.names, FrenchTerms.abbreviations),
        .german: (GermanTerms.names, GermanTerms.abbreviations),
        .russian: (RussianTerms.names, RussianTerms.abbreviations),
        .portuguese: (PortugueseTerms.names, PortugueseTerms.abbreviations),
    ]

    /// Languages accepted by the reference parser, in declaration order:
    /// ``BibleLanguage/auto``, English and every language with bundled book names.
    public static let supportedParsingLanguages: [BibleLanguage] =
        BibleLanguage.allCases.filter(\.isParsingSupported)

    /// The order in which bundled languages are tried in auto mode, after
    /// English and any preferred languages.
    public static let autoLanguagePrecedence: [BibleLanguage] = [
        .arabic, .chinese, .french, .german, .hebrew, .hindi, .indonesian, .korean,
        .portuguese, .russian, .spanish, .tagalog,
    ]

    /// The names of `book` in `language`, preferred spelling first.
    ///
    /// Returns an empty list for ``BibleLanguage/auto``, for English (whose
    /// name is ``BibleBook/fullName``) and for languages without bundled data.
    public static func names(_ language: BibleLanguage, _ book: BibleBook) -> [String] {
        tables[language]?.names[book.rawValue] ?? []
    }

    /// The abbreviations of `book` in `language`, in registration order.
    ///
    /// Returns an empty list when ``names(_:_:)`` would return one.
    public static func abbreviations(_ language: BibleLanguage, _ book: BibleBook) -> [String] {
        tables[language]?.abbreviations[book.rawValue] ?? []
    }

    /// English names and abbreviations accepted in addition to the book's
    /// full name and compact code. They are used for parsing only.
    public static func englishAliases(_ book: BibleBook) -> [String] {
        EnglishTerms.aliases[book.rawValue]
    }
}
