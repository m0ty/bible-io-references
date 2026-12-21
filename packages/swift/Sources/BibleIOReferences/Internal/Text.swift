// Text is handled internally as UTF-16 code units, as in the Dart, TypeScript,
// C# and Kotlin packages. Offsets are therefore UTF-16 offsets, and lookups
// compare code units exactly: Swift's own string comparison would treat
// canonically equivalent spellings as equal, which the other packages do not.

/// A string as UTF-16 code units.
typealias Units = [UInt16]

extension String {
    /// The UTF-16 code units of this string.
    var units: Units { Array(utf16) }

    /// Creates a string from UTF-16 code units.
    init(units: some Collection<UInt16>) {
        self.init(decoding: units, as: UTF16.self)
    }
}

/// Whitespace and case helpers that match the other BibleIO References
/// packages exactly, independent of locale and of the platform's own
/// definition of whitespace.
enum Text {
    static let space: UInt16 = 0x20

    /// The Unicode White_Space characters the grammar skips, without U+0085,
    /// plus U+FEFF.
    static func isSpace(_ value: UInt16) -> Bool {
        if value <= 0x20 {
            return value == 0x20 || (value >= 0x09 && value <= 0x0d)
        }
        if value < 0xa0 {
            return false
        }
        return value == 0xa0
            || value == 0x1680
            || (value >= 0x2000 && value <= 0x200a)
            || value == 0x2028
            || value == 0x2029
            || value == 0x202f
            || value == 0x205f
            || value == 0x3000
            || value == 0xfeff
    }

    /// Any character except a line terminator.
    static func isAny(_ value: UInt16) -> Bool {
        value != 0x0a && value != 0x0d && value != 0x2028 && value != 0x2029
    }

    private static func isTrimmed(_ value: UInt16) -> Bool {
        isSpace(value) || value == 0x85
    }

    /// Removes leading and trailing whitespace, including U+0085.
    static func trim(_ value: Units) -> Units {
        var start = 0
        var end = value.count
        while start < end && isTrimmed(value[start]) {
            start += 1
        }
        while end > start && isTrimmed(value[end - 1]) {
            end -= 1
        }
        return start == 0 && end == value.count ? value : Array(value[start..<end])
    }

    /// Removes leading whitespace, including U+0085.
    static func trimStart(_ value: Units) -> Units {
        var start = 0
        while start < value.count && isTrimmed(value[start]) {
            start += 1
        }
        return start == 0 ? value : Array(value[start...])
    }

    /// Replaces every run of whitespace with one space.
    static func collapseWhitespace(_ value: Units) -> Units {
        var needed = false
        for index in value.indices {
            let current = value[index]
            if isSpace(current)
                && (current != space || (index + 1 < value.count && isSpace(value[index + 1])))
            {
                needed = true
                break
            }
        }
        if !needed {
            return value
        }
        var result = Units()
        result.reserveCapacity(value.count)
        var inRun = false
        for current in value {
            if isSpace(current) {
                if !inRun {
                    result.append(space)
                }
                inRun = true
            } else {
                result.append(current)
                inRun = false
            }
        }
        return result
    }

    /// Whether `value` is empty or only whitespace.
    static func isBlank(_ value: Units) -> Bool {
        value.allSatisfy(isTrimmed)
    }

    static func isAsciiDigit(_ value: UInt16) -> Bool {
        value >= 0x30 && value <= 0x39
    }

    static func isAsciiLetter(_ value: UInt16) -> Bool {
        (value >= 0x41 && value <= 0x5a) || (value >= 0x61 && value <= 0x7a)
    }

    /// Returns `value` without any occurrence of `removed`.
    static func without(_ value: Units, _ removed: UInt16) -> Units {
        value.contains(removed) ? value.filter { $0 != removed } : value
    }

    static func indexOf(_ value: Units, _ unit: UInt16, from start: Int = 0) -> Int? {
        var index = start
        while index < value.count {
            if value[index] == unit {
                return index
            }
            index += 1
        }
        return nil
    }

    static func startsWith(_ value: Units, _ prefix: Units, at offset: Int) -> Bool {
        if offset + prefix.count > value.count {
            return false
        }
        for index in prefix.indices where value[offset + index] != prefix[index] {
            return false
        }
        return true
    }

