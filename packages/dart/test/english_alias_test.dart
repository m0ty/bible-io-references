import 'package:bible_io_references/bible_io_references.dart';
import 'package:bible_io_references/languages/english.dart';
import 'package:test/test.dart';

void main() {
  const english = BibleLanguageEnum.english;

  group('English aliases', () {
    test('common abbreviations parse with the English language selected', () {
      const expected = {
        'Gen 1:1': 'Genesis 1:1',
        'Exod 20:1': 'Exodus 20:1',
        'Deut. 6:4': 'Deuteronomy 6:4',
        'Psalm 23:1': 'Psalms 23:1',
        'Prov 3:5': 'Proverbs 3:5',
        'Song of Songs 2:1': 'Song of Solomon 2:1',
        'Isa 53:5': 'Isaiah 53:5',
        'Matt 5:3': 'Matthew 5:3',
        'Rom 8:28': 'Romans 8:28',
        '1 Cor 13:4': '1 Corinthians 13:4',
        'Phil 4:13': 'Philippians 4:13',
        '1 Thess 5:17': '1 Thessalonians 5:17',
        'Jas 1:5': 'James 1:5',
        '1 Jn 1:9': '1 John 1:9',
        'Rev 21:1': 'Revelation 21:1',
        'Ecclesiasticus 1:1': 'Sirach 1:1',
      };

      expected.forEach((input, display) {
        expect(
          Reference.parse(input, language: english).displayString,
          display,
          reason: input,
        );
        expect(
          Reference.parse(input).displayString,
          display,
          reason: '$input (auto)',
        );
      });
    });

    test('every alias resolves to its own book', () {
      englishBookAliases.forEach((book, aliases) {
        for (final alias in aliases) {
          expect(
            ReferenceParser.standard.tryParseBook(alias, language: english),
            book,
            reason: alias,
          );
        }
      });
    });

    test('aliases do not change formatting or compact codes', () {
      final verse = Reference.parse('Gen 1:1', language: english);

      expect(verse.format(), 'Genesis 1:1');
      expect(
        verse.format(bookNameStyle: ReferenceBookNameStyle.short),
        'gn 1:1',
      );
      expect(verse.toJson()['book'], 'gn');
      expect(
        Reference.parse('Sg 1:1').displayString,
        'Wisdom 1:1',
        reason: 'the French abbreviation keeps its auto-detected meaning',
      );
    });

    test('metadata reports English for an English alias', () {
      final metadata = Reference.parseResult('Rom 8:28').metadataOrNull!;

      expect(metadata.detectedLanguage, english);
      expect(metadata.bookMatches.single.selected.alias, 'Rom');
    });
  });

  group('leading book numbers', () {
    test('Roman, ordinal, and spelled-out numbers equal their digit', () {
      const expected = {
        'I John 1:9': '1 John 1:9',
        '1st John 1:9': '1 John 1:9',
        'First John 1:9': '1 John 1:9',
        'II Cor 5:17': '2 Corinthians 5:17',
        '2nd Cor. 5:17': '2 Corinthians 5:17',
        'Second Corinthians 5:17': '2 Corinthians 5:17',
        'III John 4': '3 John 1:4',
        'iv macc 1:1': '4 Maccabees 1:1',
        'II. Kings 2:11': '2 Kings 2:11',
      };

      expected.forEach((input, display) {
        expect(Passage.parse(input).displayString, display, reason: input);
      });
      expect(
        Reference.parse('III Juan 1:4', language: BibleLanguageEnum.spanish)
            .displayString,
        '3 John 1:4',
      );
    });

    test('a number is only rewritten when the numbered book exists', () {
      ReferenceParseErrorCode? codeOf(String input) =>
          Reference.parseResult(input).errorOrNull?.errorCode;

      expect(codeOf('II Mark 1:1'), ReferenceParseErrorCode.unknownBook);
      expect(codeOf('I am 3:3'), ReferenceParseErrorCode.unknownBook);
      expect(codeOf('First 3:3'), ReferenceParseErrorCode.unknownBook);
    });

    test('extraction includes the leading number', () {
      final matches = ReferenceExtractor().extract(
        'Read II Tim 3:16 and Second Peter 1:5, then I John 4:8.',
      );

      expect(
        [for (final match in matches) match.sourceText],
        ['II Tim 3:16', 'Second Peter 1:5', 'I John 4:8'],
      );
      expect(matches.last.passage.displayString, '1 John 4:8');
    });
  });

  group('lookup tables', () {
    test('language names and JSON book names resolve as before', () {
      expect(BibleLanguageEnum.parse(' ES '), BibleLanguageEnum.spanish);
      expect(BibleLanguageEnum.parse('zh-Hant'), BibleLanguageEnum.chinese);
      expect(BibleLanguageEnum.parse('fil'), BibleLanguageEnum.tagalog);
      expect(BibleLanguageEnum.parse('Global'), BibleLanguageEnum.auto);
      expect(() => BibleLanguageEnum.parse('xx'), throwsArgumentError);

      for (final book in BibleBookEnum.values) {
        for (final name in [book.abbreviation, book.name, book.fullName]) {
          expect(
            VerseRef.fromJson({
              'book': ' ${name.toUpperCase()} ',
              'chapter': 1,
              'verse': 1,
            }).book,
            book,
            reason: name,
          );
        }
      }
      expect(
        () => VerseRef.fromJson({'book': 'nope', 'chapter': 1, 'verse': 1}),
        throwsFormatException,
      );
    });

    test('Jonah is stored as jon and the earlier jn code still loads', () {
      const jonah = VerseRef(
        book: BibleBookEnum.jonah,
        chapter: 1,
        verse: 1,
      );
      expect(BibleBookEnum.jonah.abbreviation, 'jon');
      expect(jonah.toJson()['book'], 'jon');
      expect(BibleBookEnum.fromAbbreviation('jon'), BibleBookEnum.jonah);
      expect(BibleBookEnum.fromAbbreviation('jn'), BibleBookEnum.jonah);
      expect(BibleBookEnum.fromAbbreviation('jo'), BibleBookEnum.john);
      for (final code in ['jon', 'jn', 'JN']) {
        expect(
          VerseRef.fromJson({'book': code, 'chapter': 1, 'verse': 1}),
          jonah,
          reason: code,
        );
      }
      expect(
        VerseRef.fromJson({'book': 'jo', 'chapter': 1, 'verse': 1}).book,
        BibleBookEnum.john,
      );
      // Typed text is different: Jn is the usual English short form of John.
      for (final language in [
        BibleLanguageEnum.english,
        BibleLanguageEnum.auto
      ]) {
        expect(
          VerseRef.parse('Jn 3:16', language: language).book,
          BibleBookEnum.john,
        );
        expect(
          VerseRef.parse('Jon 1:1', language: language).book,
          BibleBookEnum.jonah,
        );
      }
    });

    test('very long digit-heavy input fails quickly', () {
      final input = List.filled(20000, '1').join(' ');
      final stopwatch = Stopwatch()..start();

      expect(Passage.tryParse(input), isNull);
      expect(Passage.tryParse('John $input'), isNull);
      // The unbounded book search took minutes on input of this size.
      expect(stopwatch.elapsed, lessThan(const Duration(seconds: 10)));
    });
  });
}
