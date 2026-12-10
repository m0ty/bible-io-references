import { BibleBook, Books, resolveBook, type BookInput } from "./book.js";
import { buildLanguagePriority, ParserBookIndex, significantLength } from "./book-index.js";
import { ReferenceParseError } from "./errors.js";
import { BibleLanguage, Languages, type LanguageInput } from "./language.js";
import {
  BookPassage,
  ChapterPassage,
  PassageSequence,
  VersePassage,
  VerseRangeRef,
  VerseRef,
  type ParseOptions,
  type Passage,
  type Reference,
} from "./models.js";
import { normalizeForParsing } from "./normalizer.js";
import {
  parseFailure,
  parseSuccess,
  ReferenceBookTokenMatch,
  ReferenceParseMetadata,
  type ParseResult,
  type ReferenceAmbiguityPolicy,
  type ReferenceBookCandidate,
} from "./parse-result.js";
import {
  ensureReferenceIsNotEmpty,
  maxReferenceChapterNumber,
  maxReferenceVerseNumber,
  parseReferenceNumber,
  parseVerseToken,
} from "./parse-support.js";
import { collapseWhitespace, trim } from "./text.js";

/** Aliases mapped to books, as a plain object or a `Map`. */
export type BookAliasTable = Readonly<Record<string, BookInput>> | ReadonlyMap<string, BookInput>;

/** Options for {@link ReferenceParser}. */
export interface ReferenceParserOptions {
  /** Language-neutral aliases. They outrank the bundled aliases. */
  aliases?: BookAliasTable;
  /**
   * Aliases scoped to one language, keyed by language or language code. They
   * are considered only in auto mode or when that language is selected.
   */
  aliasesByLanguage?:
    Readonly<Record<string, BookAliasTable>> | ReadonlyMap<LanguageInput, BookAliasTable>;
  /** Languages tried first in auto mode. */
  preferredLanguages?: Iterable<LanguageInput>;
  /** What happens when an alias names several books. Defaults to `preferLanguagePriority`. */
  ambiguityPolicy?: ReferenceAmbiguityPolicy;
}

interface ParserState {
  readonly aliasesByLanguage: ReadonlyMap<BibleLanguage, ReadonlyMap<string, BibleBook>>;
  readonly ambiguityPolicy: ReferenceAmbiguityPolicy;
  readonly languagePriority: readonly BibleLanguage[];
  readonly bookIndex: ParserBookIndex;
}

interface Parsed<T> {
  readonly value: T;
  readonly metadata: ReferenceParseMetadata;
}

const STATES = new WeakMap<ReferenceParser, ParserState>();

function stateOf(parser: ReferenceParser): ParserState {
  const state = STATES.get(parser);
  if (state === undefined) throw new TypeError("expected a ReferenceParser");
  return state;
}

function aliasEntries(table: BookAliasTable): Map<string, BibleBook> {
  const entries = table instanceof Map ? table.entries() : Object.entries(table);
  const result = new Map<string, BibleBook>();
  for (const [alias, book] of entries as Iterable<[string, BookInput]>) {
    result.set(alias, resolveBook(book));
  }
  return result;
}

function concreteLanguage(input: LanguageInput, parameter: string): BibleLanguage {
  const language = typeof input === "string" ? BibleLanguage.parse(input) : input;
  if (!(language instanceof BibleLanguage)) {
    throw new TypeError(`${parameter} must contain BibleLanguage values or language codes`);
  }
  if (language === Languages.auto) {
    throw new RangeError(`${parameter}: auto is not a concrete language`);
  }
  return language;
}

/**
 * A configurable, reusable Bible-reference parser.
 *
 * Custom aliases are language-neutral and intentionally outrank bundled
 * aliases. `aliasesByLanguage` adds localized aliases that are considered
 * only in auto mode or when that language is explicitly selected.
 *
 * ```ts
 * const parser = new ReferenceParser({ aliases: { favorite: Books.john } });
 * parser.parse("favorite 3:16").displayString; // "John 3:16"
 * ```
 */
export class ReferenceParser {
  /** Language-neutral aliases that override bundled aliases. */
  readonly aliases: ReadonlyMap<string, BibleBook>;

  /** Caller-provided aliases scoped to a concrete language. */
  readonly aliasesByLanguage: ReadonlyMap<BibleLanguage, ReadonlyMap<string, BibleBook>>;

