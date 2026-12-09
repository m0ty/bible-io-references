import { describe, expect, test } from "vitest";
import {
  BookPassage,
  Books,
  ChapterPassage,
  Passage,
  PassageSequence,
  Reference,
  ReferenceFormatError,
  VersePassage,
  VerseRangeRef,
  VerseRef,
} from "../src/index.js";

const john316 = new VerseRef({ book: Books.john, chapter: 3, verse: 16 });

describe("VerseRef", () => {
  test("holds its coordinates and is immutable", () => {
    const verse = new VerseRef({ book: Books.john, chapter: 1, verse: 5, subdivision: "a" });
    expect(verse.type).toBe("verse");
    expect(verse.verseLabel).toBe("5a");
    expect(verse.displayString).toBe("John 1:5a");
    expect(String(verse)).toBe("John 1:5a");
    expect(`${verse}`).toBe("John 1:5a");
    expect(john316.subdivision).toBeNull();
    expect(Object.isFrozen(verse)).toBe(true);
    expect(() => {
      (verse as { chapter: number }).chapter = 2;
    }).toThrow(TypeError);
  });

  test("rejects coordinates outside the broad limits", () => {
    const make = (changes: object) => () =>
      new VerseRef({ book: Books.john, chapter: 1, verse: 1, ...changes });
    for (const changes of [
      { chapter: 0 },
      { chapter: 1000 },
      { chapter: 1.5 },
      { verse: 0 },
      { verse: 1000 },
      { verse: Number.NaN },
      { subdivision: "A" },
      { subdivision: "ab" },
      { subdivision: "" },
    ]) {
      expect(make(changes), JSON.stringify(changes)).toThrow(RangeError);
    }
    expect(make({ book: "jo" })).toThrow(TypeError);
    expect(make({ chapter: 999, verse: 999, subdivision: "z" })).not.toThrow();
  });

  test("compares by book, chapter, verse, then subdivision", () => {
    const at = (chapter: number, verse: number, subdivision?: string, book = Books.john) =>
      new VerseRef({ book, chapter, verse, subdivision });
    const sorted = [
      at(1, 6),
      at(1, 5, "b"),
      at(1, 5),
      at(1, 5, "a"),
      at(1, 1, undefined, Books.acts),
      at(2, 1),
    ]
      .sort((left, right) => left.compareTo(right))
      .map(String);
    expect(sorted).toEqual([
      "John 1:5",
      "John 1:5a",
      "John 1:5b",
      "John 1:6",
      "John 2:1",
      "Acts 1:1",
    ]);
    expect(at(1, 5).compareTo(at(1, 5))).toBe(0);
  });

  test("has value equality", () => {
    expect(john316.equals(new VerseRef({ book: Books.john, chapter: 3, verse: 16 }))).toBe(true);
    expect(john316.equals(john316.copyWith({ subdivision: "a" }))).toBe(false);
    expect(john316.equals({ book: Books.john, chapter: 3, verse: 16 })).toBe(false);
    expect(john316.equals(null)).toBe(false);
  });

  test("copies with replaced fields", () => {
    const verse = john316.copyWith({ subdivision: "b" });
    expect(verse.copyWith({ verse: 17 }).displayString).toBe("John 3:17b");
    expect(verse.copyWith({ subdivision: null }).displayString).toBe("John 3:16");
    expect(verse.copyWith({ book: Books.acts, chapter: 2 }).displayString).toBe("Acts 2:16b");
    expect(() => verse.copyWith({ chapter: 0 })).toThrow(RangeError);
  });

  test("serializes to the stable JSON form", () => {
    expect(john316.toJSON()).toStrictEqual({ type: "verse", book: "jo", chapter: 3, verse: 16 });
    expect(JSON.stringify(john316.copyWith({ subdivision: "a" }))).toBe(
      '{"type":"verse","book":"jo","chapter":3,"verse":16,"subdivision":"a"}',
    );
    expect(VerseRef.fromJSON(john316.toJSON()).equals(john316)).toBe(true);
  });

  test("reads stored book names in every accepted spelling", () => {
    const read = (book: string) => VerseRef.fromJSON({ book, chapter: 1, verse: 1 }).book;
    expect(read("jo")).toBe(Books.john);
    expect(read("JO")).toBe(Books.john);
    expect(read("John")).toBe(Books.john);
    expect(read("firstSamuel")).toBe(Books.firstSamuel);
    expect(read("1 Samuel")).toBe(Books.firstSamuel);
    expect(read(" jon ")).toBe(Books.jonah);
    expect(read("jn")).toBe(Books.jonah);
    expect(
      VerseRef.fromJSON({ book: "jo", chapter: 1, verse: 1, subdivision: null }).subdivision,
    ).toBeNull();
  });

  test("rejects JSON of the wrong shape", () => {
    for (const json of [
      null,
      "John 3:16",
      [],
      { chapter: 1, verse: 1 },
      { book: "", chapter: 1, verse: 1 },
      { book: "nope", chapter: 1, verse: 1 },
      { book: "jo", chapter: "1", verse: 1 },
      { book: "jo", chapter: 1, verse: 1.5 },
      { book: "jo", chapter: 1, verse: 1, subdivision: 1 },
    ]) {
      expect(() => VerseRef.fromJSON(json), JSON.stringify(json)).toThrow(ReferenceFormatError);
    }
    expect(() => VerseRef.fromJSON({ book: "jo", chapter: 0, verse: 1 })).toThrow(RangeError);
  });
});

