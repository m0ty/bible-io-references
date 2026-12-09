// Runs every shared fixture under tests/fixtures against the public API.

import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, test } from "vitest";
import {
  BibleBook,
  Passage,
  PassageParser,
  Reference,
  ReferenceExtractor,
  ReferenceFormatError,
  ReferenceParseError,
  ReferenceParser,
  VerseLabel,
  normalizeReferenceInput,
  referenceFromOsisIdentifier,
  referenceFromUsfmIdentifier,
} from "../src/index.js";

interface Fixture {
  id: string;
  operation: string;
  input: {
    text: string;
    language?: string;
    output_language?: string;
    style?: "long" | "short";
    compact?: boolean;
    format?: "osis" | "usfm";
    book?: string;
    chapter?: number;
    aliases?: Record<string, string>;
    ambiguity?: "reject" | "prefer_language_priority";
  };
  expected?: unknown;
  expected_error?: string;
}

const root = fileURLToPath(new URL("../../../", import.meta.url));
const directory = `${root}tests/fixtures`;

function execute(fixture: Fixture): unknown {
  const args = fixture.input;
  const text = args.text;
  const language = args.language ?? "auto";
  const parser = new ReferenceParser({
    aliases: args.aliases ?? {},
    ambiguityPolicy: args.ambiguity === "reject" ? "reject" : "preferLanguagePriority",
  });
  switch (fixture.operation) {
    case "parse_reference": {
      const reference = parser.parse(text, { language });
      // Check native wire round trips as well as normalized output.
      const restored = Reference.fromJSON(JSON.parse(JSON.stringify(reference)));
      if (!restored.equals(reference)) throw new Error("JSON round trip");
      return {
        value: reference.toJSON(),
        display: reference.displayString,
        osis: reference.osisIdentifier,
        usfm: reference.usfmIdentifier,
      };
    }
    case "parse_passage": {
      const passage = new PassageParser({ referenceParser: parser }).parse(text, { language });
      const restored = Passage.fromJSON(JSON.parse(JSON.stringify(passage)));
      if (!restored.equals(passage)) throw new Error("JSON round trip");
      return {
        value: passage.toJSON(),
        display: passage.displayString,
        osis: passage.osisIdentifier,
        usfm: passage.usfmIdentifier,
      };
    }
    case "format_reference":
      return parser.parse(text, { language }).format({
        language: args.output_language ?? "en",
        bookNameStyle: args.style === "short" ? "short" : "long",
        compactRanges: args.compact ?? true,
      });
    case "book_lookup": {
      const book = parser.parseVerse(`${text} 1:1`, { language }).book;
      return {
        code: book.abbreviation,
        name: book.fullName,
        osis: book.osisIdentifier,
        usfm: book.usfmIdentifier,
      };
    }
    case "identifier":
      return (
        args.format === "osis"
          ? referenceFromOsisIdentifier(text)
          : referenceFromUsfmIdentifier(text)
      ).toJSON();
    case "normalize":
      return normalizeReferenceInput(text);
    case "extract":
      return new ReferenceExtractor()
        .extract(text)
        .map((match) => ({ source: match.sourceText, value: match.passage.toJSON() }));
    case "verse_label": {
      const label = VerseLabel.parse(text);
      if (!VerseLabel.fromJSON(JSON.parse(JSON.stringify(label))).equals(label)) {
        throw new Error("JSON round trip");
      }
      return {
        value: label.toJSON(),
        display: label.displayString,
        reference: label
          .toReference({
            book: BibleBook.fromAbbreviation(args.book ?? "jo"),
            chapter: args.chapter ?? 1,
          })
          .toJSON(),
      };
    }
    default:
      throw new Error(`Unknown operation: ${fixture.operation}`);
  }
}

if (!existsSync(directory)) {
  if (existsSync(`${root}spec/VERSION`)) throw new Error("Shared fixtures missing from monorepo");
  test.skip("shared fixtures require a monorepo checkout", () => {});
} else {
  const files = readdirSync(directory)
    .filter((name) => name.endsWith(".json"))
    .sort();
  if (files.length === 0) throw new Error("Shared fixture collection is empty");
  let total = 0;
  for (const file of files) {
    const fixtures = JSON.parse(readFileSync(`${directory}/${file}`, "utf8")) as Fixture[];
    total += fixtures.length;
    describe(`shared/${file}`, () => {
      for (const fixture of fixtures) {
        test(fixture.id, () => {
          if (fixture.expected_error === undefined) {
            expect(execute(fixture)).toStrictEqual(fixture.expected);
            return;
          }
          let thrown: unknown;
          try {
            execute(fixture);
          } catch (error) {
            thrown = error;
          }
          if (fixture.expected_error === "invalid_identifier") {
            expect(thrown).toBeInstanceOf(ReferenceFormatError);
          } else {
            expect(thrown).toBeInstanceOf(ReferenceParseError);
            if (fixture.expected_error !== "invalid_reference") {
              expect((thrown as ReferenceParseError).code).toBe(fixture.expected_error);
            }
          }
        });
      }
    });
  }
  test("the shared fixture collection is not empty", () => {
    expect(total).toBeGreaterThan(0);
  });
}
