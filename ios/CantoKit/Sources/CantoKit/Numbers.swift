import Foundation

/// A spoken Cantonese phrase as (characters, Jyutping) pieces, one syllable each.
public struct Spoken: Hashable, Sendable {
    public struct Piece: Hashable, Sendable {
        public let chinese: String
        public let jyutping: String
        public init(_ chinese: String, _ jyutping: String) {
            self.chinese = chinese
            self.jyutping = jyutping
        }
    }

    public var pieces: [Piece]

    public init(_ pieces: [Piece] = []) { self.pieces = pieces }

    public var chinese: String { pieces.map(\.chinese).joined() }
    public var jyutping: String { pieces.map(\.jyutping).joined(separator: " ") }

    static func + (lhs: Spoken, rhs: Spoken) -> Spoken { Spoken(lhs.pieces + rhs.pieces) }
    static func + (lhs: Spoken, rhs: Piece) -> Spoken { Spoken(lhs.pieces + [rhs]) }
}

/// Numbers, prices and clock times, following the rules in Chapter 13 of the book:
/// four-digit groups (萬, 億), one 零 per internal gap, 兩 for counting and at the front
/// of a number, 二 for tens, tails, digits, ordinals and dates.
public enum CantoneseNumbers {
    static let digits: [Spoken.Piece] = [
        .init("零", "ling4"), .init("一", "jat1"), .init("二", "ji6"), .init("三", "saam1"),
        .init("四", "sei3"), .init("五", "ng5"), .init("六", "luk6"), .init("七", "cat1"),
        .init("八", "baat3"), .init("九", "gau2"),
    ]
    static let loeng = Spoken.Piece("兩", "loeng5")
    static let placeUnits: [Spoken.Piece?] = [nil, .init("十", "sap6"), .init("百", "baak3"), .init("千", "cin1")]
    static let groupUnits: [Spoken.Piece?] = [nil, .init("萬", "maan6"), .init("億", "jik1")]

    public static let maximum = 999_999_999_999

    /// The full cardinal form: 105 -> 一百零五, 20200 -> 兩萬零兩百.
    public static func number(_ n: Int) -> Spoken {
        precondition(n >= 0 && n <= maximum, "out of range")
        if n == 0 { return Spoken([digits[0]]) }
        let digitsOf = String(n).compactMap { Int(String($0)) }
        let top = digitsOf.count - 1
        var out: [Spoken.Piece] = []
        var lastNonZero: Int?
        for (index, digit) in digitsOf.enumerated() {
            let position = top - index
            let place = position % 4
            let group = position / 4
            if digit != 0 {
                if let last = lastNonZero, last - position > 1 { out.append(digits[0]) }
                let atFront = out.isEmpty || out.last == digits[0]
                let beforeBigUnit = place >= 2 || (place == 0 && group > 0)
                if digit == 1 && place == 1 && out.isEmpty {
                    // 十, 十五, 十萬: a leading one before 十 is silent.
                } else if digit == 2 && beforeBigUnit && atFront {
                    out.append(loeng)
                } else {
                    out.append(digits[digit])
                }
                if let unit = placeUnits[place] { out.append(unit) }
                lastNonZero = position
            }
            if place == 0, group > 0, let unit = groupUnits[group] {
                let groupStart = max(0, index - 3)
                if digitsOf[groupStart...index].contains(where: { $0 != 0 }) { out.append(unit) }
            }
        }
        return Spoken(out)
    }

    /// Counting form before a measure word: 2 -> 兩 (兩個), everything else as `number`.
    public static func count(_ n: Int) -> Spoken {
        n == 2 ? Spoken([loeng]) : number(n)
    }

