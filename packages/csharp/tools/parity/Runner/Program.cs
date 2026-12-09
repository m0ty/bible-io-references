// Evaluates a parity corpus with this package and writes one JSON result per line.
//
// Usage: dotnet run --project tools/parity/Runner -c Release -- CORPUS OUTPUT
//
// The corpus contains lone surrogates, which System.Text.Json refuses to read
// or write, so this tool carries a small JSON reader and writer of its own.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using BibleIO.References;

var standard = new ReferenceParser();
var parsers = new Dictionary<string, ReferenceParser>(StringComparer.Ordinal);
string[] lines = File.ReadAllLines(args[0], Encoding.UTF8).Where(line => line.Length > 0).ToArray();
var output = new StringBuilder();
for (int index = 0; index < lines.Length; index++)
{
    var c = (Dictionary<string, object?>)MiniJson.Parse(lines[index])!;
    object? result;
    try
    {
        result = Evaluate(c, lines[index]);
    }
    catch (ReferenceParseException error)
    {
        result = Map(("error", error.CodeName));
    }
    catch (Exception error)
    {
        result = Map(("crash", error.ToString()));
    }

    MiniJson.Write(output, result);
    output.Append('\n');
}

File.WriteAllText(args[1], output.ToString(), new UTF8Encoding(false));
Console.Error.WriteLine($"{lines.Length} cases evaluated");
return 0;

static Dictionary<string, object?> Map(params (string Key, object? Value)[] entries)
{
    var result = new Dictionary<string, object?>(StringComparer.Ordinal);
    foreach ((string key, object? value) in entries)
    {
        result[key] = value;
    }

    return result;
}

static Dictionary<string, BibleBook> Table(object? source)
{
    var result = new Dictionary<string, BibleBook>(StringComparer.Ordinal);
    if (source is Dictionary<string, object?> entries)
    {
        foreach (KeyValuePair<string, object?> entry in entries)
        {
            result[entry.Key] = BibleBook.FromAbbreviation((string)entry.Value!);
        }
    }

    return result;
}

ReferenceParser ReferenceParserFor(object? config, string line)
{
    if (config is not Dictionary<string, object?> settings)
    {
        return standard;
    }

    var key = new StringBuilder();
    MiniJson.Write(key, settings);
    if (!parsers.TryGetValue(key.ToString(), out ReferenceParser? parser))
    {
        var options = new ReferenceParserOptions
        {
            AmbiguityPolicy = settings.GetValueOrDefault("ambiguity") as string == "reject"
                ? ReferenceAmbiguityPolicy.Reject
                : ReferenceAmbiguityPolicy.PreferLanguagePriority,
        };
        foreach (KeyValuePair<string, BibleBook> alias in Table(settings.GetValueOrDefault("aliases")))
        {
            options.Aliases[alias.Key] = alias.Value;
        }

        if (settings.GetValueOrDefault("aliasesByLanguage") is Dictionary<string, object?> localized)
        {
            foreach (KeyValuePair<string, object?> entry in localized)
            {
                options.AliasesByLanguage[BibleLanguage.Parse(entry.Key)] = Table(entry.Value);
            }
        }

        if (settings.GetValueOrDefault("preferred") is List<object?> preferred)
        {
            foreach (object? code in preferred)
            {
                options.PreferredLanguages.Add(BibleLanguage.Parse((string)code!));
            }
        }

        parser = new ReferenceParser(options);
        parsers[key.ToString()] = parser;
    }

    return parser;
}

static object? Candidate(ReferenceBookCandidate candidate) =>
    Map(
        ("book", candidate.Book.Abbreviation),
        ("alias", candidate.Alias),
        ("language", candidate.Language?.Code),
        ("custom", candidate.IsCustom));

static object? Metadata(ReferenceParseMetadata metadata) =>
    Map(
        ("normalizedInput", metadata.NormalizedInput),
        ("detectedLanguage", metadata.DetectedLanguage?.Code),
        ("detectedLanguages", metadata.DetectedLanguages.Select(language => (object?)language.Code).ToList()),
        ("bookMatches", metadata.BookMatches.Select(match => Map(
            ("input", match.Input),
            ("selected", Candidate(match.Selected)),
            ("alternatives", match.Alternatives.Select(Candidate).ToList()))).ToList<object?>()));

