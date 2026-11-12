from __future__ import annotations

import io
import json
import sys

import pytest

from bible_io_references.cli import (
    DATA_ERROR,
    NO_INPUT,
    SUCCESS,
    USAGE_ERROR,
    main,
    run_cli,
)


def invoke(arguments, input_value=""):
    stdin = io.StringIO(input_value)
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = run_cli(arguments, stdin, stdout, stderr)
    return code, stdout.getvalue(), stderr.getvalue()


def test_help_version_and_main_are_in_process(capsys):
    code, stdout, stderr = invoke(["--help"])
    assert code == SUCCESS
    assert stdout.startswith("Usage:")
    assert stderr == ""

    code, stdout, stderr = invoke(["--version"])
    assert code == SUCCESS
    assert stdout.startswith("bible-io-references ")
    assert stderr == ""

    assert main(["John 3:16"]) == SUCCESS
    captured = capsys.readouterr()
    assert captured.out == "John 3:16\n"


def test_single_text_joins_tokens_and_localizes_explicit_language():
    assert invoke(["John", "3:16"]) == (SUCCESS, "John 3:16\n", "")
    assert invoke(["--language", "es", "Juan", "3:16"]) == (
        SUCCESS,
        "Juan 3:16\n",
        "",
    )


def test_single_json_success_shapes_and_machine_readable_failure():
    code, stdout, stderr = invoke(["--format=json", "John 3:16"])
    assert code == SUCCESS
    assert json.loads(stdout) == {
        "type": "verse",
        "book": "jo",
        "chapter": 3,
        "verse": 16,
    }
    assert stderr == ""

    code, stdout, stderr = invoke(["--format", "json", "John 3"])
    assert code == SUCCESS
    assert json.loads(stdout) == {
        "type": "chapter",
        "book": "jo",
        "startChapter": 3,
        "endChapter": None,
    }
    assert stderr == ""

    code, stdout, stderr = invoke(["--format=json", "NotABook 1:1"])
    assert code == DATA_ERROR
    assert json.loads(stdout)["error"]["code"] == "unknown_book"
    assert json.loads(stdout)["input"] == "NotABook 1:1"
    assert stderr == ""


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["--format=osis", "John 3:16-4:1"], "John.3.16-John.4.1\n"),
        (["--format=usfm", "John 3:16-4:1"], "JHN 3:16-4:1\n"),
        (
            ["--format=osis", "John 3:16,18-20"],
            "John.3.16 John.3.18-John.3.20\n",
        ),
        (
            ["--format=usfm", "John 3:16,18-20"],
            "JHN 3:16,18-20\n",
        ),
        (["--format=osis", "John 3-4"], "John.3-John.4\n"),
        (["--format=usfm", "John; Acts 2"], "JHN; ACT 2\n"),
    ],
)
def test_identifier_formats_support_references_and_rich_passages(arguments, expected):
    assert invoke(arguments) == (SUCCESS, expected, "")


def test_text_batch_skips_blanks_continues_after_errors_and_preserves_lines():
    code, stdout, stderr = invoke(
        ["--batch"],
        "John 3:16\n\nNotABook 1:1\nActs 2:1-4\n",
    )

    assert code == DATA_ERROR
    assert stdout == "John 3:16\nActs 2:1-4\n"
    assert "Line 3: Unable to parse" in stderr
    assert "(unknown_book)" in stderr


def test_json_batch_emits_one_record_per_nonblank_line():
    code, stdout, stderr = invoke(
        ["--batch", "--format=json"],
        "John 3:16\n\nNotABook 1:1\nActs 2\n",
    )
    records = [json.loads(line) for line in stdout.splitlines()]

    assert code == DATA_ERROR
    assert stderr == ""
    assert len(records) == 3
    assert records[0]["line"] == 1
    assert records[0]["ok"] is True
    assert records[0]["reference"]["type"] == "verse"
    assert records[1]["line"] == 3
    assert records[1]["ok"] is False
    assert records[1]["error"]["code"] == "unknown_book"
    assert records[2]["line"] == 4
    assert records[2]["passage"]["type"] == "chapter"


