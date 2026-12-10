// Evaluates a parity corpus with this package and writes one JSON result per line.
//
// Usage: node tools/parity/run.mjs CORPUS OUTPUT

import { readFileSync, writeFileSync } from "node:fs";
import {
  BibleBook,
  BibleLanguage,
  Passage,
  PassageParser,
  ReferenceExtractor,
  ReferenceFormatError,
  ReferenceParseError,
  ReferenceParser,
  VerseLabel,
  normalizeReferenceInputDetailed,
  referenceFromOsisIdentifier,
  referenceFromUsfmIdentifier,
} from "../../dist/index.js";

const [corpus, output] = process.argv.slice(2);
const standard = new ReferenceParser();
const parsers = new Map();

function referenceParser(config) {
  if (!config) return standard;
  const key = JSON.stringify(config);
  if (!parsers.has(key)) {
    parsers.set(
      key,
      new ReferenceParser({
        aliases: config.aliases ?? {},
        aliasesByLanguage: config.aliasesByLanguage ?? {},
        preferredLanguages: config.preferred ?? [],
        ambiguityPolicy: config.ambiguity === "reject" ? "reject" : "preferLanguagePriority",
      }),
    );
  }
  return parsers.get(key);
}

const outcome = (result) =>
  result.ok
    ? {
        value: result.value.toJSON(),
        display: String(result.value),
        meta: result.metadata.toJSON(),
      }
    : { error: result.error.code };

function evaluate(c) {
  const options = { language: c.language ?? null };
  const parser = referenceParser(c.config);
  switch (c.op) {
    case "ref":
      return outcome(parser.parseResult(c.text, options));
    case "verse":
      return outcome(parser.parseVerseResult(c.text, options));
    case "range":
      return outcome(parser.parseRangeResult(c.text, options));
    case "book":
      return parser.tryParseBook(c.text, options)?.abbreviation ?? null;
    case "passage": {
      const passageParser = new PassageParser({
        referenceParser: parser,
        ...(c.single
          ? { singleChapterBooks: c.single.map((code) => BibleBook.fromAbbreviation(code)) }
          : {}),
      });
      const result = outcome(passageParser.parseResult(c.text, options));
      if (result.value) {
        const passage = passageParser.parse(c.text, options);
        result.osis = passage.osisIdentifier;
        result.usfm = passage.usfmIdentifier;
        if (!Passage.fromJSON(JSON.parse(JSON.stringify(passage))).equals(passage)) {
          throw new Error("JSON round trip");
        }
      }
      return result;
    }
    case "extract": {
      const extractor = new ReferenceExtractor({
        parser: new PassageParser({ referenceParser: parser }),
        includeBareBooks: c.bare,
        ...(c.behind ? { maxLookBehind: c.behind, maxLookAhead: c.ahead } : {}),
      });
      return extractor.extract(c.text, options).map((match) => ({
        start: match.start,
        end: match.end,
        source: match.sourceText,
        value: match.passage.toJSON(),
        meta: match.metadata.toJSON(),
      }));
    }
    case "format":
      return Passage.parse(c.text).format({
        language: c.language,
        bookNameStyle: c.style,
        compactRanges: c.compact,
      });
    case "lang":
      return BibleLanguage.tryParse(c.text)?.code ?? null;
    case "norm": {
      const detailed = normalizeReferenceInputDetailed(c.text);
      return {
        text: detailed.normalizedText,
        spans: detailed.sourceSpans.map((span) => [span.start, span.end]),
      };
    }
    case "osis":
    case "usfm":
      try {
        return (
          c.op === "osis"
            ? referenceFromOsisIdentifier(c.text)
            : referenceFromUsfmIdentifier(c.text)
        ).toJSON();
      } catch (error) {
        if (error instanceof ReferenceFormatError) return { error: "format" };
        throw error;
      }
    case "label": {
      const result = VerseLabel.parseResult(c.text);
      if (!result.ok) return { error: result.error.code };
      const label = result.value;
      return {
        display: label.displayString,
        combined: label.isCombined,
        reference: label
          .toReference({ book: BibleBook.fromAbbreviation("jo"), chapter: 1 })
          .toJSON(),
        normalized: result.metadata.normalizedInput,
      };
    }
    default:
      throw new Error(`unknown op ${c.op}`);
  }
}

const lines = readFileSync(corpus, "utf8").split("\n").filter(Boolean);
const results = [];
for (const line of lines) {
  const c = JSON.parse(line);
  try {
    results.push(JSON.stringify(evaluate(c)));
  } catch (error) {
    if (error instanceof ReferenceParseError) results.push(JSON.stringify({ error: error.code }));
    else results.push(JSON.stringify({ crash: String(error) }));
  }
}
writeFileSync(output, results.join("\n") + "\n");
console.error(`${results.length} cases evaluated`);
