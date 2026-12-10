package io.github.m0ty.bibleio.references

import java.util.Collections

/**
 * One of the 83 supported Bible books.
 *
 * The inventory covers the Protestant canon, the Catholic deuterocanonical
 * books and additional Eastern Orthodox books. It is not a claim that every
 * edition includes every book. Books are declared in canonical order, so
 * [ordinal] and [compareTo] follow it.
 *
 * ```kotlin
 * BibleBook.JOHN.fullName               // "John"
 * BibleBook.JOHN.abbreviation           // "jo"
 * BibleBook.fromAbbreviation("mt")      // BibleBook.MATTHEW
 * ```
 *
 * @property abbreviation The compact code, such as `gn`, `mt` or `jo`.
 * @property fullName The English name, such as `Genesis` or `1 Samuel`.
 * @property osisIdentifier The case-sensitive OSIS book identifier, such as `John` or `1Cor`.
 * @property usfmIdentifier The case-sensitive USFM book identifier, such as `JHN` or `1CO`.
 */
public enum class BibleBook(
    public val abbreviation: String,
    public val fullName: String,
    public val osisIdentifier: String,
    public val usfmIdentifier: String,
) {
    // --- Generated from data/ by tools/generate_data.py; do not edit. ---

    /** Genesis, compact code `gn`. */
    GENESIS("gn", "Genesis", "Gen", "GEN"),

    /** Exodus, compact code `ex`. */
    EXODUS("ex", "Exodus", "Exod", "EXO"),

    /** Leviticus, compact code `lv`. */
    LEVITICUS("lv", "Leviticus", "Lev", "LEV"),

    /** Numbers, compact code `nm`. */
    NUMBERS("nm", "Numbers", "Num", "NUM"),

    /** Deuteronomy, compact code `dt`. */
    DEUTERONOMY("dt", "Deuteronomy", "Deut", "DEU"),

    /** Joshua, compact code `js`. */
    JOSHUA("js", "Joshua", "Josh", "JOS"),

    /** Judges, compact code `jud`. */
    JUDGES("jud", "Judges", "Judg", "JDG"),

    /** Ruth, compact code `rt`. */
    RUTH("rt", "Ruth", "Ruth", "RUT"),

    /** 1 Samuel, compact code `1sm`. */
    FIRST_SAMUEL("1sm", "1 Samuel", "1Sam", "1SA"),

    /** 2 Samuel, compact code `2sm`. */
    SECOND_SAMUEL("2sm", "2 Samuel", "2Sam", "2SA"),

    /** 1 Kings, compact code `1kgs`. */
    FIRST_KINGS("1kgs", "1 Kings", "1Kgs", "1KI"),

    /** 2 Kings, compact code `2kgs`. */
    SECOND_KINGS("2kgs", "2 Kings", "2Kgs", "2KI"),

    /** 1 Chronicles, compact code `1ch`. */
    FIRST_CHRONICLES("1ch", "1 Chronicles", "1Chr", "1CH"),

    /** 2 Chronicles, compact code `2ch`. */
    SECOND_CHRONICLES("2ch", "2 Chronicles", "2Chr", "2CH"),

    /** Ezra, compact code `ezr`. */
    EZRA("ezr", "Ezra", "Ezra", "EZR"),

    /** Nehemiah, compact code `ne`. */
    NEHEMIAH("ne", "Nehemiah", "Neh", "NEH"),

    /** Esther, compact code `et`. */
    ESTHER("et", "Esther", "Esth", "EST"),

    /** Job, compact code `job`. */
    JOB("job", "Job", "Job", "JOB"),

    /** Psalms, compact code `ps`. */
    PSALMS("ps", "Psalms", "Ps", "PSA"),

    /** Proverbs, compact code `prv`. */
    PROVERBS("prv", "Proverbs", "Prov", "PRO"),

    /** Ecclesiastes, compact code `ec`. */
    ECCLESIASTES("ec", "Ecclesiastes", "Eccl", "ECC"),

    /** Song of Solomon, compact code `so`. */
    SONG_OF_SOLOMON("so", "Song of Solomon", "Song", "SNG"),

    /** Isaiah, compact code `is`. */
    ISAIAH("is", "Isaiah", "Isa", "ISA"),

    /** Jeremiah, compact code `jr`. */
    JEREMIAH("jr", "Jeremiah", "Jer", "JER"),

    /** Lamentations, compact code `lm`. */
    LAMENTATIONS("lm", "Lamentations", "Lam", "LAM"),

    /** Ezekiel, compact code `ez`. */
    EZEKIEL("ez", "Ezekiel", "Ezek", "EZK"),

    /** Daniel, compact code `dn`. */
    DANIEL("dn", "Daniel", "Dan", "DAN"),

    /** Hosea, compact code `ho`. */
    HOSEA("ho", "Hosea", "Hos", "HOS"),

    /** Joel, compact code `jl`. */
    JOEL("jl", "Joel", "Joel", "JOL"),

    /** Amos, compact code `am`. */
    AMOS("am", "Amos", "Amos", "AMO"),

    /** Obadiah, compact code `ob`. */
    OBADIAH("ob", "Obadiah", "Obad", "OBA"),

    /** Jonah, compact code `jon`. */
    JONAH("jon", "Jonah", "Jonah", "JON"),

    /** Micah, compact code `mi`. */
    MICAH("mi", "Micah", "Mic", "MIC"),

    /** Nahum, compact code `na`. */
    NAHUM("na", "Nahum", "Nah", "NAM"),

    /** Habakkuk, compact code `hk`. */
    HABAKKUK("hk", "Habakkuk", "Hab", "HAB"),

    /** Zephaniah, compact code `zp`. */
    ZEPHANIAH("zp", "Zephaniah", "Zeph", "ZEP"),

    /** Haggai, compact code `hg`. */
    HAGGAI("hg", "Haggai", "Hag", "HAG"),

    /** Zechariah, compact code `zc`. */
    ZECHARIAH("zc", "Zechariah", "Zech", "ZEC"),

    /** Malachi, compact code `ml`. */
    MALACHI("ml", "Malachi", "Mal", "MAL"),

    /** Matthew, compact code `mt`. */
    MATTHEW("mt", "Matthew", "Matt", "MAT"),

    /** Mark, compact code `mk`. */
    MARK("mk", "Mark", "Mark", "MRK"),

    /** Luke, compact code `lk`. */
    LUKE("lk", "Luke", "Luke", "LUK"),

    /** John, compact code `jo`. */
    JOHN("jo", "John", "John", "JHN"),

    /** Acts, compact code `act`. */
    ACTS("act", "Acts", "Acts", "ACT"),

    /** Romans, compact code `rm`. */
    ROMANS("rm", "Romans", "Rom", "ROM"),

    /** 1 Corinthians, compact code `1co`. */
    FIRST_CORINTHIANS("1co", "1 Corinthians", "1Cor", "1CO"),

    /** 2 Corinthians, compact code `2co`. */
    SECOND_CORINTHIANS("2co", "2 Corinthians", "2Cor", "2CO"),

    /** Galatians, compact code `gl`. */
    GALATIANS("gl", "Galatians", "Gal", "GAL"),

    /** Ephesians, compact code `eph`. */
    EPHESIANS("eph", "Ephesians", "Eph", "EPH"),

    /** Philippians, compact code `ph`. */
    PHILIPPIANS("ph", "Philippians", "Phil", "PHP"),

    /** Colossians, compact code `cl`. */
    COLOSSIANS("cl", "Colossians", "Col", "COL"),

    /** 1 Thessalonians, compact code `1ts`. */
    FIRST_THESSALONIANS("1ts", "1 Thessalonians", "1Thess", "1TH"),

    /** 2 Thessalonians, compact code `2ts`. */
    SECOND_THESSALONIANS("2ts", "2 Thessalonians", "2Thess", "2TH"),

    /** 1 Timothy, compact code `1tm`. */
    FIRST_TIMOTHY("1tm", "1 Timothy", "1Tim", "1TI"),

    /** 2 Timothy, compact code `2tm`. */
    SECOND_TIMOTHY("2tm", "2 Timothy", "2Tim", "2TI"),

    /** Titus, compact code `tt`. */
    TITUS("tt", "Titus", "Titus", "TIT"),

    /** Philemon, compact code `phm`. */
    PHILEMON("phm", "Philemon", "Phlm", "PHM"),

    /** Hebrews, compact code `hb`. */
    HEBREWS("hb", "Hebrews", "Heb", "HEB"),

    /** James, compact code `jm`. */
    JAMES("jm", "James", "Jas", "JAS"),

    /** 1 Peter, compact code `1pe`. */
    FIRST_PETER("1pe", "1 Peter", "1Pet", "1PE"),

    /** 2 Peter, compact code `2pe`. */
    SECOND_PETER("2pe", "2 Peter", "2Pet", "2PE"),

    /** 1 John, compact code `1jo`. */
    FIRST_JOHN("1jo", "1 John", "1John", "1JN"),

    /** 2 John, compact code `2jo`. */
    SECOND_JOHN("2jo", "2 John", "2John", "2JN"),

    /** 3 John, compact code `3jo`. */
    THIRD_JOHN("3jo", "3 John", "3John", "3JN"),

    /** Jude, compact code `jd`. */
    JUDE("jd", "Jude", "Jude", "JUD"),

    /** Revelation, compact code `re`. */
    REVELATION("re", "Revelation", "Rev", "REV"),

    /** Tobit, compact code `tb`. */
    TOBIT("tb", "Tobit", "Tob", "TOB"),

    /** Judith, compact code `jdt`. */
    JUDITH("jdt", "Judith", "Jdt", "JDT"),

    /** Wisdom, compact code `ws`. */
    WISDOM("ws", "Wisdom", "Wis", "WIS"),

    /** Sirach, compact code `sir`. */
    SIRACH("sir", "Sirach", "Sir", "SIR"),

    /** Baruch, compact code `bar`. */
    BARUCH("bar", "Baruch", "Bar", "BAR"),

    /** 1 Maccabees, compact code `1mc`. */
    FIRST_MACCABEES("1mc", "1 Maccabees", "1Macc", "1MA"),

    /** 2 Maccabees, compact code `2mc`. */
    SECOND_MACCABEES("2mc", "2 Maccabees", "2Macc", "2MA"),

    /** Esther (Greek), compact code `etg`. */
    ESTHER_ADDITIONS("etg", "Esther (Greek)", "AddEsth", "ADE"),

    /** Daniel (Song of Three), compact code `dn3`. */
    DANIEL_SONG_OF_THREE("dn3", "Daniel (Song of Three)", "PrAzar", "S3Y"),

    /** Daniel (Susanna), compact code `dns`. */
    DANIEL_SUSANNA("dns", "Daniel (Susanna)", "Sus", "SUS"),

    /** Daniel (Bel and the Dragon), compact code `dnb`. */
    DANIEL_BEL_AND_THE_DRAGON("dnb", "Daniel (Bel and the Dragon)", "Bel", "BEL"),

    /** 1 Esdras, compact code `1es`. */
    FIRST_ESDRAS("1es", "1 Esdras", "1Esd", "1ES"),

    /** 2 Esdras, compact code `2es`. */
    SECOND_ESDRAS("2es", "2 Esdras", "2Esd", "2ES"),

    /** Prayer of Manasseh, compact code `pmn`. */
    PRAYER_OF_MANASSEH("pmn", "Prayer of Manasseh", "PrMan", "MAN"),

    /** Psalm 151, compact code `ps151`. */
    PSALM_151("ps151", "Psalm 151", "AddPs", "PS2"),

    /** 3 Maccabees, compact code `3mc`. */
    THIRD_MACCABEES("3mc", "3 Maccabees", "3Macc", "3MA"),

    /** 4 Maccabees, compact code `4mc`. */
    FOURTH_MACCABEES("4mc", "4 Maccabees", "4Macc", "4MA"),

    // --- End of generated books. ---
    ;

    /** Returns the English name, such as `John`. */
    override fun toString(): String = fullName

    /** Lookups by code and identifier. */
    public companion object {
        private val byAbbreviation: Map<String, BibleBook>
        private val byOsis: Map<String, BibleBook>
        private val byUsfm: Map<String, BibleBook>
        private val byStoredName: Map<String, BibleBook>

        /**
         * Compact codes written by earlier versions that now read differently.
         *
         * Jonah's code was `jn` before it became `jon`. As a stored code, such
         * as a JSON `book` value or a [fromAbbreviation] argument, `jn` still
         * means Jonah so that existing data keeps loading. Typed text is
         * different: the reference parsers read `Jn 3:16` as John.
         */
        @JvmStatic
        public val legacyAbbreviations: Map<String, BibleBook> = Collections.singletonMap("jn", JONAH)

        init {
            val books = values()
            val abbreviations = HashMap<String, BibleBook>()
            val osis = HashMap<String, BibleBook>()
            val usfm = HashMap<String, BibleBook>()
            val stored = HashMap<String, BibleBook>()
            for (book in books) {
                abbreviations[book.abbreviation] = book
                osis[book.osisIdentifier] = book
                usfm[book.usfmIdentifier] = book
            }
            // The first book in canonical order keeps a shared spelling.
            for (book in books) {
                // `FIRST_SAMUEL` is stored as `firstsamuel`, the spelling the
                // other BibleIO References packages produce for the member name.
                val member = Text.without(book.name, '_')
                for (name in arrayOf(book.abbreviation, member, book.name, book.fullName)) {
                    val key = Text.toLower(name)
                    if (!stored.containsKey(key)) {
                        stored[key] = book
                    }
                }
            }
            // Data stored by earlier versions keeps its meaning.
            for ((code, book) in legacyAbbreviations) {
                abbreviations[code] = book
                if (!stored.containsKey(code)) {
                    stored[code] = book
                }
            }
            byAbbreviation = abbreviations
            byOsis = osis
            byUsfm = usfm
            byStoredName = stored
        }

        /**
         * Returns the book for a compact code, ignoring case.
         *
         * Only compact codes are accepted: `gn`, `mt`, `jo`, `jon` (Jonah; the
         * earlier code `jn` is still accepted). Use [ReferenceParser.parseBookOrNull]
         * for names and abbreviations as people type them.
         *
         * @throws IllegalArgumentException when the code is not recognized.
         */
        @JvmStatic
        public fun fromAbbreviation(abbreviation: String): BibleBook =
            fromAbbreviationOrNull(abbreviation)
                ?: throw IllegalArgumentException("Unknown Bible book abbreviation: $abbreviation")

        /** Looks up a compact code like [fromAbbreviation], returning `null` for an unknown code. */
        @JvmStatic
        public fun fromAbbreviationOrNull(abbreviation: String?): BibleBook? =
            if (abbreviation == null) null else byAbbreviation[Text.toLower(abbreviation)]

        /**
         * Resolves an exact, case-sensitive OSIS book identifier such as `1Cor`.
         *
         * @throws IllegalArgumentException when the identifier is not a canonical OSIS book.
         */
        @JvmStatic
        public fun fromOsisIdentifier(identifier: String): BibleBook =
            fromOsisIdentifierOrNull(identifier)
                ?: throw IllegalArgumentException("Unknown or non-canonical OSIS book identifier: $identifier")

        /** Resolves an exact OSIS book identifier, returning `null` when it is unknown. */
        @JvmStatic
        public fun fromOsisIdentifierOrNull(identifier: String?): BibleBook? = if (identifier == null) null else byOsis[identifier]

        /**
         * Resolves an exact, case-sensitive USFM book identifier such as `1CO`.
         *
         * @throws IllegalArgumentException when the identifier is not a canonical USFM book.
         */
        @JvmStatic
        public fun fromUsfmIdentifier(identifier: String): BibleBook =
            fromUsfmIdentifierOrNull(identifier)
                ?: throw IllegalArgumentException("Unknown or non-canonical USFM book identifier: $identifier")

        /** Resolves an exact USFM book identifier, returning `null` when it is unknown. */
        @JvmStatic
        public fun fromUsfmIdentifierOrNull(identifier: String?): BibleBook? = if (identifier == null) null else byUsfm[identifier]

        /** Reads a stored `book` value: a compact code, member name or English name, ignoring case. */
        internal fun fromStoredName(value: String): BibleBook? = byStoredName[Text.toLower(Text.trim(value))]

        /** Every book in canonical order; the array must not be modified. */
        internal val all: Array<BibleBook> = values()
    }
}
