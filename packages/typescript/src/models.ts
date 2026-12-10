import { BibleBook, bookFromStoredName } from "./book.js";
import { ReferenceFormatError } from "./errors.js";
import { ReferenceFormatter, type ReferenceFormatOptions } from "./formatter.js";
import type { LanguageInput } from "./language.js";
import { maxReferenceChapterNumber, maxReferenceVerseNumber } from "./parse-support.js";
import type { ParseResult } from "./parse-result.js";
import { standardPassageParser, standardReferenceParser } from "./parser.js";
import { trim } from "./text.js";

/** Options accepted by every parsing entry point. */
export interface ParseOptions {
  /**
   * The language of the book names, as a {@link BibleLanguage} or a code such
   * as `"es"`. Omit it, or pass `"auto"`, to detect the language.
   */
  language?: LanguageInput | null;
}

/** The stable JSON form of a {@link VerseRef}. `subdivision` is absent for a whole verse. */
export interface VerseRefJson {
  type: "verse";
  book: string;
  chapter: number;
  verse: number;
  subdivision?: string;
}

/** The stable JSON form of a {@link VerseRangeRef}. */
export interface VerseRangeRefJson {
  type: "range";
  start: VerseRefJson;
  end: VerseRefJson;
}

/** The stable JSON form of a {@link Reference}. */
export type ReferenceJson = VerseRefJson | VerseRangeRefJson;

/** The stable JSON form of a {@link BookPassage}. */
export interface BookPassageJson {
  type: "book";
  book: string;
}

/** The stable JSON form of a {@link ChapterPassage}. */
export interface ChapterPassageJson {
  type: "chapter";
  book: string;
  startChapter: number;
  endChapter: number | null;
}

/** The stable JSON form of a {@link VersePassage}. */
export interface VersePassageJson {
  type: "verses";
  selections: ReferenceJson[];
}

/** The stable JSON form of a {@link PassageSequence}. */
export interface PassageSequenceJson {
  type: "sequence";
  passages: PassageJson[];
}

/** The stable JSON form of a {@link Passage}. */
export type PassageJson =
  BookPassageJson | ChapterPassageJson | VersePassageJson | PassageSequenceJson;

const SUBDIVISION = /^[a-z]$/;

function checkNumber(value: number, component: string, maximum: number): void {
  if (!Number.isInteger(value) || value < 1 || value > maximum) {
    throw new RangeError(`${component} must be an integer between 1 and ${maximum}: ${value}`);
  }
}

function checkBook(book: unknown): asserts book is BibleBook {
  if (!(book instanceof BibleBook)) throw new TypeError("book must be a BibleBook");
}

function jsonObject(value: unknown, component: string): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new ReferenceFormatError(`"${component}" must be an object`);
  }
  return value as Record<string, unknown>;
}

function intFromJson(json: Record<string, unknown>, key: string): number {
  const value = json[key];
  if (typeof value !== "number" || !Number.isInteger(value)) {
    throw new ReferenceFormatError(`"${key}" must be an integer`);
  }
  return value;
}

function bookFromJson(value: unknown): BibleBook {
  if (value instanceof BibleBook) return value;
  if (typeof value !== "string" || trim(value).length === 0) {
    throw new ReferenceFormatError('"book" must be a non-empty string');
  }
  const book = bookFromStoredName(value);
  if (book === null) throw new ReferenceFormatError(`unknown Bible book: ${value}`);
  return book;
}

function verseToOsis(verse: VerseRef): string {
  return (
    `${verse.book.osisIdentifier}.${verse.chapter}.${verse.verse}` +
    (verse.subdivision === null ? "" : `!${verse.subdivision}`)
  );
}

function verseToUsfm(verse: VerseRef): string {
  return `${verse.book.usfmIdentifier} ${verse.chapter}:${verse.verseLabel}`;
}

abstract class ReferenceBase {
  /** A human-readable English form of this reference. */
  abstract get displayString(): string;

  /**
   * Formats this reference with localized long or short book names.
   *
   * ```ts
   * Reference.parse("John 3:16").format({ language: "es" }); // "Juan 3:16"
   * ```
   */
  format(options?: ReferenceFormatOptions): string {
    return new ReferenceFormatter(options).format(this as unknown as Reference);
  }

