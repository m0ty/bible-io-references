//! Reusable, configurable parsing for verse references and ranges.

use std::{
    collections::{BTreeMap, HashMap, HashSet},
    sync::{Arc, OnceLock},
};

use crate::{
    Book, Language, ParseError, ParseErrorKind, Reference, VerseRange, VerseRef,
    language_data::aliases as localized_aliases,
    normalize::normalize_for_parsing,
    reference::{MAX_CHAPTER_NUMBER, MAX_VERSE_NUMBER},
};

/// Built-in language priority after English during automatic detection.
pub const AUTO_LANGUAGE_PRECEDENCE: &[Language] = &[
    Language::Arabic,
    Language::Chinese,
    Language::French,
    Language::German,
    Language::Hebrew,
    Language::Hindi,
    Language::Indonesian,
    Language::Korean,
    Language::Portuguese,
    Language::Russian,
    Language::Spanish,
    Language::Tagalog,
];

/// Controls how a parser handles aliases that name distinct books.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub enum AmbiguityPolicy {
    /// Select the first match in configured language priority order.
    #[default]
    PreferLanguagePriority,
    /// Reject an alias when it resolves to more than one distinct book.
    Reject,
}

/// One candidate considered while resolving a book token.
#[derive(Clone, Debug, Eq, Hash, PartialEq)]
pub struct BookCandidate {
    book: Book,
    alias: Arc<str>,
    language: Option<Language>,
    custom: bool,
}

impl BookCandidate {
    /// Return the candidate book.
    #[must_use]
    pub const fn book(&self) -> Book {
        self.book
    }

    /// Return the registered alias that produced this candidate.
    #[must_use]
    pub fn alias(&self) -> &str {
        &self.alias
    }

    /// Return the language that contributed the alias.
    ///
    /// A language-neutral custom alias returns `None`.
    #[must_use]
    pub const fn language(&self) -> Option<Language> {
        self.language
    }

    /// Whether this candidate came from parser configuration.
    #[must_use]
    pub const fn is_custom(&self) -> bool {
        self.custom
    }
}

/// Resolution details for one explicit book token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BookMatch {
    token: String,
    selected: BookCandidate,
    alternatives: Vec<BookCandidate>,
}

impl BookMatch {
    /// Return the normalized token as it appeared in the parsed input.
    #[must_use]
    pub fn token(&self) -> &str {
        &self.token
    }

    /// Return the selected candidate.
    #[must_use]
    pub const fn selected(&self) -> &BookCandidate {
        &self.selected
    }

    /// Return all candidates not selected by the parser.
    #[must_use]
    pub fn alternatives(&self) -> &[BookCandidate] {
        &self.alternatives
    }

    /// Whether distinct books matched this token.
    #[must_use]
    pub fn is_ambiguous(&self) -> bool {
        self.alternatives
            .iter()
            .any(|candidate| candidate.book != self.selected.book)
    }
}

/// Metadata captured during a successful parse.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParseMetadata {
    normalized_input: String,
    book_matches: Vec<BookMatch>,
}

impl ParseMetadata {
    pub(crate) fn from_parts(normalized_input: String, book_matches: Vec<BookMatch>) -> Self {
        Self {
            normalized_input,
            book_matches,
        }
    }

    /// Return the parser-ready normalized input.
    #[must_use]
    pub fn normalized_input(&self) -> &str {
        &self.normalized_input
    }

    /// Return book matches in source order.
    #[must_use]
    pub fn book_matches(&self) -> &[BookMatch] {
        &self.book_matches
    }

    /// Return the selected languages, without duplicates, in source order.
    #[must_use]
    pub fn detected_languages(&self) -> Vec<Language> {
        let mut languages = Vec::new();
        for language in self
            .book_matches
            .iter()
            .filter_map(|book_match| book_match.selected.language)
        {
            if !languages.contains(&language) {
                languages.push(language);
            }
        }
        languages
    }

    /// Return a language when every localized match selected the same one.
    #[must_use]
    pub fn detected_language(&self) -> Option<Language> {
        let languages = self.detected_languages();
        match languages.as_slice() {
            [language] => Some(*language),
            _ => None,
        }
    }

    /// Whether any token had candidates for distinct books.
    #[must_use]
    pub fn has_ambiguity(&self) -> bool {
        self.book_matches.iter().any(BookMatch::is_ambiguous)
    }

    /// Iterate over every non-selected book candidate.
    pub fn alternate_matches(&self) -> impl Iterator<Item = &BookCandidate> {
        self.book_matches
            .iter()
            .flat_map(|book_match| book_match.alternatives.iter())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct CustomAlias {
    /// Lowercase, whitespace-collapsed spelling of the alias.
    normalized: String,
    /// The spellings under which the alias is found; see [`alias_keys`].
    keys: Vec<String>,
    alias: Arc<str>,
    book: Book,
}

impl CustomAlias {
    fn new(alias: String, book: Book) -> Result<Self, ParseError> {
        let normalized = normalize_alias(&alias);
        if normalized.is_empty() {
            return Err(ParseError::new(
                ParseErrorKind::EmptyBookToken,
                "custom aliases must contain a book token",
            ));
        }
        Ok(Self {
            keys: alias_keys(&normalized),
            normalized,
            alias: Arc::from(alias),
            book,
        })
    }
}

/// A parsed value paired with detection metadata.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Parsed<T> {
    value: T,
    metadata: ParseMetadata,
}

impl<T> Parsed<T> {
    /// Construct a parsed value. Primarily useful to parser adapters.
    #[must_use]
    pub const fn new(value: T, metadata: ParseMetadata) -> Self {
        Self { value, metadata }
    }

    /// Borrow the parsed value.
    #[must_use]
    pub const fn value(&self) -> &T {
        &self.value
    }

