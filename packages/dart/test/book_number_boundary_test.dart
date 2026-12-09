import 'package:bible_io_references/bible_io_references.dart';
import 'package:test/test.dart';

void main() {
  group('numbers after a book token', () {
    test('a spaced number is a chapter, not part of a compact alias', () {
      // `PS2` is the USFM code for Psalm 151 and must not absorb a chapter.
      expect(Passage.parse('Ps 2'), ChapterPassage(BibleBookEnum.psalms, 2));
      expect(Passage.parse('Ps 21'), ChapterPassage(BibleBookEnum.psalms, 21));
      expect(Passage.parse('Ps 23'), ChapterPassage(BibleBookEnum.psalms, 23));
      expect(Passage.parse('Ps23'), ChapterPassage(BibleBookEnum.psalms, 23));
      expect(
        Passage.parse('Ps 2', language: BibleLanguageEnum.french),
        ChapterPassage(BibleBookEnum.psalms, 2),
      );
      expect(
        Passage.parse('요 13', language: BibleLanguageEnum.korean),
        ChapterPassage(BibleBookEnum.john, 13),
      );
    });

    test('passages and references agree on the book', () {
      for (final input in ['Ps 23:1', 'Ps 2:1', '요 13:1']) {
        expect(
          Passage.parse(input),
          VersePassage([Reference.parse(input)]),
          reason: input,
        );
      }
      expect(Reference.parse('Ps 23:1').displayString, 'Psalms 23:1');
    });

    test('aliases that contain a number still resolve', () {
      const psalm151 = BookPassage(BibleBookEnum.psalm151);
      expect(Passage.parse('Psalm 151'), psalm151);
      expect(Passage.parse('PS2'), psalm151);
      expect(Passage.parse('Ps151'), psalm151);
      expect(
        Passage.parse('Ps 151', language: BibleLanguageEnum.french),
        psalm151,
      );
      expect(
        Passage.parse('PS2 3'),
        ChapterPassage(BibleBookEnum.psalm151, 3),
      );
      expect(
        Passage.parse('Psalm 151 1:2').displayString,
        'Psalm 151 1:2',
      );
      expect(
        Passage.parse('요1 3', language: BibleLanguageEnum.korean),
        ChapterPassage(BibleBookEnum.firstJohn, 3),
      );
      expect(Passage.parse('1 John 3'),
          ChapterPassage(BibleBookEnum.firstJohn, 3));
      expect(Passage.parse('1John 3:16').displayString, '1 John 3:16');
    });

    test('input without a book keeps its error codes', () {
      ReferenceParseErrorCode? codeOf(String input) =>
          Passage.parseResult(input).errorOrNull?.errorCode;

      expect(codeOf('23'), ReferenceParseErrorCode.unknownBook);
      expect(codeOf('23:1'), ReferenceParseErrorCode.unknownBook);
      expect(codeOf('2 x'), ReferenceParseErrorCode.patternMismatch);
      expect(codeOf('Foo 3:16'), ReferenceParseErrorCode.unknownBook);
      expect(codeOf('John 3:16,x'), ReferenceParseErrorCode.patternMismatch);
    });

    test('extraction keeps chapters with their book', () {
      final matches = ReferenceExtractor().extract('Read Ps 23 and Ps 2.');

      expect(
        [for (final match in matches) match.sourceText],
        ['Ps 23', 'Ps 2'],
      );
      expect(
        [for (final match in matches) match.passage],
        [
          ChapterPassage(BibleBookEnum.psalms, 23),
          ChapterPassage(BibleBookEnum.psalms, 2),
        ],
      );
    });
  });

  group('ReferenceParser.tryParseBook', () {
    test('resolves names and abbreviations on their own', () {
      final parser = ReferenceParser.standard;

      expect(parser.tryParseBook('John'), BibleBookEnum.john);
      expect(parser.tryParseBook(' 1 Cor. '), BibleBookEnum.firstCorinthians);
      expect(
        parser.tryParseBook('Juan', language: BibleLanguageEnum.spanish),
        BibleBookEnum.john,
      );
      expect(parser.tryParseBook('Ps 2'), isNull);
      expect(parser.tryParseBook('John 3'), isNull);
      expect(parser.tryParseBook(''), isNull);
      expect(
        parser.tryParseBook('Juan', language: BibleLanguageEnum.english),
        isNull,
      );
      expect(
        parser.tryParseBook('John', language: BibleLanguageEnum.finnish),
        isNull,
      );
    });

    test('honors custom aliases and the ambiguity policy', () {
      final custom = ReferenceParser(aliases: {'Fourth': BibleBookEnum.john});
      expect(custom.tryParseBook('fourth'), BibleBookEnum.john);

      final strict = ReferenceParser(
        ambiguityPolicy: ReferenceAmbiguityPolicy.reject,
      );
      final ambiguous = autoLanguageCollisions.keys.first;
      expect(ReferenceParser.standard.tryParseBook(ambiguous), isNotNull);
      expect(strict.tryParseBook(ambiguous), isNull);
    });
  });
}
