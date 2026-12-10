// Lookup of book names and abbreviations as people type them.

import { BibleBook } from "./book.js";
import { englishBookAliases } from "./generated/english.js";
import type { BookTermTable } from "./generated/books.js";
import { BibleLanguage, Languages } from "./language.js";
import {
  bookAbbreviationsByLanguage,
  bookNamesByLanguage,
  supportedParsingLanguages,
} from "./languages.js";
import { normalizeForParsing } from "./normalizer.js";
import { ReferenceBookCandidate } from "./parse-result.js";
import { collapseWhitespace, trim } from "./text.js";

/**
 * The order in which bundled languages are tried in auto mode, after English
 * and any preferred languages.
 */
export const autoLanguagePrecedence: readonly string[] = Object.freeze([
  "ar",
  "zh",
  "fr",
  "de",
  "he",
  "hi",
  "id",
  "ko",
  "pt",
  "ru",
  "es",
  "tl",
]);

/** @internal */
export class ParserBookIndex {
  readonly #candidatesByKey = new Map<string, ReferenceBookCandidate[]>();
  #longestAlias = 0;

  constructor(
    aliases: ReadonlyMap<string, BibleBook>,
    aliasesByLanguage: ReadonlyMap<BibleLanguage, ReadonlyMap<string, BibleBook>>,
  ) {
    for (const book of BibleBook.values) {
      this.#register(book.fullName, book, Languages.english, false);
      this.#register(book.abbreviation, book, Languages.english, false);
    }
    this.#registerTable(englishBookAliases, Languages.english);

    for (const language of BibleLanguage.values) {
      if (language === Languages.auto || language === Languages.english) continue;
      const names = bookNamesByLanguage[language.code];
      const abbreviations = bookAbbreviationsByLanguage[language.code];
      if (names !== undefined) this.#registerTable(names, language);
      if (abbreviations !== undefined) this.#registerTable(abbreviations, language);
    }

    for (const [alias, book] of aliases) this.#register(alias, book, null, true);
    for (const [language, table] of aliasesByLanguage) {
      for (const [alias, book] of table) this.#register(alias, book, language, true);
    }
  }

  /**
   * A generous bound on the letters and digits a book token can contain.
   *
   * Doubling covers characters that grow when lowercased, and the constant
   * covers spelled-out book numbers such as `fourth`.
   */
  get longestTokenLength(): number {
    return this.#longestAlias * 2 + 8;
  }

  #registerTable(table: BookTermTable, language: BibleLanguage): void {
    for (const book of BibleBook.values) {
      for (const alias of table[book.name]) this.#register(alias, book, language, false);
    }
  }

  #register(alias: string, book: BibleBook, language: BibleLanguage | null, isCustom: boolean) {
    const normalized = normalizeParserAlias(alias);
    if (normalized.length === 0) {
      if (isCustom) throw new RangeError(`alias must not be empty: ${JSON.stringify(alias)}`);
      return;
    }
    const candidate = new ReferenceBookCandidate({ book, alias, language, isCustom });
    const length = significantLength(normalized);
    if (length > this.#longestAlias) this.#longestAlias = length;
    for (const key of parserAliasKeys(normalized)) {
      let candidates = this.#candidatesByKey.get(key);
      if (candidates === undefined) {
        candidates = [];
        this.#candidatesByKey.set(key, candidates);
      }
      const duplicate = candidates.some(
        (existing) =>
          existing.book === book &&
          existing.language === language &&
          existing.isCustom === isCustom,
      );
      if (!duplicate) candidates.push(candidate);
    }
  }

  /**
   * Returns the candidates for `input` that `accept` allows.
   *
   * The spellings of `input` are tried from the most to the least exact (as
   * typed, without periods, without spaces); the first one with an accepted
   * candidate wins, so a language's compact alias (`2Esd`) is still found
   * when another language spells the token exactly (`2 Esd`).
   */
  lookup(
    input: string,
    accept: (candidate: ReferenceBookCandidate) => boolean,
  ): ReferenceBookCandidate[] {
    const normalized = normalizeParserAlias(input);
    if (normalized.length === 0) return [];
    const direct = this.#lookupNormalized(normalized, accept);
    if (direct.length > 0) return direct;

    // `II Cor`, `2nd Cor`, and `Second Corinthians` all name `2 Cor`.
    const ordinal = LEADING_ORDINAL.exec(normalized);
    if (ordinal === null) return [];
    const number = LEADING_ORDINAL_NUMBERS[ordinal[1] as string] as number;
    return this.#lookupNormalized(`${number} ${normalized.substring(ordinal[0].length)}`, accept);
  }

  #lookupNormalized(
    normalized: string,
    accept: (candidate: ReferenceBookCandidate) => boolean,
  ): ReferenceBookCandidate[] {
    for (const key of parserLookupKeys(normalized)) {
      const candidates = this.#candidatesByKey.get(key);
      if (candidates === undefined) continue;
      const accepted = candidates.filter(accept);
      if (accepted.length > 0) return accepted;
    }
    return [];
  }
}

/** @internal */
export function buildLanguagePriority(preferred: Iterable<BibleLanguage>): BibleLanguage[] {
  const result: BibleLanguage[] = [];
  const add = (language: BibleLanguage) => {
    if (language !== Languages.auto && !result.includes(language)) result.push(language);
  };
  for (const language of preferred) add(language);
  add(Languages.english);
  for (const code of autoLanguagePrecedence) {
    const language = BibleLanguage.values.find((candidate) => candidate.code === code);
    if (language !== undefined) add(language);
  }
  for (const language of supportedParsingLanguages) add(language);
  return result;
}

function normalizeParserAlias(value: string): string {
  return collapseWhitespace(trim(normalizeForParsing(value))).toLowerCase();
}

/** A spelled-out, ordinal, or Roman book number in front of a book name. */
const LEADING_ORDINAL = /^(first|second|third|fourth|1st|2nd|3rd|4th|iii|ii|iv|i)\.? +(?=[^ ])/;

const LEADING_ORDINAL_NUMBERS: Readonly<Record<string, number>> = {
  first: 1,
  "1st": 1,
  i: 1,
  second: 2,
  "2nd": 2,
  ii: 2,
  third: 3,
  "3rd": 3,
  iii: 3,
  fourth: 4,
  "4th": 4,
  iv: 4,
};

const TRAILING_SPACED_NUMBER = /\s[0-9]+$/;

/**
 * Keys tried, in order, when resolving a book token typed by a user.
 *
 * A token ending in whitespace and a number, such as `Ps 2`, reads as a book
 * followed by a chapter. It therefore matches only aliases spelled with that
 * space (`Psalm 151`), never a compact alias such as `PS2` whose number is
 * part of the name.
 */
function parserLookupKeys(normalized: string): string[] {
  const withoutPeriods = normalized.replaceAll(".", "");
  const keys = [normalized, withoutPeriods];
  if (!TRAILING_SPACED_NUMBER.test(withoutPeriods)) keys.push(withoutPeriods.replaceAll(" ", ""));
  return keys;
}

function parserAliasKeys(normalized: string): Set<string> {
  const withoutPeriods = normalized.replaceAll(".", "");
  return new Set([normalized, withoutPeriods, withoutPeriods.replaceAll(" ", "")]);
}

/**
 * Counts the code units of `value` other than spaces and periods.
 *
 * @internal
 */
export function significantLength(value: string): number {
  let count = 0;
  for (let index = 0; index < value.length; index++) {
    const unit = value.charCodeAt(index);
    if (unit > 0x20 && unit !== 0x2e) count++;
  }
  return count;
}
