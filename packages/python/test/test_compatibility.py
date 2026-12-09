"""Execute the shared contract using public native APIs."""

import json
from pathlib import Path
import pytest
import bible_io_references as api

FIXTURES = Path(__file__).resolve().parents[3] / "tests/fixtures"


def cases():
    if not FIXTURES.exists():
        if (FIXTURES.parent.parent / "spec/VERSION").exists():
            raise RuntimeError("Shared fixtures missing from monorepo")
        return []  # Standalone source archives retain all native tests.
    result = [
        case
        for path in sorted(FIXTURES.glob("*.json"))
        for case in json.loads(path.read_text(encoding="utf8"))
    ]
    if not result:
        raise RuntimeError("Shared fixture collection is empty")
    return result


def execute(case):
    args = case["input"]
    text = args["text"]
    language = args.get("language", "auto")
    parser = (
        api.ReferenceParser(
            aliases={
                alias: api.Book.parse(book)
                for alias, book in args.get("aliases", {}).items()
            },
            ambiguity_policy=args.get("ambiguity", "prefer_language_priority"),
        )
        if "aliases" in args or "ambiguity" in args
        else api.ReferenceParser.standard
    )
    operation = case["operation"]
    if operation == "parse_reference":
        ref = parser.parse(text, language=language)
        assert api.reference_from_dict(ref.to_dict()) == ref
        return dict(
            value=ref.to_dict(),
            display=str(ref),
            osis=ref.osis_identifier,
            usfm=ref.usfm_identifier,
        )
    if operation == "parse_passage":
        passage = api.PassageParser(reference_parser=parser).parse(
            text, language=language
        )
        assert api.passage_from_dict(passage.to_dict()) == passage
        return dict(
            value=passage.to_dict(),
            display=str(passage),
            osis=passage.osis_identifier,
            usfm=passage.usfm_identifier,
        )
    if operation == "format_reference":
        return parser.parse(text, language=language).format(
            language=args.get("output_language", "en"),
            book_name_style=args.get("style", "long"),
            compact_ranges=args.get("compact", True),
        )
    if operation == "book_lookup":
        book = parser.parse_book(text, language=language)
        return dict(
            code=book.abbreviation,
            name=book.full_name,
            osis=api.osis_book_identifier(book),
            usfm=api.usfm_book_identifier(book),
        )
    if operation == "identifier":
        fn = (
            api.reference_from_osis_identifier
            if args["format"] == "osis"
            else api.reference_from_usfm_identifier
        )
        return fn(text).to_dict()
    if operation == "normalize":
        return api.normalize_reference_input(text)
    if operation == "extract":
        return [
            dict(source=match.source_text, value=match.passage.to_dict())
            for match in api.ReferenceExtractor().extract(text)
        ]
    if operation == "verse_label":
        label = api.VerseLabel.parse(text)
        assert api.VerseLabel.from_dict(label.to_dict()) == label
        return dict(
            value=label.to_dict(),
            display=str(label),
            reference=label.to_reference(
                book=api.Book.parse(args.get("book", "jo")),
                chapter=args.get("chapter", 1),
            ).to_dict(),
        )
    raise AssertionError(f"Unknown operation {operation}")


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_shared(case):
    if "expected_error" in case:
        expected = case["expected_error"]
        error_type = (
            api.IdentifierError
            if expected == "invalid_identifier"
            else api.ParseVerseRefError
        )
        with pytest.raises(error_type) as caught:
            execute(case)
        if expected not in ("invalid_reference", "invalid_identifier"):
            assert caught.value.code == expected, case["id"]
    else:
        assert execute(case) == case["expected"], case["id"]
