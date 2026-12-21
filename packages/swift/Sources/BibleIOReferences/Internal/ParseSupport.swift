/// Shared number and verse-token rules of the parsers.
enum ParseSupport {
    static func checkNotEmpty(_ reference: Units) throws {
        if Text.isBlank(reference) {
            throw ParseFailure(.emptyReference, "reference must not be empty")
        }
    }

    /// Parses and broadly validates a chapter or verse number.
    static func number(_ value: Units, _ component: String, _ maximum: Int) throws -> Int {
        if value.isEmpty || !value.allSatisfy(Text.isAsciiDigit) {
            throw ParseFailure(.invalidNumericToken, "\(component) token \"\(String(units: value))\" is not an integer")
        }
        var result = 0
        for digit in value {
            result = result * 10 + Int(digit - 0x30)
            if result > maximum {
                throw ParseFailure(
                    .numericTokenOutOfRange,
                    "\(component) token \"\(String(units: value))\" exceeds the sanity limit \(maximum)"
                )
            }
        }
        if result <= 0 {
            throw ParseFailure(
                .nonPositiveNumericToken,
                "\(component) token \"\(String(units: value))\" must be greater than zero"
            )
        }
        return result
    }

    /// A verse number with an optional lowercase subdivision letter.
    struct VerseToken: Comparable {
        let verse: Int
        let letter: UInt16

        var subdivision: Character? {
            letter == 0 ? nil : Character(Unicode.Scalar(UInt8(letter)))
        }

        static func < (left: VerseToken, right: VerseToken) -> Bool {
            left.verse != right.verse ? left.verse < right.verse : left.letter < right.letter
        }
    }

    /// Parses a verse number with an optional letter, such as `16` or `16A`.
    static func verseToken(_ token: Units, _ component: String) throws -> VerseToken {
        var digits = 0
        while digits < token.count && Text.isAsciiDigit(token[digits]) {
            digits += 1
        }
        let hasLetter = digits == token.count - 1 && Text.isAsciiLetter(token[digits])
        if digits == 0 || (digits != token.count && !hasLetter) {
            throw ParseFailure(
                .patternMismatch,
                "\(component) token \"\(String(units: token))\" must be a number with an optional letter a-z"
            )
        }
        let verse = try number(Array(token[0..<digits]), component, Reference.maxVerseNumber)
        return VerseToken(verse: verse, letter: hasLetter ? token[digits] | 0x20 : 0)
    }
}
