/// Enumeration of all Bible books with standardized abbreviations and full names.
///
/// This enum includes books from the Protestant canon (66 books), Catholic deuterocanonical
/// books, and Eastern Orthodox additional books. Each book has a unique short abbreviation
/// and a canonical full name.
///
/// The enum values use camelCase naming following Dart conventions, while the abbreviations
/// and full names follow common Biblical conventions.
///
/// Example:
/// ```dart
/// final john = BibleBookEnum.john;
/// print(john.fullName); // "John"
/// print(john.abbreviation); // "jo"
///
/// // Parse from abbreviation
/// final book = BibleBookEnum.fromAbbreviation("mt"); // BibleBookEnum.matthew
/// ```
enum BibleBookEnum {
  // --- Protestant Canon and additional books; generated from data/.
  /// Genesis, compact code `gn`.
  genesis("gn", "Genesis"),

  /// Exodus, compact code `ex`.
  exodus("ex", "Exodus"),

  /// Leviticus, compact code `lv`.
  leviticus("lv", "Leviticus"),

  /// Numbers, compact code `nm`.
  numbers("nm", "Numbers"),

  /// Deuteronomy, compact code `dt`.
  deuteronomy("dt", "Deuteronomy"),

  /// Joshua, compact code `js`.
  joshua("js", "Joshua"),

  /// Judges, compact code `jud`.
  judges("jud", "Judges"),

  /// Ruth, compact code `rt`.
  ruth("rt", "Ruth"),

  /// 1 Samuel, compact code `1sm`.
  firstSamuel("1sm", "1 Samuel"),

  /// 2 Samuel, compact code `2sm`.
  secondSamuel("2sm", "2 Samuel"),

  /// 1 Kings, compact code `1kgs`.
  firstKings("1kgs", "1 Kings"),

  /// 2 Kings, compact code `2kgs`.
  secondKings("2kgs", "2 Kings"),

  /// 1 Chronicles, compact code `1ch`.
  firstChronicles("1ch", "1 Chronicles"),

  /// 2 Chronicles, compact code `2ch`.
  secondChronicles("2ch", "2 Chronicles"),

  /// Ezra, compact code `ezr`.
  ezra("ezr", "Ezra"),

  /// Nehemiah, compact code `ne`.
  nehemiah("ne", "Nehemiah"),

  /// Esther, compact code `et`.
  esther("et", "Esther"),

  /// Job, compact code `job`.
  job("job", "Job"),

  /// Psalms, compact code `ps`.
  psalms("ps", "Psalms"),

  /// Proverbs, compact code `prv`.
  proverbs("prv", "Proverbs"),

  /// Ecclesiastes, compact code `ec`.
  ecclesiastes("ec", "Ecclesiastes"),

  /// Song of Solomon, compact code `so`.
  songOfSolomon("so", "Song of Solomon"),

  /// Isaiah, compact code `is`.
  isaiah("is", "Isaiah"),

  /// Jeremiah, compact code `jr`.
  jeremiah("jr", "Jeremiah"),

  /// Lamentations, compact code `lm`.
  lamentations("lm", "Lamentations"),

  /// Ezekiel, compact code `ez`.
  ezekiel("ez", "Ezekiel"),

  /// Daniel, compact code `dn`.
  daniel("dn", "Daniel"),

  /// Hosea, compact code `ho`.
  hosea("ho", "Hosea"),

  /// Joel, compact code `jl`.
  joel("jl", "Joel"),

  /// Amos, compact code `am`.
  amos("am", "Amos"),

  /// Obadiah, compact code `ob`.
  obadiah("ob", "Obadiah"),

  /// Jonah, compact code `jon`.
  jonah("jon", "Jonah"),

  /// Micah, compact code `mi`.
  micah("mi", "Micah"),

  /// Nahum, compact code `na`.
  nahum("na", "Nahum"),

  /// Habakkuk, compact code `hk`.
  habakkuk("hk", "Habakkuk"),

