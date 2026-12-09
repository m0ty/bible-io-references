// The deprecated names are exercised on purpose.
// ignore_for_file: deprecated_member_use_from_same_package

import 'package:bible_io_references/bible_io_references.dart';
import 'package:test/test.dart';

void main() {
  group('BibleBookEnum names', () {
    test('fromAbbreviation resolves compact codes', () {
      expect(BibleBookEnum.fromAbbreviation('jo'), BibleBookEnum.john);
      expect(BibleBookEnum.fromAbbreviation('JO'), BibleBookEnum.john);
      expect(BibleBookEnum.tryFromAbbreviation('jon'), BibleBookEnum.jonah);
      expect(BibleBookEnum.tryFromAbbreviation('John'), isNull);
      expect(BibleBookEnum.tryFromAbbreviation(''), isNull);
    });

    test('unknown codes throw an error that is also an Exception', () {
      for (final code in ['', 'xyz', ' jo']) {
        expect(
          () => BibleBookEnum.fromAbbreviation(code),
          throwsA(
            allOf(
              isA<ParseBibleBookError>(),
              isA<Error>(),
              isA<Exception>(),
            ),
          ),
          reason: code,
        );
      }
    });

    test('deprecated fromStr and asStr still work', () {
      for (final book in BibleBookEnum.values) {
        expect(book.asStr(), book.abbreviation);
        expect(BibleBookEnum.fromStr(book.abbreviation), book);
      }
      expect(
        () => BibleBookEnum.fromStr('xyz'),
        throwsA(isA<ParseBibleBookError>()),
      );
    });
  });

  group('BibleLanguageEnum names', () {
    test('parse and tryParse accept codes, names and locale tags', () {
      expect(BibleLanguageEnum.parse('fr'), BibleLanguageEnum.french);
      expect(BibleLanguageEnum.parse(' French '), BibleLanguageEnum.french);
      expect(BibleLanguageEnum.parse('pt-BR'), BibleLanguageEnum.portuguese);
      expect(BibleLanguageEnum.tryParse('fil'), BibleLanguageEnum.tagalog);
      expect(BibleLanguageEnum.tryParse('xx'), isNull);
      expect(BibleLanguageEnum.tryParse('  '), isNull);
      expect(() => BibleLanguageEnum.parse('xx'), throwsArgumentError);
      expect(() => BibleLanguageEnum.parse(''), throwsArgumentError);
    });

    test('deprecated fromStr matches parse', () {
      for (final language in BibleLanguageEnum.values) {
        for (final alias in language.allAliases) {
          expect(
            BibleLanguageEnum.fromStr(alias),
            BibleLanguageEnum.parse(alias),
          );
        }
      }
      expect(() => BibleLanguageEnum.fromStr('xx'), throwsArgumentError);
    });
  });

  group('ReferenceExtractor names', () {
    final extractor = ReferenceExtractor();
    const source = 'Read John 3:16 and Rom 8:1.';
    Uri uriFor(PassageMatch match) => Uri.parse('/b/${match.start}');

    test('deprecated aliases return what the current names return', () {
      final matches = extractor.extract(source);
      expect(matches, hasLength(2));
      expect(extractor.findAll(source), matches);
      expect(matches.first.startOffset, matches.first.start);
      expect(matches.first.endOffset, matches.first.end);
      expect(
        extractor.linkify(source, (match) => '<${match.sourceText}>'),
        extractor.replaceMatches(source, (match) => '<${match.sourceText}>'),
      );
      expect(
        extractor.markdownLinkify(source, uriBuilder: uriFor),
        extractor.linkifyMarkdown(source, uriBuilder: uriFor),
      );
    });
  });
}