  /** Languages moved ahead of the default auto-detection order. */
  readonly preferredLanguages: readonly BibleLanguage[];

  /** The configured collision policy. */
  readonly ambiguityPolicy: ReferenceAmbiguityPolicy;

  /**
   * Creates a parser.
   *
   * @throws {RangeError} when `auto` is used as an alias language or a
   * preferred language, a language code is unknown, or an alias is empty.
   * @throws {BibleBookError} when an alias names an unknown compact code.
   */
  constructor(options: ReferenceParserOptions = {}) {
    const aliases = aliasEntries(options.aliases ?? {});
    const localized = new Map<BibleLanguage, Map<string, BibleBook>>();
    const source = options.aliasesByLanguage ?? {};
    const tables = source instanceof Map ? source.entries() : Object.entries(source);
    for (const [key, table] of tables as Iterable<[LanguageInput, BookAliasTable]>) {
      localized.set(concreteLanguage(key, "aliasesByLanguage"), aliasEntries(table));
    }
    const preferred: BibleLanguage[] = [];
    for (const input of options.preferredLanguages ?? []) {
      const language = concreteLanguage(input, "preferredLanguages");
      if (!preferred.includes(language)) preferred.push(language);
    }
    const ambiguityPolicy = options.ambiguityPolicy ?? "preferLanguagePriority";
    if (ambiguityPolicy !== "preferLanguagePriority" && ambiguityPolicy !== "reject") {
      throw new RangeError(`unknown ambiguity policy: ${String(ambiguityPolicy)}`);
    }

    this.aliases = aliases;
    this.aliasesByLanguage = localized;
    this.preferredLanguages = Object.freeze(preferred);
    this.ambiguityPolicy = ambiguityPolicy;
    STATES.set(this, {
      aliasesByLanguage: localized,
      ambiguityPolicy,
      languagePriority: buildLanguagePriority(preferred),
      bookIndex: new ParserBookIndex(aliases, localized),
    });
    Object.freeze(this);
  }

  /** The shared parser used by the static parsing entry points. */
  static get standard(): ReferenceParser {
    return standardReferenceParser();
  }

  /**
   * Parses a verse or range.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parse(text: string, options?: ParseOptions): Reference {
    return parseReference(stateOf(this), text, options?.language).value;
  }

  /** Parses a verse or range, returning `null` on failure. */
  tryParse(text: string, options?: ParseOptions): Reference | null {
    return this.parseResult(text, options).value ?? null;
  }

  /** Parses a verse or range without throwing. */
  parseResult(text: string, options?: ParseOptions): ParseResult<Reference> {
    return capture(() => parseReference(stateOf(this), text, options?.language));
  }

  /**
   * Parses a single verse.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parseVerse(text: string, options?: ParseOptions): VerseRef {
    return parseVerse(stateOf(this), text, options?.language).value;
  }

  /** Parses a single verse, returning `null` on failure. */
  tryParseVerse(text: string, options?: ParseOptions): VerseRef | null {
    return this.parseVerseResult(text, options).value ?? null;
  }

  /** Parses a single verse without throwing. */
  parseVerseResult(text: string, options?: ParseOptions): ParseResult<VerseRef> {
    return capture(() => parseVerse(stateOf(this), text, options?.language));
  }

  /**
   * Parses a verse range.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parseRange(text: string, options?: ParseOptions): VerseRangeRef {
    return parseRange(stateOf(this), text, options?.language).value;
  }

  /** Parses a verse range, returning `null` on failure. */
  tryParseRange(text: string, options?: ParseOptions): VerseRangeRef | null {
    return this.parseRangeResult(text, options).value ?? null;
  }

  /** Parses a verse range without throwing. */
  parseRangeResult(text: string, options?: ParseOptions): ParseResult<VerseRangeRef> {
    return capture(() => parseRange(stateOf(this), text, options?.language));
  }

  /**
   * Resolves a book name or abbreviation on its own, such as `1 Cor`.
   *
   * Returns `null` when `name` matches no book for the language, is
   * ambiguous under the `reject` policy, or the language is unsupported.
   */
  tryParseBook(name: string, options?: ParseOptions): BibleBook | null {
    try {
      const state = stateOf(this);
      const language = validateLanguage(state, options?.language);
      return resolveBookToken(state, name, language).selected.book;
    } catch (error) {
      if (error instanceof ReferenceParseError) return null;
      throw error;
    }
  }
}

