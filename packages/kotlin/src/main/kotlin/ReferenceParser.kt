package io.github.m0ty.bibleio.references

import java.util.Collections
import java.util.regex.Matcher
import java.util.regex.Pattern

/**
 * A configurable, reusable Bible-reference parser.
 *
 * Custom aliases are language-neutral and intentionally outrank bundled
 * aliases. Aliases by language add localized aliases that are considered
 * only in auto mode or when that language is explicitly selected.
 *
 * A parser is immutable after construction and safe to share between threads.
 *
 * ```kotlin
 * val parser = ReferenceParser(aliases = mapOf("favorite" to BibleBook.JOHN))
 * parser.parse("favorite 3:16").displayString // "John 3:16"
 * ```
 *
 * From Java, use [builder]:
 *
 * ```java
 * ReferenceParser parser = ReferenceParser.builder()
 *     .alias("favorite", BibleBook.JOHN)
 *     .preferLanguage(BibleLanguage.PORTUGUESE)
 *     .build();
 * ```
 *
 * @param aliases Language-neutral aliases. They outrank the bundled aliases.
 * @param aliasesByLanguage Aliases scoped to one language. They are considered
 * only in auto mode or when that language is selected.
 * @param preferredLanguages Languages tried first in auto mode.
 * @param ambiguityPolicy What happens when an alias names several books.
 * @throws IllegalArgumentException when [BibleLanguage.AUTO] is used as an
 * alias language or a preferred language, or an alias is empty.
 */
