import type { BibleBook } from "./book.js";
import type { ReferenceParseError } from "./errors.js";
import type { BibleLanguage } from "./language.js";

/** How a {@link ReferenceParser} resolves an alias that matches several books. */
export type ReferenceAmbiguityPolicy =
  /** Select the first candidate according to custom-alias and language priority. */
  | "preferLanguagePriority"
  /** Fail with `ambiguous_book` when distinct books match. */
  | "reject";

/** A single possible interpretation of a parsed book token. */
export class ReferenceBookCandidate {
  /** The book represented by this candidate. */
  readonly book: BibleBook;

  /** The registered alias that produced this candidate. */
  readonly alias: string;

  /** The alias language, or `null` for a language-neutral custom alias. */
  readonly language: BibleLanguage | null;

  /** Whether this candidate came from caller-provided aliases. */
  readonly isCustom: boolean;

  constructor(init: {
    book: BibleBook;
    alias: string;
    language: BibleLanguage | null;
    isCustom: boolean;
  }) {
    this.book = init.book;
    this.alias = init.alias;
    this.language = init.language;
    this.isCustom = init.isCustom;
    Object.freeze(this);
  }

  /** Whether `other` is a candidate with the same book, alias, language and origin. */
  equals(other: unknown): boolean {
    return (
      other instanceof ReferenceBookCandidate &&
      this.book === other.book &&
      this.alias === other.alias &&
      this.language === other.language &&
      this.isCustom === other.isCustom
    );
  }

  /** Returns a JSON-compatible object describing this candidate. */
  toJSON(): { book: string; alias: string; language: string | null; custom: boolean } {
    return {
      book: this.book.abbreviation,
      alias: this.alias,
      language: this.language?.code ?? null,
      custom: this.isCustom,
    };
  }
}

/** Match information for one explicit book token in the source text. */
export class ReferenceBookTokenMatch {
  /** The syntax-normalized book token, trimmed but otherwise unchanged. */
  readonly input: string;

  /** The candidate chosen by the parser. */
  readonly selected: ReferenceBookCandidate;

  /** Other candidates that matched the same normalized token. */
  readonly alternatives: readonly ReferenceBookCandidate[];

  constructor(init: {
    input: string;
    selected: ReferenceBookCandidate;
    alternatives?: Iterable<ReferenceBookCandidate>;
  }) {
    this.input = init.input;
    this.selected = init.selected;
    this.alternatives = Object.freeze([...(init.alternatives ?? [])]);
    Object.freeze(this);
  }

  /** The selected language, or `null` for a language-neutral custom alias. */
  get detectedLanguage(): BibleLanguage | null {
    return this.selected.language;
  }

  /** Whether the token could have selected a different book. */
  get isAmbiguous(): boolean {
    return this.alternatives.some((candidate) => candidate.book !== this.selected.book);
  }

  /** Whether `other` describes the same token, selection and alternatives. */
  equals(other: unknown): boolean {
    return (
      other instanceof ReferenceBookTokenMatch &&
      this.input === other.input &&
      this.selected.equals(other.selected) &&
      this.alternatives.length === other.alternatives.length &&
      this.alternatives.every((candidate, index) => candidate.equals(other.alternatives[index]))
    );
  }

  /** Returns a JSON-compatible object describing this match. */
  toJSON(): {
    input: string;
    selected: ReturnType<ReferenceBookCandidate["toJSON"]>;
    alternatives: ReturnType<ReferenceBookCandidate["toJSON"]>[];
  } {
    return {
      input: this.input,
      selected: this.selected.toJSON(),
      alternatives: this.alternatives.map((candidate) => candidate.toJSON()),
    };
  }
}

/** Metadata captured while a reference is parsed successfully. */
export class ReferenceParseMetadata {
  /** Empty metadata, for results that were not produced by a parser. */
  static readonly empty = new ReferenceParseMetadata({ normalizedInput: "" });

  /** The Unicode-syntax-normalized, trimmed, whitespace-normalized source. */
  readonly normalizedInput: string;

  /** Matches for each explicit book token in source order. */
  readonly bookMatches: readonly ReferenceBookTokenMatch[];

  constructor(init: { normalizedInput: string; bookMatches?: Iterable<ReferenceBookTokenMatch> }) {
    this.normalizedInput = init.normalizedInput;
    this.bookMatches = Object.freeze([...(init.bookMatches ?? [])]);
    Object.freeze(this);
  }

  /** Every distinct language selected for explicit book tokens, in source order. */
  get detectedLanguages(): BibleLanguage[] {
    const languages: BibleLanguage[] = [];
    for (const match of this.bookMatches) {
      const language = match.detectedLanguage;
      if (language !== null && !languages.includes(language)) languages.push(language);
    }
    return languages;
  }

  /** The one detected language, or `null` for mixed or language-neutral matches. */
  get detectedLanguage(): BibleLanguage | null {
    const languages = this.detectedLanguages;
    return languages.length === 1 ? (languages[0] as BibleLanguage) : null;
  }

  /** All non-selected book candidates in source order. */
  get alternateMatches(): ReferenceBookCandidate[] {
    return this.bookMatches.flatMap((match) => match.alternatives);
  }

  /** Whether any explicit token matched more than one distinct book. */
  get hasAmbiguity(): boolean {
    return this.bookMatches.some((match) => match.isAmbiguous);
  }

  /** Whether `other` has the same normalized input and book matches. */
  equals(other: unknown): boolean {
    return (
      other instanceof ReferenceParseMetadata &&
      this.normalizedInput === other.normalizedInput &&
      this.bookMatches.length === other.bookMatches.length &&
      this.bookMatches.every((match, index) => match.equals(other.bookMatches[index]))
    );
  }

  /** Returns a JSON-compatible object describing this metadata. */
  toJSON(): {
    normalizedInput: string;
    detectedLanguage: string | null;
    detectedLanguages: string[];
    bookMatches: ReturnType<ReferenceBookTokenMatch["toJSON"]>[];
  } {
    return {
      normalizedInput: this.normalizedInput,
      detectedLanguage: this.detectedLanguage?.code ?? null,
      detectedLanguages: this.detectedLanguages.map((language) => language.code),
      bookMatches: this.bookMatches.map((match) => match.toJSON()),
    };
  }
}

/** A successful parse: the value and what the parser learned on the way. */
export interface ParseSuccess<T> {
  readonly ok: true;
  /** The parsed value. */
  readonly value: T;
  /** Information about normalization, language detection, and book matching. */
  readonly metadata: ReferenceParseMetadata;
  readonly error?: undefined;
}

/** A failed parse and the reason for it. */
export interface ParseFailure {
  readonly ok: false;
  /** Why parsing failed. */
  readonly error: ReferenceParseError;
  readonly value?: undefined;
  readonly metadata?: undefined;
}

/**
 * The result of a non-throwing parse.
 *
 * ```ts
 * const result = Reference.parseResult(input);
 * if (result.ok) show(result.value);
 * else report(result.error.code);
 * ```
 */
export type ParseResult<T> = ParseSuccess<T> | ParseFailure;

/** @internal */
export function parseSuccess<T>(value: T, metadata: ReferenceParseMetadata): ParseSuccess<T> {
  return Object.freeze({ ok: true as const, value, metadata });
}

/** @internal */
export function parseFailure(error: ReferenceParseError): ParseFailure {
  return Object.freeze({ ok: false as const, error });
}
