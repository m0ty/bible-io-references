import { describe, expect, test } from "vitest";
import {
  BibleBookError,
  Books,
  Languages,
  Passage,
  PassageParser,
  Reference,
  ReferenceParseError,
  ReferenceParser,
  VerseRangeRef,
  VerseRef,
} from "../src/index.js";

function codeOf(operation: () => unknown): string {
  try {
    operation();
  } catch (error) {
    if (error instanceof ReferenceParseError) return error.code;
    throw error;
  }
  throw new Error("expected a ReferenceParseError");
}

describe("Reference parsing", () => {
  test("parses verses and ranges in common spellings", () => {
    expect(Reference.parse("John 3:16").displayString).toBe("John 3:16");
    expect(Reference.parse("jo3.16").displayString).toBe("John 3:16");
    expect(Reference.parse(" 1 Jn. 4 : 8 ").displayString).toBe("1 John 4:8");
    expect(Reference.parse("John 3:16–17").displayString).toBe("John 3:16-17");
    expect(Reference.parse("John 3:16—4:1").displayString).toBe("John 3:16-4:1");
    expect(Reference.parse("John 21:25-Acts 1:2").displayString).toBe("John 21:25-Acts 1:2");
    expect(Reference.parse("John 3:16A").displayString).toBe("John 3:16a");
    expect(Reference.parse("II Cor 5:17").displayString).toBe("2 Corinthians 5:17");
    expect(Reference.parse("Second Corinthians 5:17").displayString).toBe("2 Corinthians 5:17");
    expect(Reference.parse("يوحنا ٣:١٦").displayString).toBe("John 3:16");
    expect(Reference.parse("Ｊｏｈｎ　３：１６").displayString).toBe("John 3:16");
  });

  test("reads Jn as John and Jon as Jonah in typed English", () => {
    expect(Reference.parse("Jn 3:16").displayString).toBe("John 3:16");
    expect(Reference.parse("Jo 3:16").displayString).toBe("John 3:16");
    expect(Reference.parse("Jon 1:1").displayString).toBe("Jonah 1:1");
    expect(Reference.parse("Jn 1:1", { language: "pt" }).displayString).toBe("Jonah 1:1");
  });

  test("selects a language by instance, code or name", () => {
    for (const language of [Languages.spanish, "es", "Spanish", "spa", "es-MX"]) {
      expect(Reference.parse("Juan 3:16", { language }).displayString).toBe("John 3:16");
    }
    expect(Reference.parse("Juan 3:16").displayString).toBe("John 3:16");
    expect(Reference.parse("Juan 3:16", { language: "auto" }).displayString).toBe("John 3:16");
    expect(Reference.parse("Juan 3:16", { language: null }).displayString).toBe("John 3:16");
    expect(codeOf(() => Reference.parse("Juan 3:16", { language: "en" }))).toBe("unknown_book");
    expect(codeOf(() => Reference.parse("John 3:16", { language: "fi" }))).toBe(
      "unsupported_language",
    );
    expect(codeOf(() => Reference.parse("John 3:16", { language: "klingon" }))).toBe(
      "unsupported_language",
    );
  });

  test("reports stable error codes", () => {
    expect(codeOf(() => Reference.parse(""))).toBe("empty_reference");
    expect(codeOf(() => Reference.parse(" ‏ "))).toBe("empty_reference");
    expect(codeOf(() => Reference.parse("John"))).toBe("pattern_mismatch");
    expect(codeOf(() => Reference.parse("Nope 3:16"))).toBe("unknown_book");
    expect(codeOf(() => Reference.parse("John 0:1"))).toBe("non_positive_numeric_token");
    expect(codeOf(() => Reference.parse("John 1000:1"))).toBe("numeric_token_out_of_range");
    expect(codeOf(() => Reference.parse("John 99999999999999999999:1"))).toBe(
      "numeric_token_out_of_range",
    );
    expect(codeOf(() => Reference.parse("John 3:17-16"))).toBe("same_book_range_not_ascending");
    expect(codeOf(() => Reference.parse("Acts 1:1-John 1:1"))).toBe(
      "cross_book_range_not_ascending",
    );
    expect(codeOf(() => VerseRangeRef.parse("John 3:16"))).toBe("pattern_mismatch");
    expect(codeOf(() => VerseRef.parse("John 3:16-17"))).toBe("pattern_mismatch");
  });

  test("offers nullable and result-returning variants", () => {
    expect(Reference.tryParse("nope")).toBeNull();
    expect(VerseRef.tryParse("John 3:16")?.verse).toBe(16);
    expect(VerseRef.tryParse("John 3:16-17")).toBeNull();
    expect(VerseRangeRef.tryParse("John 3:16-17")?.end.verse).toBe(17);
    expect(VerseRangeRef.tryParse("John 3:16")).toBeNull();

    const failure = Reference.parseResult("Nope 3:16");
    expect(failure.ok).toBe(false);
    expect(failure.error?.code).toBe("unknown_book");
    expect(failure.error?.details).toContain("Nope");
    expect(failure.error?.message).toContain("unknown_book");
    expect(failure.value).toBeUndefined();

    const success = VerseRef.parseResult("  Juan   3:16 ");
    if (!success.ok) throw new Error("expected success");
    expect(success.value.displayString).toBe("John 3:16");
    expect(success.metadata.normalizedInput).toBe("Juan 3:16");
    expect(success.metadata.detectedLanguage).toBe(Languages.spanish);
    expect(success.metadata.bookMatches[0]?.input).toBe("Juan");
    expect(VerseRangeRef.parseResult("John 3:16-17").ok).toBe(true);
  });
});

