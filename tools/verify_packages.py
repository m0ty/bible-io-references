"""Inspect distributables and exercise packages outside the monorepo."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from check_release import ROOT, package_version


def run(*args, cwd=None, env=None):
    result = subprocess.run(
        [str(arg) for arg in args],
        cwd=cwd,
        env=env,
        check=False,
        text=True,
        encoding="utf8",
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {args!r}\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


def dart_binary():
    dart = shutil.which("dart")
    if dart and dart.lower().endswith(".bat"):
        direct = Path(dart).parent / "cache/dart-sdk/bin/dart.exe"
        if direct.exists():
            return str(direct)
    if not dart:
        raise RuntimeError("Dart SDK missing")
    return dart


def verify_python(temp):
    version = package_version("python")
    dist = ROOT / "packages/python/dist"
    wheels = list(dist.glob(f"bible_io_references-{version}-*.whl"))
    sdists = list(dist.glob(f"bible_io_references-{version}.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError("Build exactly one wheel and sdist for the manifest version")
    with zipfile.ZipFile(wheels[0]) as archive:
        files = archive.namelist()
        for suffix in [
            "bible_io_references/verse_label.py",
            "bible_io_references/py.typed",
            "bible_io_references/languages/hebrew.py",
        ]:
            assert suffix in files, suffix
        metadata = archive.read(
            f"bible_io_references-{version}.dist-info/METADATA"
        ).decode()
        assert f"Version: {version}\n" in metadata
        assert "Name: bible-io-references\n" in metadata
        assert any(name.endswith("/licenses/LICENSE") for name in files)
    with tarfile.open(sdists[0]) as archive:
        names = archive.getnames()
        assert any(
            name.endswith("/src/bible_io_references/verse_label.py") for name in names
        )
        assert any(name.endswith("/LICENSE") for name in names)
    smoke = """
import json
from pathlib import Path
import bible_io_references as b
assert 'site-packages' in str(Path(b.__file__))
assert b.__version__ == VERSION
assert len(tuple(b.Book)) == 83
v=b.parse_reference('John 1:5a')
assert v.subdivision == 'a'
assert b.reference_from_osis_identifier(v.osis_identifier) == v
assert b.reference_from_usfm_identifier(v.usfm_identifier) == v
assert str(b.VerseLabel.parse('5A–5b')) == '5a-5b'
assert b.ReferenceExtractor().extract('Read John 1:5a.')[0].source_text == 'John 1:5a'
for code,table in b.BOOK_NAMES_BY_LANGUAGE.items():
    assert b.parse_reference(table[b.Book.John][0]+' 1:5a', language=code) == v
""".replace("VERSION", repr(version))
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    for index, artifact in enumerate([*wheels, *sdists]):
        venv = temp / f"python-{index}"
        run(sys.executable, "-m", "venv", venv)
        executable = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        run(
            executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-deps",
            artifact,
            env=env,
            cwd=temp,
        )
        run(executable, "-I", "-c", smoke, env=env, cwd=temp)
        output = run(
            executable,
            "-I",
            "-m",
            "bible_io_references",
            "--format=json",
            "John 1:5a",
            env=env,
            cwd=temp,
        )
        assert json.loads(output)["subdivision"] == "a"
    print(f"Python {version}: wheel and sdist installed and exercised independently")


def verify_rust(temp):
    version = package_version("rust")
    artifact = (
        ROOT / f"packages/rust/target/package/bible-io-references-{version}.crate"
    )
    with tarfile.open(artifact) as archive:
        names = archive.getnames()
        for suffix in [
            "src/verse_label.rs",
            "src/language_data.rs",
            "LICENSE",
            "Cargo.toml",
        ]:
            assert f"bible-io-references-{version}/{suffix}" in names, suffix
        archive.extractall(temp, filter="data")
    package = temp / f"bible-io-references-{version}"
    output = run(
        "cargo",
        "run",
        "--quiet",
        "--offline",
        "--manifest-path",
        package / "Cargo.toml",
        "--",
        "--format=json",
        "John 1:5a",
        cwd=temp,
    )
    assert json.loads(output)["subdivision"] == "a"
    run(
        "cargo",
        "check",
        "--quiet",
        "--offline",
        "--all-features",
        "--manifest-path",
        package / "Cargo.toml",
        cwd=temp,
    )
    print(
        f"Rust {version}: crate contents, default-feature CLI and serde build verified independently"
    )


def verify_dart(temp):
    version = package_version("dart")
    source = ROOT / "packages/dart"
    package = temp / "dart-package"
    package.mkdir()
    files = [
        p
        for folder in ["lib", "bin", "example", "test"]
        for p in (source / folder).rglob("*")
        if p.is_file()
    ]
    files += [
        source / name
        for name in [
            "pubspec.yaml",
            "README.md",
            "LICENSE",
            "CHANGELOG.md",
            "analysis_options.yaml",
            "dart_test.yaml",
        ]
    ]
    artifact = ROOT / f".migration/dist/dart-{version}.tar.gz"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(artifact, "w:gz") as archive:
        for path in files:
            archive.add(path, arcname=path.relative_to(source))
    with tarfile.open(artifact) as archive:
        archive.extractall(package, filter="data")
    consumer = temp / "consumer"
    consumer.mkdir()
    (consumer / "pubspec.yaml").write_text(
        f"name: smoke\nenvironment:\n  sdk: '>=3.0.0 <4.0.0'\ndependencies:\n  bible_io_references:\n    path: {json.dumps(str(package))}\n"
    )
    (consumer / "smoke.dart").write_text(
        """
