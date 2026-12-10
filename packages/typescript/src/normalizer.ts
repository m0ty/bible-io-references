// Dependency-free Unicode normalization for Bible-reference input.
//
// This is deliberately a small, reference-syntax-oriented normalization
// rather than general Unicode NFKD normalization. It keeps letter case and
// whitespace runs unchanged.

import { trim } from "./text.js";

/** A half-open UTF-16 source span `[start, end)`. */
export interface ReferenceInputSpan {
  /** Inclusive UTF-16 start offset. */
  readonly start: number;
  /** Exclusive UTF-16 end offset. */
  readonly end: number;
}

/**
 * Returns `input` with common compatibility characters normalized.
 *
 * Fullwidth forms and Arabic-Indic digits become ASCII, dash, colon, comma,
 * semicolon and space variants become their ASCII forms, and combining
 * marks, vocalization marks and invisible direction controls are removed.
 *
 * ```ts
 * normalizeReferenceInput("John ٣：١٦"); // "John 3:16"
 * ```
 */
export function normalizeReferenceInput(input: string): string {
  return isAlreadyNormalized(input) ? input : normalizeReferenceInputDetailed(input).normalizedText;
}

const LINE_WHITESPACE = /[\t-\r\u0085\u2028\u2029]/g;

/**
 * Normalizes `input` for parsing: surrounding whitespace is removed and every
 * other whitespace character becomes a plain space, so the grammar only ever
 * sees U+0020.
 *
 * @internal
 */
export function normalizeForParsing(input: string): string {
  return trim(normalizeReferenceInput(input).replace(LINE_WHITESPACE, " "));
}

/**
 * Normalizes `input` and keeps the UTF-16 source span of every output code
 * unit, so that a position in the normalized text can be mapped back.
 */
export function normalizeReferenceInputDetailed(input: string): ReferenceInputNormalization {
  let output = "";
  const starts: number[] = [];
  const ends: number[] = [];
  let pendingRemovedStart = -1;
  let lastEmissionStart = 0;
  let offset = 0;

  while (offset < input.length) {
    const value = codePointAt(input, offset);
    const sourceEnd = offset + (value > 0xffff ? 2 : 1);

    if (isRemovedCodePoint(value)) {
      if (starts.length === 0) {
        if (pendingRemovedStart < 0) pendingRemovedStart = offset;
      } else {
        for (let i = lastEmissionStart; i < ends.length; i++) ends[i] = sourceEnd;
      }
      offset = sourceEnd;
      continue;
    }

    const normalized = normalizeCodePoint(value);
    const sourceStart = pendingRemovedStart >= 0 ? pendingRemovedStart : offset;
    pendingRemovedStart = -1;
    lastEmissionStart = starts.length;
    if (normalized > 0xffff) {
      output += String.fromCodePoint(normalized);
      starts.push(sourceStart, sourceStart);
      ends.push(sourceEnd, sourceEnd);
    } else {
      output += String.fromCharCode(normalized);
      starts.push(sourceStart);
      ends.push(sourceEnd);
    }
    offset = sourceEnd;
  }

  return new ReferenceInputNormalization(input, output, starts, ends);
}

/** The normalized input and its UTF-16 mapping back to the original text. */
export class ReferenceInputNormalization {
  /** The text as it was given. */
  readonly originalText: string;

  /** Syntax-normalized text. Letter case and whitespace runs are preserved. */
  readonly normalizedText: string;

  readonly #starts: readonly number[];
  readonly #ends: readonly number[];

  /** @internal */
  constructor(
    originalText: string,
    normalizedText: string,
    starts: readonly number[],
    ends: readonly number[],
  ) {
    this.originalText = originalText;
    this.normalizedText = normalizedText;
    this.#starts = starts;
    this.#ends = ends;
    Object.freeze(this);
  }

  /**
   * One original source span per UTF-16 code unit in {@link normalizedText}.
   *
   * Both halves of a surrogate pair point to the complete original scalar.
   * Removed marks are attached to the nearest preceding emitted scalar, or
   * to the first scalar when they occur at the beginning of the input.
   */
  get sourceSpans(): ReferenceInputSpan[] {
    return this.#starts.map((start, index) => ({ start, end: this.#ends[index] as number }));
  }

  /** Whether normalization changed the input text. */
  get changed(): boolean {
    return this.normalizedText !== this.originalText;
  }

  /** The number of UTF-16 code units in {@link normalizedText}. */
  get normalizedLength(): number {
    return this.normalizedText.length;
  }

  /**
   * Maps normalized UTF-16 `[start, end)` to its exact original source span.
   *
   * A non-empty span that includes a normalized surrogate code unit maps to
   * the complete source scalar. Removed controls and marks between selected
   * output characters are included in the returned span.
   *
   * @throws {RangeError} when the offsets are outside the normalized text or
   * `end` is less than `start`.
   */
  mapNormalizedSpan(start: number, end: number): ReferenceInputSpan {
    const length = this.normalizedText.length;
    if (!Number.isInteger(start) || start < 0 || start > length) {
      throw new RangeError(`start must be between 0 and ${length}: ${start}`);
    }
    if (!Number.isInteger(end) || end < 0 || end > length) {
      throw new RangeError(`end must be between 0 and ${length}: ${end}`);
    }
    if (end < start) throw new RangeError("end must not be less than start");

    const starts = this.#starts;
    const ends = this.#ends;
    if (start < end) {
      return { start: starts[start] as number, end: ends[end - 1] as number };
    }
    if (starts.length === 0) {
      // The only normalized span is empty. When normalization removed the
      // complete input, preserving that source extent is more useful than
      // silently losing it (and makes full-input mapping lossless).
      return { start: 0, end: this.originalText.length };
    }
    const offset =
      start === starts.length ? (ends[ends.length - 1] as number) : (starts[start] as number);
    return { start: offset, end: offset };
  }