    /// Borrow parse metadata.
    #[must_use]
    pub const fn metadata(&self) -> &ParseMetadata {
        &self.metadata
    }

    /// Consume the wrapper and return the parsed value.
    #[must_use]
    pub fn into_value(self) -> T {
        self.value
    }

    /// Consume the wrapper and return both components.
    #[must_use]
    pub fn into_parts(self) -> (T, ParseMetadata) {
        (self.value, self.metadata)
    }
}

/// Builder for a reusable [`ReferenceParser`].
#[derive(Clone, Debug, Default)]
pub struct ParserBuilder {
    aliases: Vec<(String, Book)>,
    aliases_by_language: Vec<(Language, String, Book)>,
    preferred_languages: Vec<Language>,
    ambiguity_policy: AmbiguityPolicy,
}

impl ParserBuilder {
    /// Register a language-neutral alias that takes precedence over bundled data.
    #[must_use]
    pub fn alias(mut self, alias: impl Into<String>, book: Book) -> Self {
        self.aliases.push((alias.into(), book));
        self
    }

    /// Register an alias that is available only for one language.
    #[must_use]
    pub fn language_alias(
        mut self,
        language: Language,
        alias: impl Into<String>,
        book: Book,
    ) -> Self {
        self.aliases_by_language
            .push((language, alias.into(), book));
        self
    }

    /// Set languages that should rank before the built-in automatic order.
    #[must_use]
    pub fn preferred_languages(mut self, languages: impl IntoIterator<Item = Language>) -> Self {
        self.preferred_languages.clear();
        for language in languages {
            if !self.preferred_languages.contains(&language) {
                self.preferred_languages.push(language);
            }
        }
        self
    }

    /// Set the ambiguity policy.
    #[must_use]
    pub const fn ambiguity_policy(mut self, policy: AmbiguityPolicy) -> Self {
        self.ambiguity_policy = policy;
        self
    }

    /// Validate configuration and construct a reusable parser.
    pub fn build(self) -> Result<ReferenceParser, ParseError> {
        if self.preferred_languages.contains(&Language::Auto) {
            return Err(ParseError::new(
                ParseErrorKind::UnsupportedLanguage,
                "preferred languages must be concrete languages, not auto mode",
            ));
        }
        let mut aliases = Vec::new();
        for (alias, book) in self.aliases {
            aliases.push(CustomAlias::new(alias, book)?);
        }

        let mut aliases_by_language = Vec::new();
        for (language, alias, book) in self.aliases_by_language {
            if language.is_auto() {
                return Err(ParseError::new(
                    ParseErrorKind::UnsupportedLanguage,
                    "language-specific aliases cannot use auto mode",
                ));
            }
            aliases_by_language.push((language, CustomAlias::new(alias, book)?));
        }

        Ok(ReferenceParser {
            aliases,
            aliases_by_language,
            preferred_languages: self.preferred_languages,
            ambiguity_policy: self.ambiguity_policy,
        })
    }
}

/// A reusable parser with immutable alias and ambiguity configuration.
#[derive(Clone, Debug, Default)]
pub struct ReferenceParser {
    aliases: Vec<CustomAlias>,
    aliases_by_language: Vec<(Language, CustomAlias)>,
    preferred_languages: Vec<Language>,
    ambiguity_policy: AmbiguityPolicy,
}

impl ReferenceParser {
    /// Construct a parser with bundled aliases and automatic detection.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Start configuring a parser.
    #[must_use]
    pub fn builder() -> ParserBuilder {
        ParserBuilder::default()
    }

    /// Return configured preferred languages.
    #[must_use]
    pub fn preferred_languages(&self) -> &[Language] {
        &self.preferred_languages
    }

    /// Iterate over configured language-neutral aliases in registration order.
    pub fn aliases(&self) -> impl Iterator<Item = (&str, Book)> {
        self.aliases
            .iter()
            .map(|alias| (alias.alias.as_ref(), alias.book))
    }

    /// Iterate over configured language-specific aliases in registration
    /// order.
    pub fn aliases_by_language(&self) -> impl Iterator<Item = (Language, &str, Book)> {
        self.aliases_by_language
            .iter()
            .map(|(language, alias)| (*language, alias.alias.as_ref(), alias.book))
    }

    /// Return this parser's ambiguity policy.
    #[must_use]
    pub const fn ambiguity_policy(&self) -> AmbiguityPolicy {
        self.ambiguity_policy
    }

    /// Parse a single verse or an inclusive range using automatic detection.
    pub fn parse(&self, input: &str) -> Result<Reference, ParseError> {
        self.parse_detailed(input).map(Parsed::into_value)
    }

    /// Parse a reference using one explicit language.
    pub fn parse_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Reference, ParseError> {
        self.parse_detailed_with_language(input, language)
            .map(Parsed::into_value)
    }

    /// Parse a reference and retain normalization and language metadata.
    pub fn parse_detailed(&self, input: &str) -> Result<Parsed<Reference>, ParseError> {
        self.parse_detailed_inner(input, Language::Auto)
    }

    /// Parse with an explicit language and retain metadata.
    pub fn parse_detailed_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<Reference>, ParseError> {
        self.parse_detailed_inner(input, language)
    }

    /// Return `None` rather than an error for invalid input.
    #[must_use]
    pub fn try_parse(&self, input: &str) -> Option<Reference> {
        self.parse(input).ok()
    }

    /// Parse with an explicit language, returning `None` for invalid input.
    #[must_use]
    pub fn try_parse_with_language(&self, input: &str, language: Language) -> Option<Reference> {
        self.parse_with_language(input, language).ok()
    }

