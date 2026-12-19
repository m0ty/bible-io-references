"""Guard release isolation and shared-contract failure modes."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
import yaml
from jsonschema import Draft202012Validator, ValidationError
from check_release import ROOT, package_version


class ToolingTests(unittest.TestCase):
    def test_fixture_contract_rejects_conflicting_or_missing_expectations(self):
        schema = json.loads((ROOT / "tests/schemas/fixture.schema.json").read_text())
        validator = Draft202012Validator(schema)
        base = dict(
            id="invalid_contract",
            operation="identifier",
            input=dict(text="John.1.1", format="osis"),
        )
        for case in [
            base,
            dict(base, expected={}, expected_error="invalid_identifier"),
            dict(base, expected={}, input=dict(text="John.1.1")),
            dict(base, expected={}, operation="invented"),
        ]:
            with self.assertRaises(ValidationError):
                validator.validate([case])

    def test_release_tags_are_language_and_version_specific(self):
        for language in [
            "python",
            "rust",
            "dart",
            "typescript",
            "csharp",
            "kotlin",
            "swift",
        ]:
            tag = f"{language}-v{package_version(language)}"
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools/check_release.py"), language, tag],
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for invalid in [
                "Release-1.0.0",
                "python-v999.0.0",
                "rust-v999.0.0",
                "dart-v999.0.0",
                "typescript-v999.0.0",
                "csharp-v999.0.0",
                "kotlin-v999.0.0",
                "swift-v999.0.0",
                "2.0.0",
                tag + "-extra",
            ]:
                result = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "tools/check_release.py"),
                        language,
                        invalid,
                    ],
                    capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0, invalid)

    def test_ci_always_runs_every_language(self):
        # BaseLoader preserves the GitHub key "on" (YAML 1.1 treats it as boolean).
        ci = yaml.load(
            (ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
        )
        self.assertIn("pull_request", ci["on"])
        self.assertNotIn("paths", ci["on"]["pull_request"] or {})
        self.assertEqual(
            set(ci["jobs"]["required"]["needs"]),
            {
                "shared",
                "dart",
                "dart-min-sdk",
                "python",
                "rust",
                "rust-msrv",
                "typescript",
                "typescript-runtimes",
                "csharp",
                "kotlin",
                "swift",
                "swift-macos",
                "swift-min",
                "parity",
            },
        )
        # Every package with a parity runner takes part in the comparison.
        self.assertEqual(
            set(ci["jobs"]["parity"]["needs"]),
            {"dart", "python", "rust", "typescript", "csharp", "kotlin", "swift"},
        )
        compare = ci["jobs"]["parity"]["steps"][4]["run"]
        for language in ci["jobs"]["parity"]["needs"]:
            self.assertIn(f'{language}="$dir/{language}.jsonl"', compare)
        for language in [
            "dart",
            "python",
            "rust",
            "typescript",
            "csharp",
            "kotlin",
            "swift",
        ]:
            workflow = yaml.load(
                (ROOT / f".github/workflows/release-{language}.yml").read_text(),
                Loader=yaml.BaseLoader,
            )
            self.assertEqual(workflow["on"]["push"]["tags"], [f"{language}-v*"])
            publish = workflow["jobs"]["publish"]
            self.assertEqual(
                publish["if"], f"vars.ENABLE_{language.upper()}_PUBLISH == 'true'"
            )
            self.assertEqual(publish["needs"], "prepare")
            self.assertEqual(
                workflow["jobs"]["checks"]["uses"], "./.github/workflows/ci.yml"
            )


if __name__ == "__main__":
    unittest.main()