describe("ReferenceParser", () => {
  test("lets custom aliases outrank bundled ones", () => {
    const parser = new ReferenceParser({ aliases: { favorite: Books.john, jn: "jon" } });
    expect(parser.parse("Favorite 3:16").displayString).toBe("John 3:16");
    expect(parser.parse("Jn 1:1").displayString).toBe("Jonah 1:1");
    expect(parser.parse("favorite 3:16", { language: "es" }).displayString).toBe("John 3:16");
    expect(parser.aliases.get("favorite")).toBe(Books.john);
    expect(ReferenceParser.standard.tryParse("favorite 3:16")).toBeNull();
    expect(ReferenceParser.standard).toBe(ReferenceParser.standard);
    const fromMap = new ReferenceParser({ aliases: new Map([["fav", Books.acts]]) });
    expect(fromMap.parseVerse("fav 2:1").book).toBe(Books.acts);
  });

  test("scopes aliases to a language, including one without bundled data", () => {
    const parser = new ReferenceParser({
      aliasesByLanguage: { fi: { Johannes: Books.john }, es: { Juanito: "jo" } },
    });
    expect(parser.parse("Johannes 3:16", { language: "fi" }).displayString).toBe("John 3:16");
    expect(parser.parse("Juanito 3:16").displayString).toBe("John 3:16");
    expect(parser.tryParse("Juanito 3:16", { language: "fr" })).toBeNull();
    expect(parser.aliasesByLanguage.get(Languages.finnish)?.get("Johannes")).toBe(Books.john);
    const keyedByLanguage = new ReferenceParser({
      aliasesByLanguage: new Map([[Languages.greek, { Ioannes: Books.john }]]),
    });
    expect(keyedByLanguage.parse("Ioannes 1:1", { language: "el" }).displayString).toBe("John 1:1");
  });

  test("validates its configuration", () => {
    expect(() => new ReferenceParser({ preferredLanguages: ["auto"] })).toThrow(RangeError);
    expect(() => new ReferenceParser({ aliasesByLanguage: { auto: {} } })).toThrow(RangeError);
    expect(() => new ReferenceParser({ preferredLanguages: ["klingon"] })).toThrow(RangeError);
    expect(() => new ReferenceParser({ aliases: { "  ": Books.john } })).toThrow(RangeError);
    expect(() => new ReferenceParser({ aliases: { x: "nope" } })).toThrow(BibleBookError);
    expect(() => new ReferenceParser({ ambiguityPolicy: "strict" as unknown as "reject" })).toThrow(
      RangeError,
    );
    expect(
      new ReferenceParser({ preferredLanguages: ["pt", "pt", Languages.spanish] })
        .preferredLanguages,
    ).toEqual([Languages.portuguese, Languages.spanish]);
  });

  test("orders ambiguous aliases by language priority", () => {
    const standard = ReferenceParser.standard.parseResult("Jn 1:1");
    if (!standard.ok) throw new Error("expected success");
    expect(standard.value.displayString).toBe("John 1:1");
    expect(standard.metadata.hasAmbiguity).toBe(true);
    expect(standard.metadata.detectedLanguages).toEqual([Languages.english]);
    expect(
      standard.metadata.alternateMatches.some((candidate) => candidate.book === Books.jonah),
    ).toBe(true);
    expect(standard.metadata.toJSON().bookMatches[0]?.selected).toStrictEqual({
      book: "jo",
      alias: "Jn",
      language: "en",
      custom: false,
    });

    const portugueseFirst = new ReferenceParser({ preferredLanguages: ["pt"] });
    expect(portugueseFirst.parse("Jn 1:1").displayString).toBe("Jonah 1:1");

    const strict = new ReferenceParser({ ambiguityPolicy: "reject" });
    expect(codeOf(() => strict.parse("Jn 1:1"))).toBe("ambiguous_book");
    expect(strict.parse("John 1:1").displayString).toBe("John 1:1");
    expect(strict.tryParseBook("Jn")).toBeNull();
    const resolved = new ReferenceParser({
      ambiguityPolicy: "reject",
      aliases: { jn: Books.john },
    });
    expect(resolved.parse("Jn 1:1").displayString).toBe("John 1:1");
  });

  test("resolves a book name on its own", () => {
    const parser = ReferenceParser.standard;
    expect(parser.tryParseBook("1 Cor")).toBe(Books.firstCorinthians);
    expect(parser.tryParseBook("1cor.")).toBe(Books.firstCorinthians);
    expect(parser.tryParseBook("Génesis", { language: "es" })).toBe(Books.genesis);
    expect(parser.tryParseBook("Génesis", { language: "fr" })).toBeNull();
    expect(parser.tryParseBook("Genesis", { language: "fi" })).toBeNull();
    expect(parser.tryParseBook("Ps 2")).toBeNull();
    expect(parser.tryParseBook("PS2")).toBe(Books.psalm151);
    expect(parser.tryParseBook("")).toBeNull();
  });
});

