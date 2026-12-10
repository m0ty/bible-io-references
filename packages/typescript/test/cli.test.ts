import { describe, expect, test } from "vitest";
import { runCli } from "../src/cli.js";

async function run(args: string[], input?: string | Uint8Array | Error) {
  const output: string[] = [];
  const errors: string[] = [];
  const requested: (string | null)[] = [];
  const code = await runCli(args, {
    writeOutput: (line) => output.push(line),
    writeError: (line) => errors.push(line),
    readInput: (path) => {
      requested.push(path);
      if (input instanceof Error) throw input;
      return input ?? "";
    },
  });
  return { code, output, errors, requested };
}

describe("command-line interface", () => {
  test("parses one reference in every output format", async () => {
    expect(await run(["John", "3:16-17"])).toMatchObject({ code: 0, output: ["John 3:16-17"] });
    expect((await run(["--format", "osis", "John 3:16-17"])).output).toEqual([
      "John.3.16-John.3.17",
    ]);
    expect((await run(["-f", "usfm", "John 3:16-17"])).output).toEqual(["JHN 3:16-17"]);
    expect((await run(["--format=json", "John 1:5a"])).output).toEqual([
      '{"type":"verse","book":"jo","chapter":1,"verse":5,"subdivision":"a"}',
    ]);
    expect((await run(["Jn 3:16-18; Jon 1"])).output).toEqual(["John 3:16-18; Jonah 1"]);
    expect((await run(["-l", "es", "Juan 3:16"])).output).toEqual(["Juan 3:16"]);
    expect((await run(["--language=es", "Juan 3"])).output).toEqual(["Juan 3"]);
  });

  test("reports a parse failure with exit code 65", async () => {
    const text = await run(["Nope 3:16"]);
    expect(text.code).toBe(65);
    expect(text.output).toEqual([]);
    expect(text.errors[0]).toBe('Unable to parse "Nope 3:16" (unknown_book).');
    const json = await run(["-f", "json", "Nope 3:16"]);
    expect(json.code).toBe(65);
    expect(JSON.parse(json.output[0] as string)).toStrictEqual({
      ok: false,
      input: "Nope 3:16",
      error: { code: "unknown_book", details: 'book token "Nope" did not match known books' },
    });
  });

  test("rejects bad usage with exit code 64", async () => {
    for (const args of [
      [],
      ["--format", "xml", "John 3:16"],
      ["--format"],
      ["--language"],
      ["--language", "klingon", "John 3:16"],
      ["--language", "fi", "John 3:16"],
      ["--input"],
      ["--input="],
      ["--wat", "John 3:16"],
      ["--batch", "--input", "file.txt"],
      ["--batch", "John 3:16"],
    ]) {
      const result = await run(args);
      expect(result.code, args.join(" ")).toBe(64);
      expect(result.errors.join("\n"), args.join(" ")).toContain("Usage:");
    }
    const help = await run(["--help"]);
    expect(help.code).toBe(0);
    expect(help.output[0]).toBe("Usage:");
  });

  test("parses batch input line by line", async () => {
    const batch = "John 3:16\r\n\n  Nope 1  \nJude 5\rActs 2\n";
    const text = await run(["--batch"], batch);
    expect(text.requested).toEqual([null]);
    expect(text.code).toBe(65);
    expect(text.output).toEqual(["John 3:16", "Jude 1:5", "Acts 2"]);
    expect(text.errors[0]).toBe('Line 3: Unable to parse "Nope 1" (unknown_book).');

    const json = await run(["-i", "refs.txt", "-f", "json"], new TextEncoder().encode(batch));
    expect(json.requested).toEqual(["refs.txt"]);
    expect(json.output.map((line) => JSON.parse(line))).toStrictEqual([
      {
        line: 1,
        input: "John 3:16",
        ok: true,
        reference: { type: "verse", book: "jo", chapter: 3, verse: 16 },
      },
      {
        line: 3,
        input: "Nope 1",
        ok: false,
        error: { code: "unknown_book", details: 'book token "Nope" did not match known books' },
      },
      {
        line: 4,
        input: "Jude 5",
        ok: true,
        passage: {
          type: "verses",
          selections: [{ type: "verse", book: "jd", chapter: 1, verse: 5 }],
        },
      },
      {
        line: 5,
        input: "Acts 2",
        ok: true,
        passage: { type: "chapter", book: "act", startChapter: 2, endChapter: null },
      },
    ]);
    expect((await run(["-b"], "John 3:16\nActs 2\n")).code).toBe(0);
  });

  test("reports unreadable input with exit code 66", async () => {
    const missing = await run(["--input", "missing.txt"], new Error("no such file"));
    expect(missing.code).toBe(66);
    expect(missing.errors).toEqual(['Unable to read "missing.txt": no such file.']);
    const invalid = await run(["--batch"], new Uint8Array([0x4a, 0xff, 0xfe]));
    expect(invalid.code).toBe(66);
    expect(invalid.errors).toEqual(["Unable to read standard input: input is not valid UTF-8."]);
  });
});