  /** The same text as {@link displayString}. */
  toString(): string {
    return this.displayString;
  }
}

/**
 * A reference to a single Bible verse.
 *
 * Instances are immutable. They describe a location; they do not check that
 * the verse exists in a particular edition.
 *
 * ```ts
 * const verse = VerseRef.parse("John 3:16");
 * verse.book.fullName; // "John"
 * verse.chapter; // 3
 * verse.verse; // 16
 * ```
 */
export class VerseRef extends ReferenceBase {
  /** Discriminates a verse from a range. */
  readonly type = "verse" as const;

  /** The Bible book containing this verse. */
  readonly book: BibleBook;

  /** The chapter number, starting at 1. */
  readonly chapter: number;

  /** The verse number within the chapter, starting at 1. */
  readonly verse: number;

  /**
   * An optional verse subdivision: one lowercase letter `a`-`z`, or `null`.
   * For `John 1:5a`, `verse` is `5` and `subdivision` is `"a"`.
   */
  readonly subdivision: string | null;

  /**
   * Creates a verse reference.
   *
   * @throws {RangeError} when the chapter or verse is not an integer in
   * 1..999, or the subdivision is not one lowercase letter.
   */
  constructor(init: {
    book: BibleBook;
    chapter: number;
    verse: number;
    subdivision?: string | null;
  }) {
    super();
    checkBook(init.book);
    checkNumber(init.chapter, "chapter", maxReferenceChapterNumber);
    checkNumber(init.verse, "verse", maxReferenceVerseNumber);
    const subdivision = init.subdivision ?? null;
    if (
      subdivision !== null &&
      (typeof subdivision !== "string" || !SUBDIVISION.test(subdivision))
    ) {
      throw new RangeError(`subdivision must be one lowercase letter a-z: ${String(subdivision)}`);
    }
    this.book = init.book;
    this.chapter = init.chapter;
    this.verse = init.verse;
    this.subdivision = subdivision;
    Object.freeze(this);
  }

  /**
   * Parses a single verse such as `John 3:16` or `John 3.16`.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  static parse(text: string, options?: ParseOptions): VerseRef {
    return standardReferenceParser().parseVerse(text, options);
  }

  /** Parses a single verse, returning `null` instead of throwing for invalid input. */
  static tryParse(text: string, options?: ParseOptions): VerseRef | null {
    return standardReferenceParser().tryParseVerse(text, options);
  }

  /** Parses a single verse into an explicit success or failure value. */
  static parseResult(text: string, options?: ParseOptions): ParseResult<VerseRef> {
    return standardReferenceParser().parseVerseResult(text, options);
  }

  /**
   * Restores a verse reference produced by {@link VerseRef.toJSON}.
   *
   * @throws {ReferenceFormatError} when the value does not have that shape.
   * @throws {RangeError} when a coordinate is out of range.
   */
  static fromJSON(json: unknown): VerseRef {
    const object = jsonObject(json, "reference");
    const book = bookFromJson(object["book"]);
    const chapter = intFromJson(object, "chapter");
    const verse = intFromJson(object, "verse");
    const subdivision = object["subdivision"];
    if (subdivision != null && typeof subdivision !== "string") {
      throw new ReferenceFormatError('"subdivision" must be a string or null');
    }
    return new VerseRef({ book, chapter, verse, subdivision: subdivision ?? null });
  }

  /** The verse number with its subdivision, such as `5` or `5a`. */
  get verseLabel(): string {
    return `${this.verse}${this.subdivision ?? ""}`;
  }

  get displayString(): string {
    return `${this.book.fullName} ${this.chapter}:${this.verseLabel}`;
  }

  /** The OSIS identifier, such as `John.3.16` or `John.1.5!a`. */
  get osisIdentifier(): string {
    return verseToOsis(this);
  }

  /** The USFM reference, such as `JHN 3:16` or `JHN 1:5a`. */
  get usfmIdentifier(): string {
    return verseToUsfm(this);
  }