public class ReferenceParser
    @JvmOverloads
    constructor(
        aliases: Map<String, BibleBook> = emptyMap(),
        aliasesByLanguage: Map<BibleLanguage, Map<String, BibleBook>> = emptyMap(),
        preferredLanguages: List<BibleLanguage> = emptyList(),
        /** The configured collision policy. */
        public val ambiguityPolicy: ReferenceAmbiguityPolicy = ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY,
    ) {
        /** Language-neutral aliases that override bundled aliases. */
        public val aliases: Map<String, BibleBook> = Collections.unmodifiableMap(LinkedHashMap(aliases))

        /** Caller-provided aliases scoped to a concrete language. */
        public val aliasesByLanguage: Map<BibleLanguage, Map<String, BibleBook>>

        /** Languages moved ahead of the default auto-detection order. */
        public val preferredLanguages: List<BibleLanguage>

        // The rank of every language by its ordinal; see [rank].
        private val languageRanks: IntArray
        private val bookIndex: BookIndex

        init {
            val localized = LinkedHashMap<BibleLanguage, Map<String, BibleBook>>()
            for ((language, table) in aliasesByLanguage) {
                require(language != BibleLanguage.AUTO) { "aliasesByLanguage: AUTO is not a concrete language." }
                localized[language] = Collections.unmodifiableMap(LinkedHashMap(table))
            }
            this.aliasesByLanguage = Collections.unmodifiableMap(localized)

            val preferred = ArrayList<BibleLanguage>()
            for (language in preferredLanguages) {
                require(language != BibleLanguage.AUTO) { "preferredLanguages: AUTO is not a concrete language." }
                if (!preferred.contains(language)) {
                    preferred.add(language)
                }
            }
            this.preferredLanguages = Collections.unmodifiableList(preferred)

            val priority = ArrayList<BibleLanguage>(preferred)
            for (language in listOf(BibleLanguage.ENGLISH) + BookTerms.autoLanguagePrecedence +
                BookTerms.supportedParsingLanguages) {
                if (language != BibleLanguage.AUTO && !priority.contains(language)) {
                    priority.add(language)
                }
            }
            languageRanks = IntArray(BibleLanguage.values().size) { priority.size }
            for (index in priority.indices) {
                languageRanks[priority[index].ordinal] = index
            }
            bookIndex = BookIndex(this.aliases, this.aliasesByLanguage)
        }

        internal val longestTokenLength: Int
            get() = bookIndex.longestTokenLength

        /**
         * Parses a verse or range.
         *
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmOverloads
        public fun parse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Reference = referenceCore(text, language).getOrThrow()

        /** Parses a verse or range, returning `null` on failure. */
        @JvmOverloads
        public fun parseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): Reference? = if (text == null) null else referenceCore(text, language).value

        /** Parses a verse or range without throwing. */
        @JvmOverloads
        public fun parseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<Reference> = referenceCore(text, language)

        /**
         * Parses a single verse.
         *
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmOverloads
        public fun parseVerse(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRef = verseCore(text, language, null).getOrThrow()

        /** Parses a single verse, returning `null` on failure. */
        @JvmOverloads
        public fun parseVerseOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRef? = if (text == null) null else verseCore(text, language, null).value

        /** Parses a single verse without throwing. */
        @JvmOverloads
        public fun parseVerseDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<VerseRef> = verseCore(text, language, null)

        /**
         * Parses a verse range.
         *
         * @throws ReferenceParseException when parsing fails.
         */
        @JvmOverloads
        public fun parseRange(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRangeRef = rangeCore(text, language, null, null).getOrThrow()

        /** Parses a verse range, returning `null` on failure. */
        @JvmOverloads
        public fun parseRangeOrNull(
            text: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): VerseRangeRef? = if (text == null) null else rangeCore(text, language, null, null).value

        /** Parses a verse range without throwing. */
        @JvmOverloads
        public fun parseRangeDetailed(
            text: String,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): ParseResult<VerseRangeRef> = rangeCore(text, language, null, null)

        /**
         * Resolves a book name or abbreviation on its own, such as `1 Cor`.
         *
         * Returns `null` when [name] matches no book for the language, is
         * ambiguous under [ReferenceAmbiguityPolicy.REJECT], or the language
         * is unsupported.
         */
        @JvmOverloads
        public fun parseBookOrNull(
            name: String?,
            language: BibleLanguage = BibleLanguage.AUTO,
        ): BibleBook? {
            if (name == null || validateLanguage(language) != null) {
                return null
            }
            return resolveBookToken(name, language, ErrorSink())?.selected?.book
        }

        internal fun validateLanguage(language: BibleLanguage): ParseError? {
            if (language == BibleLanguage.AUTO ||
                language.isParsingSupported ||
                aliasesByLanguage.containsKey(language)
            ) {
                return null
            }
            return ParseError(
                ReferenceParseErrorCode.UNSUPPORTED_LANGUAGE,
                "unsupported language code: ${language.code}",
            )
        }

        internal fun referenceCore(
            text: String,
            language: BibleLanguage,
        ): ParseResult<Reference> {
            val normalized = ReferenceInputNormalizer.normalizeForParsing(text)
            ParseSupport.emptyError(normalized)?.let { return ParseResult(it) }
            // Hand the normalized text and range match on, so neither is redone.
            val rangeMatch = flexibleRangePattern.matcher(normalized)
            return if (rangeMatch.matches()) {
                rangeCore(text, language, normalized, rangeMatch)
            } else {
                verseCore(text, language, normalized)
            }
        }

        /** Returns the match for a book token, or `null` with the failure in [sink]. */
        internal fun resolveBookToken(
            input: String,
            language: BibleLanguage,
            sink: ErrorSink,
        ): ReferenceBookTokenMatch? {
            val explicitLanguage = if (language == BibleLanguage.AUTO) null else language
            val filtered = bookIndex.lookup(input, explicitLanguage)
            if (filtered.isEmpty()) {
                val scope = if (explicitLanguage == null) "known books" else "language ${explicitLanguage.code}"
                sink.fail(ReferenceParseErrorCode.UNKNOWN_BOOK, "book token \"$input\" did not match $scope")
                return null
            }
            if (filtered.size > 1) {
                sortByPriority(filtered)
                if (ambiguityPolicy == ReferenceAmbiguityPolicy.REJECT) {
                    var pool: List<ReferenceBookCandidate> = filtered.filter { it.isCustom }
                    if (pool.isEmpty()) {
                        pool = filtered
                    }
                    if (pool.any { it.book != pool[0].book }) {
                        val descriptions = ArrayList<String>()
                        for (candidate in pool) {
                            val description = "${candidate.book.fullName} (${candidate.language?.code ?: "custom"})"
                            if (!descriptions.contains(description)) {
                                descriptions.add(description)
                            }
                        }
                        sink.fail(
                            ReferenceParseErrorCode.AMBIGUOUS_BOOK,
                            "book token \"$input\" is ambiguous: ${descriptions.joinToString(", ")}",
                        )
                        return null
                    }
                }
            }
            val selected = filtered[0]
            val alternatives = ArrayList<ReferenceBookCandidate>(filtered.size - 1)
            for (candidate in filtered) {
                if (candidate != selected) {
                    alternatives.add(candidate)
                }
            }
            return ReferenceBookTokenMatch(Text.collapseWhitespace(Text.trim(input)), selected, alternatives)
        }

        private fun rank(candidate: ReferenceBookCandidate): Int {
            val language = candidate.language ?: return -1
            return languageRanks[language.ordinal]
        }

        private fun comparePriority(
            left: ReferenceBookCandidate,
            right: ReferenceBookCandidate,
        ): Int {
            val custom = (if (left.isCustom) 0 else 1) - (if (right.isCustom) 0 else 1)
            if (custom != 0) {
                return custom
            }
            val rank = rank(left) - rank(right)
            return if (rank != 0) rank else left.book.ordinal - right.book.ordinal
        }

        // An insertion sort: stable, and the lists are short.
        private fun sortByPriority(candidates: MutableList<ReferenceBookCandidate>) {
            for (index in 1 until candidates.size) {
                val current = candidates[index]
                var position = index - 1
                while (position >= 0 && comparePriority(candidates[position], current) > 0) {
                    candidates[position + 1] = candidates[position]
                    position--
                }
                candidates[position + 1] = current
            }
        }

        private fun verseCore(
            text: String,
            language: BibleLanguage,
            normalizedText: String?,
        ): ParseResult<VerseRef> {
            val normalized = normalizedText ?: ReferenceInputNormalizer.normalizeForParsing(text)
            (ParseSupport.emptyError(normalized) ?: validateLanguage(language))?.let { return ParseResult(it) }
            if (flexibleRangePattern.matcher(normalized).matches()) {
                return ParseResult(
                    ParseError(
                        ReferenceParseErrorCode.PATTERN_MISMATCH,
                        "expected a single verse, found range syntax",
                    ),
                )
            }
            val match = versePattern.matcher(normalized)
            if (!match.matches()) {
                return ParseResult(
                    ParseError(
                        ReferenceParseErrorCode.PATTERN_MISMATCH,
                        "reference \"$text\" does not match expected format",
                    ),
                )
            }
            val sink = ErrorSink()
            val chapter = ParseSupport.number(match.group(2), "chapter", Reference.MAX_CHAPTER_NUMBER, sink)
            if (chapter == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val verse = ParseSupport.verseToken(match.group(3), "verse", sink)
            if (verse == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val bookMatch = resolveBookToken(match.group(1), language, sink) ?: return ParseResult(sink.error!!)
            val value =
                VerseRef(bookMatch.selected.book, chapter, ParseSupport.verseOf(verse), ParseSupport.letterOf(verse))
            return ParseResult(value, metadataFor(normalized, listOf(bookMatch)))
        }

        private fun rangeCore(
            text: String,
            language: BibleLanguage,
            normalizedText: String?,
            normalizedMatch: Matcher?,
        ): ParseResult<VerseRangeRef> {
            val normalized = normalizedText ?: ReferenceInputNormalizer.normalizeForParsing(text)
            (ParseSupport.emptyError(normalized) ?: validateLanguage(language))?.let { return ParseResult(it) }
            val match = normalizedMatch ?: flexibleRangePattern.matcher(normalized)
            if (normalizedMatch == null && !match.matches()) {
                return ParseResult(
                    ParseError(
                        ReferenceParseErrorCode.PATTERN_MISMATCH,
                        "reference \"$text\" does not match expected range format",
                    ),
                )
            }
            val sink = ErrorSink()
            val startChapter = ParseSupport.number(match.group(2), "start chapter", Reference.MAX_CHAPTER_NUMBER, sink)
            if (startChapter == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val startVerse = ParseSupport.verseToken(match.group(3), "start verse", sink)
            if (startVerse == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val startMatch = resolveBookToken(match.group(1), language, sink) ?: return ParseResult(sink.error!!)
            val startBook = startMatch.selected.book
            val matches = ArrayList<ReferenceBookTokenMatch>(2)
            matches.add(startMatch)

            val endExpression = Text.trim(match.group(4))
            var endBook = startBook
            var endChapter = startChapter
            val endVerseToken: String
            var end = sameChapterRangeEnd.matcher(endExpression)
            if (end.matches()) {
                endVerseToken = end.group(1)
            } else {
                end = crossChapterRangeEnd.matcher(endExpression)
                if (end.matches()) {
                    endChapter = ParseSupport.number(end.group(1), "end chapter", Reference.MAX_CHAPTER_NUMBER, sink)
                    if (endChapter == ParseSupport.FAILED) {
                        return ParseResult(sink.error!!)
                    }
                    endVerseToken = end.group(2)
                } else {
                    end = crossBookRangeEnd.matcher(endExpression)
                    if (!end.matches()) {
                        return ParseResult(
                            ParseError(
                                ReferenceParseErrorCode.PATTERN_MISMATCH,
                                "range end \"$endExpression\" does not match expected format",
                            ),
                        )
                    }
                    val endMatch = resolveBookToken(end.group(1), language, sink) ?: return ParseResult(sink.error!!)
                    endBook = endMatch.selected.book
                    matches.add(endMatch)
                    endChapter = ParseSupport.number(end.group(2), "end chapter", Reference.MAX_CHAPTER_NUMBER, sink)
                    if (endChapter == ParseSupport.FAILED) {
                        return ParseResult(sink.error!!)
                    }
                    endVerseToken = end.group(3)
                }
            }
            val endVerse = ParseSupport.verseToken(endVerseToken, "end verse", sink)
            if (endVerse == ParseSupport.FAILED) {
                return ParseResult(sink.error!!)
            }
            val startRef =
                VerseRef(startBook, startChapter, ParseSupport.verseOf(startVerse), ParseSupport.letterOf(startVerse))
            val endRef = VerseRef(endBook, endChapter, ParseSupport.verseOf(endVerse), ParseSupport.letterOf(endVerse))
            if (startRef >= endRef) {
                return ParseResult(
                    ParseError(
                        if (startBook == endBook) {
                            ReferenceParseErrorCode.SAME_BOOK_RANGE_NOT_ASCENDING
                        } else {
                            ReferenceParseErrorCode.CROSS_BOOK_RANGE_NOT_ASCENDING
                        },
                        "end reference must come after start reference",
                    ),
                )
            }
            return ParseResult(VerseRangeRef(startRef, endRef), metadataFor(normalized, matches))
        }

        /**
         * Collects the settings of a [ReferenceParser]; the way to configure
         * one from Java.
         */
        public class Builder internal constructor() {
            private val aliases = LinkedHashMap<String, BibleBook>()
            private val aliasesByLanguage = LinkedHashMap<BibleLanguage, MutableMap<String, BibleBook>>()
            private val preferredLanguages = ArrayList<BibleLanguage>()
            private var ambiguityPolicy = ReferenceAmbiguityPolicy.PREFER_LANGUAGE_PRIORITY

            /** Adds a language-neutral alias, which outranks the bundled aliases. */
            public fun alias(
                alias: String,
                book: BibleBook,
            ): Builder = apply { aliases[alias] = book }

            /** Adds an alias that is considered only in auto mode or when [language] is selected. */
            public fun alias(
                language: BibleLanguage,
                alias: String,
                book: BibleBook,
            ): Builder = apply { aliasesByLanguage.getOrPut(language) { LinkedHashMap() }[alias] = book }

            /** Adds every language-neutral alias in [aliases]. */
            public fun aliases(aliases: Map<String, BibleBook>): Builder = apply { this.aliases.putAll(aliases) }

            /** Tries [language] first in auto mode, after languages preferred earlier. */
            public fun preferLanguage(language: BibleLanguage): Builder = apply { preferredLanguages.add(language) }

            /** Sets what happens when an alias names several books. */
            public fun ambiguityPolicy(policy: ReferenceAmbiguityPolicy): Builder = apply { ambiguityPolicy = policy }

            /**
             * Creates the parser.
             *
             * @throws IllegalArgumentException as the [ReferenceParser] constructor does.
             */
            public fun build(): ReferenceParser = ReferenceParser(aliases, aliasesByLanguage, preferredLanguages, ambiguityPolicy)
        }

        /** The shared parser and the builder. */
        public companion object {
            private const val S = Text.SPACE_CLASS
            private const val ANY = Text.ANY_CLASS
            private const val DASH = """[-–—―]"""
            private const val VERSE_TOKEN = "[0-9]+[a-zA-Z]?"

            private val versePattern: Pattern =
                Pattern.compile("$S*($ANY+?)$S*(?<![0-9])([0-9]+)$S*[:.]$S*($VERSE_TOKEN)$S*")

            private val flexibleRangePattern: Pattern =
                Pattern.compile("$S*($ANY+?)$S*(?<![0-9])([0-9]+)$S*[:.]$S*($VERSE_TOKEN)$S*$DASH$S*($ANY+?)$S*")

            private val sameChapterRangeEnd: Pattern = Pattern.compile("($VERSE_TOKEN)")

            private val crossChapterRangeEnd: Pattern = Pattern.compile("([0-9]+)$S*[:.]$S*($VERSE_TOKEN)")

            private val crossBookRangeEnd: Pattern = Pattern.compile("($ANY+?)$S*(?<![0-9])([0-9]+)$S*[:.]$S*($VERSE_TOKEN)")

            private val standardParser: ReferenceParser by lazy { ReferenceParser() }

            /** The shared parser used by the static parsing entry points. */
            @JvmStatic
            public val standard: ReferenceParser
                get() = standardParser

            /** Starts the configuration of a parser. */
            @JvmStatic
            public fun builder(): Builder = Builder()

            internal fun metadataFor(
                input: String,
                matches: List<ReferenceBookTokenMatch>,
            ): ReferenceParseMetadata = ReferenceParseMetadata(Text.collapseWhitespace(Text.trim(input)), matches)
        }
    }