describe("VerseRangeRef", () => {
  const range = new VerseRangeRef(john316, john316.copyWith({ verse: 17 }));

  test("requires ascending endpoints", () => {
    expect(range.type).toBe("range");
    expect(() => new VerseRangeRef(john316, john316)).toThrow(RangeError);
    expect(() => new VerseRangeRef(range.end, range.start)).toThrow(RangeError);
    expect(() => range.copyWith({ end: john316 })).toThrow(RangeError);
    expect(new VerseRangeRef(john316, john316.copyWith({ subdivision: "a" })).displayString).toBe(
      "John 3:16-16a",
    );
  });

  test("displays compactly", () => {
    const acts = new VerseRef({ book: Books.acts, chapter: 1, verse: 2 });
    expect(range.displayString).toBe("John 3:16-17");
    expect(range.copyWith({ end: john316.copyWith({ chapter: 4, verse: 1 }) }).displayString).toBe(
      "John 3:16-4:1",
    );
    expect(new VerseRangeRef(john316, acts).displayString).toBe("John 3:16-Acts 1:2");
  });

  test("round-trips through JSON", () => {
    expect(range.toJSON()).toStrictEqual({
      type: "range",
      start: { type: "verse", book: "jo", chapter: 3, verse: 16 },
      end: { type: "verse", book: "jo", chapter: 3, verse: 17 },
    });
    const restored = Reference.fromJSON(JSON.parse(JSON.stringify(range)));
    expect(restored.equals(range)).toBe(true);
    expect(restored.equals(john316)).toBe(false);
    expect(() => Reference.fromJSON({ type: "chapter" })).toThrow(ReferenceFormatError);
    expect(() => VerseRangeRef.fromJSON({ type: "range", start: john316.toJSON() })).toThrow(
      ReferenceFormatError,
    );
    expect(() =>
      VerseRangeRef.fromJSON({ start: range.end.toJSON(), end: range.start.toJSON() }),
    ).toThrow(RangeError);
  });

  test("narrows by type", () => {
    const reference: Reference = Reference.parse("John 3:16-17");
    expect(Reference.isReference(reference)).toBe(true);
    expect(Reference.isReference({ type: "verse" })).toBe(false);
    if (reference.type !== "range") throw new Error("expected a range");
    expect(reference.end.verse).toBe(17);
  });
});

describe("passages", () => {
  test("book passages", () => {
    const passage = new BookPassage(Books.john);
    expect(passage.displayString).toBe("John");
    expect(passage.toJSON()).toStrictEqual({ type: "book", book: "jo" });
    expect(passage.equals(new BookPassage(Books.john))).toBe(true);
    expect(passage.equals(new BookPassage(Books.acts))).toBe(false);
  });

  test("chapter passages", () => {
    const one = new ChapterPassage(Books.john, 3);
    const several = new ChapterPassage(Books.john, 3, 5);
    expect(one.endChapter).toBeNull();
    expect(one.displayString).toBe("John 3");
    expect(several.displayString).toBe("John 3-5");
    expect(one.toJSON()).toStrictEqual({
      type: "chapter",
      book: "jo",
      startChapter: 3,
      endChapter: null,
    });
    expect(ChapterPassage.fromJSON({ book: "jo", startChapter: 3 }).equals(one)).toBe(true);
    expect(several.equals(one)).toBe(false);
    expect(() => new ChapterPassage(Books.john, 3, 3)).toThrow(RangeError);
    expect(() => new ChapterPassage(Books.john, 0)).toThrow(RangeError);
    expect(() => new ChapterPassage(Books.john, 1, 1000)).toThrow(RangeError);
    expect(() => ChapterPassage.fromJSON({ book: "jo", startChapter: 3, endChapter: "5" })).toThrow(
      ReferenceFormatError,
    );
  });

  test("verse passages and sequences", () => {
    const verses = new VersePassage([
      john316,
      Reference.parse("John 3:18-20"),
      Reference.parse("John 4:1"),
    ]);
    expect(verses.displayString).toBe("John 3:16,18-20,4:1");
    expect(Object.isFrozen(verses.selections)).toBe(true);
    expect(() => new VersePassage([])).toThrow(RangeError);
    expect(() => new VersePassage([{} as VerseRef])).toThrow(TypeError);

    const sequence = new PassageSequence([verses, new ChapterPassage(Books.acts, 2)]);
    expect(sequence.displayString).toBe("John 3:16,18-20,4:1; Acts 2");
    expect(String(sequence)).toBe(sequence.displayString);
    expect(() => new PassageSequence([])).toThrow(RangeError);

    const restored = Passage.fromJSON(JSON.parse(JSON.stringify(sequence)));
    expect(restored.equals(sequence)).toBe(true);
    expect(restored.equals(verses)).toBe(false);
    expect(Passage.isPassage(restored)).toBe(true);
    expect(Passage.isPassage(john316)).toBe(false);
    expect(() => Passage.fromJSON({ type: "verse" })).toThrow(ReferenceFormatError);
    expect(() => Passage.fromJSON({ type: "verses", selections: "John" })).toThrow(
      ReferenceFormatError,
    );
    expect(() => Passage.fromJSON({ type: "sequence" })).toThrow(ReferenceFormatError);
  });
});