  /// Zephaniah, compact code `zp`.
  zephaniah("zp", "Zephaniah"),

  /// Haggai, compact code `hg`.
  haggai("hg", "Haggai"),

  /// Zechariah, compact code `zc`.
  zechariah("zc", "Zechariah"),

  /// Malachi, compact code `ml`.
  malachi("ml", "Malachi"),

  /// Matthew, compact code `mt`.
  matthew("mt", "Matthew"),

  /// Mark, compact code `mk`.
  mark("mk", "Mark"),

  /// Luke, compact code `lk`.
  luke("lk", "Luke"),

  /// John, compact code `jo`.
  john("jo", "John"),

  /// Acts, compact code `act`.
  acts("act", "Acts"),

  /// Romans, compact code `rm`.
  romans("rm", "Romans"),

  /// 1 Corinthians, compact code `1co`.
  firstCorinthians("1co", "1 Corinthians"),

  /// 2 Corinthians, compact code `2co`.
  secondCorinthians("2co", "2 Corinthians"),

  /// Galatians, compact code `gl`.
  galatians("gl", "Galatians"),

  /// Ephesians, compact code `eph`.
  ephesians("eph", "Ephesians"),

  /// Philippians, compact code `ph`.
  philippians("ph", "Philippians"),

  /// Colossians, compact code `cl`.
  colossians("cl", "Colossians"),

  /// 1 Thessalonians, compact code `1ts`.
  firstThessalonians("1ts", "1 Thessalonians"),

  /// 2 Thessalonians, compact code `2ts`.
  secondThessalonians("2ts", "2 Thessalonians"),

  /// 1 Timothy, compact code `1tm`.
  firstTimothy("1tm", "1 Timothy"),

  /// 2 Timothy, compact code `2tm`.
  secondTimothy("2tm", "2 Timothy"),

  /// Titus, compact code `tt`.
  titus("tt", "Titus"),

  /// Philemon, compact code `phm`.
  philemon("phm", "Philemon"),

  /// Hebrews, compact code `hb`.
  hebrews("hb", "Hebrews"),

  /// James, compact code `jm`.
  james("jm", "James"),

  /// 1 Peter, compact code `1pe`.
  firstPeter("1pe", "1 Peter"),

  /// 2 Peter, compact code `2pe`.
  secondPeter("2pe", "2 Peter"),

  /// 1 John, compact code `1jo`.
  firstJohn("1jo", "1 John"),

  /// 2 John, compact code `2jo`.
  secondJohn("2jo", "2 John"),

  /// 3 John, compact code `3jo`.
  thirdJohn("3jo", "3 John"),

  /// Jude, compact code `jd`.
  jude("jd", "Jude"),

  /// Revelation, compact code `re`.
  revelation("re", "Revelation"),

  /// Tobit, compact code `tb`.
  tobit("tb", "Tobit"),

  /// Judith, compact code `jdt`.
  judith("jdt", "Judith"),

  /// Wisdom, compact code `ws`.
  wisdom("ws", "Wisdom"),

  /// Sirach, compact code `sir`.
  sirach("sir", "Sirach"),

  /// Baruch, compact code `bar`.
  baruch("bar", "Baruch"),

  /// 1 Maccabees, compact code `1mc`.
  firstMaccabees("1mc", "1 Maccabees"),

  /// 2 Maccabees, compact code `2mc`.
  secondMaccabees("2mc", "2 Maccabees"),

  /// Esther (Greek), compact code `etg`.
  estherAdditions("etg", "Esther (Greek)"),

  /// Daniel (Song of Three), compact code `dn3`.
  danielSongOfThree("dn3", "Daniel (Song of Three)"),

  /// Daniel (Susanna), compact code `dns`.
  danielSusanna("dns", "Daniel (Susanna)"),

  /// Daniel (Bel and the Dragon), compact code `dnb`.
  danielBelAndTheDragon("dnb", "Daniel (Bel and the Dragon)"),

