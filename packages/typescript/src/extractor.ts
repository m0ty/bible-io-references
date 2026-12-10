import { Books } from "./book.js";
import { BibleLanguage, Languages, type LanguageInput } from "./language.js";
import type { ParseOptions, Passage } from "./models.js";
import {
  isBidiControl,
  normalizeReferenceInputDetailed,
  type ReferenceInputNormalization,
  type ReferenceInputSpan,
} from "./normalizer.js";
import type { ParseResult, ReferenceParseMetadata } from "./parse-result.js";
import { PassageParser } from "./parser.js";
import { trim, trimStart } from "./text.js";

/** A successfully parsed passage and its exact location in a source string. */
export class PassageMatch {
  /** The parsed passage. */
  readonly passage: Passage;

  /** Inclusive UTF-16 offset in the original source string. */
  readonly start: number;

  /** Exclusive UTF-16 offset in the original source string. */
  readonly end: number;

  /** The exact substring at `[start, end)` in the original source. */
  readonly sourceText: string;

  /** Metadata produced by the passage parser. */
  readonly metadata: ReferenceParseMetadata;

  /** Creates a match. {@link ReferenceExtractor} builds these; tests may too. */
  constructor(init: {
    passage: Passage;
    start: number;
    end: number;
    sourceText: string;
    metadata: ReferenceParseMetadata;
  }) {
    this.passage = init.passage;
    this.start = init.start;
    this.end = init.end;
    this.sourceText = init.sourceText;
    this.metadata = init.metadata;
    Object.freeze(this);
  }

  /** Number of UTF-16 code units covered by the match. */
  get length(): number {
    return this.end - this.start;
  }

  /** Whether `other` is the same passage at the same place with the same metadata. */
  equals(other: unknown): boolean {
    return (
      other instanceof PassageMatch &&
      this.passage.equals(other.passage) &&
      this.start === other.start &&
      this.end === other.end &&
      this.sourceText === other.sourceText &&
      this.metadata.equals(other.metadata)
    );
  }
}

/** Creates replacement text for a passage found in an original source string. */
export type PassageReplacement = (match: PassageMatch) => string;

/** Creates a destination address for a passage found in source text. */
export type PassageUriBuilder = (match: PassageMatch) => URL | string;

/** Options for {@link ReferenceExtractor}. */
export interface ReferenceExtractorOptions {
  /** Validates every candidate span. Defaults to a standard {@link PassageParser}. */
  parser?: PassageParser;
  /** Whether whole-book passages without a chapter or verse are included. Defaults to `false`. */
  includeBareBooks?: boolean;
  /** How far, in UTF-16 code units, a passage may extend before its first number. Defaults to 96. */
  maxLookBehind?: number;
  /** How far, in UTF-16 code units, a passage may extend after its first number. Defaults to 256. */
  maxLookAhead?: number;
}

/** Options for {@link ReferenceExtractor.linkifyMarkdown}. */
export interface LinkifyMarkdownOptions extends ParseOptions {
  /** Returns the link destination for a match. */
  uriBuilder: PassageUriBuilder;
  /** Returns the link text for a match. Defaults to the matched source text. */
  labelBuilder?: (match: PassageMatch) => string;
}

type Anchor = readonly [start: number, end: number];

/**
 * Finds parseable Bible passages embedded in arbitrary prose.
 *
 * Extraction is parser-driven rather than tied to one language's book-name
 * regular expression. Matches are returned from left to right, never overlap,
 * and prefer the longest parse that begins at a given source offset.
 *
 * ```ts
 * const matches = new ReferenceExtractor().extract("Study John 3:16 and Acts 2:1-4 today.");
 * matches.map((match) => match.sourceText); // ["John 3:16", "Acts 2:1-4"]
 * ```
 */
export class ReferenceExtractor {
  /** Parser used to validate every candidate span. */
  readonly parser: PassageParser;

  /** Whether whole-book passages without chapter or verse syntax are included. */
  readonly includeBareBooks: boolean;

  /** Maximum number of UTF-16 code units searched before a numeric anchor. */
  readonly maxLookBehind: number;

  /** Maximum number of UTF-16 code units searched after a numeric anchor. */
  readonly maxLookAhead: number;