let standardReference: ReferenceParser | undefined;
let standardPassage: PassageParser | undefined;

/** @internal */
export function standardReferenceParser(): ReferenceParser {
  return (standardReference ??= new ReferenceParser());
}

/** @internal */
export function standardPassageParser(): PassageParser {
  return (standardPassage ??= new PassageParser());
}

function capture<T>(operation: () => Parsed<T>): ParseResult<T> {
  try {
    const parsed = operation();
    return parseSuccess(parsed.value, parsed.metadata);
  } catch (error) {
    if (error instanceof ReferenceParseError) return parseFailure(error);
    throw error;
  }
}

const VERSE = /^\s*(.+?)\s*(\d+)\s*[:.]\s*(\d+[a-zA-Z]?)\s*$/;
const FLEXIBLE_RANGE = /^\s*(.+?)\s*(\d+)\s*[:.]\s*(\d+[a-zA-Z]?)\s*[-–—―]\s*(.+?)\s*$/;

/**
 * Runs a pattern whose first two groups are the book and the chapter, and
 * rejects a match that splits a number between them: the chapter is a whole
 * number, so `12:3` has no book. (A lookbehind would say the same, but older
 * Safari cannot compile one.)
 */
function matchBookAndChapter(pattern: RegExp, normalized: string): RegExpExecArray | null {
  const match = pattern.exec(normalized);
  if (match === null) return null;
  const book = match[1] as string;
  const splitsNumber =
    /[0-9]$/.test(book) && normalized.startsWith(book + (match[2] as string), match.index);
  return splitsNumber ? null : match;
}

const SAME_CHAPTER_RANGE_END = /^(\d+[a-zA-Z]?)$/;
const CROSS_CHAPTER_RANGE_END = /^(\d+)\s*[:.]\s*(\d+[a-zA-Z]?)$/;
const CROSS_BOOK_RANGE_END = /^(.+?)\s*(\d+)\s*[:.]\s*(\d+[a-zA-Z]?)$/;

function validateLanguage(
  state: ParserState,
  input: LanguageInput | null | undefined,
): BibleLanguage | null {
  if (input == null) return null;
  let language: BibleLanguage | null;
  if (typeof input === "string") {
    language = BibleLanguage.tryParse(input);
    if (language === null) {
      throw new ReferenceParseError("unsupported_language", `unknown language: ${input}`);
    }
  } else {
    language = input;
  }
  if (language === Languages.auto) return language;
  if (!language.isParsingSupported && !state.aliasesByLanguage.has(language)) {
    throw new ReferenceParseError(
      "unsupported_language",
      `unsupported language code: ${language.code}`,
    );
  }
  return language;
}

function metadataFor(input: string, matches: Iterable<ReferenceBookTokenMatch>) {
  return new ReferenceParseMetadata({
    normalizedInput: collapseWhitespace(trim(input)),
    bookMatches: matches,
  });
}

function parseReference(
  state: ParserState,
  text: string,
  language: LanguageInput | null | undefined,
): Parsed<Reference> {
  const normalized = normalizeForParsing(text);
  ensureReferenceIsNotEmpty(normalized);
  // Hand the normalized text and range match on, so neither is redone.
  const rangeMatch = matchBookAndChapter(FLEXIBLE_RANGE, normalized);
  if (rangeMatch !== null) return parseRange(state, text, language, normalized, rangeMatch);
  return parseVerse(state, text, language, normalized);
}

function parseVerse(
  state: ParserState,
  text: string,
  languageInput: LanguageInput | null | undefined,
  normalizedText?: string,
): Parsed<VerseRef> {
  const normalized = normalizedText ?? normalizeForParsing(text);
  ensureReferenceIsNotEmpty(normalized);
  const language = validateLanguage(state, languageInput);
  if (matchBookAndChapter(FLEXIBLE_RANGE, normalized) !== null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      "expected a single verse, found range syntax",
    );
  }
  const match = matchBookAndChapter(VERSE, normalized);
  if (match === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `reference "${text}" does not match expected format`,
    );
  }
  const chapter = parseReferenceNumber(match[2] as string, "chapter", maxReferenceChapterNumber);
  const verse = parseVerseToken(match[3] as string, "verse");
  const bookMatch = resolveBookToken(state, match[1] as string, language);
  const value = new VerseRef({
    book: bookMatch.selected.book,
    chapter,
    verse: verse.verse,
    subdivision: verse.subdivision,
  });
  return { value, metadata: metadataFor(normalized, [bookMatch]) };
}

