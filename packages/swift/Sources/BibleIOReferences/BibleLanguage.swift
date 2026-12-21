/// A language known to the package, or the ``auto`` detection mode.
///
/// Not every language has parser data yet; see ``isParsingSupported``.
public enum BibleLanguage: Int, CaseIterable, Sendable, CustomStringConvertible {
    /// Try every bundled language, preferring English on shared terms.
    case auto
    /// Arabic.
    case arabic
    /// Chinese.
    case chinese
    /// English.
    case english
    /// Esperanto. No parser data is bundled.
    case esperanto
    /// Finnish. No parser data is bundled.
    case finnish
    /// French.
    case french
    /// German.
    case german
    /// Greek. No parser data is bundled.
    case greek
    /// Hebrew.
    case hebrew
    /// Hindi.
    case hindi
    /// Indonesian.
    case indonesian
    /// Korean.
    case korean
    /// Portuguese.
    case portuguese
    /// Romanian. No parser data is bundled.
    case romanian
    /// Russian.
    case russian
    /// Spanish.
    case spanish
    /// Tagalog.
    case tagalog
    /// Vietnamese. No parser data is bundled.
    case vietnamese

    private static let rows: [(name: String, code: String, prefix: String, parsing: Bool, aliases: [String])] = [
        ("Auto", "auto", "auto", true, ["all", "global"]),
        ("Arabic", "ar", "arb", true, []),
        ("Chinese", "zh", "zho", true, []),
        ("English", "en", "eng", true, []),
        ("Esperanto", "eo", "epo", false, []),
        ("Finnish", "fi", "fin", false, []),
        ("French", "fr", "fra", true, []),
        ("German", "de", "deu", true, []),
        ("Greek", "el", "ell", false, []),
        ("Hebrew", "he", "heb", true, []),
        ("Hindi", "hi", "hin", true, []),
        ("Indonesian", "id", "ind", true, []),
        ("Korean", "ko", "kor", true, []),
        ("Portuguese", "pt", "por", true, []),
        ("Romanian", "ro", "ron", false, []),
        ("Russian", "ru", "rus", true, []),
        ("Spanish", "es", "spa", true, []),
        ("Tagalog", "tl", "tgl", true, ["fil"]),
        ("Vietnamese", "vi", "vie", false, []),
    ]

    /// English name of the language, such as `French`.
    public var displayName: String { Self.rows[rawValue].name }

    /// Two-letter ISO 639-1 code, or `auto`.
    public var code: String { Self.rows[rawValue].code }

    /// Three-letter ISO 639 code, or `auto`.
    public var identifierPrefix: String { Self.rows[rawValue].prefix }

    /// Whether the bundled parser has data for this language: true for
    /// ``auto``, English and the 12 localized language packs.
    public var isParsingSupported: Bool { Self.rows[rawValue].parsing }

    /// Extra lowercase names accepted by ``init(_:)``.
    public var aliases: [String] { Self.rows[rawValue].aliases }

    /// Every lowercase string that ``init(_:)`` resolves to this language.
    public var allAliases: [String] {
        [displayName, code, identifierPrefix].map { String(units: Text.toLower($0.units)) } + aliases
    }

    /// The English name of the language.
    public var description: String { displayName }

    // The first language in declaration order keeps a shared alias.
    private static let byAlias: [UnitKey: BibleLanguage] = {
        var result = [UnitKey: BibleLanguage]()
        for language in allCases {
            for alias in language.allAliases where result[alias.units] == nil {
                result[alias.units] = language
            }
        }
        return result
    }()

    /// Resolves a language name, code, or locale tag such as `fr`, `French`,
    /// `fra` or `pt-BR`, ignoring case and surrounding whitespace.
    ///
    /// Returns `nil` when `value` is empty or unknown.
    public init?(_ value: String) {
        let normalized = Text.toLower(Text.trim(value.units))
        if normalized.isEmpty {
            return nil
        }
        if let language = Self.byAlias[normalized] {
            self = language
            return
        }
        guard let hyphen = Text.indexOf(normalized, 0x2d),
            let language = Self.byAlias[Array(normalized[0..<hyphen])]
        else {
            return nil
        }
        self = language
    }
}
