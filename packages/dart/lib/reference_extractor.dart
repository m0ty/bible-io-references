import 'bible_book_enum.dart';
import 'bible_language_enum.dart';
import 'reference_input_normalizer.dart';
import 'references.dart';

/// A successfully parsed passage and its exact location in a source string.
final class PassageMatch {
  /// Creates a match. [ReferenceExtractor] builds these; tests may too.
  const PassageMatch({
    required this.passage,
    required this.start,
    required this.end,
    required this.sourceText,
    required this.metadata,
  });

  /// The parsed passage.
  final Passage passage;

  /// Inclusive UTF-16 offset in the original source string.
  final int start;

  /// Exclusive UTF-16 offset in the original source string.
  final int end;

  /// The exact substring at `[start, end)` in the original source.
  final String sourceText;

  /// Metadata produced by the passage parser.
  final ReferenceParseMetadata metadata;

  /// Earlier name of [start].
  @Deprecated('Use start instead')
  int get startOffset => start;

  /// Earlier name of [end].
  @Deprecated('Use end instead')
  int get endOffset => end;

  /// Number of UTF-16 code units covered by the match.
  int get length => end - start;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is PassageMatch &&
          passage == other.passage &&
          start == other.start &&
          end == other.end &&
          sourceText == other.sourceText &&
          metadata == other.metadata;

  @override
  int get hashCode => Object.hash(passage, start, end, sourceText, metadata);
}

/// Creates replacement text for a passage found in an original source string.
typedef PassageReplacement = String Function(PassageMatch match);

/// Creates a destination URI for a passage found in source text.
typedef PassageUriBuilder = Uri Function(PassageMatch match);

/// Finds parseable Bible passages embedded in arbitrary prose.
///
/// Extraction is parser-driven rather than tied to one language's book-name
/// regular expression. Matches are returned from left to right, never overlap,
/// and prefer the longest parse that begins at a given source offset.
final class ReferenceExtractor {
  /// Creates an extractor.
  ///
  /// [parser] defaults to a standard [PassageParser]. [maxLookBehind] and
  /// [maxLookAhead] bound, in UTF-16 code units, how far a passage may extend
  /// before and after its first number.
  ReferenceExtractor({
    PassageParser? parser,
    this.includeBareBooks = false,
    this.maxLookBehind = 96,
    this.maxLookAhead = 256,
  }) : parser = parser ?? PassageParser() {
    RangeError.checkValueInInterval(
      maxLookBehind,
      1,
      4096,
      'maxLookBehind',
    );
    RangeError.checkValueInInterval(
      maxLookAhead,
      1,
      4096,
      'maxLookAhead',
    );
  }

  /// Parser used to validate every candidate span.
  final PassageParser parser;

  /// Whether whole-book passages without chapter or verse syntax are included.
  final bool includeBareBooks;

  /// Maximum number of UTF-16 code units searched before a numeric anchor.
  final int maxLookBehind;

  /// Maximum number of UTF-16 code units searched after a numeric anchor.
  final int maxLookAhead;

  /// Finds deterministic, non-overlapping passages in [source].
  List<PassageMatch> extract(
    String source, {
    BibleLanguageEnum? language,
  }) {
    if (source.isEmpty) return const [];

    final normalization = ReferenceInputNormalizer.normalizeDetailed(source);
    // Line breaks and tabs act as plain spaces, as they do in the parsers.
    final searchText =
        normalization.normalizedText.replaceAll(_lineWhitespacePattern, ' ');
    final candidates = <(int, int), PassageMatch>{};
    final search = _ExtractionSearch(parser, language);
    final anchors = _numericAnchors(searchText);
    final candidateStarts = _numericCandidateStarts(
      searchText,
      anchors: anchors,
      search: search,
    );
    for (final anchor in anchors) {
      final minimumStart =
          _clamp(anchor.$1 - maxLookBehind, 0, searchText.length);
      final maximumEnd = _clamp(anchor.$2 + maxLookAhead, 0, searchText.length);
      _searchWindow(
        searchText,
        normalization: normalization,
        minimumStart: minimumStart,
        requiredStartBefore: anchor.$1,
        requiredEndAfter: anchor.$2,
        maximumEnd: maximumEnd,
        search: search,
        candidateStarts: candidateStarts,
        output: candidates,
      );
    }

    if (includeBareBooks) {
      _searchBarePassages(
        searchText,
        normalization: normalization,
        search: search,
        candidateStarts: {
          ...candidateStarts,
          ..._bareCandidateStarts(searchText, search: search),
        },
        output: candidates,
      );
    }

    final ordered = candidates.values.toList()
      ..sort((left, right) {
        final startComparison = left.start.compareTo(right.start);
        if (startComparison != 0) return startComparison;
        return right.end.compareTo(left.end);
      });

    final selected = <PassageMatch>[];
    var consumedThrough = 0;
    for (final candidate in ordered) {
      if (candidate.start < consumedThrough) continue;
      selected.add(candidate);
      consumedThrough = candidate.end;
    }
    return List.unmodifiable(selected);
  }

