// Evaluates a parity corpus with this package and writes one JSON result per line.
//
// Usage, from the repository root:
//     swift run -c release BibleIOReferencesParity CORPUS OUTPUT
//
// The corpus contains unpaired UTF-16 surrogates, which a Swift string cannot
// hold, so this tool reads JSON into code units itself and answers such cases
// with {"skip": ...}, as the Rust runner does.
import BibleIOReferences
import Foundation

/// A JSON value whose strings are kept as UTF-16 code units.
indirect enum Value {
    case null
    case bool(Bool)
    case number(Int)
    case string([UInt16])
    case array([Value])
    case object([(String, Value)])

    subscript(key: String) -> Value? {
        if case .object(let members) = self {
            return members.first { $0.0 == key }?.1
        }
        return nil
    }

    var string: String? {
        if case .string(let units) = self {
            let text = String(decoding: units, as: UTF16.self)
            return Array(text.utf16) == units ? text : nil
        }
        return nil
    }

    var isNull: Bool {
        if case .null = self { return true }
        return false
    }
}

struct Skip: Error {}

struct Reader {
    let units: [UInt16]
    var position = 0

    init(_ text: [UInt16]) { units = text }

    mutating func skipSpace() {
        while position < units.count, [0x20, 0x09, 0x0a, 0x0d].contains(units[position]) {
            position += 1
        }
    }

    mutating func value() -> Value {
        skipSpace()
        let current = units[position]
        switch current {
        case 0x7b:  // {
            position += 1
            var members = [(String, Value)]()
            skipSpace()
            while units[position] != 0x7d {
                guard case .string(let key) = value() else { fatalError("key") }
                skipSpace()
                position += 1  // :
                members.append((String(decoding: key, as: UTF16.self), value()))
                skipSpace()
                if units[position] == 0x2c {
                    position += 1
                    skipSpace()
                }
            }
            position += 1
            return .object(members)
        case 0x5b:  // [
            position += 1
            var items = [Value]()
            skipSpace()
            while units[position] != 0x5d {
                items.append(value())
                skipSpace()
                if units[position] == 0x2c {
                    position += 1
                }
                skipSpace()
            }
            position += 1
            return .array(items)
        case 0x22:
            return .string(string())
        case 0x74:
            position += 4
            return .bool(true)
        case 0x66:
            position += 5
            return .bool(false)
        case 0x6e:
            position += 4
            return .null
        default:
            let start = position
            while position < units.count, units[position] == 0x2d || (0x30...0x39).contains(units[position]) {
                position += 1
            }
            return .number(Int(String(decoding: units[start..<position], as: UTF16.self))!)
        }
    }

    private mutating func string() -> [UInt16] {
        var result = [UInt16]()
        position += 1
        while units[position] != 0x22 {
            let current = units[position]
            position += 1
            if current != 0x5c {
                result.append(current)
                continue
            }
            let escape = units[position]
            position += 1
            switch escape {
            case 0x75:  // u
                result.append(UInt16(String(decoding: units[position..<position + 4], as: UTF16.self), radix: 16)!)
                position += 4
            case 0x6e: result.append(0x0a)
            case 0x74: result.append(0x09)
            case 0x72: result.append(0x0d)
            case 0x62: result.append(0x08)
            case 0x66: result.append(0x0c)
            default: result.append(escape)
            }
        }
        position += 1
        return result
    }
}

/// Writes JSON with every non-ASCII code unit escaped.
func write(_ value: Any?, to output: inout String) {
    switch value {
    case nil, is NSNull:
        output += "null"
    case let flag as Bool:
        output += flag ? "true" : "false"
    case let number as Int:
        output += String(number)
    case let text as String:
        output += "\""
        for unit in text.utf16 {
            if unit == 0x22 || unit == 0x5c {
                output += "\\" + String(UnicodeScalar(UInt8(unit)))
            } else if unit < 0x20 || unit > 0x7e {
                output += "\\u" + String(format: "%04x", unit)
            } else {
                output += String(UnicodeScalar(UInt8(unit)))
            }
        }
        output += "\""
    case let json as Value:
        switch json {
        case .null: output += "null"
        case .bool(let flag): write(flag, to: &output)
        case .number(let number): write(number, to: &output)
        case .string(let units): write(String(decoding: units, as: UTF16.self), to: &output)
        case .array(let items): write(items.map { $0 as Any? }, to: &output)
        case .object(let members): writeObject(members.map { ($0.0, $0.1 as Any?) }, to: &output)
        }
    case let dictionary as [String: Any]:
        writeObject(dictionary.keys.sorted().map { ($0, dictionary[$0]) }, to: &output)
    case let list as [Any?]:
        output += "["
        for (index, item) in list.enumerated() {
            if index > 0 { output += "," }
            write(item, to: &output)
        }
        output += "]"
    default:
        fatalError("cannot write \(String(describing: value))")
    }
}

func writeObject(_ pairs: [(String, Any?)], to output: inout String) {
    output += "{"
    for (index, pair) in pairs.enumerated() {
        if index > 0 { output += "," }
        write(pair.0, to: &output)
        output += ":"
        write(pair.1, to: &output)
    }
    output += "}"
}

/// The JSON tree of an encodable value.
func tree<T: Encodable>(_ value: T) -> Value {
    let data = try! JSONEncoder().encode(value)
    var reader = Reader(Array(String(decoding: data, as: UTF8.self).utf16))
    return reader.value()
}

func required(_ value: Value?) throws -> String {
    guard let text = value?.string else { throw Skip() }
    return text
}

func table(_ value: Value?) -> [String: BibleBook] {
    var result = [String: BibleBook]()
    if case .object(let members)? = value {
        for (alias, code) in members {
            result[alias] = BibleBook(abbreviation: code.string!)!
        }
    }
    return result
}