  /**
   * Creates an extractor.
   *
   * @throws {RangeError} when a look-around bound is not an integer in 1..4096.
   */
  constructor(options: ReferenceExtractorOptions = {}) {
    this.parser = options.parser ?? new PassageParser();
    this.includeBareBooks = options.includeBareBooks ?? false;
    this.maxLookBehind = options.maxLookBehind ?? 96;
    this.maxLookAhead = options.maxLookAhead ?? 256;
    for (const name of ["maxLookBehind", "maxLookAhead"] as const) {
      const value = this[name];
      if (!Number.isInteger(value) || value < 1 || value > 4096) {
        throw new RangeError(`${name} must be an integer between 1 and 4096: ${value}`);
      }
    }
    Object.freeze(this);
  }

  /** Finds deterministic, non-overlapping passages in `source`. */
  extract(source: string, options?: ParseOptions): PassageMatch[] {
    if (source.length === 0) return [];
    const languageInput = options?.language ?? null;
    let language: BibleLanguage | null = null;
    if (languageInput !== null) {
      language =
        typeof languageInput === "string" ? BibleLanguage.tryParse(languageInput) : languageInput;
      // Nothing parses in an unknown language.
      if (language === null) return [];
    }

    const normalization = normalizeReferenceInputDetailed(source);
    // Line breaks and tabs act as plain spaces, as they do in the parsers.
    const searchText = normalization.normalizedText.replace(LINE_WHITESPACE, " ");
    const candidates = new Map<string, PassageMatch>();
    const search = new ExtractionSearch(this.parser, language);
    const anchors = numericAnchors(searchText);
    const candidateStarts = this.#numericCandidateStarts(searchText, anchors, search);
    for (const [anchorStart, anchorEnd] of anchors) {
      this.#searchWindow(
        searchText,
        normalization,
        clamp(anchorStart - this.maxLookBehind, 0, searchText.length),
        anchorStart,
        anchorEnd,
        clamp(anchorEnd + this.maxLookAhead, 0, searchText.length),
        search,
        candidateStarts,
        candidates,
      );
    }

    if (this.includeBareBooks) {
      const starts = new Set(candidateStarts);
      for (const start of this.#bareCandidateStarts(searchText, search)) starts.add(start);
      this.#searchBarePassages(searchText, normalization, search, starts, candidates);
    }

    const ordered = [...candidates.values()].sort(
      (left, right) => left.start - right.start || right.end - left.end,
    );
    const selected: PassageMatch[] = [];
    let consumedThrough = 0;
    for (const candidate of ordered) {
      if (candidate.start < consumedThrough) continue;
      selected.push(candidate);
      consumedThrough = candidate.end;
    }
    return selected;
  }

  /** Replaces matches in one pass without scanning replacement text again. */
  replaceMatches(source: string, replacement: PassageReplacement, options?: ParseOptions): string {
    const matches = this.extract(source, options);
    if (matches.length === 0) return source;
    let output = "";
    let copiedThrough = 0;
    for (const match of matches) {
      output += source.substring(copiedThrough, match.start);
      output += replacement(match);
      copiedThrough = match.end;
    }
    return output + source.substring(copiedThrough);
  }

  /**
   * Replaces matches with Markdown links.
   *
   * ```ts
   * extractor.linkifyMarkdown("See John 3:16.", {
   *   uriBuilder: (match) => `https://example.org/${match.passage.osisIdentifier}`,
   * });
   * // "See [John 3:16](https://example.org/John.3.16)."
   * ```
   */
  linkifyMarkdown(source: string, options: LinkifyMarkdownOptions): string {
    const { uriBuilder, labelBuilder } = options;
    return this.replaceMatches(
      source,
      (match) => {
        const label = escapeMarkdownLabel(labelBuilder?.(match) ?? match.sourceText);
        const destination = escapeMarkdownDestination(String(uriBuilder(match)));
        return `[${label}](${destination})`;
      },
      options,
    );
  }