function parseRange(
  state: ParserState,
  text: string,
  languageInput: LanguageInput | null | undefined,
  normalizedText?: string,
  normalizedMatch?: RegExpExecArray,
): Parsed<VerseRangeRef> {
  const normalized = normalizedText ?? normalizeForParsing(text);
  ensureReferenceIsNotEmpty(normalized);
  const language = validateLanguage(state, languageInput);
  const match = normalizedMatch ?? matchBookAndChapter(FLEXIBLE_RANGE, normalized);
  if (match === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `reference "${text}" does not match expected range format`,
    );
  }

  const startChapter = parseReferenceNumber(
    match[2] as string,
    "start chapter",
    maxReferenceChapterNumber,
  );
  const startVerse = parseVerseToken(match[3] as string, "start verse");
  const startMatch = resolveBookToken(state, match[1] as string, language);
  const startBook = startMatch.selected.book;
  const matches = [startMatch];
  const endExpression = trim(match[4] as string);
  const sameChapterEnd = SAME_CHAPTER_RANGE_END.exec(endExpression);
  const crossChapterEnd = CROSS_CHAPTER_RANGE_END.exec(endExpression);
  const crossBookEnd = CROSS_BOOK_RANGE_END.exec(endExpression);
  let endBook: BibleBook;
  let endChapter: number;
  let endVerseToken: string;
  if (sameChapterEnd !== null) {
    endBook = startBook;
    endChapter = startChapter;
    endVerseToken = sameChapterEnd[1] as string;
  } else if (crossChapterEnd !== null) {
    endBook = startBook;
    endChapter = parseReferenceNumber(
      crossChapterEnd[1] as string,
      "end chapter",
      maxReferenceChapterNumber,
    );
    endVerseToken = crossChapterEnd[2] as string;
  } else if (crossBookEnd !== null) {
    const endMatch = resolveBookToken(state, crossBookEnd[1] as string, language);
    endBook = endMatch.selected.book;
    matches.push(endMatch);
    endChapter = parseReferenceNumber(
      crossBookEnd[2] as string,
      "end chapter",
      maxReferenceChapterNumber,
    );
    endVerseToken = crossBookEnd[3] as string;
  } else {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `range end "${endExpression}" does not match expected format`,
    );
  }
  const endVerse = parseVerseToken(endVerseToken, "end verse");

  const start = new VerseRef({
    book: startBook,
    chapter: startChapter,
    verse: startVerse.verse,
    subdivision: startVerse.subdivision,
  });
  const end = new VerseRef({
    book: endBook,
    chapter: endChapter,
    verse: endVerse.verse,
    subdivision: endVerse.subdivision,
  });
  if (start.compareTo(end) >= 0) {
    throw new ReferenceParseError(
      start.book === end.book ? "same_book_range_not_ascending" : "cross_book_range_not_ascending",
      "end reference must come after start reference",
    );
  }
  return { value: new VerseRangeRef(start, end), metadata: metadataFor(normalized, matches) };
}

