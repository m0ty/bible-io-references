"""Validate release artifacts from an isolated wheel installation."""

from __future__ import annotations

import argparse
from importlib import metadata, resources
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

import bible_io_references as bible


PACKAGE_NAME = "bible-io-references"
IMPORT_NAME = "bible_io_references"


def _release_artifacts(dist: Path, package_version: str) -> tuple[Path, Path]:
    wheel_pattern = f"bible_io_references-{package_version}-*.whl"
    sdist_pattern = f"bible_io_references-{package_version}.tar.gz"
    wheels = tuple(dist.glob(wheel_pattern))
    sdists = tuple(dist.glob(sdist_pattern))

    if len(wheels) != 1 or len(sdists) != 1:
        raise AssertionError(
            "expected one wheel and one source distribution for "
            f"{package_version}; found wheels={wheels!r}, sdists={sdists!r}"
        )
    return wheels[0], sdists[0]


def _assert_distribution_contents(wheel: Path, sdist: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        wheel_files = set(archive.namelist())

    required_wheel_files = {
        f"{IMPORT_NAME}/__init__.py",
        f"{IMPORT_NAME}/__main__.py",
        f"{IMPORT_NAME}/cli.py",
        f"{IMPORT_NAME}/py.typed",
    }
    missing_wheel_files = required_wheel_files - wheel_files
    if missing_wheel_files:
        raise AssertionError(f"wheel is missing files: {sorted(missing_wheel_files)!r}")

    with tarfile.open(sdist, mode="r:gz") as archive:
        sdist_files = set(archive.getnames())

    roots = {name.partition("/")[0] for name in sdist_files}
    if len(roots) != 1:
        raise AssertionError(f"sdist has unexpected roots: {sorted(roots)!r}")
    root = roots.pop()
    required_sdist_files = {
        f"{root}/LICENSE",
        f"{root}/README.md",
        f"{root}/pyproject.toml",
        f"{root}/src/{IMPORT_NAME}/py.typed",
    }
    missing_sdist_files = required_sdist_files - sdist_files
    if missing_sdist_files:
        raise AssertionError(f"sdist is missing files: {sorted(missing_sdist_files)!r}")
    if any("/.uv-cache/" in name for name in sdist_files):
        raise AssertionError("sdist must not contain the local uv cache")


def _assert_installed_api(package_version: str) -> None:
    if bible.__version__ != package_version:
        raise AssertionError(
            f"imported version {bible.__version__!r}, expected {package_version!r}"
        )
    if len(tuple(bible.BibleBookEnum)) != 83:
        raise AssertionError("installed package does not expose all 83 books")
    if bible.parse_reference("John 3:16") != bible.VerseRef(
        bible.BibleBookEnum.John, 3, 16
    ):
        raise AssertionError("installed parser smoke test failed")
    if not resources.files(IMPORT_NAME).joinpath("py.typed").is_file():
        raise AssertionError("installed package is missing its py.typed marker")

    console_scripts = metadata.entry_points(group="console_scripts")
    matching_scripts = tuple(
        entry_point
        for entry_point in console_scripts
        if entry_point.name == "bible-io-references"
    )
    if len(matching_scripts) != 1:
        raise AssertionError("console entry point is missing or duplicated")


def _assert_installed_cli() -> None:
    executable_name = (
        "bible-io-references.exe" if os.name == "nt" else "bible-io-references"
    )
    executable = Path(sys.executable).with_name(executable_name)
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment["PYTHONNOUSERSITE"] = "1"
    result = subprocess.run(
        [str(executable), "--format=json", "John 3:16"],
        check=True,
        capture_output=True,
        cwd=Path(sys.executable).parent,
        env=environment,
        text=True,
    )
    if result.stderr:
        raise AssertionError(f"CLI wrote unexpected stderr: {result.stderr!r}")
    if json.loads(result.stdout) != {
        "type": "verse",
        "book": "jo",
        "chapter": 3,
        "verse": 16,
    }:
        raise AssertionError(f"CLI returned unexpected output: {result.stdout!r}")


def main() -> None:
    argument_parser = argparse.ArgumentParser()
    argument_parser.add_argument("dist", type=Path)
    arguments = argument_parser.parse_args()

    package_version = metadata.version(PACKAGE_NAME)
    wheel, sdist = _release_artifacts(arguments.dist, package_version)
    _assert_distribution_contents(wheel, sdist)
    _assert_installed_api(package_version)
    _assert_installed_cli()


if __name__ == "__main__":
    main()
