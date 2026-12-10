//! Evaluate a cross-package parity corpus with this crate.
//!
//! Usage, from packages/rust:
//! `cargo run --release --features serde --example parity -- CORPUS OUTPUT`
//!
//! Writes one JSON result per corpus line in the shared result shape
//! (tools/parity/README.md at the repository root). UTF-8 byte offsets are
//! converted to UTF-16 code units so that every package reports the same
//! numbers. Lines whose text has unpaired UTF-16 surrogates cannot be a Rust
//! string and are answered with `{"skip": ...}`.

use bible_io_references::normalize::{normalize_detailed, normalize_for_parsing};
use bible_io_references::*;
use serde_json::{Value, json};
use std::collections::HashMap;
use std::panic::{AssertUnwindSafe, catch_unwind};
use std::{env, fs, process};

fn language(value: &Value) -> Option<Language> {
    value
        .as_str()
        .map(|code| code.parse().expect("corpus language"))
}

fn book(code: &Value) -> Book {
    code.as_str().unwrap().parse().expect("corpus book code")
}

fn build_parser(config: &Value) -> ReferenceParser {
    let mut builder = ReferenceParser::builder();
    if let Some(aliases) = config["aliases"].as_object() {
        for (alias, code) in aliases {
            builder = builder.alias(alias, book(code));
        }
    }
    if let Some(languages) = config["aliasesByLanguage"].as_object() {
        for (code, aliases) in languages {
            let code: Language = code.parse().expect("corpus language");
            for (alias, book_code) in aliases.as_object().unwrap() {
                builder = builder.language_alias(code, alias, book(book_code));
            }
        }
    }
    if let Some(preferred) = config["preferred"].as_array() {
        builder = builder.preferred_languages(preferred.iter().map(|code| language(code).unwrap()));
    }
    if config["ambiguity"] == "reject" {
        builder = builder.ambiguity_policy(AmbiguityPolicy::Reject);
    }
    builder.build().expect("corpus parser configuration")
}

/// UTF-16 offset of every UTF-8 byte offset in `text` (and of its end).
fn utf16_offsets(text: &str) -> Vec<usize> {
    let mut offsets = vec![0; text.len() + 1];
    let mut units = 0;
    for (index, character) in text.char_indices() {
        for byte in 0..character.len_utf8() {
            offsets[index + byte] = units;
        }
        units += character.len_utf16();
    }
    offsets[text.len()] = units;
    offsets
}

fn outcome<T: serde::Serialize + ToString>(result: Result<Parsed<T>, ParseError>) -> Value {
    match result {
        Ok(parsed) => {
            let (value, metadata) = parsed.into_parts();
            json!({"value": value, "display": value.to_string(), "meta": metadata})
        }
        Err(error) => json!({"error": error.code()}),
    }
}

