package io.github.m0ty.bibleio.references

import java.util.regex.Pattern

/** Lookup of book names and abbreviations as people type them. */
internal class BookIndex(
    aliases: Map<String, BibleBook>,
    aliasesByLanguage: Map<BibleLanguage, Map<String, BibleBook>>,
) {
    private val candidatesByKey = HashMap<String, MutableList<ReferenceBookCandidate>>()
    private var longestAlias = 0

    init {
        val books = BibleBook.all
        for (book in books) {
            register(book.fullName, book, BibleLanguage.ENGLISH, false)
            register(book.abbreviation, book, BibleLanguage.ENGLISH, false)
        }
        for (book in books) {
            for (alias in BookTerms.englishAliases(book)) {
                register(alias, book, BibleLanguage.ENGLISH, false)
            }
        }
        for (language in BibleLanguage.values()) {
            if (language == BibleLanguage.AUTO || language == BibleLanguage.ENGLISH) {
                continue
            }
            for (book in books) {
                for (alias in BookTerms.names(language, book)) {
                    register(alias, book, language, false)
                }
            }
            for (book in books) {
                for (alias in BookTerms.abbreviations(language, book)) {
                    register(alias, book, language, false)
                }
            }
        }
        for ((alias, book) in aliases) {
            register(alias, book, null, true)
        }
        for ((language, table) in aliasesByLanguage) {
            for ((alias, book) in table) {
                register(alias, book, language, true)
            }
        }
    }

    /**
     * A generous bound on the letters and digits a book token can contain.
     * Doubling covers characters that grow when lowercased, and the constant
     * covers spelled-out book numbers such as `fourth`.
     */
    val longestTokenLength: Int
        get() = longestAlias * 2 + 8

    /**
     * Returns the candidates for a book token that [explicitLanguage] allows
     * (every candidate when it is `null`).
     *
     * The spellings of the token are tried from the most to the least exact
     * (as typed, without periods, without spaces); the first one with an
     * accepted candidate wins, so a language's compact alias (`2Esd`) is
     * still found when another language spells the token exactly (`2 Esd`).
     */
    fun lookup(
        input: String,
        explicitLanguage: BibleLanguage?,
    ): ArrayList<ReferenceBookCandidate> {
        val normalized = normalizeAlias(input)
        if (normalized.isEmpty()) {
            return ArrayList()
        }
        val direct = lookupNormalized(normalized, explicitLanguage)
        if (direct.isNotEmpty()) {
            return direct
        }
        // `II Cor`, `2nd Cor`, and `Second Corinthians` all name `2 Cor`.
        val ordinal = leadingOrdinal.matcher(normalized)
        if (!ordinal.lookingAt()) {
            return ArrayList()
        }
        val number = leadingOrdinalNumbers.getValue(ordinal.group(1))
        return lookupNormalized("$number ${normalized.substring(ordinal.end())}", explicitLanguage)
    }

    private fun lookupNormalized(
        normalized: String,
        explicitLanguage: BibleLanguage?,
    ): ArrayList<ReferenceBookCandidate> {
        var accepted = accepted(candidatesByKey[normalized], explicitLanguage)
        if (accepted.isNotEmpty()) {
            return accepted
        }
        val withoutPeriods = Text.without(normalized, '.')
        accepted = accepted(candidatesByKey[withoutPeriods], explicitLanguage)
        if (accepted.isNotEmpty()) {
            return accepted
        }
        if (!endsWithSpacedNumber(withoutPeriods)) {
            return accepted(candidatesByKey[Text.without(withoutPeriods, ' ')], explicitLanguage)
        }
        return accepted
    }

    private fun accepted(
        candidates: List<ReferenceBookCandidate>?,
        explicitLanguage: BibleLanguage?,
    ): ArrayList<ReferenceBookCandidate> {
        val result = ArrayList<ReferenceBookCandidate>(candidates?.size ?: 0)
        if (candidates == null) {
            return result
        }
        for (candidate in candidates) {
            if (explicitLanguage == null ||
                candidate.language == explicitLanguage ||
                (candidate.isCustom && candidate.language == null)
            ) {
                result.add(candidate)
            }
        }
        return result
    }

    private fun register(
        alias: String,
        book: BibleBook,
        language: BibleLanguage?,
        isCustom: Boolean,
    ) {
        val normalized = normalizeAlias(alias)
        if (normalized.isEmpty()) {
            require(!isCustom) { "An alias must not be empty: \"$alias\"" }
            return
        }
        val candidate = ReferenceBookCandidate(book, alias, language, isCustom)
        val length = significantLength(normalized, 0, normalized.length)
        if (length > longestAlias) {
            longestAlias = length
        }
        val withoutPeriods = Text.without(normalized, '.')
        val compact = Text.without(withoutPeriods, ' ')
        add(normalized, candidate)
        if (withoutPeriods !== normalized) {
            add(withoutPeriods, candidate)
        }
        if (compact !== withoutPeriods) {
            add(compact, candidate)
        }
    }

    private fun add(
        key: String,
        candidate: ReferenceBookCandidate,
    ) {
        val candidates = candidatesByKey.getOrPut(key) { ArrayList(1) }
        for (existing in candidates) {
            if (existing.book == candidate.book &&
                existing.language == candidate.language &&
                existing.isCustom == candidate.isCustom
            ) {
                return
            }
        }
        candidates.add(candidate)
    }

    companion object {
        /** A spelled-out, ordinal, or Roman book number in front of a book name. */
        private val leadingOrdinal: Pattern =
            Pattern.compile("""(first|second|third|fourth|1st|2nd|3rd|4th|iii|ii|iv|i)\.? +(?=[^ ])""")

        private val leadingOrdinalNumbers: Map<String, Int> =
            hashMapOf(
                "first" to 1,
                "1st" to 1,
                "i" to 1,
                "second" to 2,
                "2nd" to 2,
                "ii" to 2,
                "third" to 3,
                "3rd" to 3,
                "iii" to 3,
                "fourth" to 4,
                "4th" to 4,
                "iv" to 4,
            )

        /** Counts the code units of [value] other than spaces and periods. */
        fun significantLength(
            value: String,
            start: Int,
            end: Int,
        ): Int {
            var count = 0
            for (index in start until end) {
                val unit = value[index]
                if (unit > ' ' && unit != '.') {
                    count++
                }
            }
            return count
        }

        private fun normalizeAlias(value: String): String =
            Text.toLower(Text.collapseWhitespace(Text.trim(ReferenceInputNormalizer.normalizeForParsing(value))))

        // A token ending in whitespace and a number, such as `Ps 2`, reads as a
        // book followed by a chapter. It therefore matches only aliases spelled
        // with that space (`Psalm 151`), never a compact alias such as `PS2`
        // whose number is part of the name.
        private fun endsWithSpacedNumber(value: String): Boolean {
            var index = value.length
            while (index > 0 && Text.isAsciiDigit(value[index - 1])) {
                index--
            }
            return index < value.length && index > 0 && Text.isSpace(value[index - 1])
        }
    }
}
