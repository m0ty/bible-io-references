package io.github.m0ty.bibleio.references

import java.util.Collections

/**
 * A language known to the package, or the [AUTO] detection mode.
 *
 * Not every language has parser data yet; see [isParsingSupported].
 *
 * @property displayName English name of the language, such as `French`.
 * @property code Two-letter ISO 639-1 code, or `auto`.
 * @property identifierPrefix Three-letter ISO 639 code, or `auto`.
 * @property isParsingSupported Whether the bundled parser has data for this
 * language: true for [AUTO], English and the 12 localized language packs.
 */
public enum class BibleLanguage(
    public val displayName: String,
    public val code: String,
    public val identifierPrefix: String,
    @get:JvmName("isParsingSupported")
    public val isParsingSupported: Boolean,
    vararg aliases: String,
) {
    /** Try every bundled language, preferring English on shared terms. */
    AUTO("Auto", "auto", "auto", true, "all", "global"),

    /** Arabic. */
    ARABIC("Arabic", "ar", "arb", true),

    /** Chinese. */
    CHINESE("Chinese", "zh", "zho", true),

    /** English. */
    ENGLISH("English", "en", "eng", true),

    /** Esperanto. No parser data is bundled. */
    ESPERANTO("Esperanto", "eo", "epo", false),

    /** Finnish. No parser data is bundled. */
    FINNISH("Finnish", "fi", "fin", false),

    /** French. */
    FRENCH("French", "fr", "fra", true),

    /** German. */
    GERMAN("German", "de", "deu", true),

    /** Greek. No parser data is bundled. */
    GREEK("Greek", "el", "ell", false),

    /** Hebrew. */
    HEBREW("Hebrew", "he", "heb", true),

    /** Hindi. */
    HINDI("Hindi", "hi", "hin", true),

    /** Indonesian. */
    INDONESIAN("Indonesian", "id", "ind", true),

    /** Korean. */
    KOREAN("Korean", "ko", "kor", true),

    /** Portuguese. */
    PORTUGUESE("Portuguese", "pt", "por", true),

    /** Romanian. No parser data is bundled. */
    ROMANIAN("Romanian", "ro", "ron", false),

    /** Russian. */
    RUSSIAN("Russian", "ru", "rus", true),

    /** Spanish. */
    SPANISH("Spanish", "es", "spa", true),

    /** Tagalog. */
    TAGALOG("Tagalog", "tl", "tgl", true, "fil"),

    /** Vietnamese. No parser data is bundled. */
    VIETNAMESE("Vietnamese", "vi", "vie", false),
    ;

    /** Extra lowercase names accepted by [parse]. */
    public val aliases: List<String> = Collections.unmodifiableList(aliases.toList())

    /** Every lowercase string that [parse] resolves to this language. */
    public val allAliases: List<String>
        get() {
            val result = ArrayList<String>(3 + aliases.size)
            result.add(Text.toLower(displayName))
            result.add(Text.toLower(code))
            result.add(Text.toLower(identifierPrefix))
            result.addAll(aliases)
            return Collections.unmodifiableList(result)
        }

    /** Returns the English name of the language. */
    override fun toString(): String = displayName

    /** Lookups by name, code and locale tag. */
    public companion object {
        // The first language in declaration order keeps a shared alias.
        private val byAlias: Map<String, BibleLanguage> =
            HashMap<String, BibleLanguage>().also { result ->
                for (language in values()) {
                    for (alias in language.allAliases) {
                        if (!result.containsKey(alias)) {
                            result[alias] = language
                        }
                    }
                }
            }

        /**
         * Resolves a language name, code, or locale tag such as `fr`,
         * `French`, `fra` or `pt-BR`, ignoring case and surrounding whitespace.
         *
         * @throws IllegalArgumentException when [value] is empty or unknown.
         */
        @JvmStatic
        public fun parse(value: String): BibleLanguage {
            require(!Text.isBlank(value)) { "Language must be a non-empty string." }
            return parseOrNull(value) ?: throw IllegalArgumentException("Unknown language: $value")
        }

        /** Resolves a language like [parse], returning `null` when [value] is empty or unknown. */
        @JvmStatic
        public fun parseOrNull(value: String?): BibleLanguage? {
            if (value == null) {
                return null
            }
            val normalized = Text.toLower(Text.trim(value))
            if (normalized.isEmpty()) {
                return null
            }
            byAlias[normalized]?.let { return it }
            val hyphen = normalized.indexOf('-')
            return if (hyphen >= 0) byAlias[normalized.substring(0, hyphen)] else null
        }
    }
}