var parsers = [String: ReferenceParser]()

func referenceParser(_ config: Value?) throws -> ReferenceParser {
    guard let config, !config.isNull else { return .standard }
    var key = ""
    write(String(describing: config), to: &key)
    if let parser = parsers[key] { return parser }
    var localized = [BibleLanguage: [String: BibleBook]]()
    if case .object(let members)? = config["aliasesByLanguage"] {
        for (code, aliases) in members {
            localized[BibleLanguage(code)!] = table(aliases)
        }
    }
    var preferred = [BibleLanguage]()
    if case .array(let items)? = config["preferred"] {
        preferred = items.map { BibleLanguage($0.string!)! }
    }
    let parser = try ReferenceParser(
        aliases: table(config["aliases"]), aliasesByLanguage: localized, preferredLanguages: preferred,
        ambiguityPolicy: config["ambiguity"]?.string == "reject" ? .reject : .preferLanguagePriority
    )
    parsers[key] = parser
    return parser
}

func outcome<T: Encodable & CustomStringConvertible>(_ result: ParseResult<T>) -> Any {
    switch result {
    case .success(let value, let metadata):
        return ["value": tree(value), "display": value.description, "meta": tree(metadata)] as [String: Any]
    case .failure(let error):
        return ["error": error.code.rawValue]
    }
}

func evaluate(_ c: Value) throws -> Any? {
    let text = try required(c["text"])
    let named = c["language"]?.string.map { BibleLanguage($0)! }
    let language = named ?? .auto
    let parser = try referenceParser(c["config"])
    switch c["op"]!.string! {
    case "ref":
        return outcome(parser.parseDetailed(text, language: language))
    case "verse":
        return outcome(parser.parseVerseDetailed(text, language: language))
    case "range":
        return outcome(parser.parseRangeDetailed(text, language: language))
    case "book":
        return parser.parseBook(text, language: language)?.abbreviation
    case "passage":
        var passageParser = PassageParser(referenceParser: parser)
        if case .array(let items)? = c["single"] {
            passageParser = PassageParser(
                referenceParser: parser, singleChapterBooks: items.map { BibleBook(abbreviation: $0.string!)! })
        }
        switch passageParser.parseDetailed(text, language: language) {
        case .failure(let error):
            return ["error": error.code.rawValue]
        case .success(let passage, let metadata):
            let decoded = try JSONDecoder().decode(Passage.self, from: JSONEncoder().encode(passage))
            precondition(decoded == passage, "JSON round trip")
            return [
                "value": tree(passage), "display": passage.displayString, "meta": tree(metadata),
                "osis": passage.osisIdentifier, "usfm": passage.usfmIdentifier,
            ] as [String: Any]
        }
    case "extract":
        var bare = false
        if case .bool(let flag)? = c["bare"] { bare = flag }
        var extractor = ReferenceExtractor(parser: PassageParser(referenceParser: parser), includeBareBooks: bare)
        if case .number(let behind)? = c["behind"], case .number(let ahead)? = c["ahead"] {
            extractor = ReferenceExtractor(
                parser: PassageParser(referenceParser: parser), includeBareBooks: bare, maxLookBehind: behind,
                maxLookAhead: ahead)
        }
        return extractor.extract(from: text, language: language).map { match -> Any in
            [
                "start": match.utf16Range.lowerBound, "end": match.utf16Range.upperBound,
                "source": match.sourceText, "value": tree(match.passage), "meta": tree(match.metadata),
            ] as [String: Any]
        }
    case "format":
        var compact = true
        if case .bool(let flag)? = c["compact"] { compact = flag }
        return try Passage.parse(text).formatted(
            language: named ?? .english, bookNameStyle: c["style"]?.string == "short" ? .short : .long,
            compactRanges: compact)
    case "lang":
        return BibleLanguage(text)?.code
    case "norm":
        let detailed = ReferenceInputNormalizer.normalizeDetailed(text)
        return [
            "text": detailed.normalizedText,
            "spans": detailed.sourceSpans.map { [$0.lowerBound, $0.upperBound] },
        ] as [String: Any]
    case "osis", "usfm":
        do {
            let reference =
                c["op"]!.string! == "osis"
                ? try Reference(osisIdentifier: text) : try Reference(usfmIdentifier: text)
            return tree(reference)
        } catch is ReferenceFormatError {
            return ["error": "format"]
        }
    case "label":
        switch VerseLabel.parseDetailed(text) {
        case .failure(let error):
            return ["error": error.code.rawValue]
        case .success(let label, let metadata):
            return [
                "display": label.displayString, "combined": label.isCombined,
                "reference": tree(try label.reference(in: .john, chapter: 1)), "normalized": metadata.normalizedInput,
            ] as [String: Any]
        }
    case let op:
        fatalError("unknown op \(op)")
    }
}

let arguments = CommandLine.arguments
let corpus = try String(contentsOfFile: arguments[1], encoding: .utf8)
var output = ""
var count = 0
for line in corpus.split(separator: "\n") where !line.isEmpty {
    var reader = Reader(Array(line.utf16))
    let c = reader.value()
    let result: Any?
    do {
        result = try evaluate(c)
    } catch is Skip {
        result = ["skip": "text is not valid Unicode (unpaired surrogate)"]
    } catch let error as ReferenceParseError {
        result = ["error": error.code.rawValue]
    } catch {
        result = ["crash": String(describing: error)]
    }
    write(result, to: &output)
    output += "\n"
    count += 1
}
try output.write(toFile: arguments[2], atomically: true, encoding: .utf8)
FileHandle.standardError.write("\(count) cases evaluated\n".data(using: .utf8)!)
