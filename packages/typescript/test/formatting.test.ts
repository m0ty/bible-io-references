import { describe, expect, test } from "vitest";
import {
  Books,
  Languages,
  Passage,
  Reference,
  ReferenceFormatError,
  ReferenceFormatter,
  ReferenceParseError,
  VerseLabel,
  referenceFromOsisIdentifier,
  referenceFromUsfmIdentifier,
} from "../src/index.js";

describe("ReferenceFormatter", () => {
  const range = Reference.parse("John 3:16-17");

  test("defaults to English long names and compact ranges", () => {
    const formatter = new ReferenceFormatter();
    expect(formatter.language).toBe(Languages.english);
    expect(formatter.bookNameStyle).toBe("long");
    expect(formatter.compactRanges).toBe(true);
    expect(formatter.format(range)).toBe("John 3:16-17");
    expect(range.format()).toBe("John 3:16-17");
  });

  test("localizes long and short book names", () => {
    expect(range.format({ language: "es" })).toBe("Juan 3:16-17");
    expect(range.format({ language: Languages.spanish, bookNameStyle: "short" })).toBe(
      "Jn 3:16-17",
    );
    expect(range.format({ bookNameStyle: "short" })).toBe("jo 3:16-17");
    expect(range.format({ language: "de" })).toBe("Johannes 3:16-17");
    expect(new ReferenceFormatter({ language: "fr" }).formatBookName(Books.genesis)).toBe("Genèse");
  });

  test("falls back to English without language data", () => {
    expect(range.format({ language: "auto" })).toBe("John 3:16-17");
    expect(range.format({ language: "fi" })).toBe("John 3:16-17");
    expect(() => range.format({ language: "klingon" })).toThrow(RangeError);
  });

  test("can repeat range components", () => {
    expect(range.format({ compactRanges: false })).toBe("John 3:16-John 3:17");
    expect(Reference.parse("John 3:16-4:1").format()).toBe("John 3:16-4:1");
    expect(Reference.parse("John 21:25-Acts 1:2").format({ language: "es" })).toBe(
      "Juan 21:25-Hechos 1:2",
    );
  });

  test("formats passages", () => {
    const passage = Passage.parse("John 3:16,18-20,4:1; Acts 2-3; Jude");
    expect(passage.format()).toBe("John 3:16,18-20,4:1; Acts 2-3; Jude");
    expect(passage.format({ language: "es" })).toBe("Juan 3:16,18-20,4:1; Hechos 2-3; Judas");
    expect(passage.format({ compactRanges: false })).toBe(
      "John 3:16,John 3:18-John 3:20,John 4:1; Acts 2-3; Jude",
    );
    expect(new ReferenceFormatter({ language: "es" }).formatPassage(passage)).toBe(
      passage.format({ language: "es" }),
    );
  });
});