static object? ReferenceOutcome<T>(ParseResult<T> result)
    where T : Reference =>
    result.IsSuccess
        ? Map(
            ("value", MiniJson.Parse(result.Value.ToJson())),
            ("display", result.Value.ToString()),
            ("meta", Metadata(result.Metadata)))
        : Map(("error", result.Error.CodeName));

object? Evaluate(Dictionary<string, object?> c, string line)
{
    string text = (string)c["text"]!;
    BibleLanguage? language = c.GetValueOrDefault("language") is string name ? BibleLanguage.Parse(name) : null;
    ReferenceParser parser = ReferenceParserFor(c.GetValueOrDefault("config"), line);
    switch ((string)c["op"]!)
    {
        case "ref":
            return ReferenceOutcome(parser.ParseDetailed(text, language));
        case "verse":
            return ReferenceOutcome(parser.ParseVerseDetailed(text, language));
        case "range":
            return ReferenceOutcome(parser.ParseRangeDetailed(text, language));
        case "book":
            return parser.TryParseBook(text, out BibleBook? book, language) ? book.Abbreviation : null;
        case "passage":
            {
                var passageParser = new PassageParser(
                    parser,
                    (c.GetValueOrDefault("single") as List<object?>)?.Select(code => BibleBook.FromAbbreviation((string)code!)));
                ParseResult<Passage> result = passageParser.ParseDetailed(text, language);
                if (!result.IsSuccess)
                {
                    return Map(("error", result.Error.CodeName));
                }

                Passage passage = passageParser.Parse(text, language);
                if (Passage.FromJson(passage.ToJson()) != passage)
                {
                    throw new InvalidOperationException("JSON round trip");
                }

                return Map(
                    ("value", MiniJson.Parse(result.Value.ToJson())),
                    ("display", result.Value.ToString()),
                    ("meta", Metadata(result.Metadata)),
                    ("osis", passage.OsisIdentifier),
                    ("usfm", passage.UsfmIdentifier));
            }

        case "extract":
            {
                var passageParser = new PassageParser(parser);
                bool bare = (bool)c["bare"]!;
                ReferenceExtractor extractor = c.GetValueOrDefault("behind") is long behind
                    ? new ReferenceExtractor(passageParser, bare, (int)behind, (int)(long)c["ahead"]!)
                    : new ReferenceExtractor(passageParser, bare);
                return extractor.Extract(text, language).Select(match => Map(
                    ("start", (long)match.Start),
                    ("end", (long)match.End),
                    ("source", match.SourceText),
                    ("value", MiniJson.Parse(match.Passage.ToJson())),
                    ("meta", Metadata(match.Metadata)))).ToList<object?>();
            }

        case "format":
            return Passage.Parse(text).Format(
                language,
                (string)c["style"]! == "short" ? ReferenceBookNameStyle.Short : ReferenceBookNameStyle.Long,
                (bool)c["compact"]!);
        case "lang":
            return BibleLanguage.TryParse(text, out BibleLanguage? parsed) ? parsed.Code : null;
        case "norm":
            {
                ReferenceInputNormalization detailed = ReferenceInputNormalizer.NormalizeDetailed(text);
                return Map(
                    ("text", detailed.NormalizedText),
                    ("spans", detailed.SourceSpans
                        .Select(span => (object?)new List<object?> { (long)span.Start, (long)span.End })
                        .ToList()));
            }

        case "osis":
        case "usfm":
            try
            {
                return MiniJson.Parse(
                    ((string)c["op"]! == "osis"
                        ? Reference.FromOsisIdentifier(text)
                        : Reference.FromUsfmIdentifier(text)).ToJson());
            }
            catch (ReferenceFormatException)
            {
                return Map(("error", "format"));
            }

        case "label":
            {
                ParseResult<VerseLabel> result = VerseLabel.ParseDetailed(text);
                if (!result.IsSuccess)
                {
                    return Map(("error", result.Error.CodeName));
                }

                VerseLabel label = result.Value;
                return Map(
                    ("display", label.DisplayString),
                    ("combined", label.IsCombined),
                    ("reference", MiniJson.Parse(label.ToReference(BibleBook.John, 1).ToJson())),
                    ("normalized", result.Metadata.NormalizedInput));
            }

        default:
            throw new InvalidOperationException($"unknown op {c["op"]}");
    }
}

