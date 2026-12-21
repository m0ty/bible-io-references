/// Stable machine-readable codes for reference parsing failures.
///
/// The raw value is the snake_case name shared with the other BibleIO
/// References packages, such as `unknown_book`.
public enum ReferenceParseErrorCode: String, CaseIterable, Sendable, CustomStringConvertible {
    /// The input is empty or only whitespace.
    case emptyReference = "empty_reference"
    /// The input does not have the shape of a reference.
    case patternMismatch = "pattern_mismatch"
    /// The book name or abbreviation is not recognized.
    case unknownBook = "unknown_book"
    /// A chapter or verse is not a valid number.
    case invalidNumericToken = "invalid_numeric_token"
    /// A chapter or verse is zero or negative.
    case nonPositiveNumericToken = "non_positive_numeric_token"
    /// A chapter or verse exceeds the broad sanity limits.
    case numericTokenOutOfRange = "numeric_token_out_of_range"
    /// The book token is empty after normalization.
    case emptyBookToken = "empty_book_token"
    /// Several books match under ``ReferenceAmbiguityPolicy/reject``.
    case ambiguousBook = "ambiguous_book"
    /// The selected language has no parser data.
    case unsupportedLanguage = "unsupported_language"
    /// A range within one book ends at or before its start.
    case sameBookRangeNotAscending = "same_book_range_not_ascending"
    /// A range across books ends at or before its start.
    case crossBookRangeNotAscending = "cross_book_range_not_ascending"
    /// A required chapter or verse is missing.
    case missingNumericToken = "missing_numeric_token"

    /// The stable snake_case name, such as `unknown_book`.
    public var description: String { rawValue }
}

/// Thrown when text cannot be parsed as a reference, passage or verse label.
///
/// ```swift
/// do {
///     _ = try Reference.parse("InvalidBook 3:16")
/// } catch let error as ReferenceParseError {
///     error.code          // .unknownBook
///     error.code.rawValue // "unknown_book"
/// }
/// ```
public struct ReferenceParseError: Error, Hashable, Sendable, CustomStringConvertible {
    /// The kind of failure.
    public let code: ReferenceParseErrorCode
    /// Human-readable details about the failure, when available.
    public let details: String?

    /// Creates a parse error.
    public init(_ code: ReferenceParseErrorCode, details: String? = nil) {
        self.code = code
        self.details = details
    }

    /// The code name, followed by the details when there are any.
    public var description: String {
        details.map { "\(code.rawValue): \($0)" } ?? code.rawValue
    }
}

/// Thrown for a malformed OSIS or USFM identifier, and for a value that is
/// out of range, such as chapter 0 or a range that does not ascend.
public struct ReferenceFormatError: Error, Hashable, Sendable, CustomStringConvertible {
    /// What is wrong.
    public let message: String
    /// The offending identifier, when the failure concerns one.
    public let identifier: String?

    /// Creates a format error.
    public init(_ message: String, identifier: String? = nil) {
        self.message = message
        self.identifier = identifier
    }

    /// The message.
    public var description: String { message }
}

/// A parse failure inside the parsers. Swift errors are cheap, so the
/// parsers throw it even where the extractor rejects very many candidates.
struct ParseFailure: Error {
    let code: ReferenceParseErrorCode
    let details: String

    init(_ code: ReferenceParseErrorCode, _ details: String) {
        self.code = code
        self.details = details
    }

    var error: ReferenceParseError { ReferenceParseError(code, details: details) }
}
