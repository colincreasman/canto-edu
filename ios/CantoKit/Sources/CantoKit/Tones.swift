import Foundation

public enum ContourShape: String, Codable, Sendable {
    case level, rising, falling
}

/// One of the six Cantonese tones, described the way the book teaches it: Chao pitch
/// levels (1 = lowest, 5 = highest) mapped onto movable-do solfège above your "do".
public struct ToneInfo: Hashable, Sendable, Identifiable {
    public let number: Int
    public let name: String
    /// Chao tone letters, e.g. [5, 5] for high level, [2, 5] for the high rise.
    public let chao: [Int]
    public let solfege: String
    public let shape: ContourShape
    public let hint: String

    public var id: Int { number }

    /// Semitones above your "do" at the start and end of the syllable.
    public var startSemitone: Double { ToneInfo.semitones(forChao: chao.first ?? 3) }
    public var endSemitone: Double { ToneInfo.semitones(forChao: chao.last ?? 3) }

    /// Chao level -> scale degree: 1 do, 2 re, 3 mi, 4 fa, 5 sol.
    public static func semitones(forChao level: Int) -> Double {
        switch level {
        case ...1: return 0
        case 2: return 2
        case 3: return 4
        case 4: return 5
        default: return 7
        }
    }
}

public enum Tones {
    public static let all: [ToneInfo] = [
        ToneInfo(number: 1, name: "high level", chao: [5, 5], solfege: "sol", shape: .level,
                 hint: "Hold a high, steady note. Some older and Guangzhou-style speakers let it fall slightly."),
        ToneInfo(number: 2, name: "high rising", chao: [2, 5], solfege: "re → sol", shape: .rising,
                 hint: "Start low-ish and slide up to the top, like a surprised \"huh?\""),
        ToneInfo(number: 3, name: "mid level", chao: [3, 3], solfege: "mi", shape: .level,
                 hint: "Your relaxed middle voice, held flat."),
        ToneInfo(number: 4, name: "low falling", chao: [2, 1], solfege: "re → do", shape: .falling,
                 hint: "Sink to the floor of your range; many speakers just sit there low."),
        ToneInfo(number: 5, name: "low rising", chao: [2, 3], solfege: "re → mi", shape: .rising,
                 hint: "A small, lazy rise from low to the middle; smaller than tone 2."),
        ToneInfo(number: 6, name: "low level", chao: [2, 2], solfege: "re", shape: .level,
                 hint: "Low and flat, a whole step under tone 3."),
    ]

    public static func info(_ tone: Int) -> ToneInfo {
        all[max(0, min(5, tone - 1))]
    }

    /// The tone melody of a Jyutping line, one note per syllable.
    public static func melody(for jyutping: String) -> [MelodyNote] {
        Jyutping.syllables(in: jyutping).map { MelodyNote(syllable: $0) }
    }

    /// "do1 ze6" -> "sol · re"
    public static func solfegeLine(for jyutping: String) -> String {
        melody(for: jyutping).map { info($0.syllable.tone).solfege }.joined(separator: " · ")
    }
}

public struct MelodyNote: Hashable, Sendable {
    public let syllable: Syllable
    public var startSemitone: Double { Tones.info(syllable.tone).startSemitone }
    public var endSemitone: Double { Tones.info(syllable.tone).endSemitone }
    /// Checked syllables (-p/-t/-k) are staccato: about half the length, clipped at the end.
    public var duration: Double { syllable.isChecked ? 0.2 : 0.42 }

    public init(syllable: Syllable) {
        self.syllable = syllable
    }
}
