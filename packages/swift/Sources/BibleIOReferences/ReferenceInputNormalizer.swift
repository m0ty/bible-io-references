/// The normalized input and its UTF-16 mapping back to the original text.
public struct ReferenceInputNormalization: Hashable, Sendable {
    /// The text as it was given.
    public let originalText: String
    /// Syntax-normalized text. Letter case and whitespace runs are preserved.
    public let normalizedText: String

    let original: Units
    let normalized: Units
    private let starts: [Int]
    private let ends: [Int]

    init(original: Units, normalized: Units, starts: [Int], ends: [Int]) {
        self.original = original
        self.normalized = normalized
        originalText = String(units: original)
        normalizedText = String(units: normalized)
        self.starts = starts
        self.ends = ends
    }

    /// Whether normalization changed the input text.
    public var isChanged: Bool { normalized != original }

    /// One original UTF-16 source span per UTF-16 code unit of ``normalizedText``.
    ///
    /// Both halves of a surrogate pair point to the complete original scalar.
    /// Removed marks are attached to the nearest preceding emitted scalar, or
    /// to the first scalar when they occur at the beginning of the input.
    public var sourceSpans: [Range<Int>] {
        zip(starts, ends).map { $0..<$1 }
    }

    /// Maps a normalized UTF-16 range to its exact original UTF-16 range.
    ///
    /// A non-empty range that includes a normalized surrogate code unit maps
    /// to the complete source scalar. Removed controls and marks between
    /// selected output characters are included in the returned range.
    ///
    /// - Precondition: `range` lies within ``normalizedText``'s UTF-16 units.
    public func mapNormalizedRange(_ range: Range<Int>) -> Range<Int> {
        let length = normalized.count
        precondition(range.lowerBound >= 0 && range.upperBound <= length, "range outside the normalized text")
        if !range.isEmpty {
            return starts[range.lowerBound]..<ends[range.upperBound - 1]
        }
        if starts.isEmpty {
            // The only normalized range is empty. When normalization removed
            // the complete input, preserving that source extent is more useful
            // than silently losing it (and makes full-input mapping lossless).
            return 0..<original.count
        }
        let offset = range.lowerBound == starts.count ? ends[ends.count - 1] : starts[range.lowerBound]
        return offset..<offset
    }

    /// Returns the original source text represented by a normalized UTF-16 range.
    ///
    /// - Precondition: `range` lies within ``normalizedText``'s UTF-16 units.
    public func originalText(for range: Range<Int>) -> String {
        String(units: original[mapNormalizedRange(range)])
    }

    /// Equal when both texts are equal.
    public static func == (left: Self, right: Self) -> Bool {
        left.original == right.original && left.normalized == right.normalized
    }

    /// Hashes both texts.
    public func hash(into hasher: inout Hasher) {
        hasher.combine(original)
        hasher.combine(normalized)
    }
}

/// Dependency-free Unicode normalization for Bible-reference input.
///
/// This is deliberately a small, reference-syntax-oriented normalization
/// rather than general Unicode NFKD normalization. It keeps letter case and
/// whitespace runs unchanged.
public enum ReferenceInputNormalizer {
    /// Returns `input` with common compatibility characters normalized.
    ///
    /// Fullwidth forms and Arabic-Indic digits become ASCII; dash, colon,
    /// comma, semicolon and space variants become their ASCII forms; and
    /// combining marks, vocalization marks and invisible direction controls
    /// are removed.
    ///
    /// ```swift
    /// ReferenceInputNormalizer.normalize("John ٣：١٦") // "John 3:16"
    /// ```
    public static func normalize(_ input: String) -> String {
        let units = input.units
        return isAlreadyNormalized(units) ? input : String(units: detailed(units).normalized)
    }

    /// Normalizes `input` and keeps the UTF-16 source span of every output
    /// code unit, so that a position in the normalized text can be mapped back.
    public static func normalizeDetailed(_ input: String) -> ReferenceInputNormalization {
        detailed(input.units)
    }

    static func normalize(_ input: Units) -> Units {
        isAlreadyNormalized(input) ? input : detailed(input).normalized
    }

    /// Normalizes for parsing: surrounding whitespace is removed and every
    /// other whitespace character becomes a plain space, so the grammar only
    /// ever sees U+0020.
    static func normalizeForParsing(_ input: Units) -> Units {
        Text.trim(lineWhitespaceToSpace(normalize(input)))
    }

    /// Replaces tabs, line breaks and the other whitespace that normalization keeps.
    static func lineWhitespaceToSpace(_ value: Units) -> Units {
        guard value.contains(where: isLineWhitespace) else {
            return value
        }
        return value.map { isLineWhitespace($0) ? Text.space : $0 }
    }

