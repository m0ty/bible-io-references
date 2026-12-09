import type { BibleBook } from "./book.js";
import { BibleLanguage, Languages, type LanguageInput } from "./language.js";
import { bookAbbreviationsByLanguage, bookNamesByLanguage } from "./languages.js";
import type {
  ChapterPassage,
  Passage,
  Reference,
  VersePassage,
  VerseRangeRef,
  VerseRef,
} from "./models.js";
import { trim } from "./text.js";

/**
 * How book names are written: `long` uses a localized full name such as
 * `Juan`, `short` a localized abbreviation such as `Jn`.
 */
export type ReferenceBookNameStyle = "long" | "short";

/** Options shared by {@link ReferenceFormatter} and the `format` methods. */
export interface ReferenceFormatOptions {
  /** The output language. Defaults to English. */
  language?: LanguageInput;
  /** Whether book names are written in long or short form. Defaults to `long`. */
  bookNameStyle?: ReferenceBookNameStyle;
  /**
   * Whether repeated range components are omitted. Defaults to `true`: a
   * same-chapter range is `John 3:16-17` when compact and
   * `John 3:16-John 3:17` otherwise.
   */
  compactRanges?: boolean;
}

/**
 * Formats parsed references with localized book names.
 *
 * Full names use the first registered name. Abbreviations use the shortest
 * registered term, with registration order breaking ties. Formatting falls
 * back to English when the language is `auto` or has no registered data.
 */
export class ReferenceFormatter {
  /** The requested output language. */
  readonly language: BibleLanguage;

  /** Whether book names are written in long or short form. */
  readonly bookNameStyle: ReferenceBookNameStyle;

  /** Whether repeated range components are omitted. */
  readonly compactRanges: boolean;

  /**
   * Creates a formatter with deterministic English defaults.
   *
   * @throws {RangeError} when `language` is a string that names no language.
   */
  constructor(options: ReferenceFormatOptions = {}) {
    const language = options.language ?? Languages.english;
    this.language = typeof language === "string" ? BibleLanguage.parse(language) : language;
    this.bookNameStyle = options.bookNameStyle ?? "long";
    this.compactRanges = options.compactRanges ?? true;
    Object.freeze(this);
  }

  /** Formats a verse or range according to this formatter's options. */
  format(reference: Reference): string {
    return reference.type === "verse" ? this.#verse(reference) : this.#range(reference);
  }

  /** Formats a whole-book, chapter, verse-selection, or sequence passage. */
  formatPassage(passage: Passage): string {
    switch (passage.type) {
      case "book":
        return this.formatBookName(passage.book);
      case "chapter":
        return this.#chapterPassage(passage);
      case "verses":
        return this.#versePassage(passage);
      case "sequence":
        return passage.passages.map((item) => this.formatPassage(item)).join("; ");
    }
  }

  /** Returns the localized display name for `book`. */
  formatBookName(book: BibleBook): string {
    const language = this.language;
    if (language !== Languages.auto && language.isParsingSupported) {
      const registry =
        this.bookNameStyle === "long" ? bookNamesByLanguage : bookAbbreviationsByLanguage;
      const terms = registry[language.code]?.[book.name];
      if (terms !== undefined) {
        const nonEmpty = terms.filter((term) => trim(term).length > 0);
        if (this.bookNameStyle === "long") {
          if (nonEmpty.length > 0) return nonEmpty[0] as string;
        } else {
          let shortest: string | null = null;
          for (const term of nonEmpty) {
            if (shortest === null || term.length < shortest.length) shortest = term;
          }
          if (shortest !== null) return shortest;
        }
      }
    }
    return this.bookNameStyle === "long" ? book.fullName : book.abbreviation;
  }

  #verse(reference: VerseRef): string {
    return `${this.formatBookName(reference.book)} ${reference.chapter}:${reference.verseLabel}`;
  }

  #range(reference: VerseRangeRef): string {
    const { start, end } = reference;
    if (!this.compactRanges || start.book !== end.book) {
      return `${this.#verse(start)}-${this.#verse(end)}`;
    }
    const startText = this.#verse(start);
    if (start.chapter === end.chapter) return `${startText}-${end.verseLabel}`;
    return `${startText}-${end.chapter}:${end.verseLabel}`;
  }

  #chapterPassage(passage: ChapterPassage): string {
    const start = `${this.formatBookName(passage.book)} ${passage.startChapter}`;
    return passage.endChapter === null ? start : `${start}-${passage.endChapter}`;
  }

  #versePassage(passage: VersePassage): string {
    const selections = passage.selections;
    if (!this.compactRanges || selections.length === 1) {
      return selections.map((selection) => this.format(selection)).join(",");
    }
    const first = selections[0] as Reference;
    const anchor = first.type === "verse" ? first : first.start;
    let output = this.format(first);
    for (const selection of selections.slice(1)) {
      output += `,${
        selection.type === "verse"
          ? this.#relativeVerse(selection, anchor)
          : this.#relativeRange(selection, anchor)
      }`;
    }
    return output;
  }

  #relativeVerse(verse: VerseRef, anchor: VerseRef): string {
    if (verse.book !== anchor.book) return this.#verse(verse);
    if (verse.chapter === anchor.chapter) return verse.verseLabel;
    return `${verse.chapter}:${verse.verseLabel}`;
  }

  #relativeRange(range: VerseRangeRef, anchor: VerseRef): string {
    const { start, end } = range;
    if (start.book !== anchor.book || end.book !== anchor.book) return this.#range(range);
    const startText =
      start.chapter === anchor.chapter ? start.verseLabel : `${start.chapter}:${start.verseLabel}`;
    const endText =
      start.chapter === end.chapter ? end.verseLabel : `${end.chapter}:${end.verseLabel}`;
    return `${startText}-${endText}`;
  }
}
