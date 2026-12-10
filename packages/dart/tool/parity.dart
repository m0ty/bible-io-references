// Evaluates a cross-package parity corpus with this package and writes one
// JSON result per corpus line in the shared result shape
// (tools/parity/README.md at the repository root).
//
// Usage, from packages/dart: dart run tool/parity.dart CORPUS OUTPUT
// ignore_for_file: avoid_dynamic_calls

import 'dart:convert';
import 'dart:io';

import 'package:bible_io_references/bible_io_references.dart';

final standard = ReferenceParser();
final parsers = <String, ReferenceParser>{};

ReferenceParser referenceParser(Map<String, dynamic>? config) {
  if (config == null) return standard;
  return parsers.putIfAbsent(jsonEncode(config), () {
    Map<String, BibleBookEnum> table(Map<String, dynamic>? source) => {
          for (final entry in (source ?? {}).entries)
            entry.key: BibleBookEnum.fromAbbreviation(entry.value as String),
        };
    return ReferenceParser(
      aliases: table(config['aliases'] as Map<String, dynamic>?),
      aliasesByLanguage: {
        for (final entry
            in ((config['aliasesByLanguage'] as Map<String, dynamic>?) ?? {})
                .entries)
          BibleLanguageEnum.parse(entry.key):
              table(entry.value as Map<String, dynamic>),
      },
      preferredLanguages: [
        for (final code in (config['preferred'] as List?) ?? [])
          BibleLanguageEnum.parse(code as String),
      ],
      ambiguityPolicy: config['ambiguity'] == 'reject'
          ? ReferenceAmbiguityPolicy.reject
          : ReferenceAmbiguityPolicy.preferLanguagePriority,
    );
  });
}

Object? outcome(ParseResult<Object> result) {
  final value = result.valueOrNull;
  if (value == null) return {'error': result.errorOrNull!.code};
  return {
    'value': value is Reference ? value.toJson() : (value as Passage).toJson(),
    'display': value.toString(),
    'meta': result.metadataOrNull!.toJson(),
  };
}

Object? evaluate(Map<String, dynamic> c) {
  final text = c['text'] as String;
  final languageName = c['language'] as String?;
  // A known language is passed on; an unknown name cannot be expressed in
  // Dart, where it would be rejected before parsing.
  final language =
      languageName == null ? null : BibleLanguageEnum.parse(languageName);
  final parser = referenceParser(c['config'] as Map<String, dynamic>?);
  switch (c['op']) {
    case 'ref':
      return outcome(parser.parseResult(text, language: language));
    case 'verse':
      return outcome(parser.parseVerseResult(text, language: language));
    case 'range':
      return outcome(parser.parseRangeResult(text, language: language));
    case 'book':
      return parser.tryParseBook(text, language: language)?.abbreviation;
    case 'passage':
      final single = c['single'] as List?;
      final passageParser = PassageParser(
        referenceParser: parser,
        singleChapterBooks: single == null
            ? null
            : {
                for (final code in single)
                  BibleBookEnum.fromAbbreviation(code as String),
              },
      );
      final result = outcome(
        passageParser.parseResult(text, language: language),
      ) as Map<String, Object?>;
      if (result.containsKey('value')) {
        final passage = passageParser.parse(text, language: language);
        result['osis'] = passage.osisIdentifier;
        result['usfm'] = passage.usfmIdentifier;
      }
      return result;
    case 'extract':
      final extractor = c['behind'] == null
          ? ReferenceExtractor(
              parser: PassageParser(referenceParser: parser),
              includeBareBooks: c['bare'] as bool,
            )
          : ReferenceExtractor(
              parser: PassageParser(referenceParser: parser),
              includeBareBooks: c['bare'] as bool,
              maxLookBehind: c['behind'] as int,
              maxLookAhead: c['ahead'] as int,
            );
      return [
        for (final match in extractor.extract(text, language: language))
          {
            'start': match.start,
            'end': match.end,
            'source': match.sourceText,
            'value': match.passage.toJson(),
            'meta': match.metadata.toJson(),
          },
      ];
    case 'format':
      return Passage.parse(text).format(
        language: language!,
        bookNameStyle: c['style'] == 'short'
            ? ReferenceBookNameStyle.short
            : ReferenceBookNameStyle.long,
        compactRanges: c['compact'] as bool,
      );
    case 'lang':
      return BibleLanguageEnum.tryParse(text)?.code;
    case 'norm':
      final detailed = ReferenceInputNormalizer.normalizeDetailed(text);
      return {
        'text': detailed.normalizedText,
        'spans': [
          for (final span in detailed.sourceSpans) [span.start, span.end],
        ],
      };
    case 'osis':
    case 'usfm':
      try {
        return (c['op'] == 'osis'
                ? referenceFromOsisIdentifier(text)
                : referenceFromUsfmIdentifier(text))
            .toJson();
      } on FormatException {
        return {'error': 'format'};
      }
    case 'label':
      final result = VerseLabel.parseResult(text);
      final label = result.valueOrNull;
      if (label == null) return {'error': result.errorOrNull!.code};
      return {
        'display': label.displayString,
        'combined': label.isCombined,
        'reference':
            label.toReference(book: BibleBookEnum.john, chapter: 1).toJson(),
        'normalized': result.metadataOrNull!.normalizedInput,
      };
    default:
      throw StateError('unknown op ${c['op']}');
  }
}

void main(List<String> arguments) {
  final lines = File(arguments[0])
      .readAsStringSync()
      .split('\n')
      .where((line) => line.isNotEmpty);
  final output = StringBuffer();
  var count = 0;
  for (final line in lines) {
    final c = jsonDecode(line) as Map<String, dynamic>;
    Object? result;
    try {
      result = evaluate(c);
    } on ParseVerseRefError catch (error) {
      result = {'error': error.code};
    } catch (error) {
      result = {'crash': error.toString()};
    }
    output.writeln(jsonEncode(result));
    count++;
  }
  File(arguments[1]).writeAsStringSync(output.toString());
  stderr.writeln('$count cases evaluated');
}