    private static func isLineWhitespace(_ value: UInt16) -> Bool {
        (value >= 0x09 && value <= 0x0d) || value == 0x85 || value == 0x2028 || value == 0x2029
    }

    static func detailed(_ input: Units) -> ReferenceInputNormalization {
        var output = Units()
        output.reserveCapacity(input.count)
        var starts = [Int]()
        var ends = [Int]()
        starts.reserveCapacity(input.count)
        ends.reserveCapacity(input.count)
        var pendingRemovedStart = -1
        var lastEmissionStart = 0
        var offset = 0
        while offset < input.count {
            let value = Text.codePoint(input, at: offset)
            let sourceEnd = offset + (value > 0xffff ? 2 : 1)
            if isRemoved(value) {
                if output.isEmpty {
                    if pendingRemovedStart < 0 {
                        pendingRemovedStart = offset
                    }
                } else {
                    for index in lastEmissionStart..<output.count {
                        ends[index] = sourceEnd
                    }
                }
                offset = sourceEnd
                continue
            }
            let normalized = normalizeCodePoint(value)
            let sourceStart = pendingRemovedStart >= 0 ? pendingRemovedStart : offset
            pendingRemovedStart = -1
            lastEmissionStart = output.count
            if normalized > 0xffff {
                let scalar = normalized - 0x10000
                output.append(UInt16(0xd800 + (scalar >> 10)))
                output.append(UInt16(0xdc00 + (scalar & 0x3ff)))
                starts.append(sourceStart)
                ends.append(sourceEnd)
            } else {
                output.append(UInt16(normalized))
            }
            starts.append(sourceStart)
            ends.append(sourceEnd)
            offset = sourceEnd
        }
        return ReferenceInputNormalization(original: input, normalized: output, starts: starts, ends: ends)
    }

    static func isBidiControl(_ value: UInt32) -> Bool {
        value == 0x061c || value == 0x200e || value == 0x200f
            || (0x202a...0x202e).contains(value) || (0x2066...0x206f).contains(value)
    }

    /// Whether normalization would return `input` unchanged. Most input is
    /// plain text, and parsers normalize every candidate.
    private static func isAlreadyNormalized(_ input: Units) -> Bool {
        var offset = 0
        while offset < input.count {
            // ASCII is never removed or replaced.
            if input[offset] < 0x80 {
                offset += 1
                continue
            }
            let value = Text.codePoint(input, at: offset)
            if isRemoved(value) || normalizeCodePoint(value) != value {
                return false
            }
            offset += value > 0xffff ? 2 : 1
        }
        return true
    }

    private static func normalizeCodePoint(_ value: UInt32) -> UInt32 {
        // Fullwidth ASCII forms.
        if (0xff01...0xff5e).contains(value) {
            return value - 0xfee0
        }
        // Arabic-Indic and Eastern Arabic/Persian digits.
        if (0x0660...0x0669).contains(value) {
            return 0x30 + value - 0x0660
        }
        if (0x06f0...0x06f9).contains(value) {
            return 0x30 + value - 0x06f0
        }
        switch value {
        case 0x060c, 0x3001, 0xfe10, 0xfe11, 0xfe50, 0xfe51, 0xff64:
            return 0x2c
        case 0x061b, 0xfe14, 0xfe54:
            return 0x3b
        case 0x2236, 0xfe13, 0xfe55:
            return 0x3a
        case 0x05be, 0x2010...0x2015, 0x2212, 0x2e3a, 0x2e3b, 0xfe58, 0xfe63:
            return 0x2d
        case 0x00a0, 0x1680, 0x2000...0x200a, 0x202f, 0x205f, 0x3000:
            return 0x20
        default:
            return value
        }
    }

    private static func isRemoved(_ value: UInt32) -> Bool {
        if value < 0x00ad {
            return false
        }
        if isBidiControl(value) {
            return true
        }
        switch value {
        // Invisible formatting characters.
        case 0x00ad, 0x180e, 0x200b...0x200d, 0x2060, 0xfeff:
            return true
        // Variation selectors.
        case 0xfe00...0xfe0f, 0xe0100...0xe01ef:
            return true
        // Combining diacritics.
        case 0x0300...0x036f, 0x1dc0...0x1dff, 0x20d0...0x20ff, 0xfe20...0xfe2f:
            return true
        // Hebrew marks.
        case 0x0591...0x05bd, 0x05bf, 0x05c1...0x05c2, 0x05c4...0x05c5, 0x05c7:
            return true
        // Arabic marks.
        case 0x0610...0x061a, 0x064b...0x065f, 0x0670, 0x06d6...0x06dc, 0x06df...0x06e4,
            0x06e7...0x06e8, 0x06ea...0x06ed, 0x08d3...0x08e1, 0x08e3...0x08ff:
            return true
        default:
            return false
        }
    }
}