fn evaluate(case: &Value, parsers: &mut HashMap<String, ReferenceParser>) -> Value {
    let text = case["text"].as_str().unwrap();
    let language = language(&case["language"]);
    let parser = match case.get("config") {
        Some(config) if !config.is_null() => parsers
            .entry(config.to_string())
            .or_insert_with(|| build_parser(config))
            .clone(),
        _ => ReferenceParser::new(),
    };
    let language_or_auto = language.unwrap_or(Language::Auto);
    match case["op"].as_str().unwrap() {
        "ref" => outcome(parser.parse_detailed_with_language(text, language_or_auto)),
        "verse" => outcome(parser.parse_verse_detailed_with_language(text, language_or_auto)),
        "range" => outcome(parser.parse_range_detailed_with_language(text, language_or_auto)),
        "book" => json!(
            parser
                .try_parse_book_with_language(text, language_or_auto)
                .map(Book::abbreviation)
        ),
        "passage" => {
            let mut passage_parser = PassageParser::from_reference_parser(parser);
            if let Some(single) = case["single"].as_array() {
                passage_parser = passage_parser.with_single_chapter_books(single.iter().map(book));
            }
            let mut result =
                outcome(passage_parser.parse_detailed_with_language(text, language_or_auto));
            if result.get("value").is_some() {
                let passage = passage_parser
                    .parse_with_language(text, language_or_auto)
                    .unwrap();
                result["osis"] = json!(passage.osis_identifier());
                result["usfm"] = json!(passage.usfm_identifier());
            }
            result
        }
        "extract" => {
            let mut extractor =
                ReferenceExtractor::from_parser(PassageParser::from_reference_parser(parser))
                    .with_include_bare_books(case["bare"].as_bool().unwrap());
            // Windows count characters here and UTF-16 units elsewhere; the
            // two differ only for characters outside the basic plane.
            if case["behind"].is_u64() && text.chars().any(|character| character.len_utf16() > 1) {
                return json!({"skip": "search windows count characters, not UTF-16 units"});
            }
            if let Some(behind) = case["behind"].as_u64() {
                extractor = extractor
                    .with_max_lookbehind(behind as usize)
                    .unwrap()
                    .with_max_lookahead(case["ahead"].as_u64().unwrap() as usize)
                    .unwrap();
            }
            let offsets = utf16_offsets(text);
            Value::Array(
                extractor
                    .extract_with_language(text, language_or_auto)
                    .iter()
                    .map(|found| {
                        json!({
                            "start": offsets[found.start()],
                            "end": offsets[found.end()],
                            "source": found.source_text(),
                            "value": found.passage(),
                            "meta": found.metadata(),
                        })
                    })
                    .collect(),
            )
        }
        "format" => {
            let passage = match Passage::parse(text) {
                Ok(passage) => passage,
                Err(error) => return json!({"error": error.code()}),
            };
            let style = if case["style"] == "short" {
                BookNameStyle::Short
            } else {
                BookNameStyle::Long
            };
            json!(
                ReferenceFormatter::for_language(language.unwrap())
                    .with_book_name_style(style)
                    .with_compact_ranges(case["compact"].as_bool().unwrap())
                    .format_passage(&passage)
                    .to_string()
            )
        }
        "lang" => json!(text.parse::<Language>().ok().map(Language::code)),
        "norm" => {
            let detailed = normalize_detailed(text);
            let offsets = utf16_offsets(text);
            let normalized = detailed.normalized();
            let spans = detailed.source_spans();
            let mut result = Vec::new();
            // One span per UTF-16 code unit of the normalized text.
            for (index, character) in normalized.char_indices() {
                let span = spans[index];
                for _ in 0..character.len_utf16() {
                    result.push(json!([offsets[span.start()], offsets[span.end()]]));
                }
            }
            json!({"text": normalized, "spans": result})
        }
        "osis" | "usfm" => {
            let parsed = if case["op"] == "osis" {
                reference_from_osis_identifier(text)
            } else {
                reference_from_usfm_identifier(text)
            };
            match parsed {
                Ok(reference) => json!(reference),
                Err(_) => json!({"error": "format"}),
            }
        }
        "label" => match VerseLabel::parse(text) {
            Err(error) => json!({"error": error.code()}),
            Ok(label) => match label.to_reference(Book::John, 1) {
                Err(error) => json!({"error": error.code()}),
                Ok(reference) => json!({
                    "display": label.to_string(),
                    "combined": label.is_combined(),
                    "reference": reference,
                    "normalized": normalize_for_parsing(text),
                }),
            },
        },
        op => panic!("unknown op {op}"),
    }
}

fn main() {
    let arguments: Vec<String> = env::args().skip(1).collect();
    if arguments.len() != 2 {
        eprintln!("usage: parity CORPUS OUTPUT");
        process::exit(64);
    }
    std::panic::set_hook(Box::new(|_| {}));
    let corpus = fs::read_to_string(&arguments[0]).expect("readable corpus");
    let mut parsers = HashMap::new();
    let mut output = String::new();
    let mut count = 0;
    for line in corpus.split('\n').filter(|line| !line.is_empty()) {
        let result = match serde_json::from_str::<Value>(line) {
            Err(_) => json!({"skip": "text is not valid Unicode (unpaired surrogate)"}),
            Ok(case) => catch_unwind(AssertUnwindSafe(|| evaluate(&case, &mut parsers)))
                .unwrap_or_else(|panic| {
                    let message = panic
                        .downcast_ref::<String>()
                        .cloned()
                        .or_else(|| panic.downcast_ref::<&str>().map(|s| (*s).to_owned()))
                        .unwrap_or_default();
                    json!({"crash": message})
                }),
        };
        output.push_str(&result.to_string());
        output.push('\n');
        count += 1;
    }
    fs::write(&arguments[1], output).expect("writable output");
    eprintln!("{count} cases evaluated");
}