/// <summary>A JSON reader and writer that keep lone surrogates intact.</summary>
internal static class MiniJson
{
    internal static object? Parse(string text)
    {
        int position = 0;
        object? value = Value(text, ref position);
        return value;
    }

    internal static void Write(StringBuilder output, object? value)
    {
        switch (value)
        {
            case null:
                output.Append("null");
                break;
            case bool flag:
                output.Append(flag ? "true" : "false");
                break;
            case long number:
                output.Append(number.ToString(CultureInfo.InvariantCulture));
                break;
            case string text:
                output.Append('"');
                foreach (char unit in text)
                {
                    if (unit == '"' || unit == '\\')
                    {
                        output.Append('\\').Append(unit);
                    }
                    else if (unit < ' ' || unit > '~')
                    {
                        output.Append("\\u").Append(((int)unit).ToString("x4", CultureInfo.InvariantCulture));
                    }
                    else
                    {
                        output.Append(unit);
                    }
                }

                output.Append('"');
                break;
            case Dictionary<string, object?> map:
                output.Append('{');
                bool first = true;
                foreach (KeyValuePair<string, object?> entry in map)
                {
                    if (!first)
                    {
                        output.Append(',');
                    }

                    first = false;
                    Write(output, entry.Key);
                    output.Append(':');
                    Write(output, entry.Value);
                }

                output.Append('}');
                break;
            case List<object?> list:
                output.Append('[');
                for (int index = 0; index < list.Count; index++)
                {
                    if (index > 0)
                    {
                        output.Append(',');
                    }

                    Write(output, list[index]);
                }

                output.Append(']');
                break;
            default:
                throw new InvalidOperationException($"cannot write {value.GetType()}");
        }
    }

    private static void SkipSpace(string text, ref int position)
    {
        while (position < text.Length && char.IsWhiteSpace(text[position]))
        {
            position++;
        }
    }

    private static object? Value(string text, ref int position)
    {
        SkipSpace(text, ref position);
        char current = text[position];
        if (current == '{')
        {
            var map = new Dictionary<string, object?>(StringComparer.Ordinal);
            position++;
            SkipSpace(text, ref position);
            while (text[position] != '}')
            {
                string key = String(text, ref position);
                SkipSpace(text, ref position);
                position++;
                map[key] = Value(text, ref position);
                SkipSpace(text, ref position);
                if (text[position] == ',')
                {
                    position++;
                    SkipSpace(text, ref position);
                }
            }

            position++;
            return map;
        }

        if (current == '[')
        {
            var list = new List<object?>();
            position++;
            SkipSpace(text, ref position);
            while (text[position] != ']')
            {
                list.Add(Value(text, ref position));
                SkipSpace(text, ref position);
                if (text[position] == ',')
                {
                    position++;
                }

                SkipSpace(text, ref position);
            }

            position++;
            return list;
        }

        if (current == '"')
        {
            return String(text, ref position);
        }

        foreach ((string literal, object? value) in new (string, object?)[] { ("true", true), ("false", false), ("null", null) })
        {
            if (string.CompareOrdinal(text, position, literal, 0, literal.Length) == 0)
            {
                position += literal.Length;
                return value;
            }
        }

        int start = position;
        while (position < text.Length && (char.IsDigit(text[position]) || text[position] == '-'))
        {
            position++;
        }

        return long.Parse(text.AsSpan(start, position - start), CultureInfo.InvariantCulture);
    }

    private static string String(string text, ref int position)
    {
        var result = new StringBuilder();
        position++;
        while (text[position] != '"')
        {
            char current = text[position++];
            if (current != '\\')
            {
                result.Append(current);
                continue;
            }

            char escape = text[position++];
            switch (escape)
            {
                case 'u':
                    result.Append((char)int.Parse(text.AsSpan(position, 4), NumberStyles.HexNumber, CultureInfo.InvariantCulture));
                    position += 4;
                    break;
                case 'n':
                    result.Append('\n');
                    break;
                case 't':
                    result.Append('\t');
                    break;
                case 'r':
                    result.Append('\r');
                    break;
                case 'b':
                    result.Append('\b');
                    break;
                case 'f':
                    result.Append('\f');
                    break;
                default:
                    result.Append(escape);
                    break;
            }
        }

        position++;
        return result.ToString();
    }
}