def test_batch_accepts_binary_utf8_and_rejects_malformed_utf8():
    stdout = io.StringIO()
    stderr = io.StringIO()
    code = run_cli(
        ["--batch", "--language=es"],
        io.BytesIO("Juan 3:16\n".encode()),
        stdout,
        stderr,
    )
    assert (code, stdout.getvalue(), stderr.getvalue()) == (
        SUCCESS,
        "Juan 3:16\n",
        "",
    )

    stdout = io.StringIO()
    stderr = io.StringIO()
    code = run_cli(
        ["--batch"],
        io.BytesIO(b"\xc3("),
        stdout,
        stderr,
    )
    assert code == NO_INPUT
    assert stdout.getvalue() == ""
    assert "input is not valid UTF-8" in stderr.getvalue()


def test_batch_streams_lines_without_reading_the_complete_input():
    class IterationOnly(io.StringIO):
        def read(self, *args, **kwargs):
            raise AssertionError("batch mode must not call read()")

    stdout = io.StringIO()
    stderr = io.StringIO()
    code = run_cli(
        ["--batch"],
        IterationOnly("John 3:16\nActs 2:1\n"),
        stdout,
        stderr,
    )

    assert (code, stdout.getvalue(), stderr.getvalue()) == (
        SUCCESS,
        "John 3:16\nActs 2:1\n",
        "",
    )


def test_process_entrypoint_reconfigures_locale_streams_to_utf8(monkeypatch):
    stdin_bytes = io.BytesIO()
    stdout_bytes = io.BytesIO()
    stderr_bytes = io.BytesIO()
    stdin = io.TextIOWrapper(stdin_bytes, encoding="cp1252")
    stdout = io.TextIOWrapper(stdout_bytes, encoding="cp1252")
    stderr = io.TextIOWrapper(stderr_bytes, encoding="cp1252")
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)

    assert main(["--language=ar", "يوحنا 3:16"]) == SUCCESS
    stdout.flush()

    assert stdout.encoding == "utf-8"
    assert stdout_bytes.getvalue().decode("utf-8").splitlines() == ["يوحنا 3:16"]


def test_input_file_supports_utf8_and_reports_file_errors(tmp_path):
    input_path = tmp_path / "references.txt"
    input_path.write_text("Juan 3:16\n", encoding="utf-8")
    code, stdout, stderr = invoke(["--input", str(input_path), "--language=es"])
    assert (code, stdout, stderr) == (SUCCESS, "Juan 3:16\n", "")

    malformed_path = tmp_path / "malformed.txt"
    malformed_path.write_bytes(b"\xc3(")
    code, stdout, stderr = invoke(["--input", str(malformed_path)])
    assert code == NO_INPUT
    assert stdout == ""
    assert "input is not valid UTF-8" in stderr

    code, stdout, stderr = invoke(["--input", str(tmp_path / "missing.txt")])
    assert code == NO_INPUT
    assert stdout == ""
    assert "Unable to read" in stderr


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ([], "A Bible reference is required"),
        (["--unknown"], "Unknown option"),
        (["--format=xml", "John 3:16"], "Unsupported format"),
        (["--language=el", "John 3:16"], "no registered parser data"),
        (["--batch", "--input=x"], "cannot be used together"),
        (["--batch", "John 3:16"], "cannot be combined with batch input"),
        (["--language"], "Missing value"),
        (["--input="], "Missing value"),
    ],
)
def test_usage_errors_return_64_and_print_usage(arguments, message):
    code, stdout, stderr = invoke(arguments)

    assert code == USAGE_ERROR
    assert stdout == ""
    assert message in stderr
    assert "Usage:" in stderr
