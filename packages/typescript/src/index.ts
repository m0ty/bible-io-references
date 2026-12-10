/**
 * Parse, format, serialize and extract multilingual Bible references.
 *
 * @packageDocumentation
 */

export { BibleBook, Books, legacyBookAbbreviations } from "./book.js";
export type { BibleBookName, BookInput, BookTermTable } from "./book.js";
export { autoLanguagePrecedence } from "./book-index.js";
export { BibleBookError, ReferenceFormatError, ReferenceParseError } from "./errors.js";
export type { ReferenceParseErrorCode } from "./errors.js";
export { PassageMatch, ReferenceExtractor } from "./extractor.js";
export type {
  LinkifyMarkdownOptions,
  PassageReplacement,
  PassageUriBuilder,
  ReferenceExtractorOptions,
} from "./extractor.js";
export { ReferenceFormatter } from "./formatter.js";
export type { ReferenceBookNameStyle, ReferenceFormatOptions } from "./formatter.js";
export { referenceFromOsisIdentifier, referenceFromUsfmIdentifier } from "./identifiers.js";
export { BibleLanguage, Languages } from "./language.js";
export type { BibleLanguageName, LanguageInput } from "./language.js";
export {
  bookAbbreviationsByLanguage,
  bookNamesByLanguage,
  englishBookAliases,
  supportedParsingLanguages,
} from "./languages.js";
export {
  BookPassage,
  ChapterPassage,
  Passage,
  PassageSequence,
  Reference,
  VersePassage,
  VerseRangeRef,
  VerseRef,
} from "./models.js";
export type {
  BookPassageJson,
  ChapterPassageJson,
  ParseOptions,
  PassageJson,
  PassageSequenceJson,
  ReferenceJson,
  VersePassageJson,
  VerseRangeRefJson,
  VerseRefJson,
} from "./models.js";
export {
  normalizeReferenceInput,
  normalizeReferenceInputDetailed,
  ReferenceInputNormalization,
} from "./normalizer.js";
export type { ReferenceInputSpan } from "./normalizer.js";
export {
  ReferenceBookCandidate,
  ReferenceBookTokenMatch,
  ReferenceParseMetadata,
} from "./parse-result.js";
export type {
  ParseFailure,
  ParseResult,
  ParseSuccess,
  ReferenceAmbiguityPolicy,
} from "./parse-result.js";
export { maxReferenceChapterNumber, maxReferenceVerseNumber } from "./parse-support.js";
export { PassageParser, ReferenceParser } from "./parser.js";
export type { BookAliasTable, PassageParserOptions, ReferenceParserOptions } from "./parser.js";
export { VerseLabel } from "./verse-label.js";

/** The version of this package. */
export const version = "2.0.0";