    /// A generous bound on the letters and digits a book token can contain.
    ///
    /// Doubling covers characters that change length when normalized, and the
    /// constant covers spelled-out book numbers such as `fourth`.
    pub(crate) fn longest_book_token(&self) -> usize {
        let custom = self
            .aliases
            .iter()
            .chain(self.aliases_by_language.iter().map(|(_, alias)| alias))
            .map(|alias| significant_len(&alias.normalized))
            .max()
            .unwrap_or(0);
        longest_bundled_alias().max(custom) * 2 + 8
    }

    /// Resolve a standalone book token using automatic language detection.
    pub fn parse_book(&self, input: &str) -> Result<Book, ParseError> {
        self.parse_book_detailed(input).map(Parsed::into_value)
    }

    /// Resolve a book name or abbreviation on its own, such as `1 Cor`,
    /// using automatic language detection.
    ///
    /// Returns `None` when `input` names no book, or names several under
    /// [`AmbiguityPolicy::Reject`].
    #[must_use]
    pub fn try_parse_book(&self, input: &str) -> Option<Book> {
        self.parse_book(input).ok()
    }

    /// Resolve a book name or abbreviation on its own with an explicit
    /// language.
    ///
    /// Returns `None` when `input` names no book for `language`, is ambiguous
    /// under [`AmbiguityPolicy::Reject`], or `language` has no parser data.
    #[must_use]
    pub fn try_parse_book_with_language(&self, input: &str, language: Language) -> Option<Book> {
        self.parse_book_with_language(input, language).ok()
    }

    /// Resolve a standalone book token using an explicit language.
    pub fn parse_book_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Book, ParseError> {
        self.parse_book_detailed_with_language(input, language)
            .map(Parsed::into_value)
    }

    /// Resolve a standalone book token and retain detection metadata.
    pub fn parse_book_detailed(&self, input: &str) -> Result<Parsed<Book>, ParseError> {
        self.parse_book_detailed_with_language(input, Language::Auto)
    }

    /// Resolve a standalone book token with an explicit language and metadata.
    pub fn parse_book_detailed_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<Book>, ParseError> {
        let text = ParsingText::new(input)?;
        self.validate_language(language)?;
        let book_match = self.resolve_book(&text.text, language)?;
        let book = book_match.selected.book;
        Ok(Parsed::new(
            book,
            ParseMetadata::from_parts(text.text, vec![book_match]),
        ))
    }

    /// Parse only a single verse.
    pub fn parse_verse(&self, input: &str) -> Result<VerseRef, ParseError> {
        self.parse_verse_detailed(input).map(Parsed::into_value)
    }

    /// Parse only a single verse with an explicit language.
    pub fn parse_verse_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<VerseRef, ParseError> {
        self.parse_verse_detailed_with_language(input, language)
            .map(Parsed::into_value)
    }

    /// Parse only a single verse and retain detection metadata.
    pub fn parse_verse_detailed(&self, input: &str) -> Result<Parsed<VerseRef>, ParseError> {
        self.parse_verse_detailed_inner(input, Language::Auto)
    }

    /// Parse only a single verse with an explicit language and metadata.
    pub fn parse_verse_detailed_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<VerseRef>, ParseError> {
        self.parse_verse_detailed_inner(input, language)
    }

    /// Parse only a single verse, returning `None` for invalid input.
    #[must_use]
    pub fn try_parse_verse(&self, input: &str) -> Option<VerseRef> {
        self.parse_verse(input).ok()
    }

    /// Parse only a single verse with an explicit language, returning `None`
    /// for invalid input.
    #[must_use]
    pub fn try_parse_verse_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Option<VerseRef> {
        self.parse_verse_with_language(input, language).ok()
    }

    /// Parse only a range.
    pub fn parse_range(&self, input: &str) -> Result<VerseRange, ParseError> {
        self.parse_range_detailed(input).map(Parsed::into_value)
    }

    /// Parse only a range with an explicit language.
    pub fn parse_range_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<VerseRange, ParseError> {
        self.parse_range_detailed_with_language(input, language)
            .map(Parsed::into_value)
    }

    /// Parse only a range and retain detection metadata.
    pub fn parse_range_detailed(&self, input: &str) -> Result<Parsed<VerseRange>, ParseError> {
        self.parse_range_detailed_inner(input, Language::Auto)
    }

    /// Parse only a range with an explicit language and metadata.
    pub fn parse_range_detailed_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<VerseRange>, ParseError> {
        self.parse_range_detailed_inner(input, language)
    }

    /// Parse only a range, returning `None` for invalid input.
    #[must_use]
    pub fn try_parse_range(&self, input: &str) -> Option<VerseRange> {
        self.parse_range(input).ok()
    }

    /// Parse only a range with an explicit language, returning `None` for
    /// invalid input.
    #[must_use]
    pub fn try_parse_range_with_language(
        &self,
        input: &str,
        language: Language,
    ) -> Option<VerseRange> {
        self.parse_range_with_language(input, language).ok()
    }

