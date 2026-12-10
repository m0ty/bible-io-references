using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Xunit;

namespace BibleIO.References.Tests;

/// <summary>Runs every shared fixture under tests/fixtures against the public API.</summary>
public class CompatibilityTests
{
    private static readonly Lazy<Dictionary<string, JsonElement>?> Fixtures =
        new Lazy<Dictionary<string, JsonElement>?>(Load);

    public static IEnumerable<object[]> FixtureIds()
    {
        Dictionary<string, JsonElement>? fixtures = Fixtures.Value;
        if (fixtures is null)
        {
            // A standalone source archive has no shared fixtures; native tests still run.
            return new[] { new object[] { string.Empty } };
        }

        return fixtures.Keys.Select(id => new object[] { id });
    }

    [Fact]
    public void Shared_fixture_collection_is_complete_in_a_monorepo_checkout()
    {
        if (Fixtures.Value is not null)
        {
            Assert.True(Fixtures.Value.Count >= 580, $"only {Fixtures.Value.Count} shared fixtures were found");
        }
    }

    [Theory]
    [MemberData(nameof(FixtureIds))]
    public void Shared_fixture(string id)
    {
        if (id.Length == 0)
        {
            return;
        }

        JsonElement fixture = Fixtures.Value![id];
        if (!fixture.TryGetProperty("expected_error", out JsonElement expectedError))
        {
            JsonNode? expected = JsonNode.Parse(fixture.GetProperty("expected").GetRawText());
            JsonNode? actual = Execute(fixture);
            Assert.True(
                JsonNode.DeepEquals(expected, actual),
                $"{id}\nexpected: {expected?.ToJsonString()}\nactual:   {actual?.ToJsonString()}");
            return;
        }

        string code = expectedError.GetString()!;
        Exception thrown = Assert.ThrowsAny<FormatException>(() => Execute(fixture));
        if (code == "invalid_identifier")
        {
            Assert.IsType<ReferenceFormatException>(thrown);
        }
        else
        {
            ReferenceParseException error = Assert.IsType<ReferenceParseException>(thrown);
            if (code != "invalid_reference")
            {
                Assert.Equal(code, error.CodeName);
            }
        }
    }

