from bible_io_references.bible_book_enums import BibleBookEnum
from bible_io_references.languages import (
    BOOK_ABBREVIATIONS_BY_LANGUAGE,
    BOOK_NAMES_BY_LANGUAGE,
    DOCUMENTED_LANGUAGE_TERM_COLLISIONS,
    arabic,
    audit_language_terms,
    german,
    korean,
)
from bible_io_references import BibleLanguageEnum, ReferenceParser
import pytest


def _complete_term_table(prefix: str) -> dict[BibleBookEnum, tuple[str, ...]]:
    return {book: (f"{prefix}_{book.name}",) for book in BibleBookEnum}


def _build_minimal_complete_tables() -> tuple[
    dict[str, dict[BibleBookEnum, tuple[str, ...]]],
    dict[str, dict[BibleBookEnum, tuple[str, ...]]],
]:
    return {"xx": _complete_term_table("name")}, {"xx": _complete_term_table("abbr")}


def test_builtin_language_tables_have_no_blocking_quality_issues():
    report = audit_language_terms()

    assert report.collisions == ()
    assert {
        (issue.language_code, issue.key) for issue in report.documented_collisions
    } == set(DOCUMENTED_LANGUAGE_TERM_COLLISIONS)
    assert {issue.normalization for issue in report.documented_collisions} == {
        "direct",
        "no_period",
        "compact",
    }
    assert report.empty_terms == ()
    assert report.non_canonical_whitespace_terms == ()
    assert report.missing_name_entries == ()
    assert report.missing_abbreviation_entries == ()
    assert not report.has_blocking_issues


def test_every_registered_localized_name_and_abbreviation_parses() -> None:
    checked = 0
    for code, names in BOOK_NAMES_BY_LANGUAGE.items():
        language = BibleLanguageEnum.from_str(code)
        abbreviations = BOOK_ABBREVIATIONS_BY_LANGUAGE[code]
        for source in (names, abbreviations):
            for expected_book, terms in source.items():
                for term in terms:
                    parsed = ReferenceParser.standard.parse_book_detailed(
                        term,
                        language=language,
                    )
                    documented = DOCUMENTED_LANGUAGE_TERM_COLLISIONS.get(
                        (code, " ".join(term.split()).casefold())
                    )
                    if documented is None:
                        assert parsed.value is expected_book, (code, term)
                    else:
                        assert parsed.value in documented
                        assert {
                            parsed.metadata.book_matches[0].selected.book,
                            *(
                                item.book
                                for item in parsed.metadata.book_matches[0].alternatives
                            ),
                        } == set(documented)
                    checked += 1

    assert checked >= 6_000


def test_public_language_registries_are_immutable() -> None:
    with pytest.raises(TypeError):
        BOOK_NAMES_BY_LANGUAGE["xx"] = {}  # type: ignore[index]
    with pytest.raises(TypeError):
        BOOK_ABBREVIATIONS_BY_LANGUAGE["es"][BibleBookEnum.John] = (  # type: ignore[index]
            "changed",
        )


def test_dart_1_1_language_terms_are_preserved_before_python_supplements():
    assert tuple(arabic.BOOK_NAMES[BibleBookEnum.Mark])[:3] == (
        "مرقس",
        "إنجيل مرقس",
        "مر",
    )
    assert tuple(arabic.BOOK_NAMES[BibleBookEnum.John])[:3] == (
        "يوحنا",
        "إنجيل يوحنا",
        "يو",
    )

    expected_arabic_abbreviations = {
        BibleBookEnum.Isaiah: {"أش"},
        BibleBookEnum.Jeremiah: {"أر"},
        BibleBookEnum.Zephaniah: {"ص"},
        BibleBookEnum.Malachi: {"مل"},
        BibleBookEnum.Galatians: {"الرسالة إلى أهل غلاطية"},
        BibleBookEnum.Judith: {"يهو"},
        BibleBookEnum.FirstMaccabees: {"1 المكابيين"},
        BibleBookEnum.SecondMaccabees: {"2 المكابيين"},
        BibleBookEnum.ThirdMaccabees: {"3 المكابيين"},
        BibleBookEnum.FourthMaccabees: {"4 المكابيين"},
        BibleBookEnum.EstherAdditions: {"أستير (اليونانية)", "أس+"},
        BibleBookEnum.DanielSongOfThree: {"دا+"},
        BibleBookEnum.DanielSusanna: {"سوس"},
        BibleBookEnum.DanielBelAndTheDragon: {"بيل"},
        BibleBookEnum.FirstEsdras: {"1 عزرا", "1عز"},
        BibleBookEnum.SecondEsdras: {"2 عزرا", "2عز"},
        BibleBookEnum.PrayerOfManasseh: {"من"},
    }
    for book, expected_terms in expected_arabic_abbreviations.items():
        assert expected_terms <= set(arabic.BOOK_ABBREVIATIONS[book])

    assert tuple(german.BOOK_NAMES[BibleBookEnum.Proverbs])[:2] == (
        "Sprüche",
        "Sprüche Salomos",
    )
    assert tuple(german.BOOK_NAMES[BibleBookEnum.Romans])[:2] == (
        "Römer",
        "Römerbrief",
    )
    assert tuple(german.BOOK_NAMES[BibleBookEnum.EstherAdditions])[:2] == (
        "Zusätze zu Esther",
        "Esther (Zusätze)",
    )
    assert tuple(german.BOOK_NAMES[BibleBookEnum.DanielSongOfThree])[:2] == (
        "Gebet Asarjas",
        "Gesang der drei Männer",
    )
    assert tuple(korean.BOOK_NAMES[BibleBookEnum.Lamentations])[:1] == (
        "예레미야 애가",
    )


def test_language_term_audit_detects_exact_duplicate_terms():
    names_by_language, abbreviations_by_language = _build_minimal_complete_tables()
    names_by_language["xx"][BibleBookEnum.Genesis] = ("dup_term", "dup_term")

    report = audit_language_terms(names_by_language, abbreviations_by_language)

    assert len(report.duplicate_terms) == 1
    issue = report.duplicate_terms[0]
    assert issue.language_code == "xx"
    assert issue.source == "names"
    assert issue.book == BibleBookEnum.Genesis
    assert issue.term == "dup_term"
    assert issue.occurrences == 2
    assert not report.has_blocking_issues


def test_language_term_audit_detects_cross_book_collisions_in_lookup_forms():
    names_by_language, abbreviations_by_language = _build_minimal_complete_tables()
    abbreviations_by_language["xx"][BibleBookEnum.Genesis] = ("A.B",)
    abbreviations_by_language["xx"][BibleBookEnum.Exodus] = ("AB",)

    report = audit_language_terms(names_by_language, abbreviations_by_language)

    assert report.has_blocking_issues
    assert any(issue.normalization == "no_period" for issue in report.collisions)
    assert any(issue.normalization == "compact" for issue in report.collisions)


def test_language_term_audit_detects_whitespace_and_missing_book_entries():
    names_by_language, abbreviations_by_language = _build_minimal_complete_tables()
    names_by_language["xx"][BibleBookEnum.Genesis] = ("  term   with   spaces  ",)
    del abbreviations_by_language["xx"][BibleBookEnum.John]

    report = audit_language_terms(names_by_language, abbreviations_by_language)

    assert len(report.non_canonical_whitespace_terms) == 1
    assert len(report.missing_abbreviation_entries) == 1
    assert report.has_blocking_issues
