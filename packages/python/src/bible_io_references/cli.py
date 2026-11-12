"""Command-line interface for parsing Bible reference and passage text."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import BinaryIO, Iterable, Iterator, Sequence, TextIO

from .formatting import format_reference
from .identifiers import osis_identifier, usfm_identifier
from .language_enums import BibleLanguageEnum
from .passages import (
    Passage,
    format_passage,
    parse_passage,
)
from .references import (
    ParseVerseRefError,
    Reference,
    VerseRangeRef,
    VerseRef,
    parse_reference,
)

SUCCESS = 0
USAGE_ERROR = 64
DATA_ERROR = 65
NO_INPUT = 66

_FORMATS = frozenset({"text", "json", "osis", "usfm"})


@dataclass(slots=True)
class _Options:
    language: BibleLanguageEnum | None = None
    output_format: str = "text"
    batch: bool = False
    input_path: str | None = None
    positionals: list[str] = field(default_factory=list)


class _CliUsageError(ValueError):
    pass


def run_cli(
    argv: Sequence[str],
    stdin: TextIO | BinaryIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run the CLI against injectable streams and return a process exit code."""

    input_stream = sys.stdin if stdin is None else stdin
    output = sys.stdout if stdout is None else stdout
    errors = sys.stderr if stderr is None else stderr

    try:
        action, options = _parse_arguments(argv)
    except _CliUsageError as error:
        return _usage_error(str(error), errors)

    if action == "help":
        _write_usage(output)
        return SUCCESS
    if action == "version":
        output.write(f"bible-io-references {_package_version()}\n")
        return SUCCESS
    assert options is not None

    is_batch = options.batch or options.input_path is not None
    if not is_batch:
        return _run_single(
            " ".join(options.positionals),
            language=options.language,
            output_format=options.output_format,
            stdout=output,
            stderr=errors,
        )

    source_name = "standard input"
    try:
        if options.input_path is None:
            lines = _iter_utf8_lines(input_stream)
        else:
            source_name = f'"{options.input_path}"'
            file_stream = Path(options.input_path).open("rb")
            lines = _iter_utf8_lines(file_stream)
        try:
            return _run_batch(
                lines,
                language=options.language,
                output_format=options.output_format,
                stdout=output,
                stderr=errors,
            )
        finally:
            if options.input_path is not None:
                file_stream.close()
    except UnicodeError:
        errors.write(f"Unable to read {source_name}: input is not valid UTF-8.\n")
        return NO_INPUT
    except OSError as error:
        message = str(error).rstrip(".")
        errors.write(f"Unable to read {source_name}: {message}.\n")
        return NO_INPUT


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line program with strict UTF-8 standard streams."""

    arguments = sys.argv[1:] if argv is None else argv
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        _configure_utf8(stream)
    return run_cli(arguments, sys.stdin, sys.stdout, sys.stderr)


def _configure_utf8(stream: object) -> None:
    """Use UTF-8 for real process streams while leaving test streams alone."""

    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8", errors="strict")


def _parse_arguments(argv: Sequence[str]) -> tuple[str | None, _Options | None]:
    options = _Options()
    arguments = list(argv)
    positional_only = False
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if positional_only:
            options.positionals.append(argument)
        elif argument == "--":
            positional_only = True
        elif argument in {"--help", "-h"}:
            return "help", None
        elif argument == "--version":
            return "version", None
        elif argument in {"--language", "-l"}:
            index += 1
            if index >= len(arguments):
                raise _CliUsageError(f"Missing value for {argument}.")
            options.language = _parse_language(arguments[index])
        elif argument.startswith("--language="):
            value = argument.partition("=")[2]
            if not value:
                raise _CliUsageError("Missing value for --language.")
            options.language = _parse_language(value)
        elif argument in {"--format", "-f"}:
            index += 1
            if index >= len(arguments):
                raise _CliUsageError(f"Missing value for {argument}.")
            options.output_format = arguments[index]
        elif argument.startswith("--format="):
            options.output_format = argument.partition("=")[2]
        elif argument in {"--batch", "-b"}:
            options.batch = True
        elif argument in {"--input", "-i"}:
            index += 1
            if index >= len(arguments):
                raise _CliUsageError(f"Missing value for {argument}.")
            options.input_path = arguments[index]
        elif argument.startswith("--input="):
            options.input_path = argument.partition("=")[2]
            if not options.input_path:
                raise _CliUsageError("Missing value for --input.")
        elif argument.startswith("-"):
            raise _CliUsageError(f"Unknown option: {argument}")
        else:
            options.positionals.append(argument)
        index += 1

    if options.output_format not in _FORMATS:
        raise _CliUsageError(
            f'Unsupported format "{options.output_format}". '
            "Use text, json, osis, or usfm."
        )
    if options.language is not None and not options.language.is_parsing_supported:
        raise _CliUsageError(
            f'Language "{options.language.code}" has no registered parser data.'
        )
    if options.batch and options.input_path is not None:
        raise _CliUsageError("--batch and --input cannot be used together.")

    is_batch = options.batch or options.input_path is not None
    if is_batch and options.positionals:
        raise _CliUsageError(
            "A positional reference cannot be combined with batch input."
        )
    if not is_batch and not options.positionals:
        raise _CliUsageError("A Bible reference is required.")
    return None, options


def _parse_language(value: str) -> BibleLanguageEnum:
    try:
        return BibleLanguageEnum.from_str(value)
    except ValueError as error:
        raise _CliUsageError(str(error)) from error


def _run_single(
    source: str,
    *,
    language: BibleLanguageEnum | None,
    output_format: str,
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    try:
        parsed = _parse_input(source, language)
    except ParseVerseRefError as error:
        if output_format == "json":
            _write_json(
                stdout,
                {
                    "ok": False,
                    "input": source,
                    "error": error.to_dict(),
                },
            )
        else:
            _write_text_error(stderr, source, error)
        return DATA_ERROR

    if output_format == "json":
        _write_json(stdout, parsed.to_dict())
    else:
        stdout.write(f"{_render(parsed, output_format, language)}\n")
    return SUCCESS


def _run_batch(
    lines: Iterable[str],
    *,
    language: BibleLanguageEnum | None,
    output_format: str,
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    had_failure = False
    for line_number, raw_line in enumerate(lines, start=1):
        source = raw_line.strip()
        if not source:
            continue
        try:
            parsed = _parse_input(source, language)
        except ParseVerseRefError as error:
            had_failure = True
            if output_format == "json":
                _write_json(
                    stdout,
                    {
                        "line": line_number,
                        "input": source,
                        "ok": False,
                        "error": error.to_dict(),
                    },
                )
            else:
                _write_text_error(
                    stderr,
                    source,
                    error,
                    line_number=line_number,
                )
            continue

        if output_format == "json":
            key = (
                "reference"
                if isinstance(parsed, (VerseRef, VerseRangeRef))
                else "passage"
            )
            _write_json(
                stdout,
                {
                    "line": line_number,
                    "input": source,
                    "ok": True,
                    key: parsed.to_dict(),
                },
            )
        else:
            stdout.write(f"{_render(parsed, output_format, language)}\n")
    return DATA_ERROR if had_failure else SUCCESS


def _parse_input(
    source: str,
    language: BibleLanguageEnum | None,
) -> Reference | Passage:
    try:
        return parse_reference(source, language=language)
    except ParseVerseRefError:
        return parse_passage(source, language=language)


def _render(
    value: Reference | Passage,
    output_format: str,
    language: BibleLanguageEnum | None,
) -> str:
    if output_format == "text":
        output_language = language or BibleLanguageEnum.ENGLISH
        if isinstance(value, (VerseRef, VerseRangeRef)):
            return format_reference(value, language=output_language)
        return format_passage(value, language=output_language)
    if output_format == "osis":
        return osis_identifier(value)
    if output_format == "usfm":
        return usfm_identifier(value)
    raise RuntimeError(f"unsupported output format: {output_format}")


def _iter_utf8_lines(stream: TextIO | BinaryIO) -> Iterator[str]:
    """Yield decoded lines without materializing the complete batch input."""

    for raw_line in stream:
        if isinstance(raw_line, bytes):
            yield raw_line.decode("utf-8", errors="strict")
        elif isinstance(raw_line, str):
            yield raw_line
        else:
            raise TypeError("input stream iteration must yield str or bytes")


def _write_json(stream: TextIO, value: object) -> None:
    stream.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")


def _write_text_error(
    stream: TextIO,
    source: str,
    error: ParseVerseRefError,
    *,
    line_number: int | None = None,
) -> None:
    prefix = "" if line_number is None else f"Line {line_number}: "
    stream.write(f'{prefix}Unable to parse "{source}" ({error.code}).\n')
    if error.details is not None:
        stream.write(f"{error.details}\n")


def _usage_error(message: str, stream: TextIO) -> int:
    stream.write(f"{message}\n")
    _write_usage(stream)
    return USAGE_ERROR


def _write_usage(stream: TextIO) -> None:
    stream.write(
        "Usage:\n"
        "  bible-io-references [--language CODE] "
        '[--format text|json|osis|usfm] "John 3:16"\n'
        "  bible-io-references [--language CODE] "
        "[--format text|json|osis|usfm] --batch\n"
        "  bible-io-references [--language CODE] "
        "[--format text|json|osis|usfm] --input FILE\n"
        "\n"
        "Batch input is UTF-8 with one passage per nonblank line.\n"
        "JSON batch output is JSON Lines, including per-line errors.\n"
        "Exit codes: 0 success, 64 usage, 65 parse failure, 66 input error.\n"
    )


def _package_version() -> str:
    try:
        return metadata.version("bible-io-references")
    except metadata.PackageNotFoundError:
        package = sys.modules.get("bible_io_references")
        candidate = getattr(package, "__version__", None)
        return candidate if isinstance(candidate, str) else "0+unknown"


__all__ = [
    "DATA_ERROR",
    "NO_INPUT",
    "SUCCESS",
    "USAGE_ERROR",
    "main",
    "run_cli",
]
