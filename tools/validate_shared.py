"""Validate fixture schemas, identifiers, contract declarations and data integrity."""

import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def main():
    schema = json.loads((ROOT / "tests/schemas/fixture.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    ids = set()
    for path in sorted((ROOT / "tests/fixtures").glob("*.json")):
        cases = json.loads(path.read_text(encoding="utf8"))
        validator.validate(cases)
        for case in cases:
            if case["id"] in ids:
                raise ValueError(f"Duplicate fixture ID: {case['id']}")
            ids.add(case["id"])
    if not ids:
        raise ValueError("No fixtures found")
    contract = json.loads((ROOT / "compatibility.json").read_text())
    version = (ROOT / "spec/VERSION").read_text().strip()
    if contract["spec"] != version or set(contract["packages"].values()) != {version}:
        raise ValueError("Specification declarations disagree")
    data = json.loads((ROOT / "data/reference-data.json").read_text(encoding="utf8"))
    books = data["books"]
    for key in ["code", "dart", "native", "osis", "usfm"]:
        if len({book[key] for book in books}) != 83:
            raise ValueError(f"Duplicate or missing {key}")
    codes = {book["code"] for book in books}
    for code, entries in data["languages"].items():
        if set(entries) != codes:
            raise ValueError(f"Incomplete language: {code}")
        for entry in entries.values():
            if set(entry) != {"names", "abbreviations"}:
                raise ValueError("Invalid language fields")
            for terms in entry.values():
                if not terms or any(
                    not isinstance(term, str) or not term.strip() for term in terms
                ):
                    raise ValueError("Empty language term")
    english = data["english_aliases"]
    if set(english) != codes:
        raise ValueError("Incomplete English aliases")
    for terms in english.values():
        if any(not isinstance(term, str) or not term.strip() for term in terms):
            raise ValueError("Empty English alias")
    for language in ["python", "rust"]:
        overrides = json.loads(
            (ROOT / f"data/{language}-overrides.json").read_text(encoding="utf8")
        )
        for code, entries in overrides.items():
            for book, fields in entries.items():
                for field, terms in fields.items():
                    canonical = data["languages"][code][book][field]
                    if not set(canonical) <= set(terms):
                        raise ValueError(
                            f"{language}/{code}/{book} loses canonical aliases"
                        )
    print(
        f"{len(ids)} shared fixtures validated; 83 books; 12 localized packs; spec {version}"
    )


if __name__ == "__main__":
    main()
