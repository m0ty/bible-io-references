#!/usr/bin/env node
// Node.js (and Bun/Deno with Node compatibility) entry point for the CLI.

import { readFile } from "node:fs/promises";
import process from "node:process";
import { runCli } from "./cli.js";

async function readStandardInput(): Promise<Uint8Array> {
  const chunks: Uint8Array[] = [];
  for await (const chunk of process.stdin) chunks.push(chunk as Uint8Array);
  return Buffer.concat(chunks);
}

process.exitCode = await runCli(process.argv.slice(2), {
  writeOutput: (line) => process.stdout.write(`${line}\n`),
  writeError: (line) => process.stderr.write(`${line}\n`),
  readInput: (path) => (path === null ? readStandardInput() : readFile(path)),
});
