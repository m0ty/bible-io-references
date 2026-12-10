import { trim } from "./text.js";

const CONSTRUCT = Symbol("BibleLanguage");

const LANGUAGE_ROWS = [
  ["auto", "Auto", "auto", "auto", ["all", "global"]],
  ["arabic", "Arabic", "ar", "arb", []],
  ["chinese", "Chinese", "zh", "zho", []],
  ["english", "English", "en", "eng", []],
  ["esperanto", "Esperanto", "eo", "epo", []],
  ["finnish", "Finnish", "fi", "fin", []],
  ["french", "French", "fr", "fra", []],
  ["german", "German", "de", "deu", []],
  ["greek", "Greek", "el", "ell", []],
  ["hebrew", "Hebrew", "he", "heb", []],
  ["hindi", "Hindi", "hi", "hin", []],
  ["indonesian", "Indonesian", "id", "ind", []],
  ["korean", "Korean", "ko", "kor", []],
  ["portuguese", "Portuguese", "pt", "por", []],
  ["romanian", "Romanian", "ro", "ron", []],
  ["russian", "Russian", "ru", "rus", []],
  ["spanish", "Spanish", "es", "spa", []],
  ["tagalog", "Tagalog", "tl", "tgl", ["fil"]],
  ["vietnamese", "Vietnamese", "vi", "vie", []],
] as const;

/** The camelCase name of a language, such as `spanish`, or `auto`. */
export type BibleLanguageName = (typeof LANGUAGE_ROWS)[number][0];

/**
 * A language known to the package, or the `auto` detection mode.
 *
 * Not every language has parser data yet; see
 * {@link BibleLanguage.isParsingSupported}. Instances are frozen singletons.
 */
export class BibleLanguage {
  /** Position in declaration order, starting at 0. */
  readonly index: number;

  /** The camelCase name, such as `spanish`. */
  readonly name: BibleLanguageName;

  /** English name of the language, such as `French`. */
  readonly displayName: string;

  /** Two-letter ISO 639-1 code, or `auto`. */
  readonly code: string;

  /** Three-letter ISO 639 code, or `auto`. */
  readonly identifierPrefix: string;

  /** Extra lowercase names accepted by {@link BibleLanguage.parse}. */
  readonly aliases: readonly string[];

  /** @internal */
  constructor(
    token: symbol,
    index: number,
    name: BibleLanguageName,
    displayName: string,
    code: string,
    identifierPrefix: string,
    aliases: readonly string[],
  ) {
    if (token !== CONSTRUCT) {
      throw new TypeError("BibleLanguage cannot be constructed; use Languages");
    }
    this.index = index;
    this.name = name;
    this.displayName = displayName;
    this.code = code;
    this.identifierPrefix = identifierPrefix;
    this.aliases = Object.freeze([...aliases]);
    Object.freeze(this);
  }

  /** Every language in declaration order, starting with `auto`. */
  static get values(): readonly BibleLanguage[] {
    return ALL_LANGUAGES;
  }

  /** Every lowercase string that {@link BibleLanguage.parse} resolves to this language. */
  get allAliases(): string[] {
    return [
      this.name.toLowerCase(),
      this.displayName.toLowerCase(),
      this.code.toLowerCase(),
      this.identifierPrefix.toLowerCase(),
      ...this.aliases,
    ];
  }

  /**
   * Whether the bundled parser has data for this language.
   *
   * True for `auto`, English and the 12 localized language packs.
   */
  get isParsingSupported(): boolean {
    return SUPPORTED_CODES.has(this.code);
  }

  /**
   * Resolves a language name, code, or locale tag such as `fr`, `French`,
   * `fra` or `pt-BR`, ignoring case and surrounding whitespace.
   *
   * @throws {RangeError} when `value` is empty or unknown.
   */
  static parse(value: string): BibleLanguage {
    if (trim(String(value)).length === 0) {
      throw new RangeError("language must be a non-empty string");
    }
    const language = BibleLanguage.tryParse(value);
    if (language === null) throw new RangeError(`unknown language: ${value}`);
    return language;
  }

  /** Like {@link BibleLanguage.parse}, but returns `null` when `value` is empty or unknown. */
  static tryParse(value: string): BibleLanguage | null {
    const normalized = trim(String(value)).toLowerCase();
    if (normalized.length === 0) return null;
    const prefix = normalized.split("-")[0] as string;
    return LANGUAGES_BY_ALIAS.get(normalized) ?? LANGUAGES_BY_ALIAS.get(prefix) ?? null;
  }

  /** The English name of the language. */
  toString(): string {
    return this.displayName;
  }

  /** Serializes as the two-letter code. */
  toJSON(): string {
    return this.code;
  }
}

// Codes of the languages with generated parser data, plus the two built-ins.
// Kept here, next to the class, so that asking a language whether it is
// supported does not pull in the language tables.
const SUPPORTED_CODES: ReadonlySet<string> = new Set([
  "auto",
  "en",
  "ar",
  "zh",
  "he",
  "hi",
  "id",
  "ko",
  "tl",
  "es",
  "fr",
  "de",
  "ru",
  "pt",
]);

const ALL_LANGUAGES: readonly BibleLanguage[] = Object.freeze(
  LANGUAGE_ROWS.map(
    ([name, displayName, code, prefix, aliases], index) =>
      new BibleLanguage(CONSTRUCT, index, name, displayName, code, prefix, aliases),
  ),
);

/**
 * Every language by its camelCase name.
 *
 * ```ts
 * Languages.spanish.code; // "es"
 * ```
 */
export const Languages: { readonly [Name in BibleLanguageName]: BibleLanguage } = Object.freeze(
  Object.fromEntries(ALL_LANGUAGES.map((language) => [language.name, language])),
) as { readonly [Name in BibleLanguageName]: BibleLanguage };

// Built once; the first language in declaration order keeps a shared alias.
const LANGUAGES_BY_ALIAS = (() => {
  const lookup = new Map<string, BibleLanguage>();
  for (const language of ALL_LANGUAGES) {
    for (const alias of language.allAliases) {
      if (!lookup.has(alias)) lookup.set(alias, language);
    }
  }
  return lookup;
})();

/**
 * A language given as a {@link BibleLanguage} or as a name, code or locale
 * tag such as `"es"`, `"Spanish"` or `"pt-BR"`.
 */
export type LanguageInput = BibleLanguage | string;
