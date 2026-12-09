using System;

namespace BibleIO.References;

/// <summary>Stable machine-readable codes for reference parsing failures.</summary>
public enum ReferenceParseErrorCode
{
    /// <summary>The input is empty or only whitespace. Code <c>empty_reference</c>.</summary>
    EmptyReference,

    /// <summary>The input does not have the shape of a reference. Code <c>pattern_mismatch</c>.</summary>
    PatternMismatch,

    /// <summary>The book name or abbreviation is not recognized. Code <c>unknown_book</c>.</summary>
    UnknownBook,

    /// <summary>A chapter or verse is not a valid number. Code <c>invalid_numeric_token</c>.</summary>
    InvalidNumericToken,

    /// <summary>A chapter or verse is zero or negative. Code <c>non_positive_numeric_token</c>.</summary>
    NonPositiveNumericToken,

    /// <summary>A chapter or verse exceeds the broad sanity limits. Code <c>numeric_token_out_of_range</c>.</summary>
    NumericTokenOutOfRange,

    /// <summary>The book token is empty after normalization. Code <c>empty_book_token</c>.</summary>
    EmptyBookToken,

    /// <summary>
    /// Several books match under <see cref="ReferenceAmbiguityPolicy.Reject"/>.
    /// Code <c>ambiguous_book</c>.
    /// </summary>
    AmbiguousBook,

    /// <summary>The selected language has no parser data. Code <c>unsupported_language</c>.</summary>
    UnsupportedLanguage,

    /// <summary>
    /// A range within one book ends at or before its start. Code
    /// <c>same_book_range_not_ascending</c>.
    /// </summary>
    SameBookRangeNotAscending,

    /// <summary>
    /// A range across books ends at or before its start. Code
    /// <c>cross_book_range_not_ascending</c>.
    /// </summary>
    CrossBookRangeNotAscending,

    /// <summary>A required chapter or verse is missing. Code <c>missing_numeric_token</c>.</summary>
    MissingNumericToken,
}

/// <summary>
/// Thrown when text cannot be parsed as a reference, passage or verse label.
/// </summary>
/// <example>
/// <code>
/// try
/// {
///     Reference.Parse("InvalidBook 3:16");
/// }
/// catch (ReferenceParseException error)
/// {
///     Console.WriteLine(error.Code);     // UnknownBook
///     Console.WriteLine(error.CodeName); // unknown_book
/// }
/// </code>
/// </example>
public sealed class ReferenceParseException : FormatException
{
    private static readonly string[] CodeNames =
    {
        "empty_reference",
        "pattern_mismatch",
        "unknown_book",
        "invalid_numeric_token",
        "non_positive_numeric_token",
        "numeric_token_out_of_range",
        "empty_book_token",
        "ambiguous_book",
        "unsupported_language",
        "same_book_range_not_ascending",
        "cross_book_range_not_ascending",
        "missing_numeric_token",
    };

    /// <summary>Creates an error with a code and optional human-readable details.</summary>
    public ReferenceParseException(ReferenceParseErrorCode code, string? details = null)
        : base(details is null ? NameOf(code) : $"{NameOf(code)}: {details}")
    {
        Code = code;
        Details = details;
    }

    /// <summary>The kind of failure.</summary>
    public ReferenceParseErrorCode Code { get; }

    /// <summary>
    /// The stable snake_case name of <see cref="Code"/>, such as
    /// <c>unknown_book</c>, shared with the other BibleIO References packages.
    /// </summary>
    public string CodeName => NameOf(Code);

    /// <summary>Human-readable details about the failure, when available.</summary>
    public string? Details { get; }

    /// <summary>Returns the stable snake_case name of a code.</summary>
    public static string NameOf(ReferenceParseErrorCode code)
    {
        int index = (int)code;
        if (index < 0 || index >= CodeNames.Length)
        {
            throw new ArgumentOutOfRangeException(nameof(code));
        }

        return CodeNames[index];
    }
}

/// <summary>
/// Thrown for a malformed machine identifier (OSIS or USFM) or a JSON value
/// that does not have the shape written by <c>ToJson</c>.
/// </summary>
public sealed class ReferenceFormatException : FormatException
{
    /// <summary>Creates an error, optionally naming the offending identifier.</summary>
    public ReferenceFormatException(string message, string? identifier = null, Exception? innerException = null)
        : base(message, innerException)
    {
        Identifier = identifier;
    }

    /// <summary>The offending identifier, when the failure concerns one.</summary>
    public string? Identifier { get; }
}