  /**
   * Copies this verse with some fields replaced. Pass `subdivision: null` to
   * clear the subdivision; leaving it out keeps it.
   */
  copyWith(changes: {
    book?: BibleBook;
    chapter?: number;
    verse?: number;
    subdivision?: string | null;
  }): VerseRef {
    return new VerseRef({
      book: changes.book ?? this.book,
      chapter: changes.chapter ?? this.chapter,
      verse: changes.verse ?? this.verse,
      subdivision: changes.subdivision === undefined ? this.subdivision : changes.subdivision,
    });
  }

  /**
   * Orders by book, chapter, verse, then subdivision (`5 < 5a < 5b < 6`).
   * Returns a negative number, zero or a positive number, so it can be passed
   * to `Array.prototype.sort`. This orders identifiers; it is not a test of
   * text containment.
   */
  compareTo(other: VerseRef): number {
    if (this.book !== other.book) return this.book.index - other.book.index;
    if (this.chapter !== other.chapter) return this.chapter - other.chapter;
    if (this.verse !== other.verse) return this.verse - other.verse;
    const left = this.subdivision ?? "";
    const right = other.subdivision ?? "";
    return left === right ? 0 : left < right ? -1 : 1;
  }

  /** Whether `other` is a verse with the same book, chapter, verse and subdivision. */
  equals(other: unknown): boolean {
    return (
      other instanceof VerseRef &&
      this.book === other.book &&
      this.chapter === other.chapter &&
      this.verse === other.verse &&
      this.subdivision === other.subdivision
    );
  }

  /** Converts this verse to its stable JSON form. Used by `JSON.stringify`. */
  toJSON(): VerseRefJson {
    const json: VerseRefJson = {
      type: "verse",
      book: this.book.abbreviation,
      chapter: this.chapter,
      verse: this.verse,
    };
    if (this.subdivision !== null) json.subdivision = this.subdivision;
    return json;
  }
}

/**
 * A reference to a range of verses, from a start verse to a later end verse.
 *
 * The range can span chapters, and even books. Instances are immutable.
 *
 * ```ts
 * const range = VerseRangeRef.parse("John 3:16-17");
 * range.start.displayString; // "John 3:16"
 * range.end.displayString; // "John 3:17"
 * ```
 */
export class VerseRangeRef extends ReferenceBase {
  /** Discriminates a range from a verse. */
  readonly type = "range" as const;

  /** The first verse in the range, inclusive. */
  readonly start: VerseRef;

  /** The last verse in the range, inclusive. */
  readonly end: VerseRef;

  /**
   * Creates an ascending range.
   *
   * @throws {RangeError} when `end` does not come after `start`.
   */
  constructor(start: VerseRef, end: VerseRef) {
    super();
    if (!(start instanceof VerseRef) || !(end instanceof VerseRef)) {
      throw new TypeError("start and end must be VerseRef values");
    }
    if (start.compareTo(end) >= 0) throw new RangeError("end must come after start");
    this.start = start;
    this.end = end;
    Object.freeze(this);
  }

  /**
   * Parses a range such as `John 3:16-17`, `John 3:16-4:1` or
   * `John 21:25-Acts 1:2`. Hyphens, en dashes and em dashes are accepted.
   *
   * @throws {ReferenceParseError} when parsing fails or the range is not ascending.
   */
  static parse(text: string, options?: ParseOptions): VerseRangeRef {
    return standardReferenceParser().parseRange(text, options);
  }

  /** Parses a range, returning `null` instead of throwing for invalid input. */
  static tryParse(text: string, options?: ParseOptions): VerseRangeRef | null {
    return standardReferenceParser().tryParseRange(text, options);
  }

  /** Parses a range into an explicit success or failure value. */
  static parseResult(text: string, options?: ParseOptions): ParseResult<VerseRangeRef> {
    return standardReferenceParser().parseRangeResult(text, options);
  }

  /**
   * Restores a range produced by {@link VerseRangeRef.toJSON}.
   *
   * @throws {ReferenceFormatError} when the value does not have that shape.
   * @throws {RangeError} when a coordinate is out of range or the range is not ascending.
   */
  static fromJSON(json: unknown): VerseRangeRef {
    const object = jsonObject(json, "reference");
    return new VerseRangeRef(
      VerseRef.fromJSON(jsonObject(object["start"], "start")),
      VerseRef.fromJSON(jsonObject(object["end"], "end")),
    );
  }