    fn parse_detailed_inner(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<Reference>, ParseError> {
        let text = ParsingText::new(input)?;
        if let Some(range) = text.match_range() {
            self.validate_language(language)?;
            self.parse_matched_range(&text, &range, language)
                .map(|parsed| Parsed::new(Reference::Range(parsed.value), parsed.metadata))
        } else {
            self.parse_normalized_verse(&text, language)
                .map(|parsed| Parsed::new(Reference::Verse(parsed.value), parsed.metadata))
        }
    }

    fn parse_verse_detailed_inner(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<VerseRef>, ParseError> {
        self.parse_normalized_verse(&ParsingText::new(input)?, language)
    }

    fn parse_range_detailed_inner(
        &self,
        input: &str,
        language: Language,
    ) -> Result<Parsed<VerseRange>, ParseError> {
        let text = ParsingText::new(input)?;
        self.validate_language(language)?;
        let Some(range) = text.match_range() else {
            return Err(ParseError::new(
                ParseErrorKind::PatternMismatch,
                "reference does not match the expected range format",
            ));
        };
        self.parse_matched_range(&text, &range, language)
    }

    fn parse_normalized_verse(
        &self,
        text: &ParsingText,
        language: Language,
    ) -> Result<Parsed<VerseRef>, ParseError> {
        self.validate_language(language)?;
        if text.match_range().is_some() {
            return Err(ParseError::new(
                ParseErrorKind::PatternMismatch,
                "expected a single verse, found range syntax",
            ));
        }
        let Some(verse) = text.match_verse() else {
            return Err(ParseError::new(
                ParseErrorKind::PatternMismatch,
                "reference does not match the expected format",
            ));
        };
        let source = text.text.as_str();
        let chapter = parse_number(
            &source[verse.chapter.clone()],
            "chapter",
            MAX_CHAPTER_NUMBER,
        )?;
        let (number, subdivision) = parse_verse_token(&source[verse.verse.clone()])?;
        let book_match = self.resolve_book(&source[verse.book.clone()], language)?;
        let value = checked_verse(book_match.selected.book, chapter, number, subdivision)?;
        Ok(Parsed::new(
            value,
            ParseMetadata {
                normalized_input: text.text.clone(),
                book_matches: vec![book_match],
            },
        ))
    }

    fn parse_matched_range(
        &self,
        text: &ParsingText,
        range: &RangeParts,
        language: Language,
    ) -> Result<Parsed<VerseRange>, ParseError> {
        let source = text.text.as_str();
        let start_chapter = parse_number(
            &source[range.start.chapter.clone()],
            "start chapter",
            MAX_CHAPTER_NUMBER,
        )?;
        let (start_verse, start_subdivision) =
            parse_verse_token(&source[range.start.verse.clone()])?;
        let start_match = self.resolve_book(&source[range.start.book.clone()], language)?;
        let start_book = start_match.selected.book;
        let mut matches = vec![start_match];

        // The end is a verse (`18`), a chapter and verse (`4:2`), or a whole
        // reference (`Luke 1:2`), tried in that order.
        let end_text = &source[range.end.clone()];
        let end_book;
        let end_chapter;
        let end_verse_token;
        if is_verse_token(end_text) {
            end_book = start_book;
            end_chapter = start_chapter;
            end_verse_token = end_text;
        } else if let Some(tail) =
            match_tail(end_text.as_bytes(), 0).filter(|tail| tail.end == end_text.len())
        {
            end_book = start_book;
            end_chapter = parse_number(&end_text[tail.chapter], "end chapter", MAX_CHAPTER_NUMBER)?;
            end_verse_token = &end_text[tail.verse];
        } else if let Some(end) = match_book_and_tail(end_text) {
            let end_match = self.resolve_book(&end_text[end.book.clone()], language)?;
            end_book = end_match.selected.book;
            matches.push(end_match);
            end_chapter = parse_number(
                &end_text[end.chapter.clone()],
                "end chapter",
                MAX_CHAPTER_NUMBER,
            )?;
            end_verse_token = &end_text[end.verse.clone()];
        } else {
            return Err(ParseError::new(
                ParseErrorKind::PatternMismatch,
                format!("range end {end_text:?} does not match the expected format"),
            ));
        }
        let (end_verse, end_subdivision) = parse_verse_token(end_verse_token)?;

        let start = checked_verse(start_book, start_chapter, start_verse, start_subdivision)?;
        let end = checked_verse(end_book, end_chapter, end_verse, end_subdivision)?;
        let value = VerseRange::new(start, end).map_err(|_| {
            let kind = if start.book() == end.book() {
                ParseErrorKind::SameBookRangeNotAscending
            } else {
                ParseErrorKind::CrossBookRangeNotAscending
            };
            ParseError::new(
                kind,
                format!("range end {end} must come after start {start}"),
            )
        })?;

        Ok(Parsed::new(
            value,
            ParseMetadata {
                normalized_input: text.text.clone(),
                book_matches: matches,
            },
        ))
    }

    /// Rejects an explicit language that has neither bundled nor configured
    /// aliases.
    pub(crate) fn validate_language(&self, language: Language) -> Result<(), ParseError> {
        if !language.is_auto()
            && !language.is_parsing_supported()
            && !self
                .aliases_by_language
                .iter()
                .any(|(alias_language, _)| *alias_language == language)
        {
            return Err(ParseError::new(
                ParseErrorKind::UnsupportedLanguage,
                format!("no aliases are registered for language {}", language.code()),
            ));
        }
        Ok(())
    }

    /// Resolves a book token to its candidates, best first.
    pub(crate) fn resolve_book(
        &self,
        token: &str,
        language: Language,
    ) -> Result<BookMatch, ParseError> {
        let display_token = token.trim_matches(' ');
        let mut candidates = self.lookup(display_token, language);
        if candidates.is_empty() {
            return Err(ParseError::new(
                ParseErrorKind::UnknownBook,
                if language.is_auto() {
                    format!("book token {display_token:?} did not match a known book")
                } else {
                    format!(
                        "book token {display_token:?} is unknown for language {}",
                        language.code()
                    )
                },
            ));
        }

        let language_priority = self.language_priority();
        candidates.sort_by_key(|candidate| {
            let custom_rank = u8::from(!candidate.custom);
            let language_rank = candidate.language.map_or(0, |language| {
                language_priority
                    .iter()
                    .position(|candidate| *candidate == language)
                    .map_or(language_priority.len() + 1, |index| index + 1)
            });
            (custom_rank, language_rank, candidate.book)
        });

        let ambiguity_candidates = if candidates.iter().any(|candidate| candidate.custom) {
            candidates
                .iter()
                .filter(|candidate| candidate.custom)
                .collect::<Vec<_>>()
        } else {
            candidates.iter().collect::<Vec<_>>()
        };
        let mut distinct_books = Vec::new();
        for candidate in ambiguity_candidates {
            if !distinct_books.contains(&candidate.book) {
                distinct_books.push(candidate.book);
            }
        }
        if self.ambiguity_policy == AmbiguityPolicy::Reject && distinct_books.len() > 1 {
            let names = distinct_books
                .iter()
                .map(|book| book.full_name())
                .collect::<Vec<_>>()
                .join(", ");
            return Err(ParseError::new(
                ParseErrorKind::AmbiguousBook,
                format!("book token {display_token:?} matches {names}"),
            ));
        }

        let mut candidates = candidates.into_iter();
        let selected = candidates.next().expect("candidates are not empty");
        Ok(BookMatch {
            token: display_token.to_owned(),
            selected,
            alternatives: candidates.collect(),
        })
    }

    /// Returns the candidates for a book token that `language` allows.
    ///
    /// The spellings of the token are tried from the most to the least exact
    /// (as typed, without periods, without spaces); the first one with an
    /// accepted candidate wins, so a language's compact alias (`2Esd`) is
    /// still found when another language spells the token exactly (`2 Esd`).
    fn lookup(&self, token: &str, language: Language) -> Vec<BookCandidate> {
        let normalized = normalize_alias(token);
        if normalized.is_empty() {
            return Vec::new();
        }
        let direct = self.lookup_normalized(&normalized, language);
        if !direct.is_empty() {
            return direct;
        }
        // `II Cor`, `2nd Cor` and `Second Corinthians` all name `2 Cor`.
        match leading_ordinal_term(&normalized) {
            Some(numbered) => self.lookup_normalized(&numbered, language),
            None => Vec::new(),
        }
    }

    fn lookup_normalized(&self, normalized: &str, language: Language) -> Vec<BookCandidate> {
        let without_periods = normalized.replace('.', "");
        // A token ending in a space and a number, such as `Ps 2`, reads as a
        // book followed by a chapter. It matches only aliases spelled with
        // that space (`Psalm 151`), never a compact alias such as `PS2`.
        let compact =
            (!ends_with_spaced_number(&without_periods)).then(|| without_periods.replace(' ', ""));
        let keys = [
            Some(normalized),
            Some(without_periods.as_str()),
            compact.as_deref(),
        ];
        for key in keys.into_iter().flatten() {
            let candidates = self.candidates_for_key(key, language);
            if !candidates.is_empty() {
                return candidates;
            }
        }
        Vec::new()
    }

    fn candidates_for_key(&self, key: &str, language: Language) -> Vec<BookCandidate> {
        let explicit = (!language.is_auto()).then_some(language);
        let mut candidates = Vec::new();
        for alias in &self.aliases {
            if alias.keys.iter().any(|alias_key| alias_key == key) {
                candidates.push(BookCandidate {
                    book: alias.book,
                    alias: Arc::clone(&alias.alias),
                    language: None,
                    custom: true,
                });
            }
        }
        for (alias_language, alias) in &self.aliases_by_language {
            if explicit.is_none_or(|language| language == *alias_language)
                && alias.keys.iter().any(|alias_key| alias_key == key)
            {
                candidates.push(BookCandidate {
                    book: alias.book,
                    alias: Arc::clone(&alias.alias),
                    language: Some(*alias_language),
                    custom: true,
                });
            }
        }
        if let Some(records) = bundled_index().get(key) {
            candidates.extend(
                records
                    .iter()
                    .filter(|candidate| {
                        explicit.is_none_or(|language| candidate.language == Some(language))
                    })
                    .cloned(),
            );
        }
        // The first alias registered for a book and language names it.
        let mut seen = HashSet::new();
        candidates.retain(|candidate| {
            seen.insert((candidate.book, candidate.language, candidate.custom))
        });
        candidates
    }

    fn language_priority(&self) -> Vec<Language> {
        let mut languages = Vec::new();
        for language in self
            .preferred_languages
            .iter()
            .copied()
            .chain([Language::English])
            .chain(AUTO_LANGUAGE_PRECEDENCE.iter().copied())
            .chain(Language::SUPPORTED)
        {
            if !language.is_auto() && !languages.contains(&language) {
                languages.push(language);
            }
        }
        languages
    }
}

/// Input prepared for the grammar: normalized, trimmed, and with every run
/// of whitespace collapsed to one space.
pub(crate) struct ParsingText {
    pub(crate) text: String,
}

/// Byte ranges of the book, chapter and verse of one matched reference.
#[derive(Clone, Debug)]
struct VerseParts {
    book: std::ops::Range<usize>,
    chapter: std::ops::Range<usize>,
    verse: std::ops::Range<usize>,
}

/// A matched range: its start and the text after the dash.
#[derive(Clone, Debug)]
struct RangeParts {
    start: VerseParts,
    end: std::ops::Range<usize>,
}

/// A matched `chapter:verse` tail and the offset just past it.
#[derive(Clone, Debug)]
struct Tail {
    chapter: std::ops::Range<usize>,
    verse: std::ops::Range<usize>,
    end: usize,
}

impl ParsingText {
    pub(crate) fn new(input: &str) -> Result<Self, ParseError> {
        let text = normalize_for_parsing(input);
        if text.is_empty() {
            return Err(ParseError::new(
                ParseErrorKind::EmptyReference,
                "reference must not be empty",
            ));
        }
        Ok(Self { text })
    }

    /// Matches `book chapter:verse`, the shortest book first.
    fn match_verse(&self) -> Option<VerseParts> {
        match_book_and_tail(&self.text)
    }

    /// Matches `book chapter:verse - end`, the shortest book first.
    fn match_range(&self) -> Option<RangeParts> {
        let source = self.text.as_bytes();
        book_ends(&self.text).find_map(|book_end| {
            let tail = match_tail(source, book_end)?;
            let dash = skip_spaces(source, tail.end);
            if source.get(dash) != Some(&b'-') {
                return None;
            }
            let end = skip_spaces(source, dash + 1);
            (end < source.len()).then_some(RangeParts {
                start: VerseParts {
                    book: 0..book_end,
                    chapter: tail.chapter,
                    verse: tail.verse,
                },
                end: end..source.len(),
            })
        })
    }
}

/// The offsets at which a book of at least one character may end. The
/// chapter after it is a whole number, so a book never ends inside a number:
/// `12:3` has no book.
fn book_ends(text: &str) -> impl Iterator<Item = usize> + '_ {
    let source = text.as_bytes();
    text.char_indices()
        .skip(1)
        .map(|(index, _)| index)
        .filter(|&index| !(source[index - 1].is_ascii_digit() && source[index].is_ascii_digit()))
}

fn skip_spaces(source: &[u8], mut index: usize) -> usize {
    while source.get(index) == Some(&b' ') {
        index += 1;
    }
    index
}

fn skip_digits(source: &[u8], mut index: usize) -> usize {
    while source.get(index).is_some_and(u8::is_ascii_digit) {
        index += 1;
    }
    index
}

/// Matches optional spaces, a chapter, `:` or `.`, and a verse with an
/// optional subdivision letter, starting at `start`.
fn match_tail(source: &[u8], start: usize) -> Option<Tail> {
    if !source
        .get(start)
        .is_some_and(|byte| *byte == b' ' || byte.is_ascii_digit())
    {
        return None;
    }
    let chapter_start = skip_spaces(source, start);
    let chapter_end = skip_digits(source, chapter_start);
    if chapter_end == chapter_start {
        return None;
    }
    let separator = skip_spaces(source, chapter_end);
    if !matches!(source.get(separator), Some(b':' | b'.')) {
        return None;
    }
    let verse_start = skip_spaces(source, separator + 1);
    let mut verse_end = skip_digits(source, verse_start);
    if verse_end == verse_start {
        return None;
    }
    if source.get(verse_end).is_some_and(u8::is_ascii_alphabetic) {
        verse_end += 1;
    }
    Some(Tail {
        chapter: chapter_start..chapter_end,
        verse: verse_start..verse_end,
        end: verse_end,
    })
}

/// Matches a whole `book chapter:verse` in `text`, the shortest book first.
fn match_book_and_tail(text: &str) -> Option<VerseParts> {
    let source = text.as_bytes();
    book_ends(text).find_map(|book_end| {
        match_tail(source, book_end)
            .filter(|tail| tail.end == source.len())
            .map(|tail| VerseParts {
                book: 0..book_end,
                chapter: tail.chapter,
                verse: tail.verse,
            })
    })
}

fn checked_verse(
    book: Book,
    chapter: u16,
    verse: u16,
    subdivision: Option<char>,
) -> Result<VerseRef, ParseError> {
    VerseRef::new(book, chapter, verse)
        .map(|value| {
            value
                .with_subdivision(subdivision)
                .expect("validated subdivision")
        })
        .map_err(|error| ParseError::new(ParseErrorKind::NumericTokenOutOfRange, error.to_string()))
}

pub(crate) fn parse_number(token: &str, component: &str, maximum: u16) -> Result<u16, ParseError> {
    if token.is_empty() || !token.bytes().all(|byte| byte.is_ascii_digit()) {
        return Err(ParseError::new(
            ParseErrorKind::InvalidNumericToken,
            format!("{component} token {token:?} is not an integer"),
        ));
    }
    // A run of digits too long for an integer is still a number, only too
    // large.
    let value = token.parse::<u32>().unwrap_or(u32::MAX);
    if value == 0 {
        return Err(ParseError::new(
            ParseErrorKind::NonPositiveNumericToken,
            format!("{component} must be greater than zero"),
        ));
    }
    if value > u32::from(maximum) {
        return Err(ParseError::new(
            ParseErrorKind::NumericTokenOutOfRange,
            format!("{component} token {token:?} exceeds the sanity limit {maximum}"),
        ));
    }
    Ok(value as u16)
}

/// Lowercase spelling of a book term with single spaces.
fn normalize_alias(term: &str) -> String {
    normalize_for_parsing(term)
        .chars()
        .flat_map(char::to_lowercase)
        .collect()
}

/// The spellings under which an alias is registered: as written, without
/// periods, and without periods or spaces.
fn alias_keys(normalized: &str) -> Vec<String> {
    let without_periods = normalized.replace('.', "");
    let compact = without_periods.replace(' ', "");
    let mut keys = vec![normalized.to_owned()];
    for key in [without_periods, compact] {
        if !keys.contains(&key) {
            keys.push(key);
        }
    }
    keys
}

/// Whether `term` ends in a space followed by a number.
fn ends_with_spaced_number(term: &str) -> bool {
    let name = term.trim_end_matches(|character: char| character.is_ascii_digit());
    name.len() < term.len() && name.ends_with(' ')
}

/// Rewrites a spelled-out, ordinal, or Roman leading book number as a digit.
fn leading_ordinal_term(normalized: &str) -> Option<String> {
    const ORDINALS: &[(&str, u8)] = &[
        ("first", 1),
        ("second", 2),
        ("third", 3),
        ("fourth", 4),
        ("1st", 1),
        ("2nd", 2),
        ("3rd", 3),
        ("4th", 4),
        ("iii", 3),
        ("ii", 2),
        ("iv", 4),
        ("i", 1),
    ];
    ORDINALS.iter().find_map(|&(prefix, number)| {
        let rest = normalized.strip_prefix(prefix)?;
        let rest = rest.strip_prefix('.').unwrap_or(rest);
        let name = rest.trim_start_matches(' ');
        (name.len() < rest.len() && !name.is_empty()).then(|| format!("{number} {name}"))
    })
}

/// Return every bundled automatic-detection alias that can resolve to
/// distinct books.
///
/// Keys use the parser's case-folded, period-free, whitespace-free lookup
/// form. Books retain canonical order, making the result deterministic.
#[must_use]
pub fn auto_language_collisions() -> &'static BTreeMap<String, Vec<Book>> {
    static COLLISIONS: OnceLock<BTreeMap<String, Vec<Book>>> = OnceLock::new();
    COLLISIONS.get_or_init(|| {
        let mut collisions = BTreeMap::new();
        for (alias, candidates) in bundled_index() {
            let mut books = candidates
                .iter()
                .map(BookCandidate::book)
                .collect::<Vec<_>>();
            books.sort_unstable();
            books.dedup();
            // Each collision is listed once, under its compact spelling.
            if books.len() > 1 && !alias.contains([' ', '.']) {
                collisions.insert(alias.clone(), books);
            }
        }
        collisions
    })
}

/// Characters in a book term that are neither whitespace nor periods.
pub(crate) fn significant_len(term: &str) -> usize {
    term.chars()
        .filter(|character| !character.is_whitespace() && *character != '.')
        .count()
}

fn longest_bundled_alias() -> usize {
    static LONGEST: OnceLock<usize> = OnceLock::new();
    *LONGEST.get_or_init(|| {
        bundled_index()
            .keys()
            .map(|key| significant_len(key))
            .max()
            .unwrap_or(0)
    })
}

/// Every bundled alias under each of its spellings, in registration order:
/// English names, codes and aliases, then each language's names and
/// abbreviations.
fn bundled_index() -> &'static HashMap<String, Vec<BookCandidate>> {
    static INDEX: OnceLock<HashMap<String, Vec<BookCandidate>>> = OnceLock::new();
    INDEX.get_or_init(|| {
        let mut index: HashMap<String, Vec<BookCandidate>> = HashMap::new();
        for &book in Book::ALL {
            for alias in [book.full_name(), book.abbreviation()] {
                register_bundled_alias(&mut index, alias, book, Language::English);
            }
        }
        for &(alias, book) in COMMON_ENGLISH_ALIASES {
            register_bundled_alias(&mut index, alias, book, Language::English);
        }
        for &language in AUTO_LANGUAGE_PRECEDENCE {
            if let Some(books) = localized_aliases(language) {
                for record in books {
                    for alias in record.all_aliases() {
                        register_bundled_alias(&mut index, alias, record.book, language);
                    }
                }
            }
        }
        index
    })
}

