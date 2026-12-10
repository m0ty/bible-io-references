"""Compare two result files produced from the same parity corpus.

Usage: python tools/parity/compare.py CORPUS DART_RESULTS KOTLIN_RESULTS
"""

from collections import Counter
import json
import sys


def main():
    corpus, left, right = (
        [line for line in open(path, encoding="utf8").read().split("\n") if line]
        for path in sys.argv[1:4]
    )
    if not len(corpus) == len(left) == len(right):
        raise SystemExit(
            f"line counts differ: {len(corpus)} cases, {len(left)} Dart, {len(right)} Kotlin"
        )
    differences = 0
    by_operation = Counter()
    for index, case in enumerate(corpus):
        by_operation[json.loads(case)["op"]] += 1
        if json.loads(left[index]) == json.loads(right[index]):
            continue
        differences += 1
        if differences <= 25:
            print(
                f"case {index + 1}: {case}\n  dart:   {left[index]}\n  kotlin: {right[index]}"
            )
    print(
        f"{len(corpus)} observations, {differences} differences", dict(by_operation)
    )
    raise SystemExit(0 if differences == 0 else 1)


if __name__ == "__main__":
    main()
