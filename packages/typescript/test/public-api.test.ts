import { expect, test } from "vitest";
import * as api from "../src/index.js";

test("the public entry point exports a stable set of names", () => {
  expect(Object.keys(api).sort()).toEqual([
    "BibleBook",
    "BibleBookError",
    "BibleLanguage",
    "BookPassage",
    "Books",
    "ChapterPassage",
    "Languages",
    "Passage",
    "PassageMatch",
    "PassageParser",
    "PassageSequence",
    "Reference",
    "ReferenceBookCandidate",
    "ReferenceBookTokenMatch",
    "ReferenceExtractor",
    "ReferenceFormatError",
    "ReferenceFormatter",
    "ReferenceInputNormalization",
    "ReferenceParseError",
    "ReferenceParseMetadata",
    "ReferenceParser",
    "VerseLabel",
    "VersePassage",
    "VerseRangeRef",
    "VerseRef",
    "autoLanguagePrecedence",
    "bookAbbreviationsByLanguage",
    "bookNamesByLanguage",
    "englishBookAliases",
    "legacyBookAbbreviations",
    "maxReferenceChapterNumber",
    "maxReferenceVerseNumber",
    "normalizeReferenceInput",
    "normalizeReferenceInputDetailed",
    "referenceFromOsisIdentifier",
    "referenceFromUsfmIdentifier",
    "supportedParsingLanguages",
    "version",
  ]);
});

test("every bundled language parses its own name for John", () => {
  const verse = api.Reference.parse("John 1:5a");
  for (const [code, table] of Object.entries(api.bookNamesByLanguage)) {
    const localized = `${table.john[0]} 1:5a`;
    expect(api.Reference.parse(localized, { language: code }).equals(verse), code).toBe(true);
    expect(
      api.Reference.parse(verse.format({ language: code }), { language: code }).equals(verse),
    ).toBe(true);
  }
});