  /// Earlier name of [extract].
  @Deprecated('Use extract instead')
  List<PassageMatch> findAll(
    String source, {
    BibleLanguageEnum? language,
  }) =>
      extract(source, language: language);

  /// Replaces matches in one pass without scanning replacement text again.
  String replaceMatches(
    String source,
    PassageReplacement replacement, {
    BibleLanguageEnum? language,
  }) {
    final matches = extract(source, language: language);
    if (matches.isEmpty) return source;

    final output = StringBuffer();
    var copiedThrough = 0;
    for (final match in matches) {
      output.write(source.substring(copiedThrough, match.start));
      output.write(replacement(match));
      copiedThrough = match.end;
    }
    output.write(source.substring(copiedThrough));
    return output.toString();
  }

  /// Earlier name of [replaceMatches].
  @Deprecated('Use replaceMatches instead')
  String linkify(
    String source,
    PassageReplacement linkBuilder, {
    BibleLanguageEnum? language,
  }) =>
      replaceMatches(source, linkBuilder, language: language);

  /// Replaces matches with Markdown links.
  String linkifyMarkdown(
    String source, {
    required PassageUriBuilder uriBuilder,
    String Function(PassageMatch match)? labelBuilder,
    BibleLanguageEnum? language,
  }) {
    return replaceMatches(
      source,
      (match) {
        final label = _escapeMarkdownLabel(
          labelBuilder?.call(match) ?? match.sourceText,
        );
        final destination = _escapeMarkdownDestination(uriBuilder(match));
        return '[$label]($destination)';
      },
      language: language,
    );
  }

  /// Earlier name of [linkifyMarkdown].
  @Deprecated('Use linkifyMarkdown instead')
  String markdownLinkify(
    String source, {
    required PassageUriBuilder uriBuilder,
    String Function(PassageMatch match)? labelBuilder,
    BibleLanguageEnum? language,
  }) =>
      linkifyMarkdown(
        source,
        uriBuilder: uriBuilder,
        labelBuilder: labelBuilder,
        language: language,
      );

  /// Returns the starts whose leading text can name a Bible book.
  ///
  /// Every numeric passage accepted by [PassageParser] begins with a book
  /// token followed by a number. Checking that once per source offset keeps
  /// ordinary prose and bare numbers away from the full passage grammar, which
  /// would otherwise run for every start and end around every number. Starts
  /// that qualify are searched exactly as before, so longest-match and
  /// lookaround behavior are unchanged.
  Set<int> _numericCandidateStarts(
    String searchText, {
    required List<(int, int)> anchors,
    required _ExtractionSearch search,
  }) {
    final result = <int>{};
    if (anchors.isEmpty) return result;

    var firstAnchor = 0;
    for (var start = 0; start < searchText.length; start++) {
      while (firstAnchor < anchors.length && anchors[firstAnchor].$1 <= start) {
        firstAnchor++;
      }
      if (firstAnchor == anchors.length) break;
      if (!_canStartAt(searchText, start)) continue;

      for (var index = firstAnchor; index < anchors.length; index++) {
        final anchorStart = anchors[index].$1;
        if (anchorStart > start + maxLookBehind) break;
        var bookPrefix = searchText.substring(start, anchorStart).trim();
        if (bookPrefix.isEmpty) continue;

        // A bare book may open a sequence (`John; Acts 2`) when bare books
        // are included. Colons and commas never occur inside a book token, so
        // an earlier number was the only possible start of the numeric body.
        final semicolon = bookPrefix.indexOf(';');
        if (semicolon >= 0) {
          if (!includeBareBooks) break;
          bookPrefix = bookPrefix.substring(0, semicolon).trim();
        }
        if (bookPrefix.contains(':') || bookPrefix.contains(',')) break;

        if (search.isBook(bookPrefix)) {
          result.add(start);
          break;
        }
      }
    }
    return result;
  }

