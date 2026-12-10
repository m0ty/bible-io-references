package io.github.m0ty.bibleio.references

/** How book names are written. */
public enum class ReferenceBookNameStyle {
    /** A localized full name, such as `Juan`. */
    LONG,

    /** A localized abbreviation, such as `Jn`. */
    SHORT,
}

/**
 * Formats parsed references with localized book names.
 *
 * Full names use the first registered name. Abbreviations use the shortest
 * registered term, with registration order breaking ties. Formatting falls
 * back to English when the language is [BibleLanguage.AUTO] or has no
 * registered data.
 *
 * @property language The requested output language. Defaults to English.
 * @property bookNameStyle Whether book names are written in long or short form.
 * @property compactRanges Whether repeated range components are omitted: a
 * same-chapter range is `John 3:16-17` when compact and `John 3:16-John 3:17`
 * otherwise.
 */
public class ReferenceFormatter
    @JvmOverloads
    constructor(
        public val language: BibleLanguage = BibleLanguage.ENGLISH,
        public val bookNameStyle: ReferenceBookNameStyle = ReferenceBookNameStyle.LONG,
        @get:JvmName("isCompactRanges")
        public val compactRanges: Boolean = true,
    ) {
        /** Formats a verse or range according to this formatter's options. */
        public fun format(reference: Reference): String =
            when (reference) {
                is VerseRangeRef -> formatRange(reference)
                is VerseRef -> formatVerse(reference)
            }

        /** Formats a whole-book, chapter, verse-selection, or sequence passage. */
        public fun format(passage: Passage): String =
            when (passage) {
                is BookPassage -> formatBookName(passage.book)
                is ChapterPassage -> {
                    val start = "${formatBookName(passage.book)} ${passage.startChapter}"
                    if (passage.endChapter == null) start else "$start-${passage.endChapter}"
                }
                is VersePassage -> formatVersePassage(passage)
                is PassageSequence -> passage.passages.joinToString("; ") { format(it) }
            }

        /** Returns the localized display name for [book]. */
        public fun formatBookName(book: BibleBook): String {
            val long = bookNameStyle == ReferenceBookNameStyle.LONG
            if (language != BibleLanguage.AUTO && language.isParsingSupported) {
                val terms = if (long) BookTerms.names(language, book) else BookTerms.abbreviations(language, book)
                var chosen: String? = null
                for (term in terms) {
                    if (Text.isBlank(term)) {
                        continue
                    }
                    if (long) {
                        return term
                    }
                    if (chosen == null || term.length < chosen.length) {
                        chosen = term
                    }
                }
                if (chosen != null) {
                    return chosen
                }
            }
            return if (long) book.fullName else book.abbreviation
        }

        private fun formatVerse(reference: VerseRef): String = "${formatBookName(reference.book)} ${reference.chapter}:${reference.label}"

        private fun formatRange(reference: VerseRangeRef): String {
            val start = reference.start
            val end = reference.end
            if (!compactRanges || start.book != end.book) {
                return "${formatVerse(start)}-${formatVerse(end)}"
            }
            return if (start.chapter == end.chapter) {
                "${formatVerse(start)}-${end.label}"
            } else {
                "${formatVerse(start)}-${end.chapter}:${end.label}"
            }
        }

        private fun formatVersePassage(passage: VersePassage): String {
            val selections = passage.selections
            if (!compactRanges || selections.size == 1) {
                return selections.joinToString(",") { format(it) }
            }
            val anchor = selections[0].start
            val output = StringBuilder(format(selections[0]))
            for (index in 1 until selections.size) {
                output.append(',')
                output.append(
                    when (val selection = selections[index]) {
                        is VerseRangeRef -> relativeRange(selection, anchor)
                        is VerseRef -> relativeVerse(selection, anchor)
                    },
                )
            }
            return output.toString()
        }

        private fun relativeVerse(
            verse: VerseRef,
            anchor: VerseRef,
        ): String {
            if (verse.book != anchor.book) {
                return formatVerse(verse)
            }
            return if (verse.chapter == anchor.chapter) verse.label else "${verse.chapter}:${verse.label}"
        }

        private fun relativeRange(
            range: VerseRangeRef,
            anchor: VerseRef,
        ): String {
            val start = range.start
            val end = range.end
            if (start.book != anchor.book || end.book != anchor.book) {
                return formatRange(range)
            }
            val startText = if (start.chapter == anchor.chapter) start.label else "${start.chapter}:${start.label}"
            val endText = if (start.chapter == end.chapter) end.label else "${end.chapter}:${end.label}"
            return "$startText-$endText"
        }
    }