function resolveBookToken(
  state: ParserState,
  input: string,
  language: BibleLanguage | null,
): ReferenceBookTokenMatch {
  const explicit = language !== null && language !== Languages.auto ? language : null;
  const filtered = state.bookIndex.lookup(
    input,
    (candidate) =>
      explicit === null ||
      candidate.language === explicit ||
      (candidate.isCustom && candidate.language === null),
  );

  if (filtered.length === 0) {
    const scope = explicit === null ? "known books" : `language ${explicit.code}`;
    throw new ReferenceParseError("unknown_book", `book token "${input}" did not match ${scope}`);
  }

  const rank = (candidate: ReferenceBookCandidate): number => {
    if (candidate.language === null) return -1;
    const index = state.languagePriority.indexOf(candidate.language);
    return index < 0 ? state.languagePriority.length : index;
  };
  filtered.sort(
    (left, right) =>
      (left.isCustom ? 0 : 1) - (right.isCustom ? 0 : 1) ||
      rank(left) - rank(right) ||
      left.book.index - right.book.index,
  );

  const custom = filtered.filter((candidate) => candidate.isCustom);
  const ambiguityPool = custom.length === 0 ? filtered : custom;
  if (
    state.ambiguityPolicy === "reject" &&
    new Set(ambiguityPool.map((candidate) => candidate.book)).size > 1
  ) {
    const descriptions = new Set(
      ambiguityPool.map(
        (candidate) => `${candidate.book.fullName} (${candidate.language?.code ?? "custom"})`,
      ),
    );
    throw new ReferenceParseError(
      "ambiguous_book",
      `book token "${input}" is ambiguous: ${[...descriptions].join(", ")}`,
    );
  }

  const selected = filtered[0] as ReferenceBookCandidate;
  return new ReferenceBookTokenMatch({
    input: collapseWhitespace(trim(input)),
    selected,
    alternatives: filtered.filter((candidate) => !candidate.equals(selected)),
  });
}

/** Options for {@link PassageParser}. */
export interface PassageParserOptions {
  /** Resolves book names. Defaults to {@link ReferenceParser.standard}. */
  referenceParser?: ReferenceParser;
  /**
   * Books in which a lone number is a verse of chapter 1. Defaults to
   * Obadiah, Philemon, 2 John, 3 John and Jude.
   */
  singleChapterBooks?: Iterable<BibleBook>;
}

const DEFAULT_SINGLE_CHAPTER_BOOKS: readonly BibleBook[] = [
  Books.obadiah,
  Books.philemon,
  Books.secondJohn,
  Books.thirdJohn,
  Books.jude,
];

const PASSAGE_CHAPTER = /^(\d+)$/;
const PASSAGE_CHAPTER_RANGE = /^(\d+)\s*[-–—―]\s*(\d+)$/;
const PASSAGE_VERSE_LIST = /^(\d+)\s*[:.]\s*(.+)$/;
const PASSAGE_VERSE_SELECTION =
  /^(?:(\d+)\s*[:.]\s*)?(\d+[a-zA-Z]?)(?:\s*[-–—―]\s*(?:(\d+)\s*[:.]\s*)?(\d+[a-zA-Z]?))?$/;
const PASSAGE_BARE_VERSE = /^\d+[a-zA-Z]?(?:\s*[-–—―]\s*\d+[a-zA-Z]?)?$/;
const STARTS_WITH_NUMBER = /^\d/;
const PASSAGE_LIST_DELIMITER = /[:,]/;

interface PassageSegment {
  readonly value: Passage;
  readonly bookMatches: readonly ReferenceBookTokenMatch[];
}

interface BookAndBody {
  readonly bookToken: string;
  readonly body: string;
  readonly match: ReferenceBookTokenMatch;
}

/**
 * A reusable parser for whole books, chapters, verse lists and
 * semicolon-separated sequences of those.
 *
 * ```ts
 * new PassageParser().parse("John 3:16,18-20; Acts 2").displayString;
 * // "John 3:16,18-20; Acts 2"
 * ```
 */
export class PassageParser {
  /** The parser used for localized and caller-supplied book aliases. */
  readonly referenceParser: ReferenceParser;

  /** Books for which a bare number is interpreted as a verse in chapter one. */
  readonly singleChapterBooks: ReadonlySet<BibleBook>;

  constructor(options: PassageParserOptions = {}) {
    this.referenceParser = options.referenceParser ?? standardReferenceParser();
    stateOf(this.referenceParser);
    this.singleChapterBooks = new Set(options.singleChapterBooks ?? DEFAULT_SINGLE_CHAPTER_BOOKS);
    Object.freeze(this);
  }

  /**
   * Parses a passage expression.
   *
   * @throws {ReferenceParseError} when parsing fails.
   */
  parse(text: string, options?: ParseOptions): Passage {
    return this.#parse(text, options?.language).value;
  }

  /** Parses a passage expression, returning `null` on failure. */
  tryParse(text: string, options?: ParseOptions): Passage | null {
    return this.parseResult(text, options).value ?? null;
  }