  /// Returns the starts that have a complete whole-book prefix.
  Set<int> _bareCandidateStarts(
    String searchText, {
    required _ExtractionSearch search,
  }) {
    final result = <int>{};
    for (var start = 0; start < searchText.length; start++) {
      if (!_canStartAt(searchText, start)) continue;
      final maximumEnd = _clamp(start + maxLookAhead, 0, searchText.length);
      for (var end = start + 1; end <= maximumEnd; end++) {
        final last = searchText.codeUnitAt(end - 1);
        if (last == 0x3a || last == 0x2c || last == 0x3b) break;
        if (!_canEndAt(searchText, end) ||
            !_hasSafeOuterBoundaries(searchText, start, end)) {
          continue;
        }
        if (search.isBook(searchText.substring(start, end))) {
          result.add(start);
          break;
        }
      }
    }
    return result;
  }

  void _searchWindow(
    String searchText, {
    required ReferenceInputNormalization normalization,
    required int minimumStart,
    required int requiredStartBefore,
    required int requiredEndAfter,
    required int maximumEnd,
    required _ExtractionSearch search,
    required Set<int> candidateStarts,
    required Map<(int, int), PassageMatch> output,
  }) {
    final starts = <int>[];
    for (var index = minimumStart; index < requiredStartBefore; index++) {
      if (candidateStarts.contains(index)) starts.add(index);
    }
    if (starts.isEmpty) return;

    final ends = <int>[];
    for (var index = requiredEndAfter; index <= maximumEnd; index++) {
      if (_canNumericEndAt(searchText, index)) ends.add(index);
    }

    for (final start in starts) {
      for (final end in ends.reversed) {
        if (end <= start || !_hasSafeOuterBoundaries(searchText, start, end)) {
          continue;
        }
        final matched = _tryCandidate(
          searchText,
          start,
          end,
          normalization: normalization,
          search: search,
          output: output,
        );
        if (matched) break;
      }
    }
  }

  void _searchBarePassages(
    String searchText, {
    required ReferenceInputNormalization normalization,
    required _ExtractionSearch search,
    required Set<int> candidateStarts,
    required Map<(int, int), PassageMatch> output,
  }) {
    for (var start = 0; start < searchText.length; start++) {
      if (!candidateStarts.contains(start)) continue;
      final maximumEnd = _clamp(start + maxLookAhead, 0, searchText.length);
      for (var end = maximumEnd; end > start; end--) {
        if (!_canEndAt(searchText, end) ||
            !_hasSafeOuterBoundaries(searchText, start, end)) {
          continue;
        }
        _tryCandidate(
          searchText,
          start,
          end,
          normalization: normalization,
          search: search,
          output: output,
        );
      }
    }
  }

