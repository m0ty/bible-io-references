"""Write a deterministic corpus of parity cases as JSON Lines.

Usage, from the repository root:
    python tools/parity/corpus.py OUTPUT [SEED] [SCALE]

Every package runner reads the same corpus and writes one JSON result per
case; tools/parity/compare.py then compares the packages with each other.
"""

import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
LANGUAGES = [
    ("auto", "Auto", "auto", ["all", "global"]),
    ("ar", "Arabic", "arb", []),
    ("zh", "Chinese", "zho", []),
    ("en", "English", "eng", []),
    ("eo", "Esperanto", "epo", []),
    ("fi", "Finnish", "fin", []),
    ("fr", "French", "fra", []),
    ("de", "German", "deu", []),
    ("el", "Greek", "ell", []),
    ("he", "Hebrew", "heb", []),
    ("hi", "Hindi", "hin", []),
    ("id", "Indonesian", "ind", []),
    ("ko", "Korean", "kor", []),
    ("pt", "Portuguese", "por", []),
    ("ro", "Romanian", "ron", []),
    ("ru", "Russian", "rus", []),
    ("es", "Spanish", "spa", []),
    ("tl", "Tagalog", "tgl", ["fil"]),
    ("vi", "Vietnamese", "vie", []),
]


def main():
    if len(sys.argv) < 2:
        raise SystemExit("usage: corpus.py OUTPUT [SEED] [SCALE]")
    output = Path(sys.argv[1])
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    data = json.loads((ROOT / "data/reference-data.json").read_text(encoding="utf8"))
    books = data["books"]
    codes = list(data["languages"])

    integer = rng.randrange
    pick = rng.choice

    def chance(probability):
        return rng.random() < probability

    aliases_by_code = {"en": []}
    for book in books:
        aliases_by_code["en"] += [
            book["name"],
            book["code"],
            *data["english_aliases"][book["code"]],
        ]
    for code in codes:
        aliases_by_code[code] = [
            term
            for book in books
            for field in ("names", "abbreviations")
            for term in data["languages"][code][book["code"]][field]
        ]
    all_aliases = [alias for aliases in aliases_by_code.values() for alias in aliases]
    # "fi" is known but has no parser data.
    language_inputs = [None, "auto", "en", *codes, "fi"]

    cases = []
    add = cases.append

    # Every registered alias, as a book, a reference and a passage.
    for code, aliases in aliases_by_code.items():
        for alias in dict.fromkeys(aliases):
            for language in (None, code):
                add({"op": "book", "text": alias, "language": language})
                add({"op": "ref", "text": f"{alias} 3:16", "language": language})
                add({"op": "passage", "text": f"{alias} 2", "language": language})
            add({"op": "ref", "text": f"{alias.upper()}3.16a-4:1", "language": None})
            add(
                {
                    "op": "passage",
                    "text": f"{alias.lower()} 3:16,18-20,4:1; {alias}",
                    "language": code,
                }
            )
            add(
                {
                    "op": "extract",
                    "text": f"Read {alias} 3:16, then {alias} 4.",
                    "language": None,
                    "bare": False,
                }
            )
            add(
                {
                    "op": "extract",
                    "text": f"({alias}) {alias} 3:16-18; {alias}",
                    "language": code,
                    "bare": True,
                }
            )

    # Formatting of every book in every language and style.
    for book in books:
        name = book["name"]
        for language in ["en", "auto", "fi", *codes]:
            for style in ("long", "short"):
                for compact in (True, False):
                    add(
                        {
                            "op": "format",
                            "text": f"{name} 3:16a-4:2; {name} 2-3; {name} 1:1,3-4,2:5",
                            "language": language,
                            "style": style,
                            "compact": compact,
                        }
                    )

    for code, name, prefix, extra in LANGUAGES:
        for alias in [name.lower(), code, prefix, *extra]:
            add({"op": "lang", "text": alias})
            add({"op": "lang", "text": f" {alias.upper()}-XX "})

    ordinals = (
        "I II III IV 1st 2nd 3rd 4th First Second Third Fourth 1 2 3 4 ii.".split()
    )
    digit_sets = ["0123456789", "٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹", "０１２３４５６７８９"]

    def number(maximum=1100):
        value = (
            integer(maximum)
            if chance(0.05)
            else 1 + integer(30 if chance(0.8) else 200)
        )
        digits = digit_sets[0] if chance(0.85) else pick(digit_sets)
        text = str(value)
        if chance(0.03):
            text = "0" + text
        if chance(0.01):
            text = "99999999999999999999"
        return "".join(digits[int(d)] for d in text)

    def letter():
        return pick([*"abcxyzABZ", "ａ", "é", "ab"]) if chance(0.2) else ""

    def colon():
        return pick([":", ":", ":", ".", " : ", "：", "∶", ": ", " ."])

    def dash():
        return pick(["-", "-", "-", "–", "—", "―", " - ", "−", "־", "‐"])

    def comma():
        return pick([",", ",", ", ", "،", "、", " ,"])

    def semicolon():
        return pick([";", "; ", "؛", " ; "])

    def space():
        return pick(
            [
                " ",
                " ",
                " ",
                " ",
                "",
                "  ",
                "\u00a0",
                "\u3000",
                "\t",
                "\u2009",
                "\u0085",
                "\n",
                "\u1680",
                "\u2028",
                "\ufeff",
                "\x1c",
            ]
        )

    noise = [
        "\u200f",
        "\u200e",
        "\u0301",
        "\u05b0",
        "\u064e",
        "\ufe0f",
        "\u00ad",
        "\u202b",
        "\u2067",
        "\ufeff",
        "\U0001f600",
        "\ud83d",
        "\udc00",
    ]

    def book():
        alias = pick(aliases_by_code["en"] if chance(0.5) else all_aliases)
        if chance(0.1):
            alias = alias.upper()
        if chance(0.1):
            alias = alias.lower()
        if chance(0.05):
            alias += "."
        if chance(0.05):
            alias = alias.replace(" ", "")
        if chance(0.06):
            alias = f"{pick(ordinals)} {re.sub(r'^[1-4] ?', '', alias)}"
        if chance(0.03):
            alias = pick(
                "İstanbul ΌΣΟΣ ß Xyz is am so at mark job Job Mark jn Jn PS2 Ps ǅ ϴ K Å".split()
            )
        if chance(0.03):
            at = integer(len(alias) + 1)
            alias = alias[:at] + pick(noise) + alias[at:]
        return alias

    def verse():
        return number() + letter()

    def body():
        kind = integer(12)
        if kind == 0:
            return ""
        if kind == 1:
            return number()
        if kind == 2:
            return number() + dash() + number()
        if kind <= 5:
            return number() + colon() + verse()
        if kind <= 7:
            return number() + colon() + verse() + dash() + verse()
        if kind == 8:
            return number() + colon() + verse() + dash() + number() + colon() + verse()
        if kind == 9:
            return (
                number()
                + colon()
                + verse()
                + dash()
                + book()
                + space()
                + number()
                + colon()
                + verse()
            )
        if kind == 10:
            text = number() + colon() + verse()
            for _ in range(1 + integer(4)):
                text += comma()
                if chance(0.3):
                    text += number() + colon()
                text += verse()
                if chance(0.4):
                    text += dash() + verse()
            return text
        return verse() + (dash() + verse() if chance(0.5) else "")

    def expression():
        text = book() + space() + body()
        if chance(0.15):
            text += semicolon() + book() + space() + body()
        if chance(0.05):
            text += semicolon() + book()
        if chance(0.04):
            text = pick(noise) + text + pick(noise)
        if chance(0.03):
            text = space() + text + space()
        return text

    words = [
        *"Read see and the in today. ( ) cf. vv. chapter at is so am mark Job page".split(),
        *"12 3:16 2026 - – , ; : . ! ? \" ' [ ] 圣经 ראה اقرأ см. v a b 1 John3 x5 _".split(),
        "\n",
        "\u200f",
        "\u202b",
        "\u0085",
    ]

    def prose():
        parts = []
        for _ in range(2 + integer(14)):
            parts.append(expression() if chance(0.45) else pick(words))
            parts.append(
                " "
                if chance(0.85)
                else pick(["", "\n", ", ", ". ", "; ", " - ", ":", "(", ")"])
            )
        return "".join(parts)

    def language():
        return None if chance(0.6) else pick(language_inputs)

    parser_configs = [
        {"aliases": {"favorite": "jo", "my book": "gn", "jn": "jon", "Ps 2": "ps151"}},
        {"ambiguity": "reject"},
        {"preferred": ["pt", "es"]},
        {
            "preferred": ["de"],
            "ambiguity": "reject",
            "aliases": {"Jn": "jo", "JN": "jon"},
        },
        {
            "aliasesByLanguage": {
                "fi": {"Johannes": "jo", "1 Moos": "gn"},
                "es": {"Juanito": "jo"},
            }
        },
        {
            "aliasesByLanguage": {"eo": {"Johano": "jo"}, "ro": {"Ioan": "jo"}},
            "preferred": ["ro"],
        },
    ]

    for _ in range(round(6000 * scale)):
        text = expression()
        lang = language()
        add(
            {
                "op": pick(["ref", "ref", "verse", "range"]),
                "text": text,
                "language": lang,
            }
        )
        add(
            {
                "op": "passage",
                "text": text,
                "language": lang,
                "single": ["jo", "ps", "jd"] if chance(0.1) else None,
            }
        )
        if chance(0.3):
            add({"op": "book", "text": book(), "language": lang})
        if chance(0.25):
            add(
                {
                    "op": pick(["ref", "passage", "book"]),
                    "text": text,
                    "language": lang,
                    "config": pick(parser_configs),
                }
            )
        if chance(0.3):
            add({"op": "norm", "text": text})
    for _ in range(round(2500 * scale)):
        options = {
            "op": "extract",
            "text": prose(),
            "language": language(),
            "bare": chance(0.3),
        }
        if chance(0.1):
            options.update(behind=1 + integer(40), ahead=1 + integer(60))
        if chance(0.1):
            options["config"] = pick(parser_configs)
        add(options)
        if chance(0.3):
            add({"op": "norm", "text": options["text"]})

    osis_books = [b["osis"] for b in books]
    usfm_books = [b["usfm"] for b in books]

    def plain():
        return str(integer(1200) if chance(0.05) else 1 + integer(40))

    def sub():
        return pick([*"abzA", "ab"]) if chance(0.2) else ""

    for _ in range(round(1500 * scale)):

        def osis_book():
            return (
                pick(osis_books) if chance(0.95) else pick(["john", "Xyz", "JHN", ""])
            )

        def osis_verse():
            return f"{osis_book()}.{plain()}.{plain()}" + (
                f"!{sub() or 'a'}" if chance(0.2) else ""
            )

        add(
            {
                "op": "osis",
                "text": osis_verse()
                if chance(0.5)
                else f"{osis_verse()}-{osis_verse()}"
                + (pick([" ", "\n"]) if chance(0.03) else ""),
            }
        )

        def usfm_book():
            return (
                pick(usfm_books)
                if chance(0.95)
                else pick(["jhn", "XYZ", "John", "5XX"])
            )

        def coordinates():
            return f"{plain()}:{plain()}{sub()}"

        kind = integer(4)
        add(
            {
                "op": "usfm",
                "text": f"{usfm_book()} {coordinates()}"
                if kind == 0
                else f"{usfm_book()} {coordinates()}-{plain()}{sub()}"
                if kind == 1
                else f"{usfm_book()} {coordinates()}-{coordinates()}"
                if kind == 2
                else f"{usfm_book()}-{usfm_book()} {coordinates()}-{coordinates()}",
            }
        )
        add(
            {
                "op": "label",
                "text": (space() if chance(0.1) else "")
                + verse()
                + (dash() + verse() if chance(0.5) else "")
                + (space() if chance(0.1) else ""),
            }
        )
    # Small alphabets reach the corners of the grammar that realistic text
    # rarely does: no book, a number at either edge, dangling separators.
    pieces = ["John", "Jn", "1", "2", "12", "0", "999", "1000", "3a", "b"]
    pieces += [" ", " ", ":", ":", ".", "-", "-", ",", ";", "\t", "\u0085", "\u3000"]
    for _ in range(int(4000 * scale)):
        text = "".join(pick(pieces) for _ in range(integer(1, 9)))
        operation = pick(["ref", "ref", "verse", "range", "passage", "passage", "book"])
        add({"op": operation, "text": text, "language": pick([None, None, "en", "es"])})
        if chance(0.2):
            add({"op": "label", "text": text})
        if chance(0.3):
            add({"op": "extract", "text": text, "language": None, "bare": chance(0.5)})

    add({"op": "ref", "text": "", "language": None})
    add({"op": "passage", "text": " ; ", "language": None})
    add({"op": "label", "text": ""})
    add({"op": "norm", "text": ""})
    add({"op": "norm", "text": "\u200f\u0301"})
    add({"op": "extract", "text": "", "language": None, "bare": True})
    add({"op": "osis", "text": "John.3.16\n"})
    add({"op": "ref", "text": "John 3:16\n"})
    add({"op": "ref", "text": "John\n3:16"})
    add({"op": "passage", "text": "John 3:16,\u202817"})

    with output.open("w", encoding="utf8", newline="\n") as stream:
        for case in cases:
            stream.write(json.dumps(case, ensure_ascii=True) + "\n")
    print(f"{len(cases)} parity cases written to {output}", file=sys.stderr)


if __name__ == "__main__":
    main()