  get displayString(): string {
    const { start, end } = this;
    const head = `${start.book.fullName} ${start.chapter}:${start.verseLabel}`;
    if (start.book !== end.book) {
      return `${head}-${end.book.fullName} ${end.chapter}:${end.verseLabel}`;
    }
    if (start.chapter === end.chapter) return `${head}-${end.verseLabel}`;
    return `${head}-${end.chapter}:${end.verseLabel}`;
  }

  /**
   * The OSIS identifier. Ranges repeat both full endpoints, as in
   * `2Cor.6.14-2Cor.7.1`.
   */
  get osisIdentifier(): string {
    return `${verseToOsis(this.start)}-${verseToOsis(this.end)}`;
  }

  /**
   * The USFM reference. Same-book ranges use the compact official form, such
   * as `JHN 3:16-17` or `JHN 3:16-4:1`.
   *
   * For a range spanning books this package writes `JHN-ACT 21:25-1:2`. USFM
   * defines the `BOOK-BOOK` prefix for book ranges but no coordinate-pair
   * form for a cross-book verse range, so the two coordinate groups are a
   * documented, reversible extension.
   */
  get usfmIdentifier(): string {
    const { start, end } = this;
    if (start.book !== end.book) {
      return (
        `${start.book.usfmIdentifier}-${end.book.usfmIdentifier} ` +
        `${start.chapter}:${start.verseLabel}-${end.chapter}:${end.verseLabel}`
      );
    }
    const head = `${start.book.usfmIdentifier} ${start.chapter}:${start.verseLabel}`;
    if (start.chapter === end.chapter) return `${head}-${end.verseLabel}`;
    return `${head}-${end.chapter}:${end.verseLabel}`;
  }

  /** Returns a checked copy with the given endpoints replaced. */
  copyWith(changes: { start?: VerseRef; end?: VerseRef }): VerseRangeRef {
    return new VerseRangeRef(changes.start ?? this.start, changes.end ?? this.end);
  }

  /** Whether `other` is a range with equal endpoints. */
  equals(other: unknown): boolean {
    return (
      other instanceof VerseRangeRef && this.start.equals(other.start) && this.end.equals(other.end)
    );
  }

  /** Converts this range to its stable JSON form. Used by `JSON.stringify`. */
  toJSON(): VerseRangeRefJson {
    return { type: "range", start: this.start.toJSON(), end: this.end.toJSON() };
  }
}

/**
 * A single verse or a verse range. Check `type` to tell them apart:
 *
 * ```ts
 * const reference = Reference.parse("John 3:16-17");
 * if (reference.type === "range") console.log(reference.end.verse); // 17
 * ```
 */
export type Reference = VerseRef | VerseRangeRef;

/** Parsing and JSON entry points for a {@link Reference} of either kind. */
export const Reference = Object.freeze({
  /**
   * Parses a verse or a range, deciding which from the text.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parse(text: string, options?: ParseOptions): Reference {
    return standardReferenceParser().parse(text, options);
  },

  /** Parses a verse or range, returning `null` instead of throwing for invalid input. */
  tryParse(text: string, options?: ParseOptions): Reference | null {
    return standardReferenceParser().tryParse(text, options);
  },

  /** Parses a verse or range into an explicit success or failure value. */
  parseResult(text: string, options?: ParseOptions): ParseResult<Reference> {
    return standardReferenceParser().parseResult(text, options);
  },

  /**
   * Restores a reference produced by `toJSON`.
   *
   * @throws {ReferenceFormatError} when the value does not have that shape.
   */
  fromJSON(json: unknown): Reference {
    const object = jsonObject(json, "reference");
    switch (object["type"]) {
      case "verse":
        return VerseRef.fromJSON(object);
      case "range":
        return VerseRangeRef.fromJSON(object);
      default:
        throw new ReferenceFormatError(`unknown reference type: ${String(object["type"])}`);
    }
  },

  /** Whether `value` is a {@link VerseRef} or a {@link VerseRangeRef}. */
  isReference(value: unknown): value is Reference {
    return value instanceof VerseRef || value instanceof VerseRangeRef;
  },
});

