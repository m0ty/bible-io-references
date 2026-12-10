using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Diagnostics.CodeAnalysis;
using System.Text.Json.Serialization;

namespace BibleIO.References;

/// <summary>
/// A language known to the package, or the <see cref="Auto"/> detection mode.
/// </summary>
/// <remarks>
/// Not every language has parser data yet; see <see cref="IsParsingSupported"/>.
/// Each language is a single shared instance, so languages can be compared
/// with <c>==</c>.
/// </remarks>
[JsonConverter(typeof(BibleLanguageJsonConverter))]
public sealed class BibleLanguage
{
    private static readonly List<BibleLanguage> All = new List<BibleLanguage>();

    /// <summary>Try every bundled language, preferring English on shared terms.</summary>
    public static readonly BibleLanguage Auto = new BibleLanguage("Auto", "auto", "auto", true, "all", "global");

    /// <summary>Arabic.</summary>
    public static readonly BibleLanguage Arabic = new BibleLanguage("Arabic", "ar", "arb", true);

    /// <summary>Chinese.</summary>
    public static readonly BibleLanguage Chinese = new BibleLanguage("Chinese", "zh", "zho", true);

    /// <summary>English.</summary>
    public static readonly BibleLanguage English = new BibleLanguage("English", "en", "eng", true);

    /// <summary>Esperanto. No parser data is bundled.</summary>
    public static readonly BibleLanguage Esperanto = new BibleLanguage("Esperanto", "eo", "epo", false);

    /// <summary>Finnish. No parser data is bundled.</summary>
    public static readonly BibleLanguage Finnish = new BibleLanguage("Finnish", "fi", "fin", false);

    /// <summary>French.</summary>
    public static readonly BibleLanguage French = new BibleLanguage("French", "fr", "fra", true);

    /// <summary>German.</summary>
    public static readonly BibleLanguage German = new BibleLanguage("German", "de", "deu", true);

    /// <summary>Greek. No parser data is bundled.</summary>
    public static readonly BibleLanguage Greek = new BibleLanguage("Greek", "el", "ell", false);

    /// <summary>Hebrew.</summary>
    public static readonly BibleLanguage Hebrew = new BibleLanguage("Hebrew", "he", "heb", true);

    /// <summary>Hindi.</summary>
    public static readonly BibleLanguage Hindi = new BibleLanguage("Hindi", "hi", "hin", true);

    /// <summary>Indonesian.</summary>
    public static readonly BibleLanguage Indonesian = new BibleLanguage("Indonesian", "id", "ind", true);

    /// <summary>Korean.</summary>
    public static readonly BibleLanguage Korean = new BibleLanguage("Korean", "ko", "kor", true);

    /// <summary>Portuguese.</summary>
    public static readonly BibleLanguage Portuguese = new BibleLanguage("Portuguese", "pt", "por", true);

    /// <summary>Romanian. No parser data is bundled.</summary>
    public static readonly BibleLanguage Romanian = new BibleLanguage("Romanian", "ro", "ron", false);

    /// <summary>Russian.</summary>
    public static readonly BibleLanguage Russian = new BibleLanguage("Russian", "ru", "rus", true);

    /// <summary>Spanish.</summary>
    public static readonly BibleLanguage Spanish = new BibleLanguage("Spanish", "es", "spa", true);

    /// <summary>Tagalog.</summary>
    public static readonly BibleLanguage Tagalog = new BibleLanguage("Tagalog", "tl", "tgl", true, "fil");

    /// <summary>Vietnamese. No parser data is bundled.</summary>
    public static readonly BibleLanguage Vietnamese = new BibleLanguage("Vietnamese", "vi", "vie", false);

    private BibleLanguage(
        string displayName,
        string code,
        string identifierPrefix,
        bool isParsingSupported,
        params string[] aliases)
    {
        Index = All.Count;
        Name = displayName;
        DisplayName = displayName;
        Code = code;
        IdentifierPrefix = identifierPrefix;
        IsParsingSupported = isParsingSupported;
        Aliases = new ReadOnlyCollection<string>(aliases);
        All.Add(this);
    }