    /// Short forms heard in real speech: 廿五, 卅二, 四呀一, 百五 (150), 千五, 萬二, 兩萬二.
    /// Returns nil when the number has no common short form.
    public static func casual(_ n: Int) -> Spoken? {
        switch n {
        case 21...29: return Spoken([.init("廿", "jaa6"), digits[n - 20]])
        case 31...39: return Spoken([.init("卅", "saa1"), digits[n - 30]])
        case 41...99 where n % 10 != 0:
            return Spoken([digits[n / 10], .init("呀", "aa6"), digits[n % 10]])
        default: break
        }
        for (unitValue, unit) in [(10_000, Spoken.Piece("萬", "maan6")), (1_000, .init("千", "cin1")), (100, .init("百", "baak3"))] {
            let lead = n / unitValue
            let rest = n % unitValue
            let next = unitValue / 10
            guard (1...9).contains(lead), rest > 0, rest % next == 0, rest / next <= 9 else { continue }
            let head: [Spoken.Piece] = lead == 1 ? [] : (lead == 2 ? [loeng] : [digits[lead]])
            return Spoken(head + [unit, digits[rest / next]])
        }
        return nil
    }

    /// Digit by digit, as for phone numbers: 二 for 2, 零 for 0.
    public static func digitString(_ text: String) -> Spoken {
        Spoken(text.compactMap { Int(String($0)) }.map { digits[$0] })
    }

    public static func year(_ year: Int) -> Spoken {
        digitString(String(year)) + Spoken.Piece("年", "nin4")
    }

    public static func ordinal(_ n: Int) -> Spoken { Spoken([.init("第", "dai6")]) + number(n) }

    /// 12-hour clock time with the book's 字 (five-minute) system.
    /// Returns the main form first, then common alternatives.
    public static func time(hour: Int, minute: Int, withPeriod: Bool = false) -> [Spoken] {
        precondition((0...23).contains(hour) && (0...59).contains(minute))
        let hour12 = hour % 12 == 0 ? 12 : hour % 12
        var base = withPeriod ? period(hour) : Spoken()
        base = base + count(hour12) + Spoken.Piece("點", "dim2")
        switch minute {
        case 0:
            return [base, base + Spoken.Piece("正", "zing3")]
        case 30:
            return [base + Spoken.Piece("半", "bun3")]
        case let m where m % 5 == 0:
            let units = m / 5
            var forms = [base + number(units),
                         base + count(units) + Spoken.Piece("個", "go3") + Spoken.Piece("字", "zi6")]
            if m == 15 { forms.append(base + Spoken([.init("一", "jat1"), .init("個", "go3"), .init("骨", "gwat1")])) }
            if m == 45 { forms.append(base + Spoken([.init("三", "saam1"), .init("個", "go3"), .init("骨", "gwat1")])) }
            return forms
        default:
            let minutes = minute < 10 ? Spoken([digits[0], digits[minute]]) : number(minute)
            return [base + minutes + Spoken.Piece("分", "fan1")]
        }
    }

    static func period(_ hour: Int) -> Spoken {
        switch hour {
        case 5...11: return Spoken([.init("朝", "ziu1"), .init("早", "zou2")])
        case 12...13: return Spoken([.init("晏", "aan3"), .init("晝", "zau3")])
        case 14...17: return Spoken([.init("下", "haa6"), .init("晝", "zau3")])
        case 18...23: return Spoken([.init("夜", "je6"), .init("晚", "maan5")])
        default: return Spoken([.init("凌", "ling4"), .init("晨", "san4")])
        }
    }

    /// Everyday prices in dollars: whole dollars, 50 cents, or a multiple of ten cents.
    /// Returns nil for amounts people would not normally say aloud this way.
    public static func price(cents: Int) -> [Spoken]? {
        guard cents > 0 else { return nil }
        let dollars = cents / 100
        let rest = cents % 100
        let man = Spoken.Piece("蚊", "man1")
        let go = Spoken.Piece("個", "go3")
        let hou = Spoken.Piece("毫", "hou4")
        let bun = Spoken.Piece("半", "bun3")
        if dollars == 0 {
            guard rest % 10 == 0 else { return nil }
            return [count(rest / 10) + hou]
        }
        if dollars > 99_999_999 { return nil }
        switch rest {
        case 0:
            var forms = [count(dollars) + man]
            if let short = casual(dollars), dollars >= 100 { forms.append(short + man) }
            return forms
        case 50:
            return [count(dollars) + man + bun, count(dollars) + go + bun]
        case let r where r % 10 == 0:
            return [count(dollars) + go + digits[r / 10], count(dollars) + man + count(r / 10) + hou]
        default:
            return nil
        }
    }
}