import 'package:bible_io_references/bible_io_references.dart';
void main() {
  final verse=VerseRef.parse('John 1:5a');
  if (verse.subdivision != 'a' || VerseLabel.parse('5A–5b').displayString != '5a-5b') throw StateError('subdivision');
  for (final entry in bookNamesByLanguage.entries) {
    final localized='${entry.value[BibleBookEnum.john]!.first} 1:5a';
    if (VerseRef.parse(localized,language:BibleLanguageEnum.parse(entry.key)) != verse) throw StateError(entry.key);
  }
}
""",
        encoding="utf8",
    )
    run(dart_binary(), "pub", "get", "--offline", cwd=consumer)
    run(dart_binary(), "run", "smoke.dart", cwd=consumer)
    print(
        f"Dart {version}: standalone archive installed by an external consumer; 12 localized packs verified"
    )


def verify_csharp(temp):
    version = package_version("csharp")
    artifacts = ROOT / "packages/csharp/artifacts"
    library = artifacts / f"BibleIO.References.{version}.nupkg"
    tool = artifacts / f"BibleIO.References.Cli.{version}.nupkg"
    with zipfile.ZipFile(library) as archive:
        files = archive.namelist()
        for name in [
            "lib/netstandard2.0/BibleIO.References.dll",
            "lib/netstandard2.0/BibleIO.References.xml",
            "lib/net8.0/BibleIO.References.dll",
            "lib/net8.0/BibleIO.References.xml",
            "README.md",
            "CHANGELOG.md",
            "LICENSE",
        ]:
            assert name in files, name
        nuspec = archive.read("BibleIO.References.nuspec").decode("utf-8-sig")
        assert f"<version>{version}</version>" in nuspec
        assert "<id>BibleIO.References</id>" in nuspec
        assert '<license type="expression">AGPL-3.0-only</license>' in nuspec
        assert '<group targetFramework="net8.0" />' in nuspec
    with zipfile.ZipFile(tool) as archive:
        files = archive.namelist()
        for name in [
            "tools/net8.0/any/DotnetToolSettings.xml",
            "tools/net8.0/any/bible-io-references.dll",
            "LICENSE",
        ]:
            assert name in files, name
    env = os.environ.copy()
    env.update(
        DOTNET_CLI_TELEMETRY_OPTOUT="1",
        DOTNET_NOLOGO="1",
        NUGET_PACKAGES=str(temp / "nuget-cache"),
    )
    (temp / "nuget.config").write_text(
        "<configuration><packageSources><clear />"
        f'<add key="local" value={json.dumps(str(artifacts))} />'
        "</packageSources></configuration>\n"
    )
    consumer = temp / "consumer"
    consumer.mkdir()
    (consumer / "consumer.csproj").write_text(
        f"""<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net8.0</TargetFramework>
    <Nullable>enable</Nullable>
    <RollForward>Major</RollForward>
    <UseAppHost>false</UseAppHost>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="BibleIO.References" Version="[{version}]" />
  </ItemGroup>
</Project>
"""
    )
    (consumer / "Program.cs").write_text(
        """
using System;
using System.Linq;
using BibleIO.References;

var verse = VerseRef.Parse("John 1:5a");
if (verse.Subdivision != 'a') throw new InvalidOperationException("subdivision");
if (BibleBook.Values.Count != 83) throw new InvalidOperationException("books");
if (Reference.FromOsisIdentifier(verse.OsisIdentifier) != verse) throw new InvalidOperationException("osis");
if (Reference.FromUsfmIdentifier(verse.UsfmIdentifier) != verse) throw new InvalidOperationException("usfm");
if (Reference.FromJson(verse.ToJson()) != verse) throw new InvalidOperationException("json");
if (VerseLabel.Parse("5A\u20135b").ToString() != "5a-5b") throw new InvalidOperationException("label");
if (new ReferenceExtractor().Extract("Read John 1:5a.").Single().SourceText != "John 1:5a")
    throw new InvalidOperationException("extract");
var languages = BookTerms.SupportedParsingLanguages
    .Where(language => language != BibleLanguage.Auto && language != BibleLanguage.English)
    .ToList();
if (languages.Count != 12) throw new InvalidOperationException("languages");
foreach (var language in languages)
{
    var localized = BookTerms.Names(language, BibleBook.John)[0] + " 1:5a";
    if (VerseRef.Parse(localized, language) != verse) throw new InvalidOperationException(language.Code);
}
""",
        encoding="utf8",
    )
    run("dotnet", "run", "--project", consumer, "-c", "Release", cwd=temp, env=env)
    run(
        "dotnet",
        "tool",
        "install",
        "BibleIO.References.Cli",
        "--version",
        version,
        "--tool-path",
        temp / "tools",
        cwd=temp,
        env=env,
    )
    executable = (
        temp
        / "tools"
        / ("bible-io-references.exe" if os.name == "nt" else "bible-io-references")
    )
    output = run(executable, "--format=json", "John 1:5a", cwd=temp, env=env)
    assert json.loads(output)["subdivision"] == "a"
    print(
        f"C# {version}: NuGet packages inspected, library consumed from a local feed "
        "with 12 localized packs, and the CLI tool installed and run"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=["python", "rust", "dart", "csharp"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="bible-io-install-") as directory:
        globals()["verify_" + args.language](Path(directory))


if __name__ == "__main__":
    main()
