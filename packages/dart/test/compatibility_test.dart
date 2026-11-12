import 'dart:convert';
import 'dart:io';
import 'package:test/test.dart';
import 'package:bible_io_references/bible_io_references.dart';
import 'compatibility_support.dart';

void main() {
  // dart test runs from the package root, including when its runner is a snapshot.
  final directory = Directory('../../tests/fixtures');
  if (!directory.existsSync()) {
    if (File('../../spec/VERSION').existsSync()) {
      throw StateError('Shared fixtures missing from monorepo');
    }
    test('shared fixtures require a monorepo checkout', () {},
        skip: 'Use native tests in standalone archives');
    return;
  }
  final files = directory
      .listSync()
      .whereType<File>()
      .where((file) => file.path.endsWith('.json'))
      .toList()
    ..sort((a, b) => a.path.compareTo(b.path));
  if (files.isEmpty) throw StateError('Shared fixture collection is empty');
  for (final file in files) {
    for (final fixture in (jsonDecode(file.readAsStringSync()) as List)
        .cast<Map<String, dynamic>>()) {
      test('shared/${fixture['id']}', () {
        if (fixture.containsKey('expected_error')) {
          final expected = fixture['expected_error'];
          expect(
              () => executeFixture(fixture),
              throwsA(predicate((error) => expected == 'invalid_reference'
                  ? error is ParseVerseRefError
                  : expected == 'invalid_identifier'
                      ? error is FormatException
                      : error is ParseVerseRefError &&
                          error.code == expected)));
        } else {
          expect(executeFixture(fixture), fixture['expected'],
              reason: fixture['id'] as String);
        }
      });
    }
  }
}