describe("Passage parsing", () => {
  test("parses books, chapters, lists and sequences", () => {
    expect(Passage.parse("John").type).toBe("book");
    expect(Passage.parse("John 3").type).toBe("chapter");
    expect(Passage.parse("John 3-5").displayString).toBe("John 3-5");
    expect(Passage.parse("John 3:16").type).toBe("verses");
    expect(Passage.parse("John 3:16,18-20,4:1").displayString).toBe("John 3:16,18-20,4:1");
    const sequence = Passage.parse("Jn 3:16,18–20; Hechos 2; Jude");
    expect(sequence.displayString).toBe("John 3:16,18-20; Acts 2; Jude");
    if (sequence.type !== "sequence") throw new Error("expected a sequence");
    expect(sequence.passages.map((passage) => passage.type)).toEqual(["verses", "chapter", "book"]);
    expect(Passage.parse("Ps 23").displayString).toBe("Psalms 23");
    expect(Passage.parse("Psalm 151").displayString).toBe("Psalm 151");
  });

  test("reads a lone number in a single-chapter book as a verse", () => {
    expect(Passage.parse("Jude 5").displayString).toBe("Jude 1:5");
    expect(Passage.parse("Jude 5-7").displayString).toBe("Jude 1:5-7");
    expect(Passage.parse("Philemon 5a").displayString).toBe("Philemon 1:5a");
    expect(Passage.parse("John 5").displayString).toBe("John 5");
    const parser = new PassageParser({ singleChapterBooks: [Books.john] });
    expect(parser.parse("John 5").displayString).toBe("John 1:5");
    expect(parser.parse("Jude 5").displayString).toBe("Jude 5");
    expect(parser.singleChapterBooks.has(Books.john)).toBe(true);
  });

  test("uses the supplied reference parser", () => {
    const parser = new PassageParser({
      referenceParser: new ReferenceParser({ aliases: { favorite: Books.john } }),
    });
    expect(parser.parse("favorite 3; favorite 4:1").displayString).toBe("John 3; John 4:1");
    expect(parser.tryParse("nope 3")).toBeNull();
    const result = parser.parseResult("favorite 3 ;  Acts 2");
    if (!result.ok) throw new Error("expected success");
    expect(result.metadata.normalizedInput).toBe("favorite 3 ; Acts 2");
    expect(result.metadata.bookMatches.map((match) => match.selected.isCustom)).toEqual([
      true,
      false,
    ]);
    expect(result.metadata.detectedLanguage).toBe(Languages.english);
  });

  test("reports stable error codes", () => {
    expect(codeOf(() => Passage.parse(" "))).toBe("empty_reference");
    expect(codeOf(() => Passage.parse("John 3;"))).toBe("pattern_mismatch");
    expect(codeOf(() => Passage.parse("Nope 3"))).toBe("unknown_book");
    expect(codeOf(() => Passage.parse("3:16"))).toBe("unknown_book");
    expect(codeOf(() => Passage.parse("John 5-3"))).toBe("same_book_range_not_ascending");
    expect(codeOf(() => Passage.parse("John 3:16,,18"))).toBe("pattern_mismatch");
    expect(codeOf(() => Passage.parse("John 3:18-16,20"))).toBe("same_book_range_not_ascending");
    expect(codeOf(() => Passage.parse("John 1000"))).toBe("numeric_token_out_of_range");
    expect(codeOf(() => Passage.parse("John 3", { language: "fi" }))).toBe("unsupported_language");
    expect(Passage.parseResult("Nope 3").error?.code).toBe("unknown_book");
  });
});
