import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import {
  BibleBook,
  BibleBookError,
  BibleLanguage,
  Books,
  Languages,
  bookAbbreviationsByLanguage,
  bookNamesByLanguage,
  englishBookAliases,
  legacyBookAbbreviations,
  supportedParsingLanguages,
  version,
} from "../src/index.js";

describe("BibleBook", () => {
  test("lists 83 books in canonical order", () => {
    expect(BibleBook.values).toHaveLength(83);
    expect(BibleBook.values[0]).toBe(Books.genesis);
    expect(BibleBook.values[82]).toBe(Books.fourthMaccabees);
    BibleBook.values.forEach((book, index) => expect(book.index).toBe(index));
    expect(new Set(BibleBook.values.map((book) => book.abbreviation)).size).toBe(83);
    expect(new Set(BibleBook.values.map((book) => book.osisIdentifier)).size).toBe(83);
    expect(new Set(BibleBook.values.map((book) => book.usfmIdentifier)).size).toBe(83);
  });

  test("exposes names, codes and machine identifiers", () => {
    expect(Books.john.name).toBe("john");
    expect(Books.john.abbreviation).toBe("jo");
    expect(Books.john.fullName).toBe("John");
    expect(Books.firstCorinthians.osisIdentifier).toBe("1Cor");
    expect(Books.firstCorinthians.usfmIdentifier).toBe("1CO");
    expect(String(Books.john)).toBe("jo");
    expect(JSON.stringify({ book: Books.john })).toBe('{"book":"jo"}');
  });

  test("resolves compact codes without regard to case", () => {
    expect(BibleBook.fromAbbreviation("mt")).toBe(Books.matthew);
    expect(BibleBook.fromAbbreviation("MT")).toBe(Books.matthew);
    expect(BibleBook.tryFromAbbreviation("xyz")).toBeNull();
    expect(BibleBook.tryFromAbbreviation("John")).toBeNull();
    expect(() => BibleBook.fromAbbreviation("xyz")).toThrow(BibleBookError);
  });

  test("keeps reading Jonah's earlier code", () => {
    expect(Books.jonah.abbreviation).toBe("jon");
    expect(BibleBook.fromAbbreviation("jon")).toBe(Books.jonah);
    expect(BibleBook.fromAbbreviation("jn")).toBe(Books.jonah);
    expect(BibleBook.fromAbbreviation("jo")).toBe(Books.john);
    expect(legacyBookAbbreviations).toEqual({ jn: Books.jonah });
  });

  test("resolves exact OSIS and USFM book identifiers", () => {
    expect(BibleBook.fromOsisIdentifier("John")).toBe(Books.john);
    expect(BibleBook.fromUsfmIdentifier("JHN")).toBe(Books.john);
    expect(() => BibleBook.fromOsisIdentifier("john")).toThrow(RangeError);
    expect(() => BibleBook.fromUsfmIdentifier(" JHN")).toThrow(RangeError);
  });

  test("cannot be constructed or changed", () => {
    expect(() => new (BibleBook as unknown as new () => BibleBook)()).toThrow(TypeError);
    expect(Object.isFrozen(Books.john)).toBe(true);
    expect(Object.isFrozen(Books)).toBe(true);
    expect(Object.isFrozen(BibleBook.values)).toBe(true);
  });
});

describe("BibleLanguage", () => {
  test("parses names, codes and locale tags", () => {
    expect(BibleLanguage.parse("fr")).toBe(Languages.french);
    expect(BibleLanguage.parse(" French ")).toBe(Languages.french);
    expect(BibleLanguage.parse("fra")).toBe(Languages.french);
    expect(BibleLanguage.parse("pt-BR")).toBe(Languages.portuguese);
    expect(BibleLanguage.parse("fil")).toBe(Languages.tagalog);
    expect(BibleLanguage.parse("all")).toBe(Languages.auto);
    expect(BibleLanguage.tryParse("klingon")).toBeNull();
    expect(BibleLanguage.tryParse("")).toBeNull();
    expect(() => BibleLanguage.parse("klingon")).toThrow(RangeError);
    expect(() => BibleLanguage.parse("  ")).toThrow(RangeError);
  });

  test("knows which languages the parser supports", () => {
    expect(supportedParsingLanguages.map((language) => language.code)).toEqual([
      "auto",
      "ar",
      "zh",
      "en",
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
    expect(Languages.finnish.isParsingSupported).toBe(false);
    // The supported set is declared next to the class; it must follow the data.
    const withData = new Set(["auto", "en", ...Object.keys(bookNamesByLanguage)]);
    for (const language of BibleLanguage.values) {
      expect(language.isParsingSupported, language.code).toBe(withData.has(language.code));
    }
    expect(Object.keys(bookAbbreviationsByLanguage)).toEqual(Object.keys(bookNamesByLanguage));
  });

  test("has complete tables for every supported language", () => {
    for (const table of [
      englishBookAliases,
      ...Object.values(bookNamesByLanguage),
      ...Object.values(bookAbbreviationsByLanguage),
    ]) {
      expect(Object.keys(table)).toEqual(BibleBook.values.map((book) => book.name));
    }
    expect(bookNamesByLanguage["es"]?.john).toEqual(["Juan"]);
  });
});

test("the exported version equals the package manifest", () => {
  const manifest = JSON.parse(
    readFileSync(new URL("../package.json", import.meta.url), "utf8"),
  ) as { version: string };
  expect(version).toBe(manifest.version);
});
