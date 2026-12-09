// Language data for book names and abbreviations.

import type { BookTermTable } from "./generated/books.js";
import { arabicBookAbbreviations, arabicBookNames } from "./generated/arabic.js";
import { chineseBookAbbreviations, chineseBookNames } from "./generated/chinese.js";
import { frenchBookAbbreviations, frenchBookNames } from "./generated/french.js";
import { germanBookAbbreviations, germanBookNames } from "./generated/german.js";
import { hebrewBookAbbreviations, hebrewBookNames } from "./generated/hebrew.js";
import { hindiBookAbbreviations, hindiBookNames } from "./generated/hindi.js";
import { indonesianBookAbbreviations, indonesianBookNames } from "./generated/indonesian.js";
import { koreanBookAbbreviations, koreanBookNames } from "./generated/korean.js";
import { portugueseBookAbbreviations, portugueseBookNames } from "./generated/portuguese.js";
import { russianBookAbbreviations, russianBookNames } from "./generated/russian.js";
import { spanishBookAbbreviations, spanishBookNames } from "./generated/spanish.js";
import { tagalogBookAbbreviations, tagalogBookNames } from "./generated/tagalog.js";
import { BibleLanguage } from "./language.js";

export { englishBookAliases } from "./generated/english.js";

/**
 * Book names by language code, then by book name.
 *
 * ```ts
 * bookNamesByLanguage.es.john; // ["Juan"]
 * ```
 */
export const bookNamesByLanguage: Readonly<Record<string, BookTermTable>> = Object.freeze({
  ar: arabicBookNames,
  zh: chineseBookNames,
  he: hebrewBookNames,
  hi: hindiBookNames,
  id: indonesianBookNames,
  ko: koreanBookNames,
  tl: tagalogBookNames,
  es: spanishBookNames,
  fr: frenchBookNames,
  de: germanBookNames,
  ru: russianBookNames,
  pt: portugueseBookNames,
});

/** Book abbreviations by language code, then by book name. */
export const bookAbbreviationsByLanguage: Readonly<Record<string, BookTermTable>> = Object.freeze({
  ar: arabicBookAbbreviations,
  zh: chineseBookAbbreviations,
  he: hebrewBookAbbreviations,
  hi: hindiBookAbbreviations,
  id: indonesianBookAbbreviations,
  ko: koreanBookAbbreviations,
  tl: tagalogBookAbbreviations,
  es: spanishBookAbbreviations,
  fr: frenchBookAbbreviations,
  de: germanBookAbbreviations,
  ru: russianBookAbbreviations,
  pt: portugueseBookAbbreviations,
});

/**
 * Languages accepted by the reference parser, in {@link BibleLanguage.values}
 * order: `auto`, English and every language with bundled book names.
 */
export const supportedParsingLanguages: readonly BibleLanguage[] = Object.freeze(
  BibleLanguage.values.filter((language) => language.isParsingSupported),
);
