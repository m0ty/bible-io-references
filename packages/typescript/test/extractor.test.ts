import { describe, expect, test } from "vitest";
import {
  Books,
  PassageMatch,
  PassageParser,
  ReferenceExtractor,
  ReferenceParser,
} from "../src/index.js";

const extractor = new ReferenceExtractor();
const sources = (text: string, target = extractor, language?: string) =>
  target.extract(text, { language }).map((match) => match.sourceText);

describe("ReferenceExtractor.extract", () => {
  test("finds passages with their UTF-16 offsets", () => {
    const prose = "Study John 3:16 and Acts 2:1-4 today.";
    const matches = extractor.extract(prose);
    expect(matches.map((match) => [match.start, match.end, String(match.passage)])).toEqual([
      [6, 15, "John 3:16"],
      [20, 30, "Acts 2:1-4"],
    ]);
    for (const match of matches) {
      expect(prose.substring(match.start, match.end)).toBe(match.sourceText);
      expect(match.length).toBe(match.sourceText.length);
      expect(match).toBeInstanceOf(PassageMatch);
    }
    expect(matches[0]?.metadata.bookMatches[0]?.selected.book).toBe(Books.john);
    expect(extractor.extract("")).toEqual([]);
    expect(extractor.extract("No references here, only 12 words and 3:16.")).toEqual([]);
  });

  test("counts offsets in UTF-16 code units after astral characters", () => {
    const prose = "😀 See John 3:16 😀";
    const [match] = extractor.extract(prose);
    expect(match?.start).toBe(7);
    expect(match?.end).toBe(16);
    expect(prose.slice(match?.start, match?.end)).toBe("John 3:16");
  });

  test("prefers the longest passage and never overlaps", () => {
    expect(sources("Read John 3:16,18-20; Acts 2 and Jude 5.")).toEqual([
      "John 3:16,18-20; Acts 2",
      "Jude 5",
    ]);
    expect(sources("John 3:16-4:1, then Romans 8")).toEqual(["John 3:16-4:1", "Romans 8"]);
  });

  test("returns the original spelling for normalized input", () => {
    const prose = "اقرأ يوحنا ٣:١٦ اليوم و Ｊｏｈｎ　１：５ａ.";
    const matches = extractor.extract(prose);
    expect(matches.map((match) => match.sourceText)).toEqual(["يوحنا ٣:١٦", "Ｊｏｈｎ　１：５ａ"]);
    expect(matches.map((match) => String(match.passage))).toEqual(["John 3:16", "John 1:5a"]);
    for (const match of matches)
      expect(prose.substring(match.start, match.end)).toBe(match.sourceText);
    expect(sources("See ‏John 3:16‏.")).toEqual(["John 3:16"]);
  });

  test("leaves ordinary words and malformed endpoints alone", () => {
    expect(sources("I am 3 years old, so 4 is next and it is 5.")).toEqual([]);
    expect(sources("mark 3 words and job 5 listings")).toEqual([]);
    expect(sources("Mark 3 and Job 5")).toEqual(["Mark 3", "Job 5"]);
    expect(sources("Read John 1:5abc today.")).toEqual([]);
    expect(sources("xJohn 3:16 John 3:16xy")).toEqual([]);
    expect(sources("John 3:16x")).toEqual(["John 3:16x"]);
    expect(sources("Chapter 2. 3 things about John 3.")).toEqual(["John 3"]);
  });

  test("includes whole books only on request", () => {
    const withBooks = new ReferenceExtractor({ includeBareBooks: true });
    expect(sources("Read Genesis and John 3 today.")).toEqual(["John 3"]);
    expect(sources("Read Genesis and John 3 today.", withBooks)).toEqual(["Genesis", "John 3"]);
    expect(sources("Romans; Acts 2", withBooks)).toEqual(["Romans; Acts 2"]);
  });

  test("honors the language and a custom parser", () => {
    expect(sources("Lee Juan 3:16 y John 3:17.")).toEqual(["Juan 3:16", "John 3:17"]);
    expect(sources("Lee Juan 3:16 y John 3:17.", extractor, "es")).toEqual([
      "Juan 3:16",
      "John 3:17",
    ]);
    expect(sources("Lee Juan 3:16 y Mateo 5.", extractor, "en")).toEqual([]);
    expect(sources("Read John 3:16.", extractor, "fi")).toEqual([]);
    expect(sources("Read John 3:16.", extractor, "klingon")).toEqual([]);
    const custom = new ReferenceExtractor({
      parser: new PassageParser({
        referenceParser: new ReferenceParser({ aliases: { Favorite: Books.john } }),
      }),
    });
    expect(sources("My Favorite 3:16 verse", custom)).toEqual(["Favorite 3:16"]);
    expect(custom.parser.referenceParser.aliases.size).toBe(1);
  });

  test("bounds how far a passage may reach", () => {
    expect(() => new ReferenceExtractor({ maxLookBehind: 0 })).toThrow(RangeError);
    expect(() => new ReferenceExtractor({ maxLookAhead: 4097 })).toThrow(RangeError);
    expect(() => new ReferenceExtractor({ maxLookAhead: 1.5 })).toThrow(RangeError);
    const narrow = new ReferenceExtractor({ maxLookBehind: 5, maxLookAhead: 4 });
    // The long book name is out of reach behind its number, and the last
    // range is cut off four code units after its first number.
    expect(sources("1 Thessalonians 5:16; John 3:16 and Acts 2:1-45", narrow)).toEqual([
      "John 3:16",
    ]);
    expect(extractor.maxLookBehind).toBe(96);
    expect(extractor.maxLookAhead).toBe(256);
    expect(extractor.includeBareBooks).toBe(false);
  });

  test("stays fast on long text", () => {
    const prose = "The quick brown fox reads Genesis 1:1 at 3 pm and 42 more. ".repeat(200);
    const started = performance.now();
    expect(extractor.extract(prose)).toHaveLength(200);
    expect(performance.now() - started).toBeLessThan(5000);
  });
});

describe("replacing and linking", () => {
  test("replaces matches in one pass", () => {
    const text = "See John 3:16 and Acts 2:1-4.";
    expect(extractor.replaceMatches(text, (match) => `<${match.passage.osisIdentifier}>`)).toBe(
      "See <John.3.16> and <Acts.2.1-Acts.2.4>.",
    );
    expect(extractor.replaceMatches(text, () => "John 1:1")).toBe("See John 1:1 and John 1:1.");
    expect(extractor.replaceMatches("nothing here", () => "x")).toBe("nothing here");
    expect(extractor.replaceMatches("Lee Juan 3:16.", () => "x", { language: "en" })).toBe(
      "Lee Juan 3:16.",
    );
  });

  test("writes Markdown links and escapes them", () => {
    const uriBuilder = (match: PassageMatch) =>
      new URL(`https://example.org/read?q=${encodeURIComponent(match.passage.usfmIdentifier)}`);
    expect(extractor.linkifyMarkdown("See John 3:16.", { uriBuilder })).toBe(
      "See [John 3:16](https://example.org/read?q=JHN%203%3A16).",
    );
    expect(
      extractor.linkifyMarkdown("See John 3:16.", {
        uriBuilder: () => "https://example.org/a_(b)",
        labelBuilder: (match) => `[${match.passage}] \\ ok`,
      }),
    ).toBe("See [\\[John 3:16\\] \\\\ ok](https://example.org/a_%28b%29).");
    expect(
      extractor.linkifyMarkdown("Lee Juan 3:16.", { uriBuilder: () => "x", language: "es" }),
    ).toBe("Lee [Juan 3:16](x).");
  });
});
