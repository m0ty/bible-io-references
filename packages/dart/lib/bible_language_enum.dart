/// Supported languages for localized parsing.
enum BibleLanguageEnum {
  /// Try every bundled language, preferring English on shared terms.
  auto('Auto', 'auto', 'auto', ['all', 'global']),

  /// Arabic.
  arabic('Arabic', 'ar', 'arb', []),

  /// Chinese.
  chinese('Chinese', 'zh', 'zho', []),

  /// English.
  english('English', 'en', 'eng', []),

  /// Esperanto.
  esperanto('Esperanto', 'eo', 'epo', []),

  /// Finnish.
  finnish('Finnish', 'fi', 'fin', []),

  /// French.
  french('French', 'fr', 'fra', []),

  /// German.
  german('German', 'de', 'deu', []),

  /// Greek.
  greek('Greek', 'el', 'ell', []),

  /// Hebrew.
  hebrew('Hebrew', 'he', 'heb', []),

  /// Hindi.
  hindi('Hindi', 'hi', 'hin', []),

  /// Indonesian.
  indonesian('Indonesian', 'id', 'ind', []),

  /// Korean.
  korean('Korean', 'ko', 'kor', []),

  /// Portuguese.
  portuguese('Portuguese', 'pt', 'por', []),

  /// Romanian.
  romanian('Romanian', 'ro', 'ron', []),

  /// Russian.
  russian('Russian', 'ru', 'rus', []),

  /// Spanish.
  spanish('Spanish', 'es', 'spa', []),

  /// Tagalog.
  tagalog('Tagalog', 'tl', 'tgl', ['fil']),

  /// Vietnamese.
  vietnamese('Vietnamese', 'vi', 'vie', []);

  const BibleLanguageEnum(
    this.displayName,
    this.code,
    this.identifierPrefix,
    this.aliases,
  );

  /// English name of the language, such as `French`.
  final String displayName;

  /// Two-letter ISO 639-1 code, or `auto`.
  final String code;

  /// Three-letter ISO 639 code, or `auto`.
  final String identifierPrefix;

  /// Extra lowercase names accepted by [parse].
  final List<String> aliases;

  /// Every lowercase string that [parse] resolves to this language.
  List<String> get allAliases => [
        name.toLowerCase(),
        displayName.toLowerCase(),
        code.toLowerCase(),
        identifierPrefix.toLowerCase(),
        ...aliases,
      ];

  /// Resolves a language name, code, or locale tag such as `fr`, `French`,
  /// `fra` or `pt-BR`, ignoring case and surrounding whitespace.
  ///
  /// Throws [ArgumentError] when [value] is empty or unknown.
  static BibleLanguageEnum parse(String value) {
    if (value.trim().isEmpty) {
      throw ArgumentError('language must be a non-empty string');
    }
    final language = tryParse(value);
    if (language == null) throw ArgumentError('unknown language: $value');
    return language;
  }

  /// Like [parse], but returns `null` when [value] is empty or unknown.
  static BibleLanguageEnum? tryParse(String value) {
    final normalized = value.trim().toLowerCase();
    if (normalized.isEmpty) return null;
    final identifierPrefix = normalized.split('-').first;
    return _languagesByAlias[normalized] ?? _languagesByAlias[identifierPrefix];
  }

  /// Earlier name of [parse].
  @Deprecated('Use BibleLanguageEnum.parse instead')
  static BibleLanguageEnum fromStr(String value) => parse(value);

  @override
  String toString() => displayName;
}

// Built once; the first language in declaration order keeps a shared alias.
final Map<String, BibleLanguageEnum> _languagesByAlias = () {
  final lookup = <String, BibleLanguageEnum>{};
  for (final language in BibleLanguageEnum.values) {
    for (final alias in language.allAliases) {
      lookup.putIfAbsent(alias, () => language);
    }
  }
  return lookup;
}();
