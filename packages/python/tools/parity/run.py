"""Evaluate a cross-package parity corpus with this package.

Usage, from the repository root:
    python packages/python/tools/parity/run.py CORPUS OUTPUT

Writes one JSON result per corpus line in the shared result shape (see
tools/parity/README.md). Source offsets are converted from Python code points
to UTF-16 code units so that every package reports the same numbers.
"""

import json
from pathlib import Path
import sys

import bible_io_references as api

STANDARD = api.ReferenceParser()
PARSERS: dict[str, api.ReferenceParser] = {}


def reference_parser(config):
    if config is None:
        return STANDARD
    key = json.dumps(config, sort_keys=True)
    if key not in PARSERS:

        def table(source):
            return {
                alias: api.BibleBookEnum.from_abbreviation(code)
                for alias, code in (source or {}).items()
            }

        PARSERS[key] = api.ReferenceParser(
            aliases=table(config.get("aliases")),
            aliases_by_language={
                api.BibleLanguageEnum.parse(language): table(entries)
                for language, entries in (config.get("aliasesByLanguage") or {}).items()
            },
            preferred_languages=[
                api.BibleLanguageEnum.parse(code)
                for code in config.get("preferred") or []
            ],
            ambiguity_policy=config.get("ambiguity", "prefer_language_priority"),
        )
    return PARSERS[key]


def utf16_offsets(text):
    """Map each code point index (and the end) to a UTF-16 offset."""
    offsets = [0]
    for character in text:
        offsets.append(offsets[-1] + (2 if ord(character) > 0xFFFF else 1))
    return offsets


def outcome(result):
    if not result.is_success:
        return {"error": result.error_or_none.code}
    value = result.value_or_none
    return {
        "value": value.to_dict(),
        "display": str(value),
        "meta": result.metadata.to_dict(),
    }


def evaluate(case):
    op = case["op"]
    text = case["text"]
    language = case.get("language")
    if language is not None:
        language = api.BibleLanguageEnum.parse(language)
    parser = reference_parser(case.get("config"))
    if op == "ref":
        return outcome(parser.parse_result(text, language=language))
    if op == "verse":
        return outcome(parser.parse_verse_result(text, language=language))
    if op == "range":
        return outcome(parser.parse_range_result(text, language=language))
    if op == "book":
        book = parser.try_parse_book(text, language=language)
        return None if book is None else book.abbreviation
    if op == "passage":
        single = case.get("single")
        passage_parser = api.PassageParser(
            reference_parser=parser,
            single_chapter_books=None
            if single is None
            else [api.BibleBookEnum.from_abbreviation(code) for code in single],
        )
        result = outcome(passage_parser.parse_result(text, language=language))
        if "value" in result:
            passage = passage_parser.parse(text, language=language)
            result["osis"] = passage.osis_identifier
            result["usfm"] = passage.usfm_identifier
        return result
    if op == "extract":
        options = {}
        if case.get("behind") is not None:
            options = dict(max_lookbehind=case["behind"], max_lookahead=case["ahead"])
        extractor = api.ReferenceExtractor(
            api.PassageParser(reference_parser=parser),
            include_bare_books=case["bare"],
            **options,
        )
        offsets = utf16_offsets(text)
        return [
            {
                "start": offsets[match.start],
                "end": offsets[match.end],
                "source": match.source_text,
                "value": match.passage.to_dict(),
                "meta": match.metadata.to_dict(),
            }
            for match in extractor.extract(text, language=language)
        ]
    if op == "format":
        return api.Passage.parse(text).format(
            language=language,
            book_name_style=case["style"],
            compact_ranges=case["compact"],
        )
    if op == "lang":
        parsed = api.BibleLanguageEnum.try_parse(text)
        return None if parsed is None else parsed.code
    if op == "norm":
        detailed = api.normalize_reference_input_detailed(text)
        offsets = utf16_offsets(text)
        spans = []
        # One span per UTF-16 code unit of the normalized text.
        for character, span in zip(detailed.normalized_text, detailed.source_spans):
            for _ in range(2 if ord(character) > 0xFFFF else 1):
                spans.append([offsets[span.start], offsets[span.end]])
        return {"text": detailed.normalized_text, "spans": spans}
    if op in ("osis", "usfm"):
        convert = (
            api.reference_from_osis_identifier
            if op == "osis"
            else api.reference_from_usfm_identifier
        )
        try:
            return convert(text).to_dict()
        except api.IdentifierError:
            return {"error": "format"}
    if op == "label":
        result = api.VerseLabel.parse_result(text)
        if not result.is_success:
            return {"error": result.error_or_none.code}
        label = result.value_or_none
        return {
            "display": label.display_string,
            "combined": label.is_combined,
            "reference": label.to_reference(
                book=api.BibleBookEnum.from_abbreviation("jo"), chapter=1
            ).to_dict(),
            "normalized": result.metadata.normalized_input,
        }
    raise ValueError(f"unknown op {op}")


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: run.py CORPUS OUTPUT")
    lines = Path(sys.argv[1]).read_text(encoding="utf8").split("\n")
    results = []
    for line in filter(None, lines):
        case = json.loads(line)
        try:
            result = evaluate(case)
        except api.ParseVerseRefError as error:
            result = {"error": error.code}
        except Exception as error:  # noqa: BLE001 - reported as a difference
            result = {"crash": f"{type(error).__name__}: {error}"}
        results.append(json.dumps(result, ensure_ascii=False))
    # surrogatepass keeps lone surrogates from the corpus as JSON escapes.
    Path(sys.argv[2]).write_bytes(
        ("\n".join(results) + "\n").encode("utf8", "surrogatepass")
    )
    print(f"{len(results)} cases evaluated", file=sys.stderr)


if __name__ == "__main__":
    main()