abstract class PassageBase {
  /** A compact, canonical English form of this passage. */
  abstract get displayString(): string;

  /**
   * Formats this passage with localized long or short book names.
   *
   * ```ts
   * Passage.parse("John 3:16,18").format({ language: "es" }); // "Juan 3:16,18"
   * ```
   */
  format(options?: ReferenceFormatOptions): string {
    return new ReferenceFormatter(options).formatPassage(this as unknown as Passage);
  }

  /** The same text as {@link displayString}. */
  toString(): string {
    return this.displayString;
  }
}

/** A passage covering an entire Bible book. */
export class BookPassage extends PassageBase {
  /** Discriminates the kinds of passage. */
  readonly type = "book" as const;

  /** The book. */
  readonly book: BibleBook;

  constructor(book: BibleBook) {
    super();
    checkBook(book);
    this.book = book;
    Object.freeze(this);
  }

  /** Restores a book passage produced by {@link BookPassage.toJSON}. */
  static fromJSON(json: unknown): BookPassage {
    return new BookPassage(bookFromJson(jsonObject(json, "passage")["book"]));
  }

  get displayString(): string {
    return this.book.fullName;
  }

  /** The OSIS book identifier, such as `John`. */
  get osisIdentifier(): string {
    return this.book.osisIdentifier;
  }

  /** The USFM book identifier, such as `JHN`. */
  get usfmIdentifier(): string {
    return this.book.usfmIdentifier;
  }

  /** Whether `other` is a passage covering the same book. */
  equals(other: unknown): boolean {
    return other instanceof BookPassage && this.book === other.book;
  }

  /** Converts this passage to its stable JSON form. */
  toJSON(): BookPassageJson {
    return { type: "book", book: this.book.abbreviation };
  }
}

/** A passage covering one chapter or an inclusive range of chapters. */
export class ChapterPassage extends PassageBase {
  /** Discriminates the kinds of passage. */
  readonly type = "chapter" as const;

  /** The book. */
  readonly book: BibleBook;

  /** The first chapter. */
  readonly startChapter: number;

  /** The last chapter, inclusive, or `null` for a single chapter. */
  readonly endChapter: number | null;

  /**
   * Creates a chapter passage.
   *
   * @throws {RangeError} when a chapter is out of range or `endChapter` does
   * not come after `startChapter`.
   */
  constructor(book: BibleBook, startChapter: number, endChapter?: number | null) {
    super();
    checkBook(book);
    checkNumber(startChapter, "startChapter", maxReferenceChapterNumber);
    const end = endChapter ?? null;
    if (end !== null) {
      checkNumber(end, "endChapter", maxReferenceChapterNumber);
      if (end <= startChapter) throw new RangeError("endChapter must come after startChapter");
    }
    this.book = book;
    this.startChapter = startChapter;
    this.endChapter = end;
    Object.freeze(this);
  }

  /** Restores a chapter passage produced by {@link ChapterPassage.toJSON}. */
  static fromJSON(json: unknown): ChapterPassage {
    const object = jsonObject(json, "passage");
    const end = object["endChapter"];
    if (end != null && (typeof end !== "number" || !Number.isInteger(end))) {
      throw new ReferenceFormatError('"endChapter" must be an integer or null');
    }
    return new ChapterPassage(
      bookFromJson(object["book"]),
      intFromJson(object, "startChapter"),
      end ?? null,
    );
  }

  get displayString(): string {
    const start = `${this.book.fullName} ${this.startChapter}`;
    return this.endChapter === null ? start : `${start}-${this.endChapter}`;
  }

  /** The OSIS form, such as `John.3` or `John.3-John.4`. */
  get osisIdentifier(): string {
    const book = this.book.osisIdentifier;
    const start = `${book}.${this.startChapter}`;
    return this.endChapter === null ? start : `${start}-${book}.${this.endChapter}`;
  }

  /** The USFM form, such as `JHN 3` or `JHN 3-4`. */
  get usfmIdentifier(): string {
    const start = `${this.book.usfmIdentifier} ${this.startChapter}`;
    return this.endChapter === null ? start : `${start}-${this.endChapter}`;
  }