fn register_bundled_alias(
    index: &mut HashMap<String, Vec<BookCandidate>>,
    alias: &str,
    book: Book,
    language: Language,
) {
    let normalized = normalize_alias(alias);
    if normalized.is_empty() {
        return;
    }
    for key in alias_keys(&normalized) {
        let candidates = index.entry(key).or_default();
        // The first alias registered for a book and language names it.
        if !candidates
            .iter()
            .any(|existing| existing.book == book && existing.language == Some(language))
        {
            candidates.push(BookCandidate {
                book,
                alias: Arc::from(alias),
                language: Some(language),
                custom: false,
            });
        }
    }
}

// Common English names and abbreviations supplement the compact codes. This
// table is generated from `english_aliases` in data/reference-data.json by
// tools/generate_data.py; edit the data instead. Typed `Jn` is John here;
// Jonah is `Jon`, and its earlier compact code `jn` is only read from stored data.
const COMMON_ENGLISH_ALIASES: &[(&str, Book)] = &[
    ("Gen", Book::Genesis),
    ("Ge", Book::Genesis),
    ("Exod", Book::Exodus),
    ("Exo", Book::Exodus),
    ("Lev", Book::Leviticus),
    ("Num", Book::Numbers),
    ("Nu", Book::Numbers),
    ("Deut", Book::Deuteronomy),
    ("Deu", Book::Deuteronomy),
    ("Josh", Book::Joshua),
    ("Jos", Book::Joshua),
    ("Judg", Book::Judges),
    ("Jdg", Book::Judges),
    ("Ru", Book::Ruth),
    ("1 Sam", Book::FirstSamuel),
    ("1 Sa", Book::FirstSamuel),
    ("2 Sam", Book::SecondSamuel),
    ("2 Sa", Book::SecondSamuel),
    ("1 Kings", Book::FirstKings),
    ("1 Kgs", Book::FirstKings),
    ("1 Kin", Book::FirstKings),
    ("1 Ki", Book::FirstKings),
    ("2 Kings", Book::SecondKings),
    ("2 Kgs", Book::SecondKings),
    ("2 Kin", Book::SecondKings),
    ("2 Ki", Book::SecondKings),
    ("1 Chr", Book::FirstChronicles),
    ("1 Chron", Book::FirstChronicles),
    ("2 Chr", Book::SecondChronicles),
    ("2 Chron", Book::SecondChronicles),
    ("Neh", Book::Nehemiah),
    ("Est", Book::Esther),
    ("Esth", Book::Esther),
    ("Psalm", Book::Psalms),
    ("Psa", Book::Psalms),
    ("Pss", Book::Psalms),
    ("Prov", Book::Proverbs),
    ("Pro", Book::Proverbs),
    ("Eccl", Book::Ecclesiastes),
    ("Eccles", Book::Ecclesiastes),
    ("Ecc", Book::Ecclesiastes),
    ("Qoheleth", Book::Ecclesiastes),
    ("Qoh", Book::Ecclesiastes),
    ("Song", Book::SongOfSolomon),
    ("Song of Songs", Book::SongOfSolomon),
    ("Canticles", Book::SongOfSolomon),
    ("Cant", Book::SongOfSolomon),
    ("Isa", Book::Isaiah),
    ("Jer", Book::Jeremiah),
    ("Lam", Book::Lamentations),
    ("Ezek", Book::Ezekiel),
    ("Ezk", Book::Ezekiel),
    ("Eze", Book::Ezekiel),
    ("Dan", Book::Daniel),
    ("Hos", Book::Hosea),
    ("Obad", Book::Obadiah),
    ("Oba", Book::Obadiah),
    ("Jnh", Book::Jonah),
    ("Mic", Book::Micah),
    ("Nah", Book::Nahum),
    ("Hab", Book::Habakkuk),
    ("Zeph", Book::Zephaniah),
    ("Zep", Book::Zephaniah),
    ("Hag", Book::Haggai),
    ("Zech", Book::Zechariah),
    ("Zec", Book::Zechariah),
    ("Mal", Book::Malachi),
    ("Matt", Book::Matthew),
    ("Mat", Book::Matthew),
    ("Mar", Book::Mark),
    ("Mrk", Book::Mark),
    ("Luk", Book::Luke),
    ("Joh", Book::John),
    ("Jhn", Book::John),
    ("Jn", Book::John),
    ("Ac", Book::Acts),
    ("Acts of the Apostles", Book::Acts),
    ("Rom", Book::Romans),
    ("Ro", Book::Romans),
    ("1 Cor", Book::FirstCorinthians),
    ("2 Cor", Book::SecondCorinthians),
    ("Gal", Book::Galatians),
    ("Ephes", Book::Ephesians),
    ("Phil", Book::Philippians),
    ("Php", Book::Philippians),
    ("Col", Book::Colossians),
    ("1 Thess", Book::FirstThessalonians),
    ("1 Thes", Book::FirstThessalonians),
    ("1 Th", Book::FirstThessalonians),
    ("2 Thess", Book::SecondThessalonians),
    ("2 Thes", Book::SecondThessalonians),
    ("2 Th", Book::SecondThessalonians),
    ("1 Tim", Book::FirstTimothy),
    ("1 Ti", Book::FirstTimothy),
    ("2 Tim", Book::SecondTimothy),
    ("2 Ti", Book::SecondTimothy),
    ("Tit", Book::Titus),
    ("Phlm", Book::Philemon),
    ("Philem", Book::Philemon),
    ("Heb", Book::Hebrews),
    ("Jas", Book::James),
    ("Jam", Book::James),
    ("1 Pet", Book::FirstPeter),
    ("1 Pt", Book::FirstPeter),
    ("2 Pet", Book::SecondPeter),
    ("2 Pt", Book::SecondPeter),
    ("1 John", Book::FirstJohn),
    ("1 Jn", Book::FirstJohn),
    ("1 Jhn", Book::FirstJohn),
    ("1 Joh", Book::FirstJohn),
    ("2 John", Book::SecondJohn),
    ("2 Jn", Book::SecondJohn),
    ("2 Jhn", Book::SecondJohn),
    ("2 Joh", Book::SecondJohn),
    ("3 John", Book::ThirdJohn),
    ("3 Jn", Book::ThirdJohn),
    ("3 Jhn", Book::ThirdJohn),
    ("3 Joh", Book::ThirdJohn),
    ("Rev", Book::Revelation),
    ("Rv", Book::Revelation),
    ("Revelations", Book::Revelation),
    ("Apocalypse", Book::Revelation),
    ("Apoc", Book::Revelation),
    ("Tob", Book::Tobit),
    ("Jth", Book::Judith),
    ("Wis", Book::Wisdom),
    ("Wisdom of Solomon", Book::Wisdom),
    ("Ecclesiasticus", Book::Sirach),
    ("Ecclus", Book::Sirach),
    ("1 Macc", Book::FirstMaccabees),
    ("1 Mac", Book::FirstMaccabees),
    ("2 Macc", Book::SecondMaccabees),
    ("2 Mac", Book::SecondMaccabees),
    ("Additions to Esther", Book::EstherAdditions),
    ("Add Esth", Book::EstherAdditions),
    ("Song of the Three", Book::DanielSongOfThree),
    ("Song of Three", Book::DanielSongOfThree),
    ("Prayer of Azariah", Book::DanielSongOfThree),
    ("Susanna", Book::DanielSusanna),
    ("Sus", Book::DanielSusanna),
    ("Bel and the Dragon", Book::DanielBelAndTheDragon),
    ("Bel", Book::DanielBelAndTheDragon),
    ("1 Esd", Book::FirstEsdras),
    ("1 Esdr", Book::FirstEsdras),
    ("2 Esd", Book::SecondEsdras),
    ("2 Esdr", Book::SecondEsdras),
    ("Pr Man", Book::PrayerOfManasseh),
    ("Ps 151", Book::Psalm151),
    ("3 Macc", Book::ThirdMaccabees),
    ("3 Mac", Book::ThirdMaccabees),
    ("4 Macc", Book::FourthMaccabees),
    ("4 Mac", Book::FourthMaccabees),
];

#[cfg(test)]
#[path = "../tests/unit/parser.rs"]
mod tests;

pub(crate) fn is_verse_token(token: &str) -> bool {
    let digits = token
        .strip_suffix(|letter: char| letter.is_ascii_alphabetic())
        .unwrap_or(token);
    !digits.is_empty() && digits.bytes().all(|byte| byte.is_ascii_digit())
}

pub(crate) fn parse_verse_token(token: &str) -> Result<(u16, Option<char>), ParseError> {
    if !is_verse_token(token) {
        return Err(ParseError::new(
            ParseErrorKind::PatternMismatch,
            "invalid verse label",
        ));
    }
    let subdivision = token
        .chars()
        .next_back()
        .filter(char::is_ascii_alphabetic)
        .map(|c| c.to_ascii_lowercase());
    let digits = if subdivision.is_some() {
        &token[..token.len() - 1]
    } else {
        token
    };
    Ok((
        parse_number(digits, "verse", MAX_VERSE_NUMBER)?,
        subdivision,
    ))
}
