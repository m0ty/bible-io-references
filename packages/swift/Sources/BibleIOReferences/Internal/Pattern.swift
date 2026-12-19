// A small backtracking matcher for the grammar's patterns. The other packages
// use their platform's regular expressions; Swift's would need Foundation on
// Linux and match grapheme clusters, so the few patterns needed are built
// from these nodes and matched over UTF-16 code units with the same
// semantics: greedy and lazy repetition, optional groups tried first, and
// alternatives in order.

/// A set of code units.
enum UnitClass: Sendable {
    case digit
    case space
    case any
    case dash
    case colonOrPeriod
    case letterOrDigit
    case asciiLetter
    case lowercaseLetter
    case usfmBookCharacter
    case notSpace
    case unit(UInt16)

    func contains(_ unit: UInt16) -> Bool {
        switch self {
        case .digit: return Text.isAsciiDigit(unit)
        case .space: return Text.isSpace(unit)
        case .any: return Text.isAny(unit)
        case .dash: return unit == 0x2d || unit == 0x2013 || unit == 0x2014 || unit == 0x2015
        case .colonOrPeriod: return unit == 0x3a || unit == 0x2e
        case .letterOrDigit: return Text.isAsciiDigit(unit) || Text.isAsciiLetter(unit)
        case .asciiLetter: return Text.isAsciiLetter(unit)
        case .lowercaseLetter: return unit >= 0x61 && unit <= 0x7a
        case .usfmBookCharacter: return (unit >= 0x41 && unit <= 0x5a) || (unit >= 0x31 && unit <= 0x34)
        case .notSpace: return unit != 0x20
        case .unit(let value): return unit == value
        }
    }
}

indirect enum PatternNode: Sendable {
    /// Between `min` and `max` units of a class.
    case repeated(UnitClass, min: Int, max: Int, lazy: Bool)
    case literal(Units)
    case group(Int, PatternNode)
    /// An optional part, tried first.
    case optional(PatternNode)
    case sequence([PatternNode])
    case alternatives([PatternNode])
    /// Succeeds when the previous unit is not in the class.
    case notPrecededBy(UnitClass)
    /// Succeeds when the next unit is in the class, without consuming it.
    case followedBy(UnitClass)

    static func one(_ c: UnitClass) -> PatternNode { .repeated(c, min: 1, max: 1, lazy: false) }
    static func star(_ c: UnitClass) -> PatternNode { .repeated(c, min: 0, max: .max, lazy: false) }
    static func plus(_ c: UnitClass) -> PatternNode { .repeated(c, min: 1, max: .max, lazy: false) }
    static func lazyPlus(_ c: UnitClass) -> PatternNode { .repeated(c, min: 1, max: .max, lazy: true) }
    static func optionalOne(_ c: UnitClass) -> PatternNode { .repeated(c, min: 0, max: 1, lazy: false) }
    static func literal(_ text: String) -> PatternNode { .literal(text.units) }
}

/// The groups captured by a successful match, as offsets into the text.
struct PatternMatch {
    let text: Units
    let captures: [Int]
    let end: Int

    /// The text of a group, or `nil` when it did not participate.
    func group(_ index: Int) -> Units? {
        let start = captures[index * 2]
        if start < 0 {
            return nil
        }
        return Array(text[start..<captures[index * 2 + 1]])
    }

    func has(_ index: Int) -> Bool { captures[index * 2] >= 0 }
}

struct Pattern: Sendable {
    let root: PatternNode
    let groupCount: Int

    init(groups: Int, _ nodes: PatternNode...) {
        root = .sequence(nodes)
        groupCount = groups
    }

    /// Matches the whole of `text[start..<end]`.
    func matches(_ text: Units, from start: Int = 0, to end: Int? = nil) -> PatternMatch? {
        let limit = end ?? text.count
        return run(text, start, limit, whole: true)
    }

    /// Matches a prefix of `text[start..<end]`.
    func matchesPrefix(_ text: Units, from start: Int = 0, to end: Int? = nil) -> PatternMatch? {
        let limit = end ?? text.count
        return run(text, start, limit, whole: false)
    }

    private func run(_ text: Units, _ start: Int, _ limit: Int, whole: Bool) -> PatternMatch? {
        let engine = Engine(text: text, low: start, high: limit, groups: groupCount)
        var finish = -1
        let found = engine.match(root, start) { position in
            if whole && position != limit {
                return false
            }
            finish = position
            return true
        }
        return found ? PatternMatch(text: text, captures: engine.captures, end: finish) : nil
    }
}

private final class Engine {
    let text: Units
    let low: Int
    let high: Int
    var captures: [Int]

    init(text: Units, low: Int, high: Int, groups: Int) {
        self.text = text
        self.low = low
        self.high = high
        captures = Array(repeating: -1, count: (groups + 1) * 2)
    }

    func match(_ node: PatternNode, _ position: Int, _ next: (Int) -> Bool) -> Bool {
        switch node {
        case let .repeated(unitClass, min, max, lazy):
            var count = 0
            var index = position
            while count < max && index < high && unitClass.contains(text[index]) {
                index += 1
                count += 1
            }
            if count < min {
                return false
            }
            if lazy {
                var taken = min
                while taken <= count {
                    if next(position + taken) {
                        return true
                    }
                    taken += 1
                }
            } else {
                var taken = count
                while taken >= min {
                    if next(position + taken) {
                        return true
                    }
                    taken -= 1
                }
            }
            return false
        case let .literal(units):
            if position + units.count > high {
                return false
            }
            for offset in units.indices where text[position + offset] != units[offset] {
                return false
            }
            return next(position + units.count)
        case let .group(index, inner):
            let savedStart = captures[index * 2]
            let savedEnd = captures[index * 2 + 1]
            let found = match(inner, position) { end in
                let innerStart = self.captures[index * 2]
                let innerEnd = self.captures[index * 2 + 1]
                self.captures[index * 2] = position
                self.captures[index * 2 + 1] = end
                if next(end) {
                    return true
                }
                self.captures[index * 2] = innerStart
                self.captures[index * 2 + 1] = innerEnd
                return false
            }
            if !found {
                captures[index * 2] = savedStart
                captures[index * 2 + 1] = savedEnd
            }
            return found
        case let .optional(inner):
            if match(inner, position, next) {
                return true
            }
            return next(position)
        case let .sequence(nodes):
            return sequence(nodes, 0, position, next)
        case let .alternatives(nodes):
            for item in nodes where match(item, position, next) {
                return true
            }
            return false
        case let .notPrecededBy(unitClass):
            if position > low && unitClass.contains(text[position - 1]) {
                return false
            }
            return next(position)
        case let .followedBy(unitClass):
            return position < high && unitClass.contains(text[position]) && next(position)
        }
    }

    private func sequence(_ nodes: [PatternNode], _ index: Int, _ position: Int, _ next: (Int) -> Bool) -> Bool {
        if index == nodes.count {
            return next(position)
        }
        return match(nodes[index], position) { end in
            self.sequence(nodes, index + 1, end, next)
        }
    }
}