    /// <summary>Every language in declaration order, starting with <see cref="Auto"/>.</summary>
    public static IReadOnlyList<BibleLanguage> Values => Lookup.Values;

    /// <summary>Position in declaration order, starting at 0.</summary>
    public int Index { get; }

    /// <summary>The member name, such as <c>Spanish</c>.</summary>
    public string Name { get; }

    /// <summary>English name of the language, such as <c>French</c>.</summary>
    public string DisplayName { get; }

    /// <summary>Two-letter ISO 639-1 code, or <c>auto</c>.</summary>
    public string Code { get; }

    /// <summary>Three-letter ISO 639 code, or <c>auto</c>.</summary>
    public string IdentifierPrefix { get; }

    /// <summary>Extra lowercase names accepted by <see cref="Parse"/>.</summary>
    public IReadOnlyList<string> Aliases { get; }

    /// <summary>
    /// Whether the bundled parser has data for this language: true for
    /// <see cref="Auto"/>, English and the 12 localized language packs.
    /// </summary>
    public bool IsParsingSupported { get; }

    /// <summary>Every lowercase string that <see cref="Parse"/> resolves to this language.</summary>
    public IReadOnlyList<string> AllAliases
    {
        get
        {
            var result = new List<string>(4 + Aliases.Count)
            {
                Text.ToLower(Name),
                Text.ToLower(DisplayName),
                Text.ToLower(Code),
                Text.ToLower(IdentifierPrefix),
            };
            result.AddRange(Aliases);
            return result;
        }
    }

    /// <summary>
    /// Resolves a language name, code, or locale tag such as <c>fr</c>,
    /// <c>French</c>, <c>fra</c> or <c>pt-BR</c>, ignoring case and
    /// surrounding whitespace.
    /// </summary>
    /// <exception cref="ArgumentException"><paramref name="value"/> is empty or unknown.</exception>
    public static BibleLanguage Parse(string value)
    {
        if (value is null)
        {
            throw new ArgumentNullException(nameof(value));
        }

        if (Text.IsBlank(value))
        {
            throw new ArgumentException("Language must be a non-empty string.", nameof(value));
        }

        if (!TryParse(value, out BibleLanguage? language))
        {
            throw new ArgumentException($"Unknown language: {value}", nameof(value));
        }

        return language;
    }

    /// <summary>
    /// Resolves a language like <see cref="Parse"/>, returning
    /// <see langword="false"/> when <paramref name="value"/> is empty or unknown.
    /// </summary>
    public static bool TryParse(string? value, [NotNullWhen(true)] out BibleLanguage? language)
    {
        language = null;
        if (value is null)
        {
            return false;
        }

        string normalized = Text.ToLower(Text.Trim(value));
        if (normalized.Length == 0)
        {
            return false;
        }

        if (Lookup.ByAlias.TryGetValue(normalized, out language))
        {
            return true;
        }

        int hyphen = normalized.IndexOf('-');
        return hyphen >= 0 && Lookup.ByAlias.TryGetValue(normalized.Substring(0, hyphen), out language);
    }

    /// <summary>Returns the English name of the language.</summary>
    public override string ToString() => DisplayName;

    // A nested class, so that the tables are built after every language exists.
    private static class Lookup
    {
        internal static readonly IReadOnlyList<BibleLanguage> Values =
            new ReadOnlyCollection<BibleLanguage>(All.ToArray());

        internal static readonly Dictionary<string, BibleLanguage> ByAlias = BuildAliases();

        // The first language in declaration order keeps a shared alias.
        private static Dictionary<string, BibleLanguage> BuildAliases()
        {
            var result = new Dictionary<string, BibleLanguage>(StringComparer.Ordinal);
            foreach (BibleLanguage language in Values)
            {
                foreach (string alias in language.AllAliases)
                {
                    if (!result.ContainsKey(alias))
                    {
                        result[alias] = language;
                    }
                }
            }

            return result;
        }
    }
}
