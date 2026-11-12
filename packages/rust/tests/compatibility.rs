//! Run the language-neutral contract with native public APIs.
#![cfg(feature = "serde")]

use bible_io_references::*;
use serde_json::{Value, json};
use std::{fs, path::Path};

fn execute(case: &Value) -> Result<Value, String> {
    let args = &case["input"];
    let text = args["text"].as_str().unwrap();
    let language: Language = args["language"].as_str().unwrap_or("auto").parse().unwrap();
    let mut builder = ReferenceParser::builder();
    if let Some(aliases) = args["aliases"].as_object() {
        for (alias, book) in aliases {
            builder = builder.alias(alias, book.as_str().unwrap().parse().unwrap());
        }
    }
    if args["ambiguity"] == "reject" {
        builder = builder.ambiguity_policy(AmbiguityPolicy::Reject);
    }
    let parser = builder.build().unwrap();
    let failure = |error: ParseError| error.code().to_owned();
    match case["operation"].as_str().unwrap() {
        "parse_reference" => {
            let reference = parser
                .parse_with_language(text, language)
                .map_err(failure)?;
            let value = serde_json::to_value(reference).unwrap();
            assert_eq!(
                serde_json::from_value::<Reference>(value.clone()).unwrap(),
                reference
            );
            Ok(
                json!({"value": value, "display": reference.to_string(), "osis": reference.osis_identifier(), "usfm": reference.usfm_identifier()}),
            )
        }
        "parse_passage" => {
            let passage = PassageParser::from_reference_parser(parser)
                .parse_with_language(text, language)
                .map_err(failure)?;
            let value = serde_json::to_value(&passage).unwrap();
            assert_eq!(
                serde_json::from_value::<Passage>(value.clone()).unwrap(),
                passage
            );
            Ok(
                json!({"value": value, "display": passage.to_string(), "osis": passage.osis_identifier(), "usfm": passage.usfm_identifier()}),
            )
        }
        "format_reference" => {
            let reference = parser
                .parse_with_language(text, language)
                .map_err(failure)?;
            let language = args["output_language"]
                .as_str()
                .unwrap_or("en")
                .parse()
                .unwrap();
            let style = if args["style"] == "short" {
                BookNameStyle::Short
            } else {
                BookNameStyle::Long
            };
            let formatter = ReferenceFormatter::for_language(language)
                .with_book_name_style(style)
                .with_compact_ranges(args["compact"].as_bool().unwrap_or(true));
            Ok(json!(formatter.format_reference(reference).to_string()))
        }
        "book_lookup" => {
            let book = parser
                .parse_book_with_language(text, language)
                .map_err(failure)?;
            Ok(
                json!({"code":book.abbreviation(), "name":book.full_name(), "osis":book.osis(), "usfm":book.usfm()}),
            )
        }
        "identifier" => {
            let result = if args["format"] == "osis" {
                reference_from_osis_identifier(text)
            } else {
                reference_from_usfm_identifier(text)
            };
            result
                .map(|reference| serde_json::to_value(reference).unwrap())
                .map_err(|_| "invalid_identifier".to_owned())
        }
        "normalize" => Ok(json!(normalize::normalize(text))),
        "extract" => Ok(json!(
            ReferenceExtractor::new()
                .extract(text)
                .iter()
                .map(|found| json!({"source":found.source_text(), "value":found.passage()}))
                .collect::<Vec<_>>()
        )),
        "verse_label" => {
            let label = VerseLabel::parse(text).map_err(failure)?;
            let book = args["book"].as_str().unwrap_or("jo").parse().unwrap();
            let reference = label
                .to_reference(book, args["chapter"].as_u64().unwrap_or(1) as u16)
                .map_err(failure)?;
            let value = serde_json::to_value(&label).unwrap();
            assert_eq!(
                serde_json::from_value::<VerseLabel>(value.clone()).unwrap(),
                label
            );
            Ok(json!({"value":value, "display":label.to_string(), "reference":reference}))
        }
        operation => panic!("Unknown operation {operation}"),
    }
}

#[test]
fn shared_compatibility() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tests/fixtures");
    if !root.exists() {
        assert!(
            !root
                .parent()
                .unwrap()
                .parent()
                .unwrap()
                .join("spec/VERSION")
                .exists(),
            "Shared fixtures missing"
        );
        eprintln!(
            "Shared compatibility requires a monorepo checkout; native tests remain available"
        );
        return;
    }
    let mut files = fs::read_dir(root)
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .filter(|path| path.extension().is_some_and(|ext| ext == "json"))
        .collect::<Vec<_>>();
    files.sort();
    let mut failures = Vec::new();
    let mut count = 0;
    for path in files {
        for case in serde_json::from_str::<Vec<Value>>(&fs::read_to_string(path).unwrap()).unwrap()
        {
            count += 1;
            let actual = execute(&case);
            let valid = if let Some(error) = case["expected_error"].as_str() {
                match &actual {
                    Err(actual) => {
                        error == actual
                            || (error == "invalid_reference" && actual != "invalid_identifier")
                    }
                    Ok(_) => false,
                }
            } else {
                actual
                    .as_ref()
                    .is_ok_and(|value| value == &case["expected"])
            };
            if !valid {
                failures.push(format!(
                    "Rust {} expected {} actual {actual:?}",
                    case["id"],
                    case.get("expected_error").unwrap_or(&case["expected"])
                ));
            }
        }
    }
    assert!(count > 0, "Shared fixture collection is empty");
    assert!(failures.is_empty(), "{}", failures.join("\n"));
    println!("Rust: {count} shared compatibility cases passed");
}
