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
    # The release job only runs `cargo package`, which never downloads optional
    # dependencies such as serde, so fetch the crate's full lockfile first.
    run(
        "cargo",
        "fetch",
        "--locked",
        "--manifest-path",
        package / "Cargo.toml",
        cwd=temp,
    )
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


def verify_typescript(temp):
    version = package_version("typescript")
    source = ROOT / "packages/typescript"
    artifact = source / f"bible-io-references-{version}.tgz"
    if not artifact.exists():
        raise ValueError("Run `npm pack` in packages/typescript first")
    with tarfile.open(artifact) as archive:
        names = archive.getnames()
        for name in [
            "package.json",
            "README.md",
            "LICENSE",
            "CHANGELOG.md",
            "dist/index.js",
            "dist/index.d.ts",
            "dist/bin.js",
            "dist/generated/hebrew.js",
            "dist/browser/bible-io-references.min.js",
            "dist/browser/bible-io-references.global.min.js",
        ]:
            assert f"package/{name}" in names, name
        assert not [n for n in names if "/src/" in n or "/test/" in n or "/tools/" in n]
        manifest = json.load(archive.extractfile("package/package.json"))
        assert manifest["name"] == "bible-io-references"
        assert manifest["version"] == version
        assert "dependencies" not in manifest
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm missing")
    consumer = temp / "consumer"
    consumer.mkdir()
    (consumer / "package.json").write_text(
        '{"name": "smoke", "private": true, "type": "module"}\n'
    )
    run(
        npm,
        "install",
        "--offline",
        "--no-audit",
        "--no-fund",
        "--ignore-scripts",
        artifact,
        cwd=consumer,
    )
    installed = consumer / "node_modules/bible-io-references"
    smoke = """
import * as b from 'bible-io-references';
const assert = (condition, message) => { if (!condition) throw new Error(message); };
assert(b.version === VERSION, 'version');
assert(b.BibleBook.values.length === 83, 'books');
const v = b.Reference.parse('John 1:5a');
assert(v.type === 'verse' && v.subdivision === 'a', 'subdivision');
assert(b.referenceFromOsisIdentifier(v.osisIdentifier).equals(v), 'osis');
assert(b.referenceFromUsfmIdentifier(v.usfmIdentifier).equals(v), 'usfm');
assert(b.Reference.fromJSON(JSON.parse(JSON.stringify(v))).equals(v), 'json');
assert(String(b.VerseLabel.parse('5A\u20135b')) === '5a-5b', 'label');
assert(new b.ReferenceExtractor().extract('Read John 1:5a.')[0].sourceText === 'John 1:5a', 'extract');
assert(b.Passage.parse('Jn 3:16,18-20; Jon 1').displayString === 'John 3:16,18-20; Jonah 1', 'passage');
const tables = Object.entries(b.bookNamesByLanguage);
assert(tables.length === 12, 'languages');
for (const [code, table] of tables) {
  assert(b.Reference.parse(table.john[0] + ' 1:5a', { language: code }).equals(v), code);
}
console.log('ok');
""".replace("VERSION", json.dumps(version))
    (consumer / "smoke.mjs").write_text(smoke, encoding="utf8")
    runtimes = {"node": ["node", "smoke.mjs"]}
    if shutil.which("deno"):
        runtimes["deno"] = ["deno", "run", "--allow-read", "smoke.mjs"]
    if shutil.which("bun"):
        runtimes["bun"] = ["bun", "smoke.mjs"]
    for name, command in runtimes.items():
        output = run(shutil.which(command[0]), *command[1:], cwd=consumer)
        assert output.splitlines()[-1] == "ok", (name, output)
    node = shutil.which("node")
    output = run(
        node, installed / "dist/bin.js", "--format=json", "John 1:5a", cwd=temp
    )
    assert json.loads(output)["subdivision"] == "a"
    # The classic-script bundle defines one global and needs no module loader.
    run(
        node,
        "-e",
        "const vm=require('node:vm'),fs=require('node:fs');"
        "const context={};vm.createContext(context);"
        "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);"
        "const text=vm.runInContext(\"BibleIO.Reference.parse('Jn 3:16').format({language:'es'})\",context);"
        "if(text!=='Juan 3:16')throw new Error(text)",
        installed / "dist/browser/bible-io-references.global.min.js",
        cwd=temp,
    )
    # Type declarations resolve for a TypeScript consumer.
    (consumer / "check.ts").write_text(
        "import { Reference, type VerseRef } from 'bible-io-references';\n"
        "const reference = Reference.parse('John 3:16');\n"
        "const verse: VerseRef | null = reference.type === 'verse' ? reference : null;\n"
        "export const chapter: number | undefined = verse?.chapter;\n",
        encoding="utf8",
    )
    (consumer / "tsconfig.json").write_text(
        json.dumps(
            {
                "compilerOptions": {
                    "noEmit": True,
                    "strict": True,
                    "module": "nodenext",
                    "moduleResolution": "nodenext",
                    "target": "es2022",
                    "types": [],
                },
                "files": ["check.ts"],
            }
        )
    )
    run(node, source / "node_modules/typescript/bin/tsc", "-p", ".", cwd=consumer)
    print(
        f"TypeScript {version}: npm tarball installed and exercised independently"
        f" with {', '.join(runtimes)}; CLI, browser bundle and type declarations verified"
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


def verify_kotlin(temp):
    # Gradle cannot manage its lock files under a Windows 8.3 short path.
    temp = Path(os.path.realpath(temp))
    version = package_version("kotlin")
    package = ROOT / "packages/kotlin"
    staging = package / "build/staging"
    release = staging / "io/github/m0ty/bible-io-references" / version
    base = f"bible-io-references-{version}"
    for suffix in [".jar", "-sources.jar", "-javadoc.jar", ".pom", ".module"]:
        for checksum in ["", ".md5", ".sha1"]:
            assert (release / (base + suffix + checksum)).is_file(), suffix + checksum
    pom = (release / f"{base}.pom").read_text(encoding="utf8")
    for expected in [
        "<groupId>io.github.m0ty</groupId>",
        "<artifactId>bible-io-references</artifactId>",
        f"<version>{version}</version>",
        "<name>AGPL-3.0-only</name>",
        "<developer>",
        "<scm>",
    ]:
        assert expected in pom, expected
    # The Kotlin standard library is the only dependency.
    assert pom.count("<dependency>") == 1 and "kotlin-stdlib" in pom
    with zipfile.ZipFile(release / f"{base}.jar") as archive:
        files = archive.namelist()
        for name in [
            "META-INF/LICENSE",
            "io/github/m0ty/bibleio/references/Reference.class",
            "io/github/m0ty/bibleio/references/generated/SpanishTerms.class",
        ]:
            assert name in files, name
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf8")
        assert f"Implementation-Version: {version}" in manifest
        # Class file version 52 is Java 8.
        for name in files:
            if name.endswith(".class"):
                header = archive.read(name)[:8]
                assert header[:4] == b"\xca\xfe\xba\xbe" and header[7] == 52, name
    with zipfile.ZipFile(release / f"{base}-sources.jar") as archive:
        assert "Reference.kt" in archive.namelist()
    with zipfile.ZipFile(release / f"{base}-javadoc.jar") as archive:
        assert "index.html" in archive.namelist()
    # A Java application outside the checkout resolves the published module
    # and its dependency from the staged Maven repository.
    consumer = temp / "consumer"
    source = consumer / "src/main/java/consumer"
    source.mkdir(parents=True)
    (consumer / "settings.gradle.kts").write_text('rootProject.name = "consumer"\n')
    (consumer / "build.gradle.kts").write_text(
        f"""plugins {{
    application
}}

repositories {{
    maven {{ url = uri({json.dumps(staging.as_uri())}) }}
    mavenCentral()
}}

dependencies {{
    implementation("io.github.m0ty:bible-io-references:{version}")
}}

tasks.withType<JavaCompile>().configureEach {{
    options.release.set(8)
    options.encoding = "UTF-8"
}}

application {{
    mainClass.set("consumer.Main")
}}
""",
        encoding="utf8",
    )
    (source / "Main.java").write_text(
        """package consumer;

import io.github.m0ty.bibleio.references.BibleBook;
import io.github.m0ty.bibleio.references.BibleLanguage;
import io.github.m0ty.bibleio.references.BookTerms;
import io.github.m0ty.bibleio.references.Passage;
import io.github.m0ty.bibleio.references.Reference;
import io.github.m0ty.bibleio.references.ReferenceExtractor;
import io.github.m0ty.bibleio.references.VerseRef;

public final class Main {
    public static void main(String[] args) {
        VerseRef verse = VerseRef.parse("John 1:5a");
        check(verse.getSubdivision() == 'a', "subdivision");
        check(BibleBook.values().length == 83, "books");
        check(Reference.fromOsisIdentifier(verse.getOsisIdentifier()).equals(verse), "osis");
        check(Reference.fromJson(verse.toJson()).equals(verse), "json");
        check(Passage.parse("Jude 5; Acts 2").toString().equals("Jude 1:5; Acts 2"), "passage");
        check(new ReferenceExtractor().extract("See John 3:16.").size() == 1, "extract");
        int languages = 0;
        for (BibleLanguage language : BookTerms.getSupportedParsingLanguages()) {
            if (language == BibleLanguage.AUTO || language == BibleLanguage.ENGLISH) {
                continue;
            }
            languages++;
            String localized = BookTerms.names(language, BibleBook.JOHN).get(0) + " 1:5a";
            check(VerseRef.parse(localized, language).equals(verse), language.getCode());
        }
        check(languages == 12, "languages");
        System.out.println("consumer ok");
    }

    private static void check(boolean condition, String what) {
        if (!condition) {
            throw new IllegalStateException(what);
        }
    }
}
""",
        encoding="utf8",
    )
    gradlew = package / ("gradlew.bat" if os.name == "nt" else "gradlew")
    output = run(
        gradlew,
        "--project-dir",
        consumer,
        "--project-cache-dir",
        temp / "gradle-cache",
        "--console=plain",
        "--quiet",
        "run",
        cwd=consumer,
    )
    assert "consumer ok" in output, output
    print(
        f"Kotlin {version}: Maven artifacts inspected (Java 8 class files, one "
        "dependency), and a Java application outside the checkout resolved "
        "the staged module and verified 12 localized packs"
    )


def verify_swift(temp):
    version = package_version("swift")
    manifest = (ROOT / "Package.swift").read_text(encoding="utf8")
    for expected in [
        '.library(name: "BibleIOReferences", targets: ["BibleIOReferences"])',
        'path: "packages/swift/Sources/BibleIOReferences"',
    ]:
        assert expected in manifest, expected
    # SwiftPM checks out the whole repository, but the package must not need
    # data/, tests/ or another language: copy only its manifest and sources.
    package = temp / "bible-io-references"
    package.mkdir()
    shutil.copy(ROOT / "Package.swift", package)
    shutil.copy(ROOT / "LICENSE", package)
    shutil.copytree(
        ROOT / "packages/swift",
        package / "packages/swift",
        ignore=shutil.ignore_patterns(".build", ".swiftpm"),
    )
    # The native tests run there; the shared fixtures are absent and skipped.
    output = run("swift", "test", cwd=package)
    assert "with 0 failures" in output or "passed" in output, output
    consumer = temp / "consumer"
    (consumer / "Sources/Consumer").mkdir(parents=True)
    (consumer / "Package.swift").write_text(
        """// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Consumer",
    dependencies: [.package(path: "../bible-io-references")],
    targets: [
        .executableTarget(
            name: "Consumer",
            dependencies: [.product(name: "BibleIOReferences", package: "bible-io-references")]
        )
    ]
)
""",
        encoding="utf8",
    )
    (consumer / "Sources/Consumer/main.swift").write_text(
        """import BibleIOReferences

func check(_ condition: Bool, _ message: String) {
    if !condition {
        fatalError(message)
    }
}

check(bibleIOReferencesVersion == VERSION, "version")
check(BibleBook.allCases.count == 83, "books")
let reference = try Reference.parse("Jn 3:16-18")
check(reference.formatted(language: .spanish) == "Juan 3:16-18", "format")
check(try Reference.parse("יוחנן 3:16").description == "John 3:16", "hebrew")
check(try Passage.parse("John 3:16,18-20; Acts 2").usfmIdentifier == "JHN 3:16,18-20; ACT 2", "usfm")
let matches = ReferenceExtractor().extract(from: "😀 John 3:16 😀 Acts 2:1")
check(matches.map(\\.utf16Range.lowerBound) == [3, 16], "offsets")
check(try VerseLabel.parse("3–4").displayString == "3-4", "label")
print("ok")
""".replace("VERSION", json.dumps(version)),
        encoding="utf8",
    )
    assert run("swift", "run", "-c", "release", cwd=consumer).endswith("ok")
    print(f"Swift package {version} built, tested and used outside the checkout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "language",
        choices=["python", "rust", "dart", "typescript", "csharp", "kotlin", "swift"],
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="bible-io-install-") as directory:
        globals()["verify_" + args.language](Path(directory))


if __name__ == "__main__":
    main()
