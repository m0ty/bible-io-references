part of '../references.dart';

final _verseRefPattern =
    RegExp(r'^\s*(.+?)\s*(?<![0-9])(\d+)\s*[:.]\s*(\d+[a-zA-Z]?)\s*$');

/// Tabs, line breaks and the other whitespace that normalization keeps.
final _lineWhitespacePattern = RegExp('[\\t-\\r\\u0085\\u2028\\u2029]');

/// Normalizes [input] for parsing: surrounding whitespace is removed and
/// every other whitespace character becomes a plain space, so the grammar
/// below only ever sees U+0020.
String _normalizeForParsing(String input) =>
    ReferenceInputNormalizer.normalize(input)
        .replaceAll(_lineWhitespacePattern, ' ')
        .trim();

/// Compiled once: parsing collapses whitespace several times per input.
final _whitespaceRunPattern = RegExp(r'\s+');
final _digitsPattern = RegExp(r'^[0-9]+$');
final _verseTokenPattern = RegExp(r'^(\d+)([a-zA-Z]?)$');
final _verseSubdivisionPattern = RegExp(r'^[a-z]$');

({int verse, String? subdivision}) _parseVerseToken(
  String token, {
  required String component,
}) {
  final match = _verseTokenPattern.firstMatch(token);
  if (match == null) {
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.patternMismatch,
      details:
          '$component token "$token" must be a number with an optional letter a-z',
    );
  }
  final suffix = match.group(2)!;
  return (
    verse: _parseReferenceNumber(
      match.group(1)!,
      component: component,
      maximum: maxReferenceVerseNumber,
    ),
    subdivision: suffix.isEmpty ? null : suffix.toLowerCase(),
  );
}

void _ensureReferenceIsNotEmpty(String ref) {
  if (ref.trim().isEmpty) {
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.emptyReference,
      details: 'reference must not be empty',
    );
  }
}

/// Parse and broadly validate a chapter or verse number.
int _parseReferenceNumber(
  String value, {
  required String component,
  required int maximum,
}) {
  final parsed = int.tryParse(value);
  if (parsed == null && _digitsPattern.hasMatch(value)) {
    // A run of digits too long for an int is still a number, only too large.
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.numericTokenOutOfRange,
      details: '$component token "$value" exceeds the sanity limit $maximum',
    );
  }
  if (parsed == null) {
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.invalidNumericToken,
      details: '$component token "$value" is not an integer',
    );
  }
  if (parsed <= 0) {
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.nonPositiveNumericToken,
      details: '$component token "$value" must be greater than zero',
    );
  }
  if (parsed > maximum) {
    throw ParseVerseRefError.typed(
      code: ReferenceParseErrorCode.numericTokenOutOfRange,
      details: '$component token "$value" exceeds the sanity limit $maximum',
    );
  }
  return parsed;
}

void _validateReferenceNumber(
  int value, {
  required String component,
  required int maximum,
}) {
  if (value < 1 || value > maximum) {
    throw RangeError.range(value, 1, maximum, component);
  }
}

int _intFromJson(Map<String, Object?> json, String key) {
  final value = json[key];
  if (value is! int) {
    throw FormatException('"$key" must be an integer');
  }
  return value;
}

Map<String, Object?> _mapFromJson(Map<String, Object?> json, String key) =>
    _jsonObject(json[key], key);

BibleBookEnum _bookFromJson(Object? value) {
  if (value is! String || value.trim().isEmpty) {
    throw const FormatException('"book" must be a non-empty string');
  }
  final book = _booksByJsonName[value.trim().toLowerCase()];
  if (book == null) throw FormatException('unknown Bible book: $value');
  return book;
}

// Built once; the first book in canonical order keeps a shared spelling.
final Map<String, BibleBookEnum> _booksByJsonName = () {
  final lookup = <String, BibleBookEnum>{};
  for (final book in BibleBookEnum.values) {
    for (final name in [book.abbreviation, book.name, book.fullName]) {
      lookup.putIfAbsent(name.toLowerCase(), () => book);
    }
  }
  // Data stored by earlier versions keeps its meaning.
  for (final entry in legacyBookAbbreviations.entries) {
    lookup.putIfAbsent(entry.key, () => entry.value);
  }
  return lookup;
}();

Map<String, Object?> _jsonObject(Object? value, String component) {
  if (value is! Map) {
    throw FormatException('"$component" must be an object');
  }
  return Map<String, Object?>.from(value);
}

bool _listsEqual<T>(List<T> left, List<T> right) {
  if (identical(left, right)) return true;
  if (left.length != right.length) return false;
  for (var index = 0; index < left.length; index++) {
    if (left[index] != right[index]) return false;
  }
  return true;
}