  bool _tryCandidate(
    String searchText,
    int start,
    int end, {
    required ReferenceInputNormalization normalization,
    required _ExtractionSearch search,
    required Map<(int, int), PassageMatch> output,
  }) {
    final language = search.language;
    final normalizedCandidate = searchText.substring(start, end);
    final normalizedResult = search.parse(normalizedCandidate);
    final normalizedPassage = normalizedResult.valueOrNull;
    final normalizedMetadata = normalizedResult.metadataOrNull;
    if (normalizedPassage == null || normalizedMetadata == null) return false;
    final lastPassage = normalizedPassage is PassageSequence
        ? normalizedPassage.passages.last
        : normalizedPassage;
    if (_canNumericEndAt(searchText, end) &&
        (_hasNumericContinuation(
              searchText,
              end,
              allowSpacedPeriod: lastPassage is ChapterPassage,
            ) ||
            _hasCrossBookContinuation(searchText, end, search: search))) {
      return false;
    }
    if (!includeBareBooks &&
        (_containsBareBook(normalizedPassage) ||
            !_containsReferenceNumber(normalizedCandidate))) {
      return false;
    }
    var passage = normalizedPassage;
    var metadata = normalizedMetadata;

    final mappedSpan = normalization.mapNormalizedSpan(start, end);
    final originalSpan = _trimBidiControls(
      normalization.originalText,
      mappedSpan,
    );
    final key = (originalSpan.start, originalSpan.end);
    if (output.containsKey(key)) return true;
    final sourceText = normalization.originalText.substring(
      originalSpan.start,
      originalSpan.end,
    );
    final originalResult = search.parse(sourceText);
    final originalPassage = originalResult.valueOrNull;
    final originalMetadata = originalResult.metadataOrNull;
    if (originalPassage != null && originalMetadata != null) {
      passage = originalPassage;
      metadata = originalMetadata;
    }
    if (_looksLikeCommonWord(metadata, language: language)) return false;

    output[key] = PassageMatch(
      passage: passage,
      start: originalSpan.start,
      end: originalSpan.end,
      sourceText: sourceText,
      metadata: metadata,
    );
    return true;
  }

  bool _hasCrossBookContinuation(
    String source,
    int end, {
    required _ExtractionSearch search,
  }) {
    final maximumEnd = _clamp(end + maxLookAhead, 0, source.length);
    final match = _crossBookContinuationPattern.firstMatch(
      source.substring(end, maximumEnd),
    );
    if (match == null) return false;
    return search.isBook(match.group(1)!);
  }
}

/// Parse results shared by every candidate span of one [ReferenceExtractor.extract] call.
///
/// Overlapping search windows ask the parser about the same text many times.
final class _ExtractionSearch {
  _ExtractionSearch(this.parser, this.language);

  final PassageParser parser;
  final BibleLanguageEnum? language;
  final Map<String, ParseResult<Passage>> _results = {};
  final Map<String, bool> _books = {};

  ParseResult<Passage> parse(String candidate) =>
      _results[candidate] ??= parser.parseResult(candidate, language: language);

  /// Whether [candidate] is exactly one book name or abbreviation.
  bool isBook(String candidate) => _books[candidate] ??=
      parser.referenceParser.tryParseBook(candidate, language: language) !=
          null;
}

final _crossBookContinuationPattern =
    RegExp(r'^\s*-\s*(.+?)\s*\d+\s*[:.]\s*\d');

List<(int, int)> _numericAnchors(String source) {
  final anchors = <(int, int)>[];
  var index = 0;
  while (index < source.length) {
    if (!_isReferenceDigit(source.codeUnitAt(index))) {
      index++;
      continue;
    }
    final start = index;
    do {
      index++;
    } while (
        index < source.length && _isReferenceDigit(source.codeUnitAt(index)));
    anchors.add((start, index));
  }
  return anchors;
}

bool _containsReferenceNumber(String value) {
  for (var index = 0; index < value.length; index++) {
    if (_isReferenceDigit(value.codeUnitAt(index))) return true;
  }
  return false;
}

bool _containsBareBook(Passage passage) => switch (passage) {
      BookPassage() => true,
      ChapterPassage() => false,
      VersePassage() => false,
      PassageSequence(:final passages) => passages.any(_containsBareBook),
    };

bool _isReferenceDigit(int codeUnit) =>
    (codeUnit >= 0x30 && codeUnit <= 0x39) ||
    (codeUnit >= 0x0660 && codeUnit <= 0x0669) ||
    (codeUnit >= 0x06f0 && codeUnit <= 0x06f9) ||
    (codeUnit >= 0xff10 && codeUnit <= 0xff19);

bool _canStartAt(String source, int index) {
  if (index < 0 || index >= source.length) return false;
  final current = source.codeUnitAt(index);
  if (_splitsSurrogatePair(source, index) || _isEdgeDelimiter(current)) {
    return false;
  }
  if (index == 0) return true;
  return !_formsWordContinuation(source, index);
}

bool _canEndAt(String source, int index) {
  if (index <= 0 || index > source.length) return false;
  if (index < source.length && _splitsSurrogatePair(source, index)) {
    return false;
  }
  return !_isEdgeDelimiter(source.codeUnitAt(index - 1));
}