  /** Whether `other` covers the same chapters of the same book. */
  equals(other: unknown): boolean {
    return (
      other instanceof ChapterPassage &&
      this.book === other.book &&
      this.startChapter === other.startChapter &&
      this.endChapter === other.endChapter
    );
  }

  /** Converts this passage to its stable JSON form. */
  toJSON(): ChapterPassageJson {
    return {
      type: "chapter",
      book: this.book.abbreviation,
      startChapter: this.startChapter,
      endChapter: this.endChapter,
    };
  }
}

const referenceStart = (reference: Reference): VerseRef =>
  reference.type === "verse" ? reference : reference.start;

function compactSelection(reference: Reference, anchor: VerseRef): string {
  const start = referenceStart(reference);
  if (start.book !== anchor.book) return reference.displayString;
  const prefix =
    start.chapter === anchor.chapter ? start.verseLabel : `${start.chapter}:${start.verseLabel}`;
  if (reference.type === "verse") return prefix;
  const end = reference.end;
  if (end.book !== start.book) {
    return `${prefix}-${end.book.fullName} ${end.chapter}:${end.verseLabel}`;
  }
  if (end.chapter === start.chapter) return `${prefix}-${end.verseLabel}`;
  return `${prefix}-${end.chapter}:${end.verseLabel}`;
}

function compactUsfmSelection(selection: Reference, anchor: VerseRef): string {
  if (selection.type === "verse") {
    if (selection.book === anchor.book && selection.chapter === anchor.chapter) {
      return selection.verseLabel;
    }
  } else if (
    selection.start.book === anchor.book &&
    selection.end.book === anchor.book &&
    selection.start.chapter === anchor.chapter &&
    selection.end.chapter === anchor.chapter
  ) {
    return `${selection.start.verseLabel}-${selection.end.verseLabel}`;
  }
  return selection.usfmIdentifier;
}

/** One or more verse references belonging to one passage expression. */
export class VersePassage extends PassageBase {
  /** Discriminates the kinds of passage. */
  readonly type = "verses" as const;

  /** The verses and ranges, in source order. Frozen. */
  readonly selections: readonly Reference[];

  /**
   * Creates a verse passage.
   *
   * @throws {RangeError} when `selections` is empty.
   */
  constructor(selections: Iterable<Reference>) {
    super();
    const copy = [...selections];
    if (copy.length === 0) throw new RangeError("selections must contain at least one reference");
    for (const selection of copy) {
      if (!Reference.isReference(selection)) {
        throw new TypeError("selections must be VerseRef or VerseRangeRef values");
      }
    }
    this.selections = Object.freeze(copy);
    Object.freeze(this);
  }

  /** Restores a verse passage produced by {@link VersePassage.toJSON}. */
  static fromJSON(json: unknown): VersePassage {
    const values = jsonObject(json, "passage")["selections"];
    if (!Array.isArray(values)) throw new ReferenceFormatError('"selections" must be an array');
    return new VersePassage(
      values.map((value) => Reference.fromJSON(jsonObject(value, "selection"))),
    );
  }

  get displayString(): string {
    const first = this.selections[0] as Reference;
    const anchor = referenceStart(first);
    let output = first.displayString;
    for (const selection of this.selections.slice(1)) {
      output += `,${compactSelection(selection, anchor)}`;
    }
    return output;
  }

  /** The OSIS identifiers of every selection, separated by spaces. */
  get osisIdentifier(): string {
    return this.selections.map((selection) => selection.osisIdentifier).join(" ");
  }

  /**
   * The USFM form. Selections in the first selection's book and chapter use
   * compact comma notation, such as `JHN 3:16,18-20`; others are written in
   * full.
   */
  get usfmIdentifier(): string {
    const first = this.selections[0] as Reference;
    const anchor = referenceStart(first);
    let output = first.usfmIdentifier;
    for (const selection of this.selections.slice(1)) {
      output += `,${compactUsfmSelection(selection, anchor)}`;
    }
    return output;
  }

  /** Whether `other` has equal selections in the same order. */
  equals(other: unknown): boolean {
    return (
      other instanceof VersePassage &&
      this.selections.length === other.selections.length &&
      this.selections.every((selection, index) => selection.equals(other.selections[index]))
    );
  }