    private static JsonNode? Execute(JsonElement fixture)
    {
        JsonElement input = fixture.GetProperty("input");
        string text = input.GetProperty("text").GetString()!;
        string? Option(string name) => input.TryGetProperty(name, out JsonElement value) ? value.GetString() : null;
        BibleLanguage language = BibleLanguage.Parse(Option("language") ?? "auto");

        var options = new ReferenceParserOptions
        {
            AmbiguityPolicy = Option("ambiguity") == "reject"
                ? ReferenceAmbiguityPolicy.Reject
                : ReferenceAmbiguityPolicy.PreferLanguagePriority,
        };
        if (input.TryGetProperty("aliases", out JsonElement aliases))
        {
            foreach (JsonProperty alias in aliases.EnumerateObject())
            {
                options.Aliases[alias.Name] = BibleBook.FromAbbreviation(alias.Value.GetString()!);
            }
        }

        var parser = new ReferenceParser(options);
        switch (fixture.GetProperty("operation").GetString())
        {
            case "parse_reference":
                {
                    Reference reference = parser.Parse(text, language);

                    // Check native wire round trips as well as normalized output.
                    Assert.Equal(reference, Reference.FromJson(reference.ToJson()));
                    Assert.Equal(reference, JsonSerializer.Deserialize<Reference>(JsonSerializer.Serialize(reference)));
                    return new JsonObject
                    {
                        ["value"] = JsonNode.Parse(reference.ToJson()),
                        ["display"] = reference.DisplayString,
                        ["osis"] = reference.OsisIdentifier,
                        ["usfm"] = reference.UsfmIdentifier,
                    };
                }

            case "parse_passage":
                {
                    Passage passage = new PassageParser(parser).Parse(text, language);
                    Assert.Equal(passage, Passage.FromJson(passage.ToJson()));
                    Assert.Equal(passage, JsonSerializer.Deserialize<Passage>(JsonSerializer.Serialize(passage)));
                    return new JsonObject
                    {
                        ["value"] = JsonNode.Parse(passage.ToJson()),
                        ["display"] = passage.DisplayString,
                        ["osis"] = passage.OsisIdentifier,
                        ["usfm"] = passage.UsfmIdentifier,
                    };
                }

            case "format_reference":
                return parser.Parse(text, language).Format(
                    BibleLanguage.Parse(Option("output_language") ?? "en"),
                    Option("style") == "short" ? ReferenceBookNameStyle.Short : ReferenceBookNameStyle.Long,
                    !input.TryGetProperty("compact", out JsonElement compact) || compact.GetBoolean());

            case "book_lookup":
                {
                    BibleBook book = parser.ParseVerse($"{text} 1:1", language).Book;
                    Assert.True(parser.TryParseBook(text, out BibleBook? direct, language));
                    Assert.Same(book, direct);
                    return new JsonObject
                    {
                        ["code"] = book.Abbreviation,
                        ["name"] = book.FullName,
                        ["osis"] = book.OsisIdentifier,
                        ["usfm"] = book.UsfmIdentifier,
                    };
                }

            case "identifier":
                return JsonNode.Parse(
                    (Option("format") == "osis"
                        ? Reference.FromOsisIdentifier(text)
                        : Reference.FromUsfmIdentifier(text)).ToJson());

            case "normalize":
                return ReferenceInputNormalizer.Normalize(text);

            case "extract":
                {
                    var matches = new JsonArray();
                    foreach (PassageMatch match in new ReferenceExtractor().Extract(text))
                    {
                        matches.Add(new JsonObject
                        {
                            ["source"] = match.SourceText,
                            ["value"] = JsonNode.Parse(match.Passage.ToJson()),
                        });
                    }

                    return matches;
                }

            case "verse_label":
                {
                    VerseLabel label = VerseLabel.Parse(text);
                    Assert.Equal(label, VerseLabel.FromJson(label.ToJson()));
                    Assert.Equal(label, JsonSerializer.Deserialize<VerseLabel>(JsonSerializer.Serialize(label)));
                    int chapter = input.TryGetProperty("chapter", out JsonElement number) ? number.GetInt32() : 1;
                    return new JsonObject
                    {
                        ["value"] = JsonNode.Parse(label.ToJson()),
                        ["display"] = label.DisplayString,
                        ["reference"] = JsonNode.Parse(
                            label.ToReference(BibleBook.FromAbbreviation(Option("book") ?? "jo"), chapter).ToJson()),
                    };
                }

            default:
                throw new InvalidOperationException($"Unknown operation: {fixture.GetProperty("operation")}");
        }
    }

    private static Dictionary<string, JsonElement>? Load()
    {
        string? root = RepositoryRoot();
        if (root is null)
        {
            return null;
        }

        string directory = Path.Combine(root, "tests", "fixtures");
        if (!Directory.Exists(directory))
        {
            throw new InvalidOperationException("Shared fixtures missing from monorepo");
        }

        var result = new Dictionary<string, JsonElement>(StringComparer.Ordinal);
        foreach (string file in Directory.GetFiles(directory, "*.json").OrderBy(name => name, StringComparer.Ordinal))
        {
            using JsonDocument document = JsonDocument.Parse(File.ReadAllText(file));
            foreach (JsonElement fixture in document.RootElement.EnumerateArray())
            {
                result.Add(fixture.GetProperty("id").GetString()!, fixture.Clone());
            }
        }

        if (result.Count == 0)
        {
            throw new InvalidOperationException("Shared fixture collection is empty");
        }

        return result;
    }

    // The monorepo root is the nearest ancestor that holds spec/VERSION.
    private static string? RepositoryRoot()
    {
        for (DirectoryInfo? directory = new DirectoryInfo(AppContext.BaseDirectory);
            directory is not null;
            directory = directory.Parent)
        {
            if (File.Exists(Path.Combine(directory.FullName, "spec", "VERSION")))
            {
                return directory.FullName;
            }
        }

        return null;
    }
}