  /** Returns the original source text represented by normalized `[start, end)`. */
  originalTextFor(start: number, end: number): string {
    const span = this.mapNormalizedSpan(start, end);
    return this.originalText.substring(span.start, span.end);
  }
}

/**
 * Whether normalization would return `input` unchanged.
 *
 * Most input is plain text, and parsers normalize every candidate, so this
 * avoids building source spans that the caller would then discard.
 */
function isAlreadyNormalized(input: string): boolean {
  let offset = 0;
  while (offset < input.length) {
    // ASCII is never removed or replaced.
    if (input.charCodeAt(offset) < 0x80) {
      offset++;
      continue;
    }
    const value = codePointAt(input, offset);
    if (isRemovedCodePoint(value) || normalizeCodePoint(value) !== value) return false;
    offset += value > 0xffff ? 2 : 1;
  }
  return true;
}

// A lone surrogate is returned as its own code unit.
function codePointAt(input: string, offset: number): number {
  const first = input.charCodeAt(offset);
  if (first >= 0xd800 && first <= 0xdbff && offset + 1 < input.length) {
    const second = input.charCodeAt(offset + 1);
    if (second >= 0xdc00 && second <= 0xdfff) {
      return 0x10000 + ((first - 0xd800) << 10) + second - 0xdc00;
    }
  }
  return first;
}

function normalizeCodePoint(value: number): number {
  // Fullwidth ASCII forms.
  if (value >= 0xff01 && value <= 0xff5e) return value - 0xfee0;

  // Arabic-Indic and Eastern Arabic/Persian digits.
  if (value >= 0x0660 && value <= 0x0669) return 0x30 + value - 0x0660;
  if (value >= 0x06f0 && value <= 0x06f9) return 0x30 + value - 0x06f0;

  if (isComma(value)) return 0x2c;
  if (isSemicolon(value)) return 0x3b;
  if (isColon(value)) return 0x3a;
  if (isDash(value)) return 0x2d;
  if (isSpace(value)) return 0x20;
  return value;
}

const isComma = (value: number): boolean =>
  value === 0x060c ||
  value === 0x3001 ||
  value === 0xfe10 ||
  value === 0xfe11 ||
  value === 0xfe50 ||
  value === 0xfe51 ||
  value === 0xff64;

const isSemicolon = (value: number): boolean =>
  value === 0x061b || value === 0xfe14 || value === 0xfe54;

const isColon = (value: number): boolean =>
  value === 0x2236 || value === 0xfe13 || value === 0xfe55;

const isDash = (value: number): boolean =>
  value === 0x05be ||
  (value >= 0x2010 && value <= 0x2015) ||
  value === 0x2212 ||
  value === 0x2e3a ||
  value === 0x2e3b ||
  value === 0xfe58 ||
  value === 0xfe63;

const isSpace = (value: number): boolean =>
  value === 0x00a0 ||
  value === 0x1680 ||
  (value >= 0x2000 && value <= 0x200a) ||
  value === 0x202f ||
  value === 0x205f ||
  value === 0x3000;

const isRemovedCodePoint = (value: number): boolean =>
  isBidiControl(value) ||
  isInvisibleFormat(value) ||
  isVariationSelector(value) ||
  isCombiningDiacritic(value) ||
  isHebrewMark(value) ||
  isArabicMark(value);

/** @internal */
export const isBidiControl = (value: number): boolean =>
  value === 0x061c ||
  value === 0x200e ||
  value === 0x200f ||
  (value >= 0x202a && value <= 0x202e) ||
  (value >= 0x2066 && value <= 0x206f);

const isInvisibleFormat = (value: number): boolean =>
  value === 0x00ad ||
  value === 0x180e ||
  (value >= 0x200b && value <= 0x200d) ||
  value === 0x2060 ||
  value === 0xfeff;

const isVariationSelector = (value: number): boolean =>
  (value >= 0xfe00 && value <= 0xfe0f) || (value >= 0xe0100 && value <= 0xe01ef);

const isCombiningDiacritic = (value: number): boolean =>
  (value >= 0x0300 && value <= 0x036f) ||
  (value >= 0x1dc0 && value <= 0x1dff) ||
  (value >= 0x20d0 && value <= 0x20ff) ||
  (value >= 0xfe20 && value <= 0xfe2f);

const isHebrewMark = (value: number): boolean =>
  (value >= 0x0591 && value <= 0x05bd) ||
  value === 0x05bf ||
  (value >= 0x05c1 && value <= 0x05c2) ||
  (value >= 0x05c4 && value <= 0x05c5) ||
  value === 0x05c7;

const isArabicMark = (value: number): boolean =>
  (value >= 0x0610 && value <= 0x061a) ||
  (value >= 0x064b && value <= 0x065f) ||
  value === 0x0670 ||
  (value >= 0x06d6 && value <= 0x06dc) ||
  (value >= 0x06df && value <= 0x06e4) ||
  (value >= 0x06e7 && value <= 0x06e8) ||
  (value >= 0x06ea && value <= 0x06ed) ||
  (value >= 0x08d3 && value <= 0x08e1) ||
  (value >= 0x08e3 && value <= 0x08ff);
