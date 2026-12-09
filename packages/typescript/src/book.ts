import { BibleBookError } from "./errors.js";
import { BOOK_ROWS, type BibleBookName } from "./generated/books.js";
import { trim } from "./text.js";

export type { BibleBookName, BookTermTable } from "./generated/books.js";

const CONSTRUCT = Symbol("BibleBook");

/**
 * One of the 83 supported Bible books.
 *
 * The inventory covers the Protestant canon, the Catholic deuterocanonical
 * books and additional Eastern Orthodox books. It is not a claim that every
 * edition includes every book. Instances are frozen singletons, so two books
 * are the same book exactly when they are `===`.
 *
 * ```ts
 * Books.john.fullName; // "John"
 * Books.john.abbreviation; // "jo"
 * BibleBook.fromAbbreviation("mt"); // Books.matthew
 * ```
 */
export class BibleBook {
  /** Position in canonical order, starting at 0. */
  readonly index: number;

  /** The camelCase name, such as `john` or `firstSamuel`. */
  readonly name: BibleBookName;

  /** The compact code, such as `gn`, `mt` or `jo`. */
  readonly abbreviation: string;

  /** The English name, such as `Genesis` or `1 Samuel`. */
  readonly fullName: string;

  /** The case-sensitive OSIS book identifier, such as `John` or `1Cor`. */
  readonly osisIdentifier: string;

  /** The case-sensitive USFM book identifier, such as `JHN` or `1CO`. */
  readonly usfmIdentifier: string;

  /** @internal */
  constructor(
    token: symbol,
    index: number,
    name: BibleBookName,
    abbreviation: string,
    fullName: string,
    osisIdentifier: string,
    usfmIdentifier: string,
  ) {
    if (token !== CONSTRUCT) throw new TypeError("BibleBook cannot be constructed; use Books");
    this.index = index;
    this.name = name;
    this.abbreviation = abbreviation;
    this.fullName = fullName;
    this.osisIdentifier = osisIdentifier;
    this.usfmIdentifier = usfmIdentifier;
    Object.freeze(this);
  }

  /** Every book in canonical order. */
  static get values(): readonly BibleBook[] {
    return ALL_BOOKS;
  }

  /**
   * Returns the book for a compact code, ignoring case.
   *
   * Only compact codes are accepted: `gn`, `mt`, `jo`, `jon` (Jonah; the
   * earlier code `jn` is still accepted). Use
   * {@link ReferenceParser.tryParseBook} for names and abbreviations as
   * people type them.
   *
   * @throws {BibleBookError} when the code is not recognized.
   */
  static fromAbbreviation(abbreviation: string): BibleBook {
    const book = BibleBook.tryFromAbbreviation(abbreviation);
    if (book === null) throw new BibleBookError();
    return book;
  }

  /** Like {@link BibleBook.fromAbbreviation}, but returns `null` for an unknown code. */
  static tryFromAbbreviation(abbreviation: string): BibleBook | null {
    return BOOKS_BY_ABBREVIATION.get(String(abbreviation).toLowerCase()) ?? null;
  }

  /**
   * Resolves an exact, case-sensitive OSIS book identifier such as `1Cor`.
   *
   * @throws {RangeError} when the identifier is not a canonical OSIS book.
   */
  static fromOsisIdentifier(identifier: string): BibleBook {
    const book = BOOKS_BY_OSIS.get(identifier);
    if (book === undefined) {
      throw new RangeError(`unknown or non-canonical OSIS book identifier: ${identifier}`);
    }
    return book;
  }

  /**
   * Resolves an exact, case-sensitive USFM book identifier such as `1CO`.
   *
   * @throws {RangeError} when the identifier is not a canonical USFM book.
   */
  static fromUsfmIdentifier(identifier: string): BibleBook {
    const book = BOOKS_BY_USFM.get(identifier);
    if (book === undefined) {
      throw new RangeError(`unknown or non-canonical USFM book identifier: ${identifier}`);
    }
    return book;
  }

  /** The compact code. */
  toString(): string {
    return this.abbreviation;
  }

  /** Serializes as the compact code. */
  toJSON(): string {
    return this.abbreviation;
  }
}

const ALL_BOOKS: readonly BibleBook[] = Object.freeze(
  BOOK_ROWS.map(
    ([name, code, fullName, osis, usfm], index) =>
      new BibleBook(CONSTRUCT, index, name, code, fullName, osis, usfm),
  ),
);

/**
 * Every book by its camelCase name.
 *
 * ```ts
 * Books.john; // John
 * Books.firstCorinthians; // 1 Corinthians
 * ```
 */
export const Books: { readonly [Name in BibleBookName]: BibleBook } = Object.freeze(
  Object.fromEntries(ALL_BOOKS.map((book) => [book.name, book])),
) as { readonly [Name in BibleBookName]: BibleBook };

/**
 * Compact codes written by earlier versions that now read differently.
 *
 * Jonah's code was `jn` before it became `jon`. As a stored code, such as a
 * JSON `book` value or a {@link BibleBook.fromAbbreviation} argument, `jn`
 * still means Jonah so that existing data keeps loading. Typed text is
 * different: the reference parsers read `Jn 3:16` as John.
 */
export const legacyBookAbbreviations: Readonly<Record<string, BibleBook>> = Object.freeze({
  jn: Books.jonah,
});

const BOOKS_BY_ABBREVIATION = new Map<string, BibleBook>([
  ...ALL_BOOKS.map((book) => [book.abbreviation, book] as const),
  ...Object.entries(legacyBookAbbreviations),
]);

const BOOKS_BY_OSIS = new Map(ALL_BOOKS.map((book) => [book.osisIdentifier, book]));
const BOOKS_BY_USFM = new Map(ALL_BOOKS.map((book) => [book.usfmIdentifier, book]));

// Built once; the first book in canonical order keeps a shared spelling.
const BOOKS_BY_JSON_NAME = (() => {
  const lookup = new Map<string, BibleBook>();
  for (const book of ALL_BOOKS) {
    for (const name of [book.abbreviation, book.name, book.fullName]) {
      const key = name.toLowerCase();
      if (!lookup.has(key)) lookup.set(key, book);
    }
  }
  // Data stored by earlier versions keeps its meaning.
  for (const [code, book] of Object.entries(legacyBookAbbreviations)) {
    if (!lookup.has(code)) lookup.set(code, book);
  }
  return lookup;
})();

/**
 * Reads a stored `book` value: a compact code, camelCase name or English name.
 *
 * @internal
 */
export function bookFromStoredName(value: string): BibleBook | null {
  return BOOKS_BY_JSON_NAME.get(trim(value).toLowerCase()) ?? null;
}

/**
 * A book given either as a {@link BibleBook} or as its compact code.
 */
export type BookInput = BibleBook | string;

/**
 * Resolves a {@link BookInput}.
 *
 * @throws {BibleBookError} when a string is not a known compact code.
 * @internal
 */
export function resolveBook(input: BookInput): BibleBook {
  if (input instanceof BibleBook) return input;
  if (typeof input === "string") return BibleBook.fromAbbreviation(input);
  throw new TypeError("expected a BibleBook or a compact book code");
}
