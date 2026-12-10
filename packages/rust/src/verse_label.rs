//! Exact source labels for individual translation entries.

use crate::{Book, ParseError, ParseErrorKind, Reference, VerseRange, VerseRef};
use core::{fmt, str::FromStr};

/// One translation entry's source spelling and normalized verse endpoints.
#[derive(Clone, Debug, Eq, Hash, PartialEq)]
pub struct VerseLabel {
    source: String,
    start: (u16, Option<char>),
    end: Option<(u16, Option<char>)>,
}

impl VerseLabel {
    /// Parse a label while retaining the exact original spelling.
    pub fn parse(source: &str) -> Result<Self, ParseError> {
        let normalized = crate::normalize::normalize_for_parsing(source);
        if normalized.is_empty() {
            return Err(ParseError::new(
                ParseErrorKind::EmptyReference,
                "empty verse label",
            ));
        }
        // The whole label must be well formed before any number is judged.
        let mut parts = normalized.split('-').map(str::trim);
        let start_token = parts.next().unwrap_or_default();
        let end_token = parts.next();
        if parts.next().is_some()
            || !crate::parser::is_verse_token(start_token)
            || end_token.is_some_and(|token| !crate::parser::is_verse_token(token))
        {
            return Err(ParseError::new(
                ParseErrorKind::PatternMismatch,
                "invalid verse label",
            ));
        }
        let start = crate::parser::parse_verse_token(start_token)?;
        let end = end_token
            .map(crate::parser::parse_verse_token)
            .transpose()?;
        if end.is_some_and(|end| start >= end) {
            return Err(ParseError::new(
                ParseErrorKind::SameBookRangeNotAscending,
                "label end must follow start",
            ));
        }
        Ok(Self {
            source: source.to_owned(),
            start,
            end,
        })
    }

    /// Parse without retaining a failure diagnostic.
    #[must_use]
    pub fn try_parse(source: &str) -> Option<Self> {
        Self::parse(source).ok()
    }
    /// Return the exact original label.
    #[must_use]
    pub fn source(&self) -> &str {
        &self.source
    }
    /// Return the first verse number.
    #[must_use]
    pub const fn start_verse(&self) -> u16 {
        self.start.0
    }
    /// Return the first subdivision.
    #[must_use]
    pub const fn start_subdivision(&self) -> Option<char> {
        self.start.1
    }
    /// Return the last verse number for a combined label.
    #[must_use]
    pub fn end_verse(&self) -> Option<u16> {
        self.end.map(|end| end.0)
    }
    /// Return the last subdivision.
    #[must_use]
    pub fn end_subdivision(&self) -> Option<char> {
        self.end.and_then(|end| end.1)
    }
    /// Whether this entry combines more than one endpoint.
    #[must_use]
    pub const fn is_combined(&self) -> bool {
        self.end.is_some()
    }
    /// Resolve the normalized label within a checked book/chapter location.
    pub fn to_reference(&self, book: Book, chapter: u16) -> Result<Reference, ParseError> {
        let build = |(verse, subdivision)| {
            VerseRef::new(book, chapter, verse)
                .map_err(|error| {
                    ParseError::new(ParseErrorKind::NumericTokenOutOfRange, error.to_string())
                })?
                .with_subdivision(subdivision)
        };
        let start = build(self.start)?;
        match self.end {
            None => Ok(Reference::Verse(start)),
            Some(end) => VerseRange::new(start, build(end)?)
                .map(Reference::Range)
                .map_err(|error| {
                    ParseError::new(ParseErrorKind::SameBookRangeNotAscending, error.to_string())
                }),
        }
    }
}

impl FromStr for VerseLabel {
    type Err = ParseError;
    fn from_str(source: &str) -> Result<Self, Self::Err> {
        Self::parse(source)
    }
}
impl fmt::Display for VerseLabel {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "{}{}",
            self.start.0,
            self.start.1.map(|c| c.to_string()).unwrap_or_default()
        )?;
        if let Some(end) = self.end {
            write!(
                f,
                "-{}{}",
                end.0,
                end.1.map(|c| c.to_string()).unwrap_or_default()
            )?;
        }
        Ok(())
    }
}

#[cfg(feature = "serde")]
impl serde::Serialize for VerseLabel {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        use serde::ser::SerializeStruct;
        let mut state = serializer.serialize_struct("VerseLabel", 1)?;
        state.serialize_field("label", self.source())?;
        state.end()
    }
}
#[cfg(feature = "serde")]
impl<'de> serde::Deserialize<'de> for VerseLabel {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        #[derive(serde::Deserialize)]
        struct Wire {
            label: String,
        }
        Self::parse(&Wire::deserialize(deserializer)?.label).map_err(serde::de::Error::custom)
    }
}
