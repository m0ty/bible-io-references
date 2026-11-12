use bible_io_references::*;

#[test]
fn every_book_and_letter_round_trips() {
    for &book in Book::ALL {
        for letter in 'a'..='z' {
            let verse = VerseRef::new(book, 1, 999)
                .unwrap()
                .with_subdivision(Some(letter))
                .unwrap();
            assert_eq!(
                reference_from_osis_identifier(&verse.osis_identifier()).unwrap(),
                Reference::Verse(verse)
            );
            assert_eq!(
                reference_from_usfm_identifier(&verse.usfm_identifier()).unwrap(),
                Reference::Verse(verse)
            );
        }
    }
}

#[test]
fn copies_preserve_subdivision_and_ordering() {
    let plain = VerseRef::new(Book::John, 1, 5).unwrap();
    let divided = plain.with_subdivision(Some('a')).unwrap();
    assert!(plain < divided);
    assert_eq!(divided.with_chapter(2).unwrap().subdivision(), Some('a'));
    assert_eq!(divided.with_verse(6).unwrap().subdivision(), Some('a'));
    assert_eq!(divided.with_subdivision(None).unwrap(), plain);
    assert!(plain.with_subdivision(Some('A')).is_err());
    assert!(plain.with_subdivision(Some('α')).is_err());
    assert!(VerseRange::new(plain, divided).is_ok());
    assert!(VerseRange::new(divided, plain).is_err());
}

#[test]
fn malformed_identifier_tokens_return_errors_without_panicking() {
    for token in ["a", "!", "!a", "5!A", "5!ab", "5a", "5!1"] {
        assert!(reference_from_osis_identifier(&format!("John.1.{token}")).is_err());
    }
}

#[test]
fn labels_preserve_source_and_validate_location() {
    let source = " ٥Ａ–٦b ";
    let label = VerseLabel::parse(source).unwrap();
    assert_eq!(label.source(), source);
    assert_eq!(label.to_string(), "5a-6b");
    assert_ne!(label, VerseLabel::parse("5a-6b").unwrap());
    assert_eq!(label.start_verse(), 5);
    assert_eq!(label.start_subdivision(), Some('a'));
    assert_eq!(label.end_verse(), Some(6));
    assert_eq!(label.end_subdivision(), Some('b'));
    assert!(label.is_combined());
    assert!(label.to_reference(Book::John, 0).is_err());
    assert!(VerseLabel::try_parse("bad").is_none());
}

#[cfg(feature = "serde")]
#[test]
fn json_rejects_invalid_subdivisions_and_preserves_old_shapes() {
    let plain = VerseRef::new(Book::John, 1, 5).unwrap();
    assert_eq!(
        serde_json::to_value(plain).unwrap(),
        serde_json::json!({"type":"verse","book":"jo","chapter":1,"verse":5})
    );
    for suffix in ["", "A", "ab", "1", "α", "a\n"] {
        let value = serde_json::json!({"type":"verse","book":"jo","chapter":1,"verse":5,"subdivision":suffix});
        assert!(serde_json::from_value::<VerseRef>(value).is_err());
    }
}
