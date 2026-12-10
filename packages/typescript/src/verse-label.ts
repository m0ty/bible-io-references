import type { BibleBook } from "./book.js";
import { ReferenceFormatError, ReferenceParseError } from "./errors.js";
import { VerseRangeRef, VerseRef, type Reference } from "./models.js";
import { normalizeReferenceInput } from "./normalizer.js";
import {
  parseFailure,
  parseSuccess,
  ReferenceParseMetadata,
  type ParseResult,
} from "./parse-result.js";
import { parseVerseToken } from "./parse-support.js";
import { collapseWhitespace, trim } from "./text.js";

const CONSTRUCT = Symbol("VerseLabel");
const LABEL = /^([0-9]+[a-zA-Z]?)(?:\s*-\s*([0-9]+[a-zA-Z]?))?$/;

const normalizeLabel = (label: string): string =>
  collapseWhitespace(trim(normalizeReferenceInput(label)));

/**
 * The verse label of one text entry in a Bible translation.
 *
 * A source may store combined verses under a label such as `3-4`, or divide a
 * verse into entries such as `5a` and `5b`. This model preserves that exact
 * `source` while exposing normalized verse numbers and subdivision letters.
 * It describes one source entry; an ordinary {@link VerseRangeRef} describes
 * only the range and does not imply that its verses share a text entry.
 *
 * Labels contain a verse number, optionally followed by one letter `a`-`z`,
 * and an optional ascending endpoint in the same chapter. Uppercase letters
 * and the Unicode syntax accepted by {@link normalizeReferenceInput} are
 * accepted.
 *
 * ```ts
 * const label = VerseLabel.parse("3–4");
 * label.source; // "3–4"
 * label.displayString; // "3-4"
 * label.toReference({ book: Books.john, chapter: 1 }); // John 1:3-4
 * ```
 */
export class VerseLabel {
  /** The exact source label, including whitespace, case, digits, and dashes. */
  readonly source: string;

  /** The verse number at the start of this entry, starting at 1. */
  readonly startVerse: number;

  /** The lowercase starting subdivision letter, or `null` for a whole verse. */
  readonly startSubdivision: string | null;

  /** The ending verse number for a combined entry, or `null` for one verse. */
  readonly endVerse: number | null;

  /** The lowercase ending subdivision letter, or `null` for a whole verse. */
  readonly endSubdivision: string | null;

  /** @internal */
  constructor(
    token: symbol,
    source: string,
    startVerse: number,
    startSubdivision: string | null,
    endVerse: number | null,
    endSubdivision: string | null,
  ) {
    if (token !== CONSTRUCT) throw new TypeError("use VerseLabel.parse");
    this.source = source;
    this.startVerse = startVerse;
    this.startSubdivision = startSubdivision;
    this.endVerse = endVerse;
    this.endSubdivision = endSubdivision;
    Object.freeze(this);
  }

  /**
   * Parses one source label, retaining its exact original spelling.
   *
   * @throws {ReferenceParseError} for invalid syntax, numbers, or range order.
   */
  static parse(label: string): VerseLabel {
    return parseNormalized(label, normalizeLabel(label));
  }

  /** Parses a label, returning `null` instead of throwing for invalid input. */
  static tryParse(label: string): VerseLabel | null {
    return VerseLabel.parseResult(label).value ?? null;
  }

  /** Parses a label into an explicit success or failure value. */
  static parseResult(label: string): ParseResult<VerseLabel> {
    const normalized = normalizeLabel(label);
    try {
      return parseSuccess(
        parseNormalized(label, normalized),
        new ReferenceParseMetadata({ normalizedInput: normalized }),
      );
    } catch (error) {
      if (error instanceof ReferenceParseError) return parseFailure(error);
      throw error;
    }
  }

  /**
   * Restores a source label produced by {@link VerseLabel.toJSON}.
   *
   * @throws {ReferenceFormatError} when `label` is not a string.
   * @throws {ReferenceParseError} when the label is invalid.
   */
  static fromJSON(json: unknown): VerseLabel {
    const label =
      typeof json === "object" && json !== null ? (json as { label?: unknown }).label : undefined;
    if (typeof label !== "string") throw new ReferenceFormatError("label must be a string");
    return VerseLabel.parse(label);
  }

  /** Whether this source entry combines a range of verses or subdivisions. */
  get isCombined(): boolean {
    return this.endVerse !== null;
  }

  /** The label with ASCII numbers, lowercase subdivisions, and a hyphen. */
  get displayString(): string {
    const start = `${this.startVerse}${this.startSubdivision ?? ""}`;
    return this.endVerse === null ? start : `${start}-${this.endVerse}${this.endSubdivision ?? ""}`;
  }

  /**
   * Creates the location covered by this entry in a book and chapter: a
   * {@link VerseRangeRef} for a combined label and a {@link VerseRef}
   * otherwise. The reference uses normalized spelling; keep this label
   * alongside the text entry to preserve its original source spelling.
   */
  toReference(location: { book: BibleBook; chapter: number }): Reference {
    const { book, chapter } = location;
    const start = new VerseRef({
      book,
      chapter,
      verse: this.startVerse,
      subdivision: this.startSubdivision,
    });
    if (this.endVerse === null) return start;
    return new VerseRangeRef(
      start,
      new VerseRef({ book, chapter, verse: this.endVerse, subdivision: this.endSubdivision }),
    );
  }

  /**
   * Labels are equal when their exact `source` spelling is equal, as the
   * shared specification requires, so `5a`, `5A` and ` 5a` are three
   * different labels. Compare {@link displayString} to ask whether two labels
   * name the same verses.
   */
  equals(other: unknown): boolean {
    return other instanceof VerseLabel && this.source === other.source;
  }

  /** Serializes the exact source label without expanding a combined entry. */
  toJSON(): { label: string } {
    return { label: this.source };
  }

  /** The same text as {@link displayString}. */
  toString(): string {
    return this.displayString;
  }
}

function parseNormalized(source: string, normalized: string): VerseLabel {
  if (normalized.length === 0) {
    throw new ReferenceParseError("empty_reference", "verse label is empty");
  }
  const match = LABEL.exec(normalized);
  if (match === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      "expected a verse label such as 3-4, 5a, or 5a-5b",
    );
  }
  const start = parseVerseToken(match[1] as string, "verse");
  const end = match[2] === undefined ? null : parseVerseToken(match[2], "end verse");
  if (
    end !== null &&
    (start.verse > end.verse ||
      (start.verse === end.verse && (start.subdivision ?? "") >= (end.subdivision ?? "")))
  ) {
    throw new ReferenceParseError(
      "same_book_range_not_ascending",
      "verse label end must come after its start",
    );
  }
  return new VerseLabel(
    CONSTRUCT,
    source,
    start.verse,
    start.subdivision,
    end?.verse ?? null,
    end?.subdivision ?? null,
  );
}
