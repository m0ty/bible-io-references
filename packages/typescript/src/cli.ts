// The command-line interface, independent of any runtime: the caller supplies
// the output sinks and the way to read batch input. See bin.ts for Node.js.

import { ReferenceParseError } from "./errors.js";
import { BibleLanguage } from "./language.js";
import { Passage, Reference } from "./models.js";
import { trim } from "./text.js";

const SUCCESS = 0;
const USAGE = 64;
const DATA_ERROR = 65;
const NO_INPUT = 66;

/** The streams and input source used by {@link runCli}. */
export interface CliEnvironment {
  /** Receives each line of standard output, without its newline. */
  writeOutput(line: string): void;
  /** Receives each line of standard error, without its newline. */
  writeError(line: string): void;
  /**
   * Reads all batch input as bytes or text: the file at `path`, or standard
   * input when `path` is `null`. May throw; the message is reported.
   */
  readInput(path: string | null): Promise<Uint8Array | string> | Uint8Array | string;
}

type OutputFormat = "text" | "json" | "osis" | "usfm";

/**
 * Runs the command-line interface and returns its process exit code:
 * 0 success, 64 usage, 65 parse failure, 66 input error.
 */
export async function runCli(
  args: readonly string[],
  environment: CliEnvironment,
): Promise<number> {
  const { writeOutput, writeError } = environment;
  const usageError = (message: string): number => {
    writeError(message);
    printUsage(writeError);
    return USAGE;
  };

  if (args.includes("--help") || args.includes("-h")) {
    printUsage(writeOutput);
    return SUCCESS;
  }

  let language: BibleLanguage | null = null;
  let outputFormat = "text";
  let batchFromStdin = false;
  let inputPath: string | null = null;
  const inputParts: string[] = [];

  for (let index = 0; index < args.length; index++) {
    const argument = args[index] as string;
    const needsValue = (): string | null =>
      index + 1 >= args.length ? null : (args[++index] as string);
    let languageValue: string | null = null;
    if (argument === "--language" || argument === "-l") {
      languageValue = needsValue();
      if (languageValue === null) return usageError(`Missing value for ${argument}.`);
    } else if (argument.startsWith("--language=")) {
      languageValue = argument.substring(11);
    } else if (argument === "--format" || argument === "-f") {
      const value = needsValue();
      if (value === null) return usageError(`Missing value for ${argument}.`);
      outputFormat = value;
    } else if (argument.startsWith("--format=")) {
      outputFormat = argument.substring(9);
    } else if (argument === "--batch" || argument === "-b") {
      batchFromStdin = true;
    } else if (argument === "--input" || argument === "-i") {
      inputPath = needsValue();
      if (inputPath === null) return usageError(`Missing value for ${argument}.`);
    } else if (argument.startsWith("--input=")) {
      inputPath = argument.substring(8);
      if (inputPath.length === 0) return usageError("Missing value for --input.");
    } else if (argument.startsWith("-")) {
      return usageError(`Unknown option: ${argument}`);
    } else {
      inputParts.push(argument);
    }
    if (languageValue !== null) {
      try {
        language = BibleLanguage.parse(languageValue);
      } catch (error) {
        return usageError((error as Error).message);
      }
    }
  }

  if (!["text", "json", "osis", "usfm"].includes(outputFormat)) {
    return usageError(`Unsupported format "${outputFormat}". Use text, json, osis, or usfm.`);
  }
  const format = outputFormat as OutputFormat;
  if (language !== null && !language.isParsingSupported) {
    return usageError(`Language "${language.code}" has no registered parser data.`);
  }
  if (batchFromStdin && inputPath !== null) {
    return usageError("--batch and --input cannot be used together.");
  }
  const isBatch = batchFromStdin || inputPath !== null;
  if (isBatch && inputParts.length > 0) {
    return usageError("A positional reference cannot be combined with batch input.");
  }
  if (!isBatch && inputParts.length === 0) {
    return usageError("A Bible reference is required.");
  }

  if (!isBatch) {
    const input = inputParts.join(" ");
    try {
      const parsed = parseInput(input, language);
      writeOutput(format === "json" ? JSON.stringify(parsed) : render(parsed, format, language));
      return SUCCESS;
    } catch (error) {
      if (!(error instanceof ReferenceParseError)) throw error;
      if (format === "json") {
        writeOutput(JSON.stringify({ ok: false, input, error: errorJson(error) }));
      } else {
        writeDiagnostic(writeError, input, error, null);
      }
      return DATA_ERROR;
    }
  }

  const source = inputPath === null ? "standard input" : `"${inputPath}"`;
  let raw: Uint8Array | string;
  try {
    raw = await environment.readInput(inputPath);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    writeError(`Unable to read ${source}: ${message.endsWith(".") ? message : `${message}.`}`);
    return NO_INPUT;
  }
  let text: string;
  try {
    text = typeof raw === "string" ? raw : new TextDecoder("utf-8", { fatal: true }).decode(raw);
  } catch {
    writeError(`Unable to read ${source}: input is not valid UTF-8.`);
    return NO_INPUT;
  }

  let hadFailure = false;
  const lines = text.split(/\r\n|\n|\r/);
  for (let index = 0; index < lines.length; index++) {
    const line = index + 1;
    const input = trim(lines[index] as string);
    if (input.length === 0) continue;
    try {
      const parsed = parseInput(input, language);
      if (format === "json") {
        const key = Reference.isReference(parsed) ? "reference" : "passage";
        writeOutput(JSON.stringify({ line, input, ok: true, [key]: parsed }));
      } else {
        writeOutput(render(parsed, format, language));
      }
    } catch (error) {
      if (!(error instanceof ReferenceParseError)) throw error;
      hadFailure = true;
      if (format === "json") {
        writeOutput(JSON.stringify({ line, input, ok: false, error: errorJson(error) }));
      } else {
        writeDiagnostic(writeError, input, error, line);
      }
    }
  }
  return hadFailure ? DATA_ERROR : SUCCESS;
}

function parseInput(input: string, language: BibleLanguage | null): Reference | Passage {
  const reference = Reference.parseResult(input, { language });
  if (reference.ok) return reference.value;
  return Passage.parse(input, { language });
}

function render(
  parsed: Reference | Passage,
  format: Exclude<OutputFormat, "json">,
  language: BibleLanguage | null,
): string {
  if (format === "osis") return parsed.osisIdentifier;
  if (format === "usfm") return parsed.usfmIdentifier;
  return parsed.format(language === null ? {} : { language });
}

function errorJson(error: ReferenceParseError): { code: string; details?: string } {
  return error.details === null
    ? { code: error.code }
    : { code: error.code, details: error.details };
}

function writeDiagnostic(
  write: (line: string) => void,
  input: string,
  error: ReferenceParseError,
  line: number | null,
): void {
  const prefix = line === null ? "" : `Line ${line}: `;
  write(`${prefix}Unable to parse "${input}" (${error.code}).`);
  if (error.details !== null) write(error.details);
}

function printUsage(write: (line: string) => void): void {
  const options = "[--language CODE] [--format text|json|osis|usfm]";
  write("Usage:");
  write(`  bible-io-references ${options} "John 3:16"`);
  write(`  bible-io-references ${options} --batch`);
  write(`  bible-io-references ${options} --input FILE`);
  write("");
  write("Batch input is UTF-8 with one passage per nonblank line.");
  write("JSON batch output is JSON Lines, including per-line errors.");
  write("Exit codes: 0 success, 64 usage, 65 parse failure, 66 input error.");
}