bool _canNumericEndAt(String source, int index) {
  if (!_canEndAt(source, index)) return false;
  final last = source.codeUnitAt(index - 1);
  final endsWithNumber = _isReferenceDigit(last);
  final endsWithSubdivision = index >= 2 &&
      _isAsciiLetter(last) &&
      _isReferenceDigit(source.codeUnitAt(index - 2));
  return endsWithNumber || endsWithSubdivision;
}

// Keep a malformed verse or range endpoint from being extracted as a shorter
// chapter or verse reference, for example "John 1" from "John 1:5abc".
bool _hasNumericContinuation(
  String source,
  int index, {
  required bool allowSpacedPeriod,
}) {
  var next = index;
  while (next < source.length && source.codeUnitAt(next) <= 0x20) {
    next++;
  }
  if (next == source.length || !':.-'.contains(source[next])) return false;
  final separator = source[next];
  next++;
  // A period followed by whitespace can end a sentence before another number.
  if (separator == '.' &&
      !allowSpacedPeriod &&
      next < source.length &&
      source.codeUnitAt(next) <= 0x20) {
    return false;
  }
  while (next < source.length && source.codeUnitAt(next) <= 0x20) {
    next++;
  }
  return next < source.length && _isReferenceDigit(source.codeUnitAt(next));
}

ReferenceInputSpan _trimBidiControls(
  String source,
  ReferenceInputSpan span,
) {
  var start = span.start;
  var end = span.end;
  while (start < end && _isBidiControl(source.codeUnitAt(start))) {
    start++;
  }
  while (end > start && _isBidiControl(source.codeUnitAt(end - 1))) {
    end--;
  }
  return ReferenceInputSpan(start, end);
}

bool _isBidiControl(int codeUnit) =>
    codeUnit == 0x061c ||
    codeUnit == 0x200e ||
    codeUnit == 0x200f ||
    (codeUnit >= 0x202a && codeUnit <= 0x202e) ||
    (codeUnit >= 0x2066 && codeUnit <= 0x206f);

bool _hasSafeOuterBoundaries(String source, int start, int end) {
  if (start > 0 && _formsWordContinuation(source, start)) return false;
  if (end < source.length && _formsWordContinuation(source, end)) return false;
  return true;
}

bool _looksLikeCommonWord(
  ReferenceParseMetadata metadata, {
  required BibleLanguageEnum? language,
}) {
  for (final match in metadata.bookMatches) {
    final book = match.selected.book;
    final token = match.input.trimLeft();
    final compactToken =
        token.toLowerCase().replaceAll(' ', '').replaceAll('.', '');
    if ((language == null || language == BibleLanguageEnum.auto) &&
        _commonAutoLanguageWords.contains(compactToken)) {
      return true;
    }
    var firstAsciiLetterIsLowercase = false;
    var asciiLetterCount = 0;
    var isSimpleAsciiAlias = true;
    for (var index = 0; index < token.length; index++) {
      final codeUnit = token.codeUnitAt(index);
      if (codeUnit >= 0x41 && codeUnit <= 0x5a) {
        asciiLetterCount++;
      } else if (codeUnit >= 0x61 && codeUnit <= 0x7a) {
        firstAsciiLetterIsLowercase |= asciiLetterCount == 0;
        asciiLetterCount++;
      } else if (codeUnit != 0x20 &&
          codeUnit != 0x2e &&
          !_isReferenceDigit(codeUnit)) {
        isSimpleAsciiAlias = false;
      }
    }
    if (!firstAsciiLetterIsLowercase) continue;
    if (book == BibleBookEnum.mark || book == BibleBookEnum.job) return true;
    if ((language == null || language == BibleLanguageEnum.auto) &&
        isSimpleAsciiAlias &&
        asciiLetterCount <= 3) {
      return true;
    }
  }
  return false;
}

const _commonAutoLanguageWords = {'am', 'at', 'is', 'so'};