  /// 1 Esdras, compact code `1es`.
  firstEsdras("1es", "1 Esdras"),

  /// 2 Esdras, compact code `2es`.
  secondEsdras("2es", "2 Esdras"),

  /// Prayer of Manasseh, compact code `pmn`.
  prayerOfManasseh("pmn", "Prayer of Manasseh"),

  /// Psalm 151, compact code `ps151`.
  psalm151("ps151", "Psalm 151"),

  /// 3 Maccabees, compact code `3mc`.
  thirdMaccabees("3mc", "3 Maccabees"),

  /// 4 Maccabees, compact code `4mc`.
  fourthMaccabees("4mc", "4 Maccabees");

  const BibleBookEnum(this.abbreviation, this.fullName);

  /// The short abbreviation for this book (e.g., "gn", "mt", "jo").
  final String abbreviation;

  /// The full canonical name for this book (e.g., "Genesis", "Matthew", "John").
  final String fullName;

  /// Earlier name of [abbreviation], kept from the original Python API.
  @Deprecated('Use abbreviation instead')
  String asStr() => abbreviation;

  /// Returns the book for a compact [abbreviation], ignoring case.
  ///
  /// The parsing is case-insensitive. Common abbreviations include:
  /// - "gn" → Genesis
  /// - "mt" → Matthew
  /// - "jo" → John
  /// - "jon" → Jonah (the earlier code "jn" is still accepted)
  /// - "rm" → Romans
  /// - "re" → Revelation
  ///
  /// Only compact codes are accepted here. Use [ReferenceParser.tryParseBook]
  /// for names and abbreviations as people type them.
  ///
  /// Throws [ParseBibleBookError] if the abbreviation is not recognized.
  ///
  /// Example:
  /// ```dart
  /// final genesis = BibleBookEnum.fromAbbreviation("gn");
  /// final matthew = BibleBookEnum.fromAbbreviation("MT"); // case insensitive
  /// ```
  static BibleBookEnum fromAbbreviation(String abbreviation) {
    final book = tryFromAbbreviation(abbreviation);
    if (book == null) throw ParseBibleBookError();
    return book;
  }

  /// Like [fromAbbreviation], but returns `null` for an unknown code.
  static BibleBookEnum? tryFromAbbreviation(String abbreviation) =>
      _abbrToBook[abbreviation.toLowerCase()];

  /// Earlier name of [fromAbbreviation].
  @Deprecated('Use BibleBookEnum.fromAbbreviation instead')
  static BibleBookEnum fromStr(String s) => fromAbbreviation(s);

  @override
  String toString() => abbreviation;
}

// Build a fast lookup (once) after the Enum is defined
final Map<String, BibleBookEnum> _abbrToBook = {
  for (final book in BibleBookEnum.values) book.abbreviation: book,
  ...legacyBookAbbreviations,
};

/// Compact codes written by earlier versions that now read differently.
///
/// Jonah's code was `jn` before it became `jon`. As a stored code, such as a
/// JSON `book` value or a [BibleBookEnum.fromAbbreviation] argument, `jn` still means
/// Jonah so that existing data keeps loading. Typed text is different: the
/// reference parsers read `Jn 3:16` as John.
const Map<String, BibleBookEnum> legacyBookAbbreviations = {
  'jn': BibleBookEnum.jonah,
};

/// Thrown by [BibleBookEnum.fromAbbreviation] for an unknown compact code.
///
/// It still extends [Error] for code that catches it that way, and also
/// implements [Exception] so that `on Exception` handlers see it like the
/// package's other parse failures.
///
/// Example:
/// ```dart
/// try {
///   final book = BibleBookEnum.fromAbbreviation("xyz");
/// } on ParseBibleBookError {
///   print("Unknown book abbreviation");
/// }
/// ```
class ParseBibleBookError extends Error implements Exception {
  @override
  String toString() => 'invalid Bible book abbreviation';
}
