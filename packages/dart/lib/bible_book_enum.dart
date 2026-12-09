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
/// print(john.asStr()); // "jo"
///
/// // Parse from abbreviation
/// final book = BibleBookEnum.fromStr("mt"); // BibleBookEnum.matthew
/// ```
enum BibleBookEnum {
  // --- Protestant Canon and additional books; generated from data/.
  genesis("gn", "Genesis"),
  exodus("ex", "Exodus"),
  leviticus("lv", "Leviticus"),
  numbers("nm", "Numbers"),
  deuteronomy("dt", "Deuteronomy"),
  joshua("js", "Joshua"),
  judges("jud", "Judges"),
  ruth("rt", "Ruth"),
  firstSamuel("1sm", "1 Samuel"),
  secondSamuel("2sm", "2 Samuel"),
  firstKings("1kgs", "1 Kings"),
  secondKings("2kgs", "2 Kings"),
  firstChronicles("1ch", "1 Chronicles"),
  secondChronicles("2ch", "2 Chronicles"),
  ezra("ezr", "Ezra"),
  nehemiah("ne", "Nehemiah"),
  esther("et", "Esther"),
  job("job", "Job"),
  psalms("ps", "Psalms"),
  proverbs("prv", "Proverbs"),
  ecclesiastes("ec", "Ecclesiastes"),
  songOfSolomon("so", "Song of Solomon"),
  isaiah("is", "Isaiah"),
  jeremiah("jr", "Jeremiah"),
  lamentations("lm", "Lamentations"),
  ezekiel("ez", "Ezekiel"),
  daniel("dn", "Daniel"),
  hosea("ho", "Hosea"),
  joel("jl", "Joel"),
  amos("am", "Amos"),
  obadiah("ob", "Obadiah"),
  jonah("jon", "Jonah"),
  micah("mi", "Micah"),
  nahum("na", "Nahum"),
  habakkuk("hk", "Habakkuk"),
  zephaniah("zp", "Zephaniah"),
  haggai("hg", "Haggai"),
  zechariah("zc", "Zechariah"),
  malachi("ml", "Malachi"),
  matthew("mt", "Matthew"),
  mark("mk", "Mark"),
  luke("lk", "Luke"),
  john("jo", "John"),
  acts("act", "Acts"),
  romans("rm", "Romans"),
  firstCorinthians("1co", "1 Corinthians"),
  secondCorinthians("2co", "2 Corinthians"),
  galatians("gl", "Galatians"),
  ephesians("eph", "Ephesians"),
  philippians("ph", "Philippians"),
  colossians("cl", "Colossians"),
  firstThessalonians("1ts", "1 Thessalonians"),
  secondThessalonians("2ts", "2 Thessalonians"),
  firstTimothy("1tm", "1 Timothy"),
  secondTimothy("2tm", "2 Timothy"),
  titus("tt", "Titus"),
  philemon("phm", "Philemon"),
  hebrews("hb", "Hebrews"),
  james("jm", "James"),
  firstPeter("1pe", "1 Peter"),
  secondPeter("2pe", "2 Peter"),
  firstJohn("1jo", "1 John"),
  secondJohn("2jo", "2 John"),
  thirdJohn("3jo", "3 John"),
  jude("jd", "Jude"),
  revelation("re", "Revelation"),
  tobit("tb", "Tobit"),
  judith("jdt", "Judith"),
  wisdom("ws", "Wisdom"),
  sirach("sir", "Sirach"),
  baruch("bar", "Baruch"),
  firstMaccabees("1mc", "1 Maccabees"),
  secondMaccabees("2mc", "2 Maccabees"),
  estherAdditions("etg", "Esther (Greek)"),
  danielSongOfThree("dn3", "Daniel (Song of Three)"),
  danielSusanna("dns", "Daniel (Susanna)"),
  danielBelAndTheDragon("dnb", "Daniel (Bel and the Dragon)"),
  firstEsdras("1es", "1 Esdras"),
  secondEsdras("2es", "2 Esdras"),
  prayerOfManasseh("pmn", "Prayer of Manasseh"),
  psalm151("ps151", "Psalm 151"),
  thirdMaccabees("3mc", "3 Maccabees"),
  fourthMaccabees("4mc", "4 Maccabees");

  const BibleBookEnum(this.abbreviation, this.fullName);

  /// The short abbreviation for this book (e.g., "gn", "mt", "jo").
  final String abbreviation;

  /// The full canonical name for this book (e.g., "Genesis", "Matthew", "John").
  final String fullName;

  /// Returns the compact abbreviation for this Bible book.
  ///
  /// This is the same as [abbreviation] and is provided for API consistency
  /// with the original Python implementation.
  ///
  /// Example:
  /// ```dart
  /// final john = BibleBookEnum.john;
  /// print(john.asStr()); // "jo"
  /// ```
  String asStr() => abbreviation;

  /// Creates a BibleBookEnum instance from its abbreviation string.
  ///
  /// The parsing is case-insensitive. Common abbreviations include:
  /// - "gn" → Genesis
  /// - "mt" → Matthew
  /// - "jo" → John
  /// - "jon" → Jonah (the earlier code "jn" is still accepted)
  /// - "rm" → Romans
  /// - "re" → Revelation
  ///
  /// Parameters:
  /// - [s]: The abbreviation string to parse
  ///
  /// Returns: The corresponding [BibleBookEnum] value
  ///
  /// Throws: [ParseBibleBookError] if the abbreviation is not recognized
  ///
  /// Example:
  /// ```dart
  /// final genesis = BibleBookEnum.fromStr("gn");
  /// final matthew = BibleBookEnum.fromStr("MT"); // case insensitive
  /// ```
  static BibleBookEnum fromStr(String s) {
    if (s.isEmpty) {
      throw ParseBibleBookError();
    }
    final key = s.toLowerCase();
    final book = _abbrToBook[key];
    if (book == null) {
      throw ParseBibleBookError();
    }
    return book;
  }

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
/// JSON `book` value or a [BibleBookEnum.fromStr] argument, `jn` still means
/// Jonah so that existing data keeps loading. Typed text is different: the
/// reference parsers read `Jn 3:16` as John.
const Map<String, BibleBookEnum> legacyBookAbbreviations = {
  'jn': BibleBookEnum.jonah,
};

/// Error raised when parsing an unknown or unsupported Bible book abbreviation.
///
/// This error is thrown by [BibleBookEnum.fromStr] when the provided abbreviation
/// string does not correspond to any known Bible book.
///
/// Example:
/// ```dart
/// try {
///   final book = BibleBookEnum.fromStr("xyz");
/// } on ParseBibleBookError {
///   print("Unknown book abbreviation");
/// }
/// ```
class ParseBibleBookError extends Error {
  @override
  String toString() => 'invalid Bible book abbreviation';
}