describe("machine identifiers", () => {
  test("writes OSIS and USFM", () => {
    const verse = Reference.parse("John 1:5a");
    expect(verse.osisIdentifier).toBe("John.1.5!a");
    expect(verse.usfmIdentifier).toBe("JHN 1:5a");
    expect(Reference.parse("2 Cor 6:14-7:1").osisIdentifier).toBe("2Cor.6.14-2Cor.7.1");
    expect(Reference.parse("2 Cor 6:14-7:1").usfmIdentifier).toBe("2CO 6:14-7:1");
    expect(Reference.parse("John 3:16-17").usfmIdentifier).toBe("JHN 3:16-17");
    expect(Reference.parse("John 21:25a-Acts 1:2b").usfmIdentifier).toBe("JHN-ACT 21:25a-1:2b");
    const passage = Passage.parse("John 3:16,18-20,4:1; Acts 2-3; Jude");
    expect(passage.osisIdentifier).toBe(
      "John.3.16 John.3.18-John.3.20 John.4.1 Acts.2-Acts.3 Jude",
    );
    expect(passage.usfmIdentifier).toBe("JHN 3:16,18-20,JHN 4:1; ACT 2-3; JUD");
  });

  test("reads OSIS and USFM back", () => {
    for (const text of ["John 3:16", "John 1:5a-5b", "John 3:16-4:1", "John 21:25a-Acts 1:2b"]) {
      const reference = Reference.parse(text);
      expect(referenceFromOsisIdentifier(reference.osisIdentifier).equals(reference), text).toBe(
        true,
      );
      expect(referenceFromUsfmIdentifier(reference.usfmIdentifier).equals(reference), text).toBe(
        true,
      );
    }
  });

  test("is strict about syntax, case and order", () => {
    for (const text of [
      "john.3.16",
      "John.3.16 ",
      "John.3",
      "John.1.5a",
      "John.0.1",
      "John.3.17-John.3.16",
      "Nope.1.1",
      "John.1.1000",
    ]) {
      expect(() => referenceFromOsisIdentifier(text), text).toThrow(ReferenceFormatError);
    }
    for (const text of [
      "jhn 3:16",
      "JHN 3.16",
      "JHN  3:16",
      "XYZ 3:16",
      "JHN 3:17-16",
      "ACT-JHN 1:1-1:2",
      "JHN 3:16A",
    ]) {
      expect(() => referenceFromUsfmIdentifier(text), text).toThrow(ReferenceFormatError);
    }
    try {
      referenceFromOsisIdentifier("Nope.1.1");
    } catch (error) {
      expect((error as ReferenceFormatError).source).toBe("Nope.1.1");
    }
  });
});

describe("VerseLabel", () => {
  test("keeps the exact source and normalizes its display", () => {
    const label = VerseLabel.parse(" ٥A–٦a ");
    expect(label.source).toBe(" ٥A–٦a ");
    expect(label.displayString).toBe("5a-6a");
    expect(String(label)).toBe("5a-6a");
    expect(label.isCombined).toBe(true);
    expect([
      label.startVerse,
      label.startSubdivision,
      label.endVerse,
      label.endSubdivision,
    ]).toEqual([5, "a", 6, "a"]);
    expect(label.toJSON()).toStrictEqual({ label: " ٥A–٦a " });
    expect(label.toReference({ book: Books.john, chapter: 1 }).displayString).toBe("John 1:5a-6a");

    const single = VerseLabel.parse("7");
    expect(single.isCombined).toBe(false);
    expect(single.endVerse).toBeNull();
    expect(single.toReference({ book: Books.jude, chapter: 1 }).displayString).toBe("Jude 1:7");
  });

  test("compares by exact source spelling", () => {
    expect(VerseLabel.parse("5a").equals(VerseLabel.parse("5a"))).toBe(true);
    expect(VerseLabel.parse("5a").equals(VerseLabel.parse("5A"))).toBe(false);
    expect(VerseLabel.parse("5a").displayString).toBe(VerseLabel.parse("5A").displayString);
    expect(VerseLabel.fromJSON({ label: "3-4" }).equals(VerseLabel.parse("3-4"))).toBe(true);
    expect(() => VerseLabel.fromJSON({ label: 3 })).toThrow(ReferenceFormatError);
    expect(() => VerseLabel.fromJSON(null)).toThrow(ReferenceFormatError);
  });

  test("rejects invalid labels", () => {
    const code = (text: string) => VerseLabel.parseResult(text).error?.code;
    expect(code("")).toBe("empty_reference");
    expect(code("a5")).toBe("pattern_mismatch");
    expect(code("5ab")).toBe("pattern_mismatch");
    expect(code("4-3")).toBe("same_book_range_not_ascending");
    expect(code("5b-5a")).toBe("same_book_range_not_ascending");
    expect(code("0")).toBe("non_positive_numeric_token");
    expect(code("1000")).toBe("numeric_token_out_of_range");
    expect(VerseLabel.tryParse("nope")).toBeNull();
    expect(() => VerseLabel.parse("nope")).toThrow(ReferenceParseError);
    const result = VerseLabel.parseResult(" 3 – 4 ");
    expect(result.ok && result.metadata.normalizedInput).toBe("3 - 4");
    expect(() => new (VerseLabel as unknown as new () => VerseLabel)()).toThrow(TypeError);
  });
});
