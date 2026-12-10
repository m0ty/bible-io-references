package io.github.m0ty.bibleio.references

import io.github.m0ty.bibleio.references.generated.ArabicTerms
import io.github.m0ty.bibleio.references.generated.ChineseTerms
import io.github.m0ty.bibleio.references.generated.EnglishTerms
import io.github.m0ty.bibleio.references.generated.FrenchTerms
import io.github.m0ty.bibleio.references.generated.GermanTerms
import io.github.m0ty.bibleio.references.generated.HebrewTerms
import io.github.m0ty.bibleio.references.generated.HindiTerms
import io.github.m0ty.bibleio.references.generated.IndonesianTerms
import io.github.m0ty.bibleio.references.generated.KoreanTerms
import io.github.m0ty.bibleio.references.generated.PortugueseTerms
import io.github.m0ty.bibleio.references.generated.RussianTerms
import io.github.m0ty.bibleio.references.generated.SpanishTerms
import io.github.m0ty.bibleio.references.generated.TagalogTerms
import java.util.Collections
import java.util.EnumMap

/**
 * The bundled book names and abbreviations of every language pack.
 *
 * ```kotlin
 * BookTerms.names(BibleLanguage.SPANISH, BibleBook.JOHN)         // ["Juan"]
 * BookTerms.abbreviations(BibleLanguage.SPANISH, BibleBook.JOHN) // ["Jn", ...]
 * ```
 */
public object BookTerms {
    private val nameTables = EnumMap<BibleLanguage, Array<List<String>>>(BibleLanguage::class.java)
    private val abbreviationTables = EnumMap<BibleLanguage, Array<List<String>>>(BibleLanguage::class.java)
    private val englishAliasTable: Array<List<String>> = wrap(EnglishTerms.ALIASES)

    init {
        register(BibleLanguage.ARABIC, ArabicTerms.NAMES, ArabicTerms.ABBREVIATIONS)
        register(BibleLanguage.CHINESE, ChineseTerms.NAMES, ChineseTerms.ABBREVIATIONS)
        register(BibleLanguage.HEBREW, HebrewTerms.NAMES, HebrewTerms.ABBREVIATIONS)
        register(BibleLanguage.HINDI, HindiTerms.NAMES, HindiTerms.ABBREVIATIONS)
        register(BibleLanguage.INDONESIAN, IndonesianTerms.NAMES, IndonesianTerms.ABBREVIATIONS)
        register(BibleLanguage.KOREAN, KoreanTerms.NAMES, KoreanTerms.ABBREVIATIONS)
        register(BibleLanguage.TAGALOG, TagalogTerms.NAMES, TagalogTerms.ABBREVIATIONS)
        register(BibleLanguage.SPANISH, SpanishTerms.NAMES, SpanishTerms.ABBREVIATIONS)
        register(BibleLanguage.FRENCH, FrenchTerms.NAMES, FrenchTerms.ABBREVIATIONS)
        register(BibleLanguage.GERMAN, GermanTerms.NAMES, GermanTerms.ABBREVIATIONS)
        register(BibleLanguage.RUSSIAN, RussianTerms.NAMES, RussianTerms.ABBREVIATIONS)
        register(BibleLanguage.PORTUGUESE, PortugueseTerms.NAMES, PortugueseTerms.ABBREVIATIONS)
    }

    /**
     * Languages accepted by the reference parser, in declaration order:
     * [BibleLanguage.AUTO], English and every language with bundled book names.
     */
    @JvmStatic
    public val supportedParsingLanguages: List<BibleLanguage> =
        Collections.unmodifiableList(BibleLanguage.values().filter { it.isParsingSupported })

    /**
     * The order in which bundled languages are tried in auto mode, after
     * English and any preferred languages.
     */
    @JvmStatic
    public val autoLanguagePrecedence: List<BibleLanguage> =
        Collections.unmodifiableList(
            listOf(
                BibleLanguage.ARABIC,
                BibleLanguage.CHINESE,
                BibleLanguage.FRENCH,
                BibleLanguage.GERMAN,
                BibleLanguage.HEBREW,
                BibleLanguage.HINDI,
                BibleLanguage.INDONESIAN,
                BibleLanguage.KOREAN,
                BibleLanguage.PORTUGUESE,
                BibleLanguage.RUSSIAN,
                BibleLanguage.SPANISH,
                BibleLanguage.TAGALOG,
            ),
        )

    /**
     * The names of [book] in [language], preferred spelling first.
     *
     * Returns an empty list for [BibleLanguage.AUTO], for English (whose name
     * is [BibleBook.fullName]) and for languages without bundled data.
     */
    @JvmStatic
    public fun names(
        language: BibleLanguage,
        book: BibleBook,
    ): List<String> = nameTables[language]?.get(book.ordinal) ?: emptyList()

    /**
     * The abbreviations of [book] in [language], in registration order.
     *
     * Returns an empty list when [names] would return one.
     */
    @JvmStatic
    public fun abbreviations(
        language: BibleLanguage,
        book: BibleBook,
    ): List<String> = abbreviationTables[language]?.get(book.ordinal) ?: emptyList()

    /**
     * English names and abbreviations accepted in addition to the book's
     * full name and compact code. They are used for parsing only.
     */
    @JvmStatic
    public fun englishAliases(book: BibleBook): List<String> = englishAliasTable[book.ordinal]

    private fun register(
        language: BibleLanguage,
        names: Array<Array<String>>,
        abbreviations: Array<Array<String>>,
    ) {
        nameTables[language] = wrap(names)
        abbreviationTables[language] = wrap(abbreviations)
    }

    private fun wrap(table: Array<Array<String>>): Array<List<String>> {
        check(table.size == BibleBook.all.size) { "Generated book terms do not match the book inventory." }
        return Array(table.size) { index -> Collections.unmodifiableList(table[index].asList()) }
    }
}
