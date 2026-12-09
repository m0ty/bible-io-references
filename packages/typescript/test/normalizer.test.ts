import { describe, expect, test } from "vitest";
import { normalizeReferenceInput, normalizeReferenceInputDetailed } from "../src/index.js";

describe("normalizeReferenceInput", () => {
  test("returns plain text unchanged", () => {
    const text = "John 3:16-17; Acts 2";
    expect(normalizeReferenceInput(text)).toBe(text);
    expect(normalizeReferenceInput("")).toBe("");
    expect(normalizeReferenceInput("Génesis 圣经 יוחנן")).toBe("Génesis 圣经 יוחנן");
  });

  test("normalizes digits, fullwidth forms, punctuation and spaces", () => {
    expect(normalizeReferenceInput("John ٣：١٦")).toBe("John 3:16");
    expect(normalizeReferenceInput("۳۴")).toBe("34");
    expect(normalizeReferenceInput("Ｊｏｈｎ　３：１６Ａ")).toBe("John 3:16A");
    expect(normalizeReferenceInput("3∶16–17—18―19−20־21")).toBe("3:16-17-18-19-20-21");
    expect(normalizeReferenceInput("1،2、3؛4")).toBe("1,2,3;4");
    expect(normalizeReferenceInput("a b c d")).toBe("a b c d");
  });

  test("removes marks and invisible controls", () => {
    expect(normalizeReferenceInput("‏John‎ 3:16‬")).toBe("John 3:16");
    expect(normalizeReferenceInput("בְּרֵאשִׁית")).toBe("בראשית");
    expect(normalizeReferenceInput("Génesis")).toBe("Genesis");
    expect(normalizeReferenceInput("a­b﻿c️")).toBe("abc");
  });
});

describe("normalizeReferenceInputDetailed", () => {
  test("maps every output unit back to its source", () => {
    const detailed = normalizeReferenceInputDetailed("‏Jóhn ٣");
    expect(detailed.originalText).toBe("‏Jóhn ٣");
    expect(detailed.normalizedText).toBe("John 3");
    expect(detailed.changed).toBe(true);
    expect(detailed.normalizedLength).toBe(6);
    expect(detailed.sourceSpans).toEqual([
      { start: 0, end: 2 }, // the leading mark is attached to J
      { start: 2, end: 4 }, // o and its combining accent
      { start: 4, end: 5 },
      { start: 5, end: 6 },
      { start: 6, end: 7 },
      { start: 7, end: 8 },
    ]);
    expect(detailed.mapNormalizedSpan(0, 4)).toEqual({ start: 0, end: 6 });
    expect(detailed.originalTextFor(1, 2)).toBe("ó");
    expect(detailed.originalTextFor(5, 6)).toBe("٣");
    expect(Object.isFrozen(detailed)).toBe(true);
  });

  test("maps empty spans to a position", () => {
    const detailed = normalizeReferenceInputDetailed("áb");
    expect(detailed.mapNormalizedSpan(0, 0)).toEqual({ start: 0, end: 0 });
    expect(detailed.mapNormalizedSpan(1, 1)).toEqual({ start: 2, end: 2 });
    expect(detailed.mapNormalizedSpan(2, 2)).toEqual({ start: 3, end: 3 });
    const removed = normalizeReferenceInputDetailed("‏́");
    expect(removed.normalizedText).toBe("");
    expect(removed.mapNormalizedSpan(0, 0)).toEqual({ start: 0, end: 2 });
    expect(normalizeReferenceInputDetailed("").mapNormalizedSpan(0, 0)).toEqual({
      start: 0,
      end: 0,
    });
  });

  test("keeps astral characters and lone surrogates intact", () => {
    const detailed = normalizeReferenceInputDetailed("😀1\ud83d");
    expect(detailed.normalizedText).toBe("😀1\ud83d");
    expect(detailed.changed).toBe(false);
    expect(detailed.sourceSpans.slice(0, 2)).toEqual([
      { start: 0, end: 2 },
      { start: 0, end: 2 },
    ]);
    expect(detailed.mapNormalizedSpan(1, 2)).toEqual({ start: 0, end: 2 });
  });

  test("rejects offsets outside the normalized text", () => {
    const detailed = normalizeReferenceInputDetailed("abc");
    expect(() => detailed.mapNormalizedSpan(-1, 1)).toThrow(RangeError);
    expect(() => detailed.mapNormalizedSpan(0, 4)).toThrow(RangeError);
    expect(() => detailed.mapNormalizedSpan(2, 1)).toThrow(RangeError);
    expect(() => detailed.mapNormalizedSpan(0.5, 1)).toThrow(RangeError);
  });
});