  /** Parses a passage expression without throwing and keeps the failure or metadata. */
  parseResult(text: string, options?: ParseOptions): ParseResult<Passage> {
    return capture(() => this.#parse(text, options?.language));
  }

  #parse(text: string, languageInput: LanguageInput | null | undefined): Parsed<Passage> {
    const state = stateOf(this.referenceParser);
    const normalized = normalizeForParsing(text);
    ensureReferenceIsNotEmpty(normalized);
    const language = validateLanguage(state, languageInput);

    const segments = normalized.split(";");
    if (segments.some((segment) => trim(segment).length === 0)) {
      throw new ReferenceParseError(
        "pattern_mismatch",
        "passage sequence contains an empty expression",
      );
    }

    const passages: Passage[] = [];
    const matches: ReferenceBookTokenMatch[] = [];
    for (const segment of segments) {
      const parsed = this.#parseSegment(state, trim(segment), language);
      passages.push(parsed.value);
      matches.push(...parsed.bookMatches);
    }

    return {
      value: passages.length === 1 ? (passages[0] as Passage) : new PassageSequence(passages),
      metadata: metadataFor(normalized, matches),
    };
  }

  #parseSegment(state: ParserState, input: string, language: BibleLanguage | null): PassageSegment {
    const wholeBook = tryResolveBookToken(state, input, language);
    if (wholeBook !== null) {
      return { value: new BookPassage(wholeBook.selected.book), bookMatches: [wholeBook] };
    }

    const split = splitBookAndBody(state, input, language);
    const book = split.match.selected.book;
    const body = split.body;
    const isSingleChapterBook = this.singleChapterBooks.has(book);
    const maximum = isSingleChapterBook ? maxReferenceVerseNumber : maxReferenceChapterNumber;
    const component = isSingleChapterBook ? "verse" : "chapter";

    const chapter = PASSAGE_CHAPTER.exec(body);
    if (chapter !== null) {
      const number = parseReferenceNumber(chapter[1] as string, component, maximum);
      const value = isSingleChapterBook
        ? new VersePassage([new VerseRef({ book, chapter: 1, verse: number })])
        : new ChapterPassage(book, number);
      return { value, bookMatches: [split.match] };
    }

    const chapterRange = PASSAGE_CHAPTER_RANGE.exec(body);
    if (chapterRange !== null) {
      const start = parseReferenceNumber(chapterRange[1] as string, `start ${component}`, maximum);
      const end = parseReferenceNumber(chapterRange[2] as string, `end ${component}`, maximum);
      if (end <= start) {
        throw new ReferenceParseError(
          "same_book_range_not_ascending",
          `end ${component} must come after start ${component}`,
        );
      }
      const value = isSingleChapterBook
        ? new VersePassage([
            new VerseRangeRef(
              new VerseRef({ book, chapter: 1, verse: start }),
              new VerseRef({ book, chapter: 1, verse: end }),
            ),
          ])
        : new ChapterPassage(book, start, end);
      return { value, bookMatches: [split.match] };
    }

    if (isSingleChapterBook && PASSAGE_BARE_VERSE.test(body)) {
      return {
        value: new VersePassage([parseVerseSelection(body, book, 1)]),
        bookMatches: [split.match],
      };
    }

    if (body.includes(",")) return parseVerseList(split);

    const parsed = parseReference(state, `${split.bookToken} ${body}`, language);
    return { value: new VersePassage([parsed.value]), bookMatches: parsed.metadata.bookMatches };
  }
}

function parseVerseList(split: BookAndBody): PassageSegment {
  const bodyMatch = PASSAGE_VERSE_LIST.exec(split.body);
  if (bodyMatch === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `verse list "${split.body}" does not match expected format`,
    );
  }
  const chapter = parseReferenceNumber(
    bodyMatch[1] as string,
    "chapter",
    maxReferenceChapterNumber,
  );
  const tokens = (bodyMatch[2] as string).split(",");
  if (tokens.some((token) => trim(token).length === 0)) {
    throw new ReferenceParseError("pattern_mismatch", "verse list contains an empty selection");
  }
  const book = split.match.selected.book;
  return {
    value: new VersePassage(tokens.map((token) => parseVerseSelection(trim(token), book, chapter))),
    bookMatches: [split.match],
  };
}

