part of '../references.dart';

const _defaultAutoLanguagePrecedence = [
  'ar',
  'zh',
  'fr',
  'de',
  'he',
  'hi',
  'id',
  'ko',
  'pt',
  'ru',
  'es',
  'tl',
];

/// Auto language precedence.
final autoLanguagePrecedence = _defaultAutoLanguagePrecedence;

final class _BookResolution {
  const _BookResolution(this.match);

  final ReferenceBookTokenMatch match;
}

final class _ParserBookIndex {
  _ParserBookIndex({
    required Map<String, BibleBookEnum> aliases,
    required Map<BibleLanguageEnum, Map<String, BibleBookEnum>>
        aliasesByLanguage,
  }) {
    for (final book in BibleBookEnum.values) {
      _register(
        book.fullName,
        book,
        language: BibleLanguageEnum.english,
      );
      _register(
        book.abbreviation,
        book,
        language: BibleLanguageEnum.english,
      );
    }

    _registerTable(englishBookAliases, language: BibleLanguageEnum.english);

    for (final language in BibleLanguageEnum.values) {
      if (language == BibleLanguageEnum.auto ||
          language == BibleLanguageEnum.english) {
        continue;
      }
      final names = bookNamesByLanguage[language.code];
      final abbreviations = bookAbbreviationsByLanguage[language.code];
      if (names != null) {
        _registerTable(names, language: language);
      }
      if (abbreviations != null) {
        _registerTable(abbreviations, language: language);
      }
    }

    for (final entry in aliases.entries) {
      _register(entry.key, entry.value, isCustom: true);
    }
    for (final languageEntry in aliasesByLanguage.entries) {
      for (final aliasEntry in languageEntry.value.entries) {
        _register(
          aliasEntry.key,
          aliasEntry.value,
          language: languageEntry.key,
          isCustom: true,
        );
      }
    }
  }

  final Map<String, List<ReferenceBookCandidate>> _candidatesByKey = {};
  int _longestAlias = 0;

  /// A generous bound on the letters and digits a book token can contain.
  ///
  /// Doubling covers characters that grow when lowercased, and the constant
  /// covers spelled-out book numbers such as `fourth`.
  int get longestTokenLength => _longestAlias * 2 + 8;

  void _registerTable(
    Map<BibleBookEnum, List<String>> table, {
    required BibleLanguageEnum language,
  }) {
    for (final entry in table.entries) {
      for (final alias in entry.value) {
        _register(alias, entry.key, language: language);
      }
    }
  }

  void _register(
    String alias,
    BibleBookEnum book, {
    BibleLanguageEnum? language,
    bool isCustom = false,
  }) {
    final normalized = _normalizeParserAlias(alias);
    if (normalized.isEmpty) {
      if (isCustom) {
        throw ArgumentError.value(alias, 'aliases', 'alias must not be empty');
      }
      return;
    }
    final candidate = ReferenceBookCandidate(
      book: book,
      alias: alias,
      language: language,
      isCustom: isCustom,
    );
    final significantLength = _significantLength(normalized);
    if (significantLength > _longestAlias) _longestAlias = significantLength;
    for (final key in _parserAliasKeys(normalized)) {
      final candidates = _candidatesByKey.putIfAbsent(key, () => []);
      final duplicate = candidates.any(
        (existing) =>
            existing.book == candidate.book &&
            existing.language == candidate.language &&
            existing.isCustom == candidate.isCustom,
      );
      if (!duplicate) candidates.add(candidate);
    }
  }

  /// Returns the candidates for [input] that [accept] allows.
  ///
  /// The spellings of [input] are tried from the most to the least exact
  /// (as typed, without periods, without spaces); the first one with an
  /// accepted candidate wins, so a language's compact alias (`2Esd`) is
  /// still found when another language spells the token exactly (`2 Esd`).
  List<ReferenceBookCandidate> lookup(
    String input,
    bool Function(ReferenceBookCandidate candidate) accept,
  ) {
    final normalized = _normalizeParserAlias(input);
    if (normalized.isEmpty) return const [];
    final direct = _lookupNormalized(normalized, accept);
    if (direct.isNotEmpty) return direct;

    // `II Cor`, `2nd Cor`, and `Second Corinthians` all name `2 Cor`.
    final ordinal = _leadingOrdinalPattern.firstMatch(normalized);
    if (ordinal == null) return const [];
    final number = _leadingOrdinalNumbers[ordinal.group(1)!]!;
    return _lookupNormalized(
      '$number ${normalized.substring(ordinal.end)}',
      accept,
    );
  }

  List<ReferenceBookCandidate> _lookupNormalized(
    String normalized,
    bool Function(ReferenceBookCandidate candidate) accept,
  ) {
    for (final key in _parserLookupKeys(normalized)) {
      final candidates = _candidatesByKey[key];
      if (candidates == null) continue;
      final accepted = candidates.where(accept).toList();
      if (accepted.isNotEmpty) return accepted;
    }
    return const [];
  }
}

List<BibleLanguageEnum> _buildLanguagePriority(
  Iterable<BibleLanguageEnum> preferred,
) {
  final result = <BibleLanguageEnum>[];
  void add(BibleLanguageEnum language) {
    if (language != BibleLanguageEnum.auto && !result.contains(language)) {
      result.add(language);
    }
  }

  for (final language in preferred) {
    add(language);
  }
  add(BibleLanguageEnum.english);
  for (final code in _defaultAutoLanguagePrecedence) {
    for (final language in BibleLanguageEnum.values) {
      if (language.code == code) {
        add(language);
        break;
      }
    }
  }
  for (final language in supportedParsingLanguages) {
    add(language);
  }
  return List.unmodifiable(result);
}

String _normalizeParserAlias(String value) => _normalizeForParsing(
      value,
    ).trim().replaceAll(_whitespaceRunPattern, ' ').toLowerCase();

/// A spelled-out, ordinal, or Roman book number in front of a book name.
final _leadingOrdinalPattern = RegExp(
  r'^(first|second|third|fourth|1st|2nd|3rd|4th|iii|ii|iv|i)\.? +(?=[^ ])',
);

const _leadingOrdinalNumbers = {
  'first': 1,
  '1st': 1,
  'i': 1,
  'second': 2,
  '2nd': 2,
  'ii': 2,
  'third': 3,
  '3rd': 3,
  'iii': 3,
  'fourth': 4,
  '4th': 4,
  'iv': 4,
};

final _trailingSpacedNumberPattern = RegExp(r'\s[0-9]+$');

/// Keys tried, in order, when resolving a book token typed by a user.
///
/// A token ending in whitespace and a number, such as `Ps 2`, reads as a book
/// followed by a chapter. It therefore matches only aliases spelled with that
/// space (`Psalm 151`), never a compact alias such as `PS2` whose number is
/// part of the name.
Iterable<String> _parserLookupKeys(String normalized) {
  final withoutPeriods = normalized.replaceAll('.', '');
  return [
    normalized,
    withoutPeriods,
    if (!_trailingSpacedNumberPattern.hasMatch(withoutPeriods))
      withoutPeriods.replaceAll(' ', ''),
  ];
}

Set<String> _parserAliasKeys(String normalized) {
  final withoutPeriods = normalized.replaceAll('.', '');
  return {
    normalized,
    withoutPeriods,
    withoutPeriods.replaceAll(' ', ''),
  };
}

/// Counts the code units of [value] other than spaces and periods.
int _significantLength(String value) {
  var count = 0;
  for (var index = 0; index < value.length; index++) {
    final unit = value.codeUnitAt(index);
    if (unit > 0x20 && unit != 0x2e) count++;
  }
  return count;
}
