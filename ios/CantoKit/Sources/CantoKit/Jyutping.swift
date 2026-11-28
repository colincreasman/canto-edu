import Foundation

/// One Jyutping syllable: initial + final + tone (LSHK romanisation).
public struct Syllable: Hashable, Codable, Sendable, CustomStringConvertible {
    public let initial: String
    public let final: String
    public let tone: Int

    public init(initial: String, final: String, tone: Int) {
        self.initial = initial
        self.final = final
        self.tone = tone
    }

    public var toneless: String { initial + final }
    public var description: String { toneless + String(tone) }

    /// Syllables ending in -p, -t or -k are "checked": short and clipped, only on tones 1, 3 and 6.
    public var isChecked: Bool {
        guard let last = final.last, final != "ng" else { return false }
        return last == "p" || last == "t" || last == "k"
    }

    /// Syllabic nasals such as 唔 m4 and 五 ng5 have no vowel at all.
    public var isSyllabicNasal: Bool { initial.isEmpty && (final == "m" || final == "ng") }

    public static func parse(_ token: String) -> Syllable? {
        let lower = token.lowercased()
        guard let toneChar = lower.last, let tone = Int(String(toneChar)), (1...6).contains(tone) else {
            return nil
        }
        return parse(toneless: String(lower.dropLast()), tone: tone)
    }

    /// Parses a syllable without its tone digit; `tone` is attached as given.
    public static func parse(toneless body: String, tone: Int) -> Syllable? {
        if body == "m" || body == "ng" { return Syllable(initial: "", final: body, tone: tone) }
        for initial in Jyutping.initials where body.hasPrefix(initial) {
            let rest = String(body.dropFirst(initial.count))
            if Jyutping.finals.contains(rest) { return Syllable(initial: initial, final: rest, tone: tone) }
        }
        if Jyutping.finals.contains(body) { return Syllable(initial: "", final: body, tone: tone) }
        return nil
    }
}

public enum Jyutping {
    /// Longest first so "gw" wins over "g" and "ng" over "n".
    public static let initials = ["gw", "kw", "ng", "b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "h", "w", "z", "c", "s", "j"]

    public static let finals: Set<String> = [
        "aa", "aai", "aau", "aam", "aan", "aang", "aap", "aat", "aak",
        "ai", "au", "am", "an", "ang", "ap", "at", "ak",
        "e", "ei", "eu", "em", "en", "eng", "ep", "et", "ek",
        "i", "iu", "im", "in", "ing", "ip", "it", "ik",
        "o", "oi", "ou", "on", "ong", "ot", "ok",
        "u", "ui", "un", "ung", "ut", "uk",
        "oe", "oeng", "oet", "oek", "eoi", "eon", "eot",
        "yu", "yun", "yut",
    ]

    /// Splits text into lowercase word tokens, dropping punctuation (keeps digits for tones).
    public static func tokens(in text: String) -> [String] {
        var tokens: [String] = []
        var current = ""
        for scalar in text.lowercased().unicodeScalars {
            if CharacterSet.lowercaseLetters.contains(scalar) && scalar.isASCII || CharacterSet.decimalDigits.contains(scalar) && scalar.isASCII {
                current.unicodeScalars.append(scalar)
            } else if !current.isEmpty {
                tokens.append(current)
                current = ""
            }
        }
        if !current.isEmpty { tokens.append(current) }
        return tokens
    }

    /// Every valid toned syllable in `text`, in order. Code-mixed English words are skipped.
    public static func syllables(in text: String) -> [Syllable] {
        tokens(in: text).compactMap(Syllable.parse)
    }

    public static func tones(in text: String) -> [Int] { syllables(in: text).map(\.tone) }

    /// True when every token is a toned Jyutping syllable.
    public static func isValid(_ text: String) -> Bool {
        let parts = tokens(in: text)
        return !parts.isEmpty && parts.allSatisfy { Syllable.parse($0) != nil }
    }

    /// True when every token is a Jyutping syllable with or without its tone digit.
    public static func looksLikeJyutping(_ text: String) -> Bool {
        let parts = tokens(in: text)
        guard !parts.isEmpty else { return false }
        return parts.allSatisfy { token in
            if Syllable.parse(token) != nil { return true }
            return Syllable.parse(toneless: token, tone: 1) != nil
        }
    }

    /// "sik6 zo2 faan6" -> "sik zo faan"
    public static func stripTones(_ text: String) -> String {
        tokens(in: text).map { token in
            token.last.map { $0.isNumber } == true ? String(token.dropLast()) : token
        }.joined(separator: " ")
    }
}
