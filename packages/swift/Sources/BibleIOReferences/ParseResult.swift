/// How a ``ReferenceParser`` resolves an alias that matches several books.
public enum ReferenceAmbiguityPolicy: Sendable {
    /// Select the first candidate according to custom-alias and language priority.
    case preferLanguagePriority
    /// Fail with ``ReferenceParseErrorCode/ambiguousBook`` when distinct books match.
    case reject
}

/// A single possible interpretation of a parsed book token.
public struct ReferenceBookCandidate: Hashable, Sendable, CustomStringConvertible {
    /// The book represented by this candidate.
    public let book: BibleBook
    /// The registered alias that produced this candidate.
    public let alias: String
    /// The alias language, or `nil` for a language-neutral custom alias.
    public let language: BibleLanguage?
    /// Whether this candidate came from caller-provided aliases.
    public let isCustom: Bool

    /// Creates a candidate.
    public init(book: BibleBook, alias: String, language: BibleLanguage?, isCustom: Bool) {
        self.book = book
        self.alias = alias
        self.language = language
        self.isCustom = isCustom
    }

    /// The alias and its book.
    public var description: String { "\(alias) -> \(book.fullName)" }
}

/// Match information for one explicit book token in the source text.
public struct ReferenceBookTokenMatch: Hashable, Sendable, CustomStringConvertible {
    /// The syntax-normalized book token, trimmed but otherwise unchanged.
    public let input: String
    /// The candidate chosen by the parser.
    public let selected: ReferenceBookCandidate
    /// Other candidates that matched the same normalized token.
    public let alternatives: [ReferenceBookCandidate]

    /// Creates a token match.
    public init(input: String, selected: ReferenceBookCandidate, alternatives: [ReferenceBookCandidate] = []) {
        self.input = input
        self.selected = selected
        self.alternatives = alternatives
    }

    /// The selected language, or `nil` for a language-neutral custom alias.
    public var detectedLanguage: BibleLanguage? { selected.language }

    /// Whether the token could have selected a different book.
    public var isAmbiguous: Bool { alternatives.contains { $0.book != selected.book } }

    /// The token and the selected candidate.
    public var description: String { "\"\(input)\": \(selected)" }
}

/// Metadata captured while a reference is parsed successfully.
public struct ReferenceParseMetadata: Hashable, Sendable, CustomStringConvertible {
    /// The Unicode-syntax-normalized, trimmed, whitespace-normalized source.
    public let normalizedInput: String
    /// Matches for each explicit book token in source order.
    public let bookMatches: [ReferenceBookTokenMatch]

    /// Creates metadata.
    public init(normalizedInput: String, bookMatches: [ReferenceBookTokenMatch] = []) {
        self.normalizedInput = normalizedInput
        self.bookMatches = bookMatches
    }

    /// Every distinct language selected for explicit book tokens, in source order.
    public var detectedLanguages: [BibleLanguage] {
        var languages = [BibleLanguage]()
        for match in bookMatches {
            if let language = match.detectedLanguage, !languages.contains(language) {
                languages.append(language)
            }
        }
        return languages
    }

    /// The one detected language, or `nil` for mixed or language-neutral matches.
    public var detectedLanguage: BibleLanguage? {
        let languages = detectedLanguages
        return languages.count == 1 ? languages[0] : nil
    }

    /// All non-selected book candidates in source order.
    public var alternateMatches: [ReferenceBookCandidate] { bookMatches.flatMap(\.alternatives) }

    /// Whether any explicit token matched more than one distinct book.
    public var hasAmbiguity: Bool { bookMatches.contains(where: \.isAmbiguous) }

    /// Returns ``normalizedInput``.
    public var description: String { normalizedInput }
}

/// The result of a non-throwing parse: either a value with its metadata, or
/// the error that explains the failure.
///
/// ```swift
/// switch Reference.parseDetailed(input) {
/// case .success(let reference, let metadata): show(reference, metadata.detectedLanguage)
/// case .failure(let error): report(error.code)
/// }
/// ```
public enum ParseResult<Value> {
    /// The parsed value and information about normalization, language
    /// detection and book matching.
    case success(Value, ReferenceParseMetadata)
    /// Why parsing failed.
    case failure(ReferenceParseError)

    /// Whether parsing succeeded.
    public var isSuccess: Bool {
        if case .success = self { return true }
        return false
    }

    /// The parsed value, or `nil` after a failure.
    public var value: Value? {
        if case .success(let value, _) = self { return value }
        return nil
    }

    /// The metadata, or `nil` after a failure.
    public var metadata: ReferenceParseMetadata? {
        if case .success(_, let metadata) = self { return metadata }
        return nil
    }

    /// The error, or `nil` after a success.
    public var error: ReferenceParseError? {
        if case .failure(let error) = self { return error }
        return nil
    }

    /// Returns the value, or throws the parse error.
    public func get() throws -> Value {
        switch self {
        case .success(let value, _): return value
        case .failure(let error): throw error
        }
    }

    init(_ body: () throws -> (Value, ReferenceParseMetadata)) {
        do {
            let (value, metadata) = try body()
            self = .success(value, metadata)
        } catch let failure as ParseFailure {
            self = .failure(failure.error)
        } catch {
            preconditionFailure("unexpected error \(error)")
        }
    }
}

extension ParseResult: Sendable where Value: Sendable {}
extension ParseResult: Equatable where Value: Equatable {}
extension ParseResult: Hashable where Value: Hashable {}