  /**
   * Returns the starts whose leading text can name a Bible book.
   *
   * Every numeric passage accepted by the passage parser begins with a book
   * token followed by a number. Checking that once per source offset keeps
   * ordinary prose and bare numbers away from the full passage grammar, which
   * would otherwise run for every start and end around every number. Starts
   * that qualify are searched exhaustively, so longest-match and lookaround
   * behavior are unaffected.
   */
  #numericCandidateStarts(
    searchText: string,
    anchors: readonly Anchor[],
    search: ExtractionSearch,
  ): Set<number> {
    const result = new Set<number>();
    if (anchors.length === 0) return result;

    let firstAnchor = 0;
    for (let start = 0; start < searchText.length; start++) {
      while (firstAnchor < anchors.length && (anchors[firstAnchor] as Anchor)[0] <= start) {
        firstAnchor++;
      }
      if (firstAnchor === anchors.length) break;
      if (!canStartAt(searchText, start)) continue;

      for (let index = firstAnchor; index < anchors.length; index++) {
        const anchorStart = (anchors[index] as Anchor)[0];
        if (anchorStart > start + this.maxLookBehind) break;
        let bookPrefix = trim(searchText.substring(start, anchorStart));
        if (bookPrefix.length === 0) continue;

        // A bare book may open a sequence (`John; Acts 2`) when bare books
        // are included. Colons and commas never occur inside a book token, so
        // an earlier number was the only possible start of the numeric body.
        const semicolon = bookPrefix.indexOf(";");
        if (semicolon >= 0) {
          if (!this.includeBareBooks) break;
          bookPrefix = trim(bookPrefix.substring(0, semicolon));
        }
        if (bookPrefix.includes(":") || bookPrefix.includes(",")) break;

        if (search.isBook(bookPrefix)) {
          result.add(start);
          break;
        }
      }
    }
    return result;
  }

  /** Returns the starts that have a complete whole-book prefix. */
  #bareCandidateStarts(searchText: string, search: ExtractionSearch): Set<number> {
    const result = new Set<number>();
    for (let start = 0; start < searchText.length; start++) {
      if (!canStartAt(searchText, start)) continue;
      const maximumEnd = clamp(start + this.maxLookAhead, 0, searchText.length);
      for (let end = start + 1; end <= maximumEnd; end++) {
        const last = searchText.charCodeAt(end - 1);
        if (last === 0x3a || last === 0x2c || last === 0x3b) break;
        if (!canEndAt(searchText, end) || !hasSafeOuterBoundaries(searchText, start, end)) {
          continue;
        }
        if (search.isBook(searchText.substring(start, end))) {
          result.add(start);
          break;
        }
      }
    }
    return result;
  }

  #searchWindow(
    searchText: string,
    normalization: ReferenceInputNormalization,
    minimumStart: number,
    requiredStartBefore: number,
    requiredEndAfter: number,
    maximumEnd: number,
    search: ExtractionSearch,
    candidateStarts: ReadonlySet<number>,
    output: Map<string, PassageMatch>,
  ): void {
    const starts: number[] = [];
    for (let index = minimumStart; index < requiredStartBefore; index++) {
      if (candidateStarts.has(index)) starts.push(index);
    }
    if (starts.length === 0) return;

    const ends: number[] = [];
    for (let index = requiredEndAfter; index <= maximumEnd; index++) {
      if (canNumericEndAt(searchText, index)) ends.push(index);
    }

    for (const start of starts) {
      for (let index = ends.length - 1; index >= 0; index--) {
        const end = ends[index] as number;
        if (end <= start || !hasSafeOuterBoundaries(searchText, start, end)) continue;
        if (this.#tryCandidate(searchText, start, end, normalization, search, output)) break;
      }
    }
  }

  #searchBarePassages(
    searchText: string,
    normalization: ReferenceInputNormalization,
    search: ExtractionSearch,
    candidateStarts: ReadonlySet<number>,
    output: Map<string, PassageMatch>,
  ): void {
    for (let start = 0; start < searchText.length; start++) {
      if (!candidateStarts.has(start)) continue;
      const maximumEnd = clamp(start + this.maxLookAhead, 0, searchText.length);
      for (let end = maximumEnd; end > start; end--) {
        if (!canEndAt(searchText, end) || !hasSafeOuterBoundaries(searchText, start, end)) {
          continue;
        }
        this.#tryCandidate(searchText, start, end, normalization, search, output);
      }
    }
  }

  #tryCandidate(
    searchText: string,
    start: number,
    end: number,
    normalization: ReferenceInputNormalization,
    search: ExtractionSearch,
    output: Map<string, PassageMatch>,
  ): boolean {
    const normalizedCandidate = searchText.substring(start, end);
    const normalizedResult = search.parse(normalizedCandidate);
    if (!normalizedResult.ok) return false;
    const normalizedPassage = normalizedResult.value;
    const lastPassage =
      normalizedPassage.type === "sequence"
        ? (normalizedPassage.passages[normalizedPassage.passages.length - 1] as Passage)
        : normalizedPassage;
    if (
      canNumericEndAt(searchText, end) &&
      (hasNumericContinuation(searchText, end, lastPassage.type === "chapter") ||
        this.#hasCrossBookContinuation(searchText, end, search))
    ) {
      return false;
    }
    if (
      !this.includeBareBooks &&
      (containsBareBook(normalizedPassage) || !containsReferenceNumber(normalizedCandidate))
    ) {
      return false;
    }
    let passage = normalizedPassage;
    let metadata = normalizedResult.metadata;

    const originalSpan = trimBidiControls(
      normalization.originalText,
      normalization.mapNormalizedSpan(start, end),
    );
    const key = `${originalSpan.start},${originalSpan.end}`;
    if (output.has(key)) return true;
    const sourceText = normalization.originalText.substring(originalSpan.start, originalSpan.end);
    const originalResult = search.parse(sourceText);
    if (originalResult.ok) {
      passage = originalResult.value;
      metadata = originalResult.metadata;
    }
    if (looksLikeCommonWord(metadata, search.language)) return false;

    output.set(
      key,
      new PassageMatch({
        passage,
        start: originalSpan.start,
        end: originalSpan.end,
        sourceText,
        metadata,
      }),
    );
    return true;
  }

  #hasCrossBookContinuation(source: string, end: number, search: ExtractionSearch): boolean {
    const maximumEnd = clamp(end + this.maxLookAhead, 0, source.length);
    const match = CROSS_BOOK_CONTINUATION.exec(source.substring(end, maximumEnd));
    return match !== null && search.isBook(match[1] as string);
  }
}

