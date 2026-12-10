/** Stable machine-readable codes for reference parsing failures. */
export type ReferenceParseErrorCode =
  /** The input is empty or only whitespace. */
  | "empty_reference"
  /** The input does not have the shape of a reference. */
  | "pattern_mismatch"
  /** The book name or abbreviation is not recognized. */
  | "unknown_book"
  /** A chapter or verse is not a valid number. */
  | "invalid_numeric_token"
  /** A chapter or verse is zero or negative. */
  | "non_positive_numeric_token"
  /** A chapter or verse exceeds the broad sanity limits. */
  | "numeric_token_out_of_range"
  /** The book token is empty after normalization. */
  | "empty_book_token"
  /** Several books match under the `reject` ambiguity policy. */
  | "ambiguous_book"
  /** The selected language is unknown or has no parser data. */
  | "unsupported_language"
  /** A range within one book ends at or before its start. */
  | "same_book_range_not_ascending"
  /** A range across books ends at or before its start. */
  | "cross_book_range_not_ascending"
  /** A required chapter or verse is missing. */
  | "missing_numeric_token";

/**
 * Thrown when text cannot be parsed as a reference, passage or verse label.
 *
 * ```ts
 * try {
 *   Reference.parse("InvalidBook 3:16");
 * } catch (error) {
 *   if (error instanceof ReferenceParseError) console.log(error.code); // "unknown_book"
 * }
 * ```
 */
export class ReferenceParseError extends Error {
  /** Machine-readable code identifying the kind of failure. */
  readonly code: ReferenceParseErrorCode;

  /** Human-readable details about the failure, when available. */
  readonly details: string | null;

  constructor(code: ReferenceParseErrorCode, details?: string | null) {
    super(details == null ? code : `${code}: ${details}`);
    this.name = "ReferenceParseError";
    this.code = code;
    this.details = details ?? null;
  }
}

/**
 * Thrown for a malformed machine identifier (OSIS or USFM) or a JSON value
 * that does not have the shape written by `toJSON`.
 */
export class ReferenceFormatError extends Error {
  /** The offending identifier, when the failure concerns one. */
  readonly source: string | null;

  constructor(message: string, source?: string | null) {
    super(message);
    this.name = "ReferenceFormatError";
    this.source = source ?? null;
  }
}

/** Thrown by {@link BibleBook.fromAbbreviation} for an unknown compact code. */
export class BibleBookError extends Error {
  constructor(message = "invalid Bible book abbreviation") {
    super(message);
    this.name = "BibleBookError";
  }
}
