import Foundation

/// Forgiving search over Jyutping: matches the ad-hoc spellings English speakers and
/// diaspora families write ("dor jeh", "do che", "m goi", "lei ho", "ngoh", "yum cha",
/// Yale "heui") as well as real Jyutping with or without tone numbers.
public enum LooseSpelling {

    /// Collapses distinctions an English ear blurs: aspiration (b/p, d/t, g/k, z/c),
    /// n/l, a dropped ng-, long vs short a, the rounded vowels, ou vs o.
    public static func skeleton(_ raw: String) -> String {
        var s = raw.lowercased().filter { $0.isLetter }
        if s == "m" || s == "ng" { return s }
        let initialMap: [(String, String)] = [
            ("ng", ""), ("gw", "gw"), ("kw", "gw"), ("z", "c"), ("c", "c"),
            ("n", "l"), ("l", "l"), ("b", "b"), ("p", "b"), ("d", "d"), ("t", "d"),
            ("g", "g"), ("k", "g"),
        ]
        for (from, to) in initialMap where s.hasPrefix(from) && s.count > from.count {
            s = to + s.dropFirst(from.count)
            break
        }
        for (from, to) in [("aa", "a"), ("eoi", "oi"), ("eo", "o"), ("oe", "o"), ("yu", "u"),
                           ("ou", "o"), ("ii", "i"), ("uu", "u")] {
            s = s.replacingOccurrences(of: from, with: to)
        }
        return s
    }

    /// Rewrites one informal or Yale token towards Jyutping spelling before skeletonising.
    public static func normaliseInformal(_ raw: String) -> String {
        var s = raw.lowercased().filter { $0.isLetter }
        guard !s.isEmpty else { return s }
        for (from, to) in [("ch", "c"), ("sh", "s"), ("ts", "c"), ("tz", "c"), ("dz", "c")] where s.hasPrefix(from) {
            s = to + s.dropFirst(from.count)
        }
        // Informal "j" is the z/c sound ("jeh", "jo"); informal "y" is Jyutping j ("yat", "yau").
        if s.hasPrefix("j") { s = "c" + s.dropFirst() }
        if s.hasPrefix("y") { s = "j" + s.dropFirst() }
        if s.hasPrefix("jyu") == false && s.hasPrefix("ju") { s = "jyu" + s.dropFirst(2) }
        for (from, to) in [("eui", "eoi"), ("ee", "i"), ("oo", "u"), ("oy", "oi"), ("ay", "ei"), ("ow", "au")] {
            s = s.replacingOccurrences(of: from, with: to)
        }
        // Yale marks low tones with an "h" after the vowel ("ngoh", "yahn"); English
        // spellers add "h"/"r" to open vowels ("dor", "jeh", "lah").
        var out = ""
        let chars = Array(s)
        for (index, char) in chars.enumerated() {
            let previousIsVowel = index > 0 && "aeiou".contains(chars[index - 1])
            if (char == "h" || char == "r") && previousIsVowel && index > 0 {
                let next = index + 1 < chars.count ? chars[index + 1] : nil
                if next == nil || !"aeiou".contains(next!) { continue }
            }
            out.append(char)
        }
        if out.hasSuffix("aw") { out = String(out.dropLast(2)) + "o" }
        return out
    }

    struct QueryToken {
        let skeleton: String
        let exact: String
        let tone: Int?
    }

    static func queryTokens(_ query: String) -> [QueryToken] {
        let tokens = Jyutping.tokens(in: query)
        let asJyutping = Jyutping.looksLikeJyutping(query)
        return tokens.map { token in
            var body = token
            var tone: Int?
            if let last = token.last, let digit = Int(String(last)), (1...6).contains(digit) {
                tone = digit
                body = String(token.dropLast())
            }
            let spelled = asJyutping ? body : normaliseInformal(body)
            return QueryToken(skeleton: skeleton(spelled), exact: body, tone: tone)
        }
    }

    /// Cost of skipping a syllable between two matched ones, e.g. the unstressed zo2 people
    /// leave out when they write "sik fan mei" for sik6 zo2 faan6 mei6.
    static let gapCost = 0.12

    /// 0 (perfect) ... 1 (no match) for a query against one Jyutping string, or nil when
    /// nothing lines up. Query syllables must match phrase syllables in order; a few
    /// skipped syllables in between are allowed at a small cost.
    public static func distance(query: String, jyutping: String) -> Double? {
        let q = queryTokens(query)
        let target = Jyutping.syllables(in: jyutping)
        guard !q.isEmpty, q.count <= target.count else { return nil }
        let targetSkeletons = target.map { skeleton($0.toneless) }
        func cost(_ token: QueryToken, _ index: Int) -> Double {
            let syllable = target[index]
            let skel = targetSkeletons[index]
            var cost = Double(editDistance(token.skeleton, skel)) / Double(max(token.skeleton.count, skel.count, 1))
            if token.exact == syllable.toneless { cost -= 0.05 }
            if let tone = token.tone, tone != syllable.tone { cost += 0.25 }
            return max(cost, 0)
        }
        // best[i][j]: cheapest way to match query tokens 0...i with token i on syllable j.
        var best = Array(repeating: Array(repeating: Double.infinity, count: target.count), count: q.count)
        for j in 0..<target.count { best[0][j] = cost(q[0], j) }
        if q.count > 1 {
            for i in 1..<q.count {
                for j in i..<target.count {
                    var previous = Double.infinity
                    for k in (i - 1)..<j where best[i - 1][k].isFinite {
                        previous = min(previous, best[i - 1][k] + Double(j - k - 1) * gapCost)
                    }
                    if previous.isFinite { best[i][j] = previous + cost(q[i], j) }
                }
            }
        }
        guard let total = best[q.count - 1].min(), total.isFinite else { return nil }
        let score = total / Double(q.count) + Double(target.count - q.count) * 0.02
        return score <= 0.4 ? score : nil
    }

    public static func editDistance(_ a: String, _ b: String) -> Int {
        let a = Array(a), b = Array(b)
        if a.isEmpty { return b.count }
        if b.isEmpty { return a.count }
        var previous = Array(0...b.count)
        var current = [Int](repeating: 0, count: b.count + 1)
        for i in 1...a.count {
            current[0] = i
            for j in 1...b.count {
                let substitution = previous[j - 1] + (a[i - 1] == b[j - 1] ? 0 : 1)
                current[j] = min(previous[j] + 1, current[j - 1] + 1, substitution)
            }
            swap(&previous, &current)
        }
        return previous[b.count]
    }
}
