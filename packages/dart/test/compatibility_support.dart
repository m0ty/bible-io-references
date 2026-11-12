import 'package:bible_io_references/bible_io_references.dart';

Object? executeFixture(Map<String, dynamic> fixture) {
  final args = fixture['input'] as Map<String, dynamic>;
  final text = args['text'] as String;
  final language =
      BibleLanguageEnum.fromStr(args['language'] as String? ?? 'auto');
  final parser = ReferenceParser(
    aliases: {
      for (final entry
          in (args['aliases'] as Map<String, dynamic>? ?? {}).entries)
        entry.key: BibleBookEnum.fromStr(entry.value as String)
    },
    ambiguityPolicy: args['ambiguity'] == 'reject'
        ? ReferenceAmbiguityPolicy.reject
        : ReferenceAmbiguityPolicy.preferLanguagePriority,
  );
  switch (fixture['operation']) {
    case 'parse_reference':
      final ref = parser.parse(text, language: language);
      // Check native wire round trips as well as normalized output.
      if (Reference.fromJson(ref.toJson()) != ref) {
        throw StateError('JSON round trip');
      }
      return {
        'value': ref.toJson(),
        'display': ref.displayString,
        'osis': ref.osisIdentifier,
        'usfm': ref.usfmIdentifier
      };
    case 'parse_passage':
      final passage = PassageParser(referenceParser: parser)
          .parse(text, language: language);
      if (Passage.fromJson(passage.toJson()) != passage) {
        throw StateError('JSON round trip');
      }
      return {
        'value': passage.toJson(),
        'display': passage.displayString,
        'osis': passage.osisIdentifier,
        'usfm': passage.usfmIdentifier
      };
    case 'format_reference':
      final ref = parser.parse(text, language: language);
      return ref.format(
        language: BibleLanguageEnum.fromStr(
            args['output_language'] as String? ?? 'en'),
        bookNameStyle: args['style'] == 'short'
            ? ReferenceBookNameStyle.short
            : ReferenceBookNameStyle.long,
        compactRanges: args['compact'] as bool? ?? true,
      );
    case 'book_lookup':
      final book = parser.parseVerse('$text 1:1', language: language).book;
      return {
        'code': book.asStr(),
        'name': book.fullName,
        'osis': bibleBookIdentifiers[book]!.osis,
        'usfm': bibleBookIdentifiers[book]!.usfm
      };
    case 'identifier':
      final ref = args['format'] == 'osis'
          ? referenceFromOsisIdentifier(text)
          : referenceFromUsfmIdentifier(text);
      return ref.toJson();
    case 'normalize':
      return ReferenceInputNormalizer.normalize(text);
    case 'extract':
      return [
        for (final match in ReferenceExtractor().extract(text))
          {'source': match.sourceText, 'value': match.passage.toJson()}
      ];
    case 'verse_label':
      final label = VerseLabel.parse(text);
      if (VerseLabel.fromJson(label.toJson()) != label) {
        throw StateError('JSON round trip');
      }
      return {
        'value': label.toJson(),
        'display': label.displayString,
        'reference': label
            .toReference(
                book: BibleBookEnum.fromStr(args['book'] as String? ?? 'jo'),
                chapter: args['chapter'] as int? ?? 1)
            .toJson()
      };
    default:
      throw StateError('Unknown operation: ${fixture['operation']}');
  }
}
