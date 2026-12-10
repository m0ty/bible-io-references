"""Compare the results of every package on one parity corpus.

Usage, from the repository root:
    python tools/parity/compare.py CORPUS NAME=RESULTS NAME=RESULTS [...]

No package is the reference. For every case the packages' answers are
grouped; when they disagree, the packages outside the largest group are
reported as the odd ones out (on a tie, every group is shown). A crash is
always a failure, even when every package crashes. A package may answer
{"skip": reason} for a case it cannot represent natively (for example Rust
for text with unpaired UTF-16 surrogates); that package is then left out of
the comparison for that case.

Exits 1 on any difference, except that packages named with --report-only
(packages with known, not yet fixed differences) are reported but do not fail
the run when they are the only odd ones out. --details writes every case with
a difference, and every package's answer, as JSON Lines.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def read_lines(path):
    text = Path(path).read_bytes().decode("utf8", "surrogatepass")
    return [line for line in text.split("\n") if line]


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("corpus")
    parser.add_argument("results", nargs="+", metavar="NAME=RESULTS")
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="examples printed per package (default 10)",
    )
    parser.add_argument(
        "--report-only",
        action="append",
        default=[],
        metavar="NAME",
        help="report this package's differences without failing (repeatable)",
    )
    parser.add_argument("--details", metavar="PATH", help="write every difference")
    args = parser.parse_args(argv)

    corpus = read_lines(args.corpus)
    packages = {}
    for entry in args.results:
        name, separator, path = entry.partition("=")
        if not separator or not name or not path:
            parser.error(f"expected NAME=RESULTS, got {entry!r}")
        lines = read_lines(path)
        if len(lines) != len(corpus):
            raise SystemExit(
                f"{name}: {len(lines)} results for {len(corpus)} corpus cases"
            )
        packages[name] = lines
    if len(packages) < 2:
        parser.error("at least two packages are needed")
    for name in args.report_only:
        if name not in packages:
            parser.error(f"--report-only {name}: no results given for it")

    by_operation = Counter()
    skipped = Counter()
    crashes = Counter()
    outliers = Counter()
    examples = defaultdict(list)
    differences = 0
    failing = 0
    details = []
    for index, line in enumerate(corpus):
        case = json.loads(line)
        by_operation[case["op"]] += 1
        answers = {}
        crashed = []
        for name, lines in packages.items():
            value = json.loads(lines[index])
            if isinstance(value, dict) and set(value) == {"skip"}:
                skipped[name] += 1
                continue
            if isinstance(value, dict) and set(value) == {"crash"}:
                crashed.append(name)
            answers[name] = canonical(value)
        groups = defaultdict(list)
        for name, answer in answers.items():
            groups[answer].append(name)
        if len(groups) <= 1 and not crashed:
            continue
        differences += 1
        ranked = sorted(groups.items(), key=lambda item: -len(item[1]))
        majority = (
            ranked[0][1]
            if len(ranked) == 1 or len(ranked[0][1]) > len(ranked[1][1])
            else []
        )
        blamed = set(crashed)
        blamed.update(name for name in answers if name not in majority)
        for name in crashed:
            crashes[name] += 1
        for name in blamed:
            outliers[name] += 1
        if blamed - set(args.report_only):
            failing += 1
        if args.details:
            details.append(
                json.dumps(
                    {
                        "case": index + 1,
                        "input": case,
                        "odd_ones_out": sorted(blamed),
                        "answers": {
                            name: json.loads(packages[name][index]) for name in packages
                        },
                    },
                    ensure_ascii=True,
                )
            )
        for name in blamed:
            if len(examples[name]) < args.limit:
                examples[name].append((index, line, ranked))

    if args.details:
        Path(args.details).write_text(
            "".join(line + "\n" for line in details), encoding="utf8"
        )
    shown = set()
    for name in packages:
        for index, line, ranked in examples[name]:
            if index in shown:
                continue
            shown.add(index)
            print(f"case {index + 1}: {line}")
            for answer, names in ranked:
                print(f"  {', '.join(names)}: {answer}")
    print()
    print(
        f"{len(corpus)} cases, {len(packages)} packages "
        f"({', '.join(packages)}), {differences} cases with differences"
    )
    print(f"operations: {dict(sorted(by_operation.items()))}")
    for name in packages:
        note = " (report only)" if name in args.report_only else ""
        print(
            f"  {name}{note}: {outliers[name]} odd one out, {crashes[name]} crashes, "
            f"{skipped[name]} skipped"
        )
    if failing:
        print(f"FAILED: {failing} cases with differences outside report-only packages")
    return 0 if failing == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