    // MARK: - Case

    /// Lowercases independently of locale, as `String.toLowerCase(Locale.ROOT)`
    /// does on the JVM: each character's full lowercase mapping, with a
    /// capital sigma that ends a word becoming a final sigma.
    static func toLower(_ value: Units) -> Units {
        if value.allSatisfy({ $0 < 0x80 }) {
            return value.map { $0 >= 0x41 && $0 <= 0x5a ? $0 | 0x20 : $0 }
        }
        let scalars = decode(value)
        var result = Units()
        result.reserveCapacity(value.count)
        for (index, item) in scalars.enumerated() {
            guard let scalar = item.scalar else {
                result.append(item.lone)
                continue
            }
            if scalar.value < 0x80 {
                let unit = UInt16(scalar.value)
                result.append(unit >= 0x41 && unit <= 0x5a ? unit | 0x20 : unit)
                continue
            }
            if scalar.value == 0x03a3 {
                result.append(isFinalSigma(scalars, index) ? 0x03c2 : 0x03c3)
                continue
            }
            if !scalar.properties.changesWhenLowercased {
                result.append(contentsOf: UTF16.encode(scalar)!)
                continue
            }
            result.append(contentsOf: scalar.properties.lowercaseMapping.utf16)
        }
        return result
    }

    /// The Final_Sigma condition of the Unicode case mapping rules.
    private static func isFinalSigma(_ scalars: [DecodedUnit], _ index: Int) -> Bool {
        var before = index - 1
        var precededByCased = false
        while before >= 0 {
            guard let scalar = scalars[before].scalar else { break }
            if scalar.properties.isCaseIgnorable {
                before -= 1
                continue
            }
            precededByCased = scalar.properties.isCased
            break
        }
        if !precededByCased {
            return false
        }
        var after = index + 1
        while after < scalars.count {
            guard let scalar = scalars[after].scalar else { return true }
            if scalar.properties.isCaseIgnorable {
                after += 1
                continue
            }
            return !scalar.properties.isCased
        }
        return true
    }

    /// A Unicode scalar, or an unpaired surrogate.
    struct DecodedUnit {
        var scalar: Unicode.Scalar?
        var lone: UInt16
    }

    static func decode(_ value: Units) -> [DecodedUnit] {
        var result = [DecodedUnit]()
        result.reserveCapacity(value.count)
        var index = 0
        while index < value.count {
            let point = codePoint(value, at: index)
            if let scalar = Unicode.Scalar(point) {
                result.append(DecodedUnit(scalar: scalar, lone: 0))
            } else {
                result.append(DecodedUnit(scalar: nil, lone: value[index]))
            }
            index += point > 0xffff ? 2 : 1
        }
        return result
    }

    // MARK: - Code points

    static func isHighSurrogate(_ unit: UInt16) -> Bool { unit >= 0xd800 && unit <= 0xdbff }

    static func isLowSurrogate(_ unit: UInt16) -> Bool { unit >= 0xdc00 && unit <= 0xdfff }

    /// The code point at `offset`; an unpaired surrogate is returned as itself.
    static func codePoint(_ value: Units, at offset: Int) -> UInt32 {
        let first = value[offset]
        if isHighSurrogate(first) && offset + 1 < value.count {
            let second = value[offset + 1]
            if isLowSurrogate(second) {
                return 0x10000 + (UInt32(first - 0xd800) << 10) + UInt32(second - 0xdc00)
            }
        }
        return UInt32(first)
    }

    /// The code point that ends just before `offset`.
    static func codePoint(_ value: Units, before offset: Int) -> UInt32 {
        let last = value[offset - 1]
        if isLowSurrogate(last) && offset >= 2 {
            let first = value[offset - 2]
            if isHighSurrogate(first) {
                return 0x10000 + (UInt32(first - 0xd800) << 10) + UInt32(last - 0xdc00)
            }
        }
        return UInt32(last)
    }

    // MARK: - Numbers

    /// Decimal digits of a non-negative integer.
    static func digits(_ value: Int) -> Units {
        String(value).units
    }
}

/// A key compared by its exact code units.
typealias UnitKey = Units
