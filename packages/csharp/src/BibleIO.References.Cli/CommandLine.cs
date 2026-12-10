using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace BibleIO.References.Cli;

/// <summary>
/// The command-line interface, independent of the process: the caller
/// supplies the output writers and the way to read batch input.
/// </summary>
internal static class CommandLine
{
    internal const int Success = 0;
    internal const int Usage = 64;
    internal const int DataError = 65;
    internal const int NoInput = 66;

    private static readonly string[] Formats = { "text", "json", "osis", "usfm" };

    private static readonly JsonWriterOptions WriterOptions = new JsonWriterOptions
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };

    /// <summary>
    /// Runs the command-line interface and returns its process exit code:
    /// 0 success, 64 usage, 65 parse failure, 66 input error.
    /// </summary>
    /// <param name="args">The command-line arguments.</param>
    /// <param name="output">Receives standard output.</param>
    /// <param name="error">Receives standard error.</param>
    /// <param name="readInput">
    /// Reads all batch input as bytes: the file at the given path, or standard
    /// input for <see langword="null"/>. May throw; the message is reported.
    /// </param>
    internal static int Run(
        IReadOnlyList<string> args,
        TextWriter output,
        TextWriter error,
        Func<string?, byte[]> readInput)
    {
        int UsageError(string message)
        {
            error.WriteLine(message);
            PrintUsage(error);
            return Usage;
        }

        foreach (string argument in args)
        {
            if (argument == "--help" || argument == "-h")
            {
                PrintUsage(output);
                return Success;
            }
        }

        BibleLanguage? language = null;
        string format = "text";
        bool batchFromStdin = false;
        string? inputPath = null;
        var inputParts = new List<string>();

        for (int index = 0; index < args.Count; index++)
        {
            string argument = args[index];
            string? languageValue = null;
            if (argument == "--language" || argument == "-l")
            {
                if (index + 1 >= args.Count)
                {
                    return UsageError($"Missing value for {argument}.");
                }

                languageValue = args[++index];
            }
            else if (argument.StartsWith("--language=", StringComparison.Ordinal))
            {
                languageValue = argument.Substring(11);
            }
            else if (argument == "--format" || argument == "-f")
            {
                if (index + 1 >= args.Count)
                {
                    return UsageError($"Missing value for {argument}.");
                }

                format = args[++index];
            }
            else if (argument.StartsWith("--format=", StringComparison.Ordinal))
            {
                format = argument.Substring(9);
            }
            else if (argument == "--batch" || argument == "-b")
            {
                batchFromStdin = true;
            }
            else if (argument == "--input" || argument == "-i")
            {
                if (index + 1 >= args.Count)
                {
                    return UsageError($"Missing value for {argument}.");
                }

                inputPath = args[++index];
            }
            else if (argument.StartsWith("--input=", StringComparison.Ordinal))
            {
                inputPath = argument.Substring(8);
                if (inputPath.Length == 0)
                {
                    return UsageError("Missing value for --input.");
                }
            }
            else if (argument.StartsWith('-'))
            {
                return UsageError($"Unknown option: {argument}");
            }
            else
            {
                inputParts.Add(argument);
            }

            if (languageValue is not null && !BibleLanguage.TryParse(languageValue, out language))
            {
                return UsageError(
                    Text.IsBlank(languageValue)
                        ? "Language must be a non-empty string."
                        : $"Unknown language: {languageValue}");
            }
        }

        if (Array.IndexOf(Formats, format) < 0)
        {
            return UsageError($"Unsupported format \"{format}\". Use text, json, osis, or usfm.");
        }

        if (language is not null && !language.IsParsingSupported)
        {
            return UsageError($"Language \"{language.Code}\" has no registered parser data.");
        }

        if (batchFromStdin && inputPath is not null)
        {
            return UsageError("--batch and --input cannot be used together.");
        }

        bool isBatch = batchFromStdin || inputPath is not null;
        if (isBatch && inputParts.Count > 0)
        {
            return UsageError("A positional reference cannot be combined with batch input.");
        }

        if (!isBatch && inputParts.Count == 0)
        {
            return UsageError("A Bible reference is required.");
        }

        if (!isBatch)
        {
            string input = string.Join(" ", inputParts);
            ReferenceParseException? failure = ParseInput(input, language, out Reference? reference, out Passage? passage);
            if (failure is null)
            {
                output.WriteLine(
                    format == "json"
                        ? reference?.ToJson() ?? passage!.ToJson()
                        : Render(reference, passage, format, language));
                return Success;
            }

            if (format == "json")
            {
                output.WriteLine(WriteJson(writer =>
                {
                    writer.WriteBoolean("ok", false);
                    writer.WriteString("input", input);
                    WriteError(writer, failure);
                }));
            }
            else
            {
                WriteDiagnostic(error, input, failure, null);
            }

            return DataError;
        }

        string source = inputPath is null ? "standard input" : $"\"{inputPath}\"";
        byte[] raw;
        try
        {
            raw = readInput(inputPath);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException or NotSupportedException or ArgumentException)
        {
            string message = exception.Message;
            error.WriteLine(
                $"Unable to read {source}: {(message.EndsWith('.') ? message : message + ".")}");
            return NoInput;
        }

        string text;
        try
        {
            text = new UTF8Encoding(false, true).GetString(raw);
        }
        catch (DecoderFallbackException)
        {
            error.WriteLine($"Unable to read {source}: input is not valid UTF-8.");
            return NoInput;
        }

        if (text.Length > 0 && text[0] == '\ufeff')
        {
            text = text.Substring(1);
        }

        bool hadFailure = false;
        string[] lines = text.Replace("\r\n", "\n").Replace('\r', '\n').Split('\n');
        for (int index = 0; index < lines.Length; index++)
        {
            int line = index + 1;
            string input = Text.Trim(lines[index]);
            if (input.Length == 0)
            {
                continue;
            }

            ReferenceParseException? failure = ParseInput(input, language, out Reference? reference, out Passage? passage);
            if (failure is null)
            {
                if (format == "json")
                {
                    output.WriteLine(WriteJson(writer =>
                    {
                        writer.WriteNumber("line", line);
                        writer.WriteString("input", input);
                        writer.WriteBoolean("ok", true);
                        writer.WritePropertyName(reference is not null ? "reference" : "passage");
                        writer.WriteRawValue(reference?.ToJson() ?? passage!.ToJson());
                    }));
                }
                else
                {
                    output.WriteLine(Render(reference, passage, format, language));
                }
            }
            else
            {
                hadFailure = true;
                if (format == "json")
                {
                    output.WriteLine(WriteJson(writer =>
                    {
                        writer.WriteNumber("line", line);
                        writer.WriteString("input", input);
                        writer.WriteBoolean("ok", false);
                        WriteError(writer, failure);
                    }));
                }
                else
                {
                    WriteDiagnostic(error, input, failure, line);
                }
            }
        }

        return hadFailure ? DataError : Success;
    }

    private static ReferenceParseException? ParseInput(
        string input,
        BibleLanguage? language,
        out Reference? reference,
        out Passage? passage)
    {
        passage = null;
        if (Reference.TryParse(input, language, out reference))
        {
            return null;
        }

        ParseResult<Passage> result = Passage.ParseDetailed(input, language);
        passage = result.Value;
        return result.Error;
    }

    private static string Render(Reference? reference, Passage? passage, string format, BibleLanguage? language)
    {
        if (format == "osis")
        {
            return reference?.OsisIdentifier ?? passage!.OsisIdentifier;
        }

        if (format == "usfm")
        {
            return reference?.UsfmIdentifier ?? passage!.UsfmIdentifier;
        }

        return reference?.Format(language) ?? passage!.Format(language);
    }

    private static string WriteJson(Action<Utf8JsonWriter> write)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream, WriterOptions))
        {
            writer.WriteStartObject();
            write(writer);
            writer.WriteEndObject();
        }

        return Encoding.UTF8.GetString(stream.ToArray());
    }

    private static void WriteError(Utf8JsonWriter writer, ReferenceParseException failure)
    {
        writer.WriteStartObject("error");
        writer.WriteString("code", failure.CodeName);
        if (failure.Details is not null)
        {
            writer.WriteString("details", failure.Details);
        }

        writer.WriteEndObject();
    }

    private static void WriteDiagnostic(TextWriter error, string input, ReferenceParseException failure, int? line)
    {
        string prefix = line is int number ? $"Line {number}: " : string.Empty;
        error.WriteLine($"{prefix}Unable to parse \"{input}\" ({failure.CodeName}).");
        if (failure.Details is not null)
        {
            error.WriteLine(failure.Details);
        }
    }

    private static void PrintUsage(TextWriter writer)
    {
        const string Options = "[--language CODE] [--format text|json|osis|usfm]";
        writer.WriteLine("Usage:");
        writer.WriteLine($"  bible-io-references {Options} \"John 3:16\"");
        writer.WriteLine($"  bible-io-references {Options} --batch");
        writer.WriteLine($"  bible-io-references {Options} --input FILE");
        writer.WriteLine();
        writer.WriteLine("Batch input is UTF-8 with one passage per nonblank line.");
        writer.WriteLine("JSON batch output is JSON Lines, including per-line errors.");
        writer.WriteLine("Exit codes: 0 success, 64 usage, 65 parse failure, 66 input error.");
    }
}
