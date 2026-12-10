import { BibleBook } from "./book.js";
import { ReferenceFormatError } from "./errors.js";
import { VerseRangeRef, VerseRef, type Reference } from "./models.js";

const OSIS_REFERENCE =
  /^([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?(?:-([A-Za-z0-9]+)\.([0-9]+)\.([0-9]+)(?:!([a-z]))?)?$/;
const USFM_SAME_BOOK_REFERENCE =
  /^([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?(?:-(?:([0-9]+):)?([0-9]+)([a-z])?)?$/;
const USFM_CROSS_BOOK_REFERENCE =
  /^([A-Z1-4]{3})-([A-Z1-4]{3}) ([0-9]+):([0-9]+)([a-z])?-([0-9]+):([0-9]+)([a-z])?$/;

type Format = "OSIS" | "USFM";

function endpoint(
  source: string,
  format: Format,
  bookIdentifier: string,
  chapterToken: string,
  verseToken: string,
  subdivision: string | undefined,
): VerseRef {
  try {
    return new VerseRef({
      book:
        format === "OSIS"
          ? BibleBook.fromOsisIdentifier(bookIdentifier)
          : BibleBook.fromUsfmIdentifier(bookIdentifier),
      chapter: Number(chapterToken),
      verse: Number(verseToken),
      subdivision: subdivision ?? null,
    });
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    throw new ReferenceFormatError(
      `Invalid ${format} reference identifier: ${error.message}`,
      source,
    );
  }
}

function checkedRange(start: VerseRef, end: VerseRef, source: string, format: Format) {
  try {
    return new VerseRangeRef(start, end);
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    throw new ReferenceFormatError(
      `Invalid ${format} reference identifier: ${error.message}`,
      source,
    );
  }
}

/**
 * Parses a verse or full-endpoint range OSIS identifier.
 *
 * Supported shapes are `John.3.16` and `2Cor.6.14-2Cor.7.1`. A verse may have
 * a single lowercase subdivision after `!`, as in `John.1.5!a`. The syntax
 * and book identifiers are case-sensitive, and surrounding whitespace is not
 * accepted.
 *
 * @throws {ReferenceFormatError} for malformed input, unknown book
 * identifiers, invalid coordinates, or non-ascending ranges.
 */
export function referenceFromOsisIdentifier(identifier: string): Reference {
  const match = OSIS_REFERENCE.exec(identifier);
  if (match === null) {
    throw new ReferenceFormatError(
      "Invalid OSIS reference identifier; expected BOOK.CHAPTER.VERSE or " +
        "BOOK.CHAPTER.VERSE-BOOK.CHAPTER.VERSE",
      identifier,
    );
  }
  const g = match as unknown as (string | undefined)[];
  const start = endpoint(identifier, "OSIS", g[1] as string, g[2] as string, g[3] as string, g[4]);
  if (g[5] === undefined) return start;
  const end = endpoint(identifier, "OSIS", g[5], g[6] as string, g[7] as string, g[8]);
  return checkedRange(start, end, identifier, "OSIS");
}

/**
 * Parses a USFM verse or range reference.
 *
 * Supported standard shapes are `JHN 3:16`, `JHN 3:16-17`, and
 * `JHN 3:16-4:1`, plus this package's reversible cross-book extension
 * `JHN-ACT 21:25-1:2`. A verse may have a single lowercase subdivision, as
 * in `JHN 1:5a`. Syntax and book identifiers are case-sensitive.
 *
 * @throws {ReferenceFormatError} for malformed input, unknown book
 * identifiers, invalid coordinates, or non-ascending ranges.
 */
export function referenceFromUsfmIdentifier(identifier: string): Reference {
  const cross = USFM_CROSS_BOOK_REFERENCE.exec(identifier) as (string | undefined)[] | null;
  if (cross !== null) {
    const start = endpoint(
      identifier,
      "USFM",
      cross[1] as string,
      cross[3] as string,
      cross[4] as string,
      cross[5],
    );
    const end = endpoint(
      identifier,
      "USFM",
      cross[2] as string,
      cross[6] as string,
      cross[7] as string,
      cross[8],
    );
    return checkedRange(start, end, identifier, "USFM");
  }

  const g = USFM_SAME_BOOK_REFERENCE.exec(identifier) as (string | undefined)[] | null;
  if (g === null) {
    throw new ReferenceFormatError(
      "Invalid USFM reference identifier; expected BOOK CHAPTER:VERSE, " +
        "BOOK CHAPTER:VERSE-VERSE, BOOK CHAPTER:VERSE-CHAPTER:VERSE, or " +
        "BOOK-BOOK CHAPTER:VERSE-CHAPTER:VERSE",
      identifier,
    );
  }
  const book = g[1] as string;
  const start = endpoint(identifier, "USFM", book, g[2] as string, g[3] as string, g[4]);
  if (g[6] === undefined) return start;
  const end = endpoint(identifier, "USFM", book, g[5] ?? (g[2] as string), g[6], g[7]);
  return checkedRange(start, end, identifier, "USFM");
}
