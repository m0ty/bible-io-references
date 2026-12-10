// Shared helpers for the parsers. Nothing here is part of the public API.

import { ReferenceParseError } from "./errors.js";
import { isBlank } from "./text.js";

/** Largest chapter number accepted; a broad sanity limit, not an edition's count. */
export const maxReferenceChapterNumber = 999;

/** Largest verse number accepted; see {@link maxReferenceChapterNumber}. */
export const maxReferenceVerseNumber = 999;

const VERSE_TOKEN = /^(\d+)([a-zA-Z]?)$/;
const DIGITS = /^[0-9]+$/;
const INT64_MAX = "9223372036854775807";

export function ensureReferenceIsNotEmpty(reference: string): void {
  if (isBlank(reference)) {
    throw new ReferenceParseError("empty_reference", "reference must not be empty");
  }
}

/**
 * Reads a run of ASCII digits, or returns `null` when it is not a number
 * that fits in 64 bits, as the reference implementation does.
 */
function tryParseInteger(value: string): number | null {
  if (!DIGITS.test(value)) return null;
  const significant = value.replace(/^0+(?=.)/, "");
  if (
    significant.length > INT64_MAX.length ||
    (significant.length === INT64_MAX.length && significant > INT64_MAX)
  ) {
    return null;
  }
  return Number(significant);
}

/** Parses and broadly validates a chapter or verse number. */
export function parseReferenceNumber(value: string, component: string, maximum: number): number {
  const parsed = tryParseInteger(value);
  if (parsed === null) {
    throw new ReferenceParseError(
      "invalid_numeric_token",
      `${component} token "${value}" is not an integer`,
    );
  }
  if (parsed <= 0) {
    throw new ReferenceParseError(
      "non_positive_numeric_token",
      `${component} token "${value}" must be greater than zero`,
    );
  }
  if (parsed > maximum) {
    throw new ReferenceParseError(
      "numeric_token_out_of_range",
      `${component} token "${value}" exceeds the sanity limit ${maximum}`,
    );
  }
  return parsed;
}

export interface VerseToken {
  readonly verse: number;
  readonly subdivision: string | null;
}

/** Parses a verse number with an optional subdivision letter, such as `16` or `16A`. */
export function parseVerseToken(token: string, component: string): VerseToken {
  const match = VERSE_TOKEN.exec(token);
  if (match === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `${component} token "${token}" must be a number with an optional letter a-z`,
    );
  }
  const suffix = match[2] as string;
  return {
    verse: parseReferenceNumber(match[1] as string, component, maxReferenceVerseNumber),
    subdivision: suffix.length === 0 ? null : suffix.toLowerCase(),
  };
}
