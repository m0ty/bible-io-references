"""Reject a release tag that disagrees with its independent package manifest."""

import argparse
import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def package_version(language):
    package = ROOT / "packages" / language
    if language == "dart":
        return re.search(
            r"^version:\s*(\S+)\s*$", (package / "pubspec.yaml").read_text(), re.M
        )[1]
    if language == "csharp":
        return re.search(
            r"<Version>([^<]+)</Version>",
            (package / "Directory.Build.props").read_text(),
        )[1]
    if language == "kotlin":
        return re.search(
            r"^version=(\S+)\s*$", (package / "gradle.properties").read_text(), re.M
        )[1]
    if language == "swift":
        # SwiftPM reads versions from git tags; the library also states its own.
        return re.search(
            r'^public let bibleIOReferencesVersion = "([^"]+)"$',
            (package / "Sources/BibleIOReferences/Version.swift").read_text(),
            re.M,
        )[1]
    if language == "typescript":
        return json.loads((package / "package.json").read_text())["version"]
    path, section = (
        ("pyproject.toml", "project")
        if language == "python"
        else ("Cargo.toml", "package")
    )
    return tomllib.loads((package / path).read_text())[section]["version"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "language",
        choices=["csharp", "dart", "kotlin", "python", "rust", "swift", "typescript"],
    )
    parser.add_argument("tag")
    args = parser.parse_args()
    version = package_version(args.language)
    if (
        not re.fullmatch(rf"{args.language}-v[0-9]+\.[0-9]+\.[0-9]+", args.tag)
        or args.tag != f"{args.language}-v{version}"
    ):
        raise SystemExit(f"Tag {args.tag!r} must equal {args.language}-v{version}")
    print(f"{args.language} release {version} verified")


if __name__ == "__main__":
    main()