/**
 * Parse results shared by every candidate span of one `extract` call.
 *
 * Overlapping search windows ask the parser about the same text many times.
 */
class ExtractionSearch {
  readonly #results = new Map<string, ParseResult<Passage>>();
  readonly #books = new Map<string, boolean>();
  readonly #options: { language: LanguageInput | null };

  constructor(
    readonly parser: PassageParser,
    readonly language: BibleLanguage | null,
  ) {
    this.#options = { language };
  }

  parse(candidate: string): ParseResult<Passage> {
    let result = this.#results.get(candidate);
    if (result === undefined) {
      result = this.parser.parseResult(candidate, this.#options);
      this.#results.set(candidate, result);
    }
    return result;
  }

  /** Whether `candidate` is exactly one book name or abbreviation. */
  isBook(candidate: string): boolean {
    let result = this.#books.get(candidate);
    if (result === undefined) {
      result = this.parser.referenceParser.tryParseBook(candidate, this.#options) !== null;
      this.#books.set(candidate, result);
    }
    return result;
  }
}

const CROSS_BOOK_CONTINUATION = /^\s*-\s*(.+?)\s*\d+\s*[:.]\s*\d/;

function numericAnchors(source: string): Anchor[] {
  const anchors: Anchor[] = [];
  let index = 0;
  while (index < source.length) {
    if (!isReferenceDigit(source.charCodeAt(index))) {
      index++;
      continue;
    }
    const start = index;
    do {
      index++;
    } while (index < source.length && isReferenceDigit(source.charCodeAt(index)));
    anchors.push([start, index]);
  }
  return anchors;
}

function containsReferenceNumber(value: string): boolean {
  for (let index = 0; index < value.length; index++) {
    if (isReferenceDigit(value.charCodeAt(index))) return true;
  }
  return false;
}

function containsBareBook(passage: Passage): boolean {
  if (passage.type === "book") return true;
  return passage.type === "sequence" && passage.passages.some(containsBareBook);
}

const isReferenceDigit = (unit: number): boolean =>
  (unit >= 0x30 && unit <= 0x39) ||
  (unit >= 0x0660 && unit <= 0x0669) ||
  (unit >= 0x06f0 && unit <= 0x06f9) ||
  (unit >= 0xff10 && unit <= 0xff19);

function canStartAt(source: string, index: number): boolean {
  if (index < 0 || index >= source.length) return false;
  const current = source.charCodeAt(index);
  if (splitsSurrogatePair(source, index) || isEdgeDelimiter(current)) return false;
  if (index === 0) return true;
  return !formsWordContinuation(source, index);
}

function canEndAt(source: string, index: number): boolean {
  if (index <= 0 || index > source.length) return false;
  if (index < source.length && splitsSurrogatePair(source, index)) return false;
  return !isEdgeDelimiter(source.charCodeAt(index - 1));
}

function canNumericEndAt(source: string, index: number): boolean {
  if (!canEndAt(source, index)) return false;
  const last = source.charCodeAt(index - 1);
  return (
    isReferenceDigit(last) ||
    (index >= 2 && isAsciiLetter(last) && isReferenceDigit(source.charCodeAt(index - 2)))
  );
}

// Keep a malformed verse or range endpoint from being extracted as a shorter
// chapter or verse reference, for example "John 1" from "John 1:5abc".
function hasNumericContinuation(source: string, index: number, allowSpacedPeriod: boolean) {
  let next = index;
  while (next < source.length && source.charCodeAt(next) <= 0x20) next++;
  if (next === source.length) return false;
  const separator = source.charCodeAt(next);
  if (separator !== 0x3a && separator !== 0x2e && separator !== 0x2d) return false;
  next++;
  // A period followed by whitespace can end a sentence before another number.
  if (
    separator === 0x2e &&
    !allowSpacedPeriod &&
    next < source.length &&
    source.charCodeAt(next) <= 0x20
  ) {
    return false;
  }
  while (next < source.length && source.charCodeAt(next) <= 0x20) next++;
  return next < source.length && isReferenceDigit(source.charCodeAt(next));
}

function trimBidiControls(source: string, span: ReferenceInputSpan): ReferenceInputSpan {
  let { start, end } = span;
  while (start < end && isBidiControl(source.charCodeAt(start))) start++;
  while (end > start && isBidiControl(source.charCodeAt(end - 1))) end--;
  return { start, end };
}

function hasSafeOuterBoundaries(source: string, start: number, end: number): boolean {
  if (start > 0 && formsWordContinuation(source, start)) return false;
  return !(end < source.length && formsWordContinuation(source, end));
}

const COMMON_AUTO_LANGUAGE_WORDS: ReadonlySet<string> = new Set(["am", "at", "is", "so"]);

function looksLikeCommonWord(metadata: ReferenceParseMetadata, language: BibleLanguage | null) {
  const isAuto = language === null || language === Languages.auto;
  for (const match of metadata.bookMatches) {
    const book = match.selected.book;
    const token = trimStart(match.input);
    const compactToken = token.toLowerCase().replaceAll(" ", "").replaceAll(".", "");
    if (isAuto && COMMON_AUTO_LANGUAGE_WORDS.has(compactToken)) return true;
    let firstAsciiLetterIsLowercase = false;
    let asciiLetterCount = 0;
    let isSimpleAsciiAlias = true;
    for (let index = 0; index < token.length; index++) {
      const unit = token.charCodeAt(index);
      if (unit >= 0x41 && unit <= 0x5a) {
        asciiLetterCount++;
      } else if (unit >= 0x61 && unit <= 0x7a) {
        if (asciiLetterCount === 0) firstAsciiLetterIsLowercase = true;
        asciiLetterCount++;
      } else if (unit !== 0x20 && unit !== 0x2e && !isReferenceDigit(unit)) {
        isSimpleAsciiAlias = false;
      }
    }
    if (!firstAsciiLetterIsLowercase) continue;
    if (book === Books.mark || book === Books.job) return true;
    if (isAuto && isSimpleAsciiAlias && asciiLetterCount <= 3) return true;
  }
  return false;
}

const isAsciiLetter = (unit: number): boolean =>
  (unit >= 0x41 && unit <= 0x5a) || (unit >= 0x61 && unit <= 0x7a);

/**
 * Whether the characters before and at `index` belong to one word, so that a
 * match may neither start nor end between them.
 *
 * Letters, marks and numbers of every script count, so `sus` is not found
 * inside `Jésus`. Chinese, Japanese and Korean text is written without spaces, so a
 * character of those scripts never continues a word.
 */
function formsWordContinuation(source: string, index: number): boolean {
  const left = codePointBefore(source, index);
  const right = codePointAt(source, index);
  if (isEastAsian(left) || isEastAsian(right)) return false;
  return isWordCodePoint(left) && isWordCodePoint(right);
}

const isHighSurrogate = (unit: number): boolean => unit >= 0xd800 && unit <= 0xdbff;

function codePointAt(source: string, index: number): number {
  const first = source.charCodeAt(index);
  if (isHighSurrogate(first) && index + 1 < source.length) {
    const second = source.charCodeAt(index + 1);
    if (isLowSurrogate(second)) return 0x10000 + ((first - 0xd800) << 10) + (second - 0xdc00);
  }
  return first;
}

function codePointBefore(source: string, index: number): number {
  const last = source.charCodeAt(index - 1);
  if (isLowSurrogate(last) && index >= 2) {
    const first = source.charCodeAt(index - 2);
    if (isHighSurrogate(first)) return 0x10000 + ((first - 0xd800) << 10) + (last - 0xdc00);
  }
  return last;
}

const UNICODE_WORD = /^[\p{L}\p{M}\p{N}_]$/u;

function isWordCodePoint(codePoint: number): boolean {
  if (codePoint < 0x80) {
    return (
      (codePoint >= 0x30 && codePoint <= 0x39) || isAsciiLetter(codePoint) || codePoint === 0x5f
    );
  }
  // An unpaired surrogate is not a character of any script.
  if (codePoint >= 0xd800 && codePoint <= 0xdfff) return false;
  return UNICODE_WORD.test(String.fromCodePoint(codePoint));
}

const isEastAsian = (codePoint: number): boolean =>
  (codePoint >= 0x1100 && codePoint <= 0x11ff) ||
  (codePoint >= 0x2e80 && codePoint <= 0x2fff) ||
  (codePoint >= 0x3040 && codePoint <= 0x30ff) ||
  (codePoint >= 0x3130 && codePoint <= 0x318f) ||
  (codePoint >= 0x3400 && codePoint <= 0x4dbf) ||
  (codePoint >= 0x4e00 && codePoint <= 0x9fff) ||
  (codePoint >= 0xac00 && codePoint <= 0xd7af) ||
  (codePoint >= 0xf900 && codePoint <= 0xfaff) ||
  (codePoint >= 0x20000 && codePoint <= 0x2fa1f);

const isLowSurrogate = (unit: number): boolean => unit >= 0xdc00 && unit <= 0xdfff;

/**
 * Whether `index` lies between the two code units of one character. An
 * unpaired surrogate is a character of its own.
 */
function splitsSurrogatePair(source: string, index: number): boolean {
  if (index <= 0 || !isLowSurrogate(source.charCodeAt(index))) return false;
  return isHighSurrogate(source.charCodeAt(index - 1));
}

const LINE_WHITESPACE = /[\t-\r\u0085\u2028\u2029]/g;

const EDGE_PUNCTUATION: ReadonlySet<number> = new Set(
  [...".,!?;:()[]{}<>\"'"].map((character) => character.charCodeAt(0)),
);

const isEdgeDelimiter = (unit: number): boolean =>
  unit <= 0x20 ||
  unit === 0x7f ||
  unit === 0x200e ||
  unit === 0x200f ||
  (unit >= 0x202a && unit <= 0x202e) ||
  (unit >= 0x2066 && unit <= 0x2069) ||
  EDGE_PUNCTUATION.has(unit);

const clamp = (value: number, minimum: number, maximum: number): number =>
  value < minimum ? minimum : value > maximum ? maximum : value;

const escapeMarkdownLabel = (value: string): string =>
  value.replaceAll("\\", "\\\\").replaceAll("[", "\\[").replaceAll("]", "\\]");

const escapeMarkdownDestination = (value: string): string =>
  value.replaceAll("(", "%28").replaceAll(")", "%29");