  /** Converts this passage to its stable JSON form. */
  toJSON(): VersePassageJson {
    return { type: "verses", selections: this.selections.map((selection) => selection.toJSON()) };
  }
}

/** A source-ordered sequence of passage expressions. */
export class PassageSequence extends PassageBase {
  /** Discriminates the kinds of passage. */
  readonly type = "sequence" as const;

  /** The passages, in source order. Frozen. */
  readonly passages: readonly Passage[];

  /**
   * Creates a sequence.
   *
   * @throws {RangeError} when `passages` is empty.
   */
  constructor(passages: Iterable<Passage>) {
    super();
    const copy = [...passages];
    if (copy.length === 0) throw new RangeError("passages must contain at least one passage");
    for (const passage of copy) {
      if (!Passage.isPassage(passage)) throw new TypeError("passages must be Passage values");
    }
    this.passages = Object.freeze(copy);
    Object.freeze(this);
  }

  /** Restores a sequence produced by {@link PassageSequence.toJSON}. */
  static fromJSON(json: unknown): PassageSequence {
    const values = jsonObject(json, "passage")["passages"];
    if (!Array.isArray(values)) throw new ReferenceFormatError('"passages" must be an array');
    return new PassageSequence(
      values.map((value) => Passage.fromJSON(jsonObject(value, "passage"))),
    );
  }

  get displayString(): string {
    return this.passages.map((passage) => passage.displayString).join("; ");
  }

  /** The OSIS identifiers of every passage, separated by spaces. */
  get osisIdentifier(): string {
    return this.passages.map((passage) => passage.osisIdentifier).join(" ");
  }

  /** The USFM forms of every passage, separated by `; `. */
  get usfmIdentifier(): string {
    return this.passages.map((passage) => passage.usfmIdentifier).join("; ");
  }

  /** Whether `other` has equal passages in the same order. */
  equals(other: unknown): boolean {
    return (
      other instanceof PassageSequence &&
      this.passages.length === other.passages.length &&
      this.passages.every((passage, index) => passage.equals(other.passages[index]))
    );
  }

  /** Converts this sequence to its stable JSON form. */
  toJSON(): PassageSequenceJson {
    return { type: "sequence", passages: this.passages.map((passage) => passage.toJSON()) };
  }
}

/**
 * A complete passage expression: a whole book, one or more chapters, a
 * selection of verses, or a sequence of those. Check `type` to tell them
 * apart.
 *
 * ```ts
 * const passage = Passage.parse("John 3:16,18-20; Acts 2");
 * if (passage.type === "sequence") console.log(passage.passages.length); // 2
 * ```
 */
export type Passage = BookPassage | ChapterPassage | VersePassage | PassageSequence;

/** Parsing and JSON entry points for a {@link Passage} of any kind. */
export const Passage = Object.freeze({
  /**
   * Parses a passage expression.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parse(text: string, options?: ParseOptions): Passage {
    return standardPassageParser().parse(text, options);
  },

  /** Parses a passage, returning `null` instead of throwing for invalid input. */
  tryParse(text: string, options?: ParseOptions): Passage | null {
    return standardPassageParser().tryParse(text, options);
  },

  /** Parses a passage into an explicit success or failure value. */
  parseResult(text: string, options?: ParseOptions): ParseResult<Passage> {
    return standardPassageParser().parseResult(text, options);
  },

  /**
   * Restores a passage produced by `toJSON`.
   *
   * @throws {ReferenceFormatError} when the value does not have that shape.
   */
  fromJSON(json: unknown): Passage {
    const object = jsonObject(json, "passage");
    switch (object["type"]) {
      case "book":
        return BookPassage.fromJSON(object);
      case "chapter":
        return ChapterPassage.fromJSON(object);
      case "verses":
        return VersePassage.fromJSON(object);
      case "sequence":
        return PassageSequence.fromJSON(object);
      default:
        throw new ReferenceFormatError(`unknown passage type: ${String(object["type"])}`);
    }
  },

  /** Whether `value` is one of the passage classes. */
  isPassage(value: unknown): value is Passage {
    return (
      value instanceof BookPassage ||
      value instanceof ChapterPassage ||
      value instanceof VersePassage ||
      value instanceof PassageSequence
    );
  },
});