function parseVerseSelection(input: string, book: BibleBook, defaultChapter: number): Reference {
  const match = PASSAGE_VERSE_SELECTION.exec(input);
  if (match === null) {
    throw new ReferenceParseError(
      "pattern_mismatch",
      `verse selection "${input}" does not match expected format`,
    );
  }
  const startChapter =
    match[1] === undefined
      ? defaultChapter
      : parseReferenceNumber(match[1], "start chapter", maxReferenceChapterNumber);
  const startVerse = parseVerseToken(match[2] as string, "start verse");
  const start = new VerseRef({
    book,
    chapter: startChapter,
    verse: startVerse.verse,
    subdivision: startVerse.subdivision,
  });

  const endVerseToken = match[4];
  if (endVerseToken === undefined) return start;
  const endChapter =
    match[3] === undefined
      ? startChapter
      : parseReferenceNumber(match[3], "end chapter", maxReferenceChapterNumber);
  const endVerse = parseVerseToken(endVerseToken, "end verse");
  const end = new VerseRef({
    book,
    chapter: endChapter,
    verse: endVerse.verse,
    subdivision: endVerse.subdivision,
  });
  if (start.compareTo(end) >= 0) {
    throw new ReferenceParseError(
      "same_book_range_not_ascending",
      "end reference must come after start reference",
    );
  }
  return new VerseRangeRef(start, end);
}

function tryResolveBookToken(
  state: ParserState,
  input: string,
  language: BibleLanguage | null,
): ReferenceBookTokenMatch | null {
  try {
    return resolveBookToken(state, input, language);
  } catch (error) {
    if (error instanceof ReferenceParseError && error.code === "unknown_book") return null;
    throw error;
  }
}

function splitBookAndBody(
  state: ParserState,
  input: string,
  language: BibleLanguage | null,
): BookAndBody {
  let lastUnknownBook: ReferenceParseError | null = null;
  const digitStarts: number[] = [];
  // A book token ends before a whole number: splitting `Ps 23` into
  // `Ps 2` and `3` would read a chapter digit as part of the book name.
  for (const match of input.matchAll(/[0-9]+/g)) {
    if (match.index > 0) digitStarts.push(match.index);
  }
  // A book token never contains reference-list punctuation, so a split to
  // the right of the first colon or comma cannot succeed. Only the leftmost
  // split that is ruled out is still resolved, and only to report the same
  // error as before.
  const firstDelimiter = input.search(PASSAGE_LIST_DELIMITER);
  // Nor is it longer than every known alias, which keeps long runs of
  // numbers from resolving one ever-longer prefix per number.
  const longestToken = state.bookIndex.longestTokenLength;
  let leftmostRuledOut = -1;

  const trySplit = (position: number): BookAndBody | null => {
    const bookToken = trim(input.substring(0, position));
    const body = trim(input.substring(position));
    if (bookToken.length === 0 || !STARTS_WITH_NUMBER.test(body)) return null;
    try {
      return { bookToken, body, match: resolveBookToken(state, bookToken, language) };
    } catch (error) {
      if (!(error instanceof ReferenceParseError) || error.code !== "unknown_book") throw error;
      lastUnknownBook = error;
      return null;
    }
  };

  let viable = digitStarts.length;
  let significant = 0;
  let scanned = 0;
  for (let index = 0; index < digitStarts.length; index++) {
    const position = digitStarts[index] as number;
    significant += significantLength(input.substring(scanned, position));
    scanned = position;
    if ((firstDelimiter >= 0 && position > firstDelimiter) || significant > longestToken) {
      viable = index;
      leftmostRuledOut = position;
      break;
    }
  }
  for (let index = viable - 1; index >= 0; index--) {
    const split = trySplit(digitStarts[index] as number);
    if (split !== null) return split;
  }
  if (lastUnknownBook === null && leftmostRuledOut >= 0) {
    const split = trySplit(leftmostRuledOut);
    if (split !== null) return split;
  }
  if (lastUnknownBook === null && STARTS_WITH_NUMBER.test(input)) {
    // Input that opens with a number has no book token at all. Keep
    // reporting its first digit as the unknown book.
    trySplit(1);
  }
  throw (
    lastUnknownBook ??
    new ReferenceParseError("pattern_mismatch", `passage "${input}" does not match expected format`)
  );
}