/// Whether the characters before and at [index] belong to one word, so that
/// a match may neither start nor end between them.
///
/// Letters, marks and numbers of every script count, so `sus` is not found
/// inside `Jésus`. Chinese, Japanese and Korean text is written without spaces, so a
/// character of those scripts never continues a word.
bool _formsWordContinuation(String source, int index) {
  final left = _codePointBefore(source, index);
  final right = _codePointAt(source, index);
  if (_isEastAsian(left) || _isEastAsian(right)) return false;
  return _isWordCodePoint(left) && _isWordCodePoint(right);
}

int _codePointAt(String source, int index) {
  final first = source.codeUnitAt(index);
  if (first >= 0xd800 && first <= 0xdbff && index + 1 < source.length) {
    final second = source.codeUnitAt(index + 1);
    if (_isLowSurrogate(second)) {
      return 0x10000 + ((first - 0xd800) << 10) + (second - 0xdc00);
    }
  }
  return first;
}

int _codePointBefore(String source, int index) {
  final last = source.codeUnitAt(index - 1);
  if (_isLowSurrogate(last) && index >= 2) {
    final first = source.codeUnitAt(index - 2);
    if (first >= 0xd800 && first <= 0xdbff) {
      return 0x10000 + ((first - 0xd800) << 10) + (last - 0xdc00);
    }
  }
  return last;
}

final _unicodeWordPattern = RegExp(r'^[\p{L}\p{M}\p{N}_]$', unicode: true);

bool _isWordCodePoint(int codePoint) {
  if (codePoint < 0x80) {
    return (codePoint >= 0x30 && codePoint <= 0x39) ||
        _isAsciiLetter(codePoint) ||
        codePoint == 0x5f;
  }
  // An unpaired surrogate is not a character of any script.
  if (codePoint >= 0xd800 && codePoint <= 0xdfff) return false;
  return _unicodeWordPattern.hasMatch(String.fromCharCode(codePoint));
}

bool _isEastAsian(int codePoint) =>
    (codePoint >= 0x1100 && codePoint <= 0x11ff) ||
    (codePoint >= 0x2e80 && codePoint <= 0x2fff) ||
    (codePoint >= 0x3040 && codePoint <= 0x30ff) ||
    (codePoint >= 0x3130 && codePoint <= 0x318f) ||
    (codePoint >= 0x3400 && codePoint <= 0x4dbf) ||
    (codePoint >= 0x4e00 && codePoint <= 0x9fff) ||
    (codePoint >= 0xac00 && codePoint <= 0xd7af) ||
    (codePoint >= 0xf900 && codePoint <= 0xfaff) ||
    (codePoint >= 0x20000 && codePoint <= 0x2fa1f);

bool _isAsciiLetter(int codeUnit) =>
    (codeUnit >= 0x41 && codeUnit <= 0x5a) ||
    (codeUnit >= 0x61 && codeUnit <= 0x7a);

bool _isLowSurrogate(int codeUnit) => codeUnit >= 0xdc00 && codeUnit <= 0xdfff;

/// Whether [index] lies between the two code units of one character. An
/// unpaired surrogate is a character of its own.
bool _splitsSurrogatePair(String source, int index) {
  if (index <= 0 || !_isLowSurrogate(source.codeUnitAt(index))) return false;
  final previous = source.codeUnitAt(index - 1);
  return previous >= 0xd800 && previous <= 0xdbff;
}

bool _isEdgeDelimiter(int codeUnit) =>
    codeUnit <= 0x20 ||
    codeUnit == 0x7f ||
    codeUnit == 0x200e ||
    codeUnit == 0x200f ||
    (codeUnit >= 0x202a && codeUnit <= 0x202e) ||
    (codeUnit >= 0x2066 && codeUnit <= 0x2069) ||
    '.,!?;:()[]{}<>"\''.codeUnits.contains(codeUnit);

final _lineWhitespacePattern = RegExp('[\\t-\\r\\u0085\\u2028\\u2029]');

int _clamp(int value, int minimum, int maximum) =>
    value < minimum ? minimum : (value > maximum ? maximum : value);

String _escapeMarkdownLabel(String value) => value
    .replaceAll('\\', '\\\\')
    .replaceAll('[', '\\[')
    .replaceAll(']', '\\]');

String _escapeMarkdownDestination(Uri value) =>
    value.toString().replaceAll('(', '%28').replaceAll(')', '%29');
