import Foundation

/// One Cantonese line: characters (for audio and lookup), Jyutping (what you read) and English.
public struct Phrase: Codable, Hashable, Identifiable, Sendable {
    public var id: String
    public var chinese: String
    public var jyutping: String
    public var english: String
    public var note: String?
    public var speaker: String?

    public init(id: String, chinese: String, jyutping: String, english: String, note: String? = nil, speaker: String? = nil) {
        self.id = id
        self.chinese = chinese
        self.jyutping = jyutping
        self.english = english
        self.note = note
        self.speaker = speaker
    }
}

public struct PhraseSection: Codable, Hashable, Identifiable, Sendable {
    public enum Kind: String, Codable, Sendable { case ex, pairs, dialogue, table }

    public var title: String
    public var kind: Kind
    public var phrases: [Phrase]

    public var id: String { "\(kind.rawValue):\(title):\(phrases.first?.id ?? "")" }

    /// Contrasting pairs for `pairs` sections (lines 1-2, 3-4, ...).
    public var pairs: [(Phrase, Phrase)] {
        stride(from: 0, to: phrases.count - 1, by: 2).map { (phrases[$0], phrases[$0 + 1]) }
    }
}

public struct Deck: Codable, Hashable, Identifiable, Sendable {
    public var id: String
    public var title: String
    public var summary: String
    public var icon: String
    public var chapters: [Int]
    public var intro: String
    public var sections: [PhraseSection]

    public var phrases: [Phrase] { sections.flatMap(\.phrases) }
}

public struct SoundLesson: Codable, Hashable, Identifiable, Sendable {
    public var id: String
    public var title: String
    public var target: String
    public var tagline: String
    public var steps: [String]
    public var misleads: String
    public var sections: [PhraseSection]
}

public struct ToneContent: Codable, Hashable, Sendable {
    public var ladders: [PhraseSection]
    public var checked: PhraseSection?
    public var pairs: [PhraseSection]
    public var melodies: [PhraseSection]
}

/// The generic content shipped with the app (committed to the repo).
public struct CoreContent: Codable, Sendable {
    public var version: Int
    public var generatedAt: String
    public var decks: [Deck]
    public var sounds: [SoundLesson]
    public var tones: ToneContent
    public var builder: [LexItem]
}

/// A `::: hum` block: a tone melody the book asks you to hum before you say it.
public struct HumExample: Codable, Hashable, Sendable {
    public var jyutping: String
    public var text: String
}

public struct BookChapter: Codable, Hashable, Identifiable, Sendable {
    public var number: Int
    public var title: String
    public var part: String
    public var outcomes: [String]
    public var takeaways: [String]
    public var missions: [String]
    public var checkpoints: [String]
    public var sections: [PhraseSection]
    public var cantodict: [Int]
    public var hums: [HumExample]?

    public var id: Int { number }
    public var phrases: [Phrase] { sections.flatMap(\.phrases) }
}

/// Exported from your local manuscript at build time (never committed).
public struct BookContent: Codable, Sendable {
    public var title: String
    public var generatedAt: String
    public var chapters: [BookChapter]
}

public struct CantoDictExample: Codable, Hashable, Identifiable, Sendable {
    public var id: Int
    public var chinese: String
    public var jyutping: String
    public var english: String
    public var note: String?
    public var level: Int?

    public var phrase: Phrase {
        Phrase(id: "cantodict:\(id)", chinese: chinese, jyutping: jyutping, english: english, note: note)
    }
}

/// Personal-use CantoDict examples from your local cache (never committed or shared).
public struct CantoDictPack: Codable, Sendable {
    public var examples: [CantoDictExample]
}

public struct SearchHit: Identifiable, Hashable, Sendable {
    public var phrase: Phrase
    public var source: String
    public var score: Double
    public var id: String { phrase.id + "@" + source }
}

/// Everything the app can show, plus lookup and search across it.
public struct ContentLibrary: Sendable {
    public var core: CoreContent
    public var book: BookContent?
    public var cantodict: CantoDictPack?
    public private(set) var index: [(phrase: Phrase, source: String)] = []
    public private(set) var phrasesByID: [String: Phrase] = [:]

    public init(core: CoreContent, book: BookContent? = nil, cantodict: CantoDictPack? = nil) {
        self.core = core
        self.book = book
        self.cantodict = cantodict
        var entries: [(Phrase, String)] = []
        for deck in core.decks { entries += deck.phrases.map { ($0, deck.title) } }
        for chapter in book?.chapters ?? [] {
            let label = chapter.number < 100 ? "Ch \(chapter.number). \(chapter.title)" : chapter.title
            entries += chapter.phrases.map { ($0, label) }
        }
        for lesson in core.sounds { entries += lesson.sections.flatMap(\.phrases).map { ($0, lesson.title) } }
        let toneSections = core.tones.ladders + core.tones.pairs + core.tones.melodies + [core.tones.checked].compactMap { $0 }
        entries += toneSections.flatMap(\.phrases).map { ($0, "Tones") }
        for example in cantodict?.examples ?? [] { entries.append((example.phrase, "CantoDict")) }
        var seen = Set<String>()
        for (phrase, source) in entries where seen.insert(phrase.id + source).inserted {
            index.append((phrase, source))
            if phrasesByID[phrase.id] == nil { phrasesByID[phrase.id] = phrase }
        }
    }

    public static func load(from bundle: Bundle, subdirectory: String? = "Content") -> ContentLibrary? {
        func decode<T: Decodable>(_ name: String, as type: T.Type) -> T? {
            guard let url = bundle.url(forResource: name, withExtension: "json", subdirectory: subdirectory)
                    ?? bundle.url(forResource: name, withExtension: "json"),
                  let data = try? Data(contentsOf: url) else { return nil }
            return try? JSONDecoder().decode(type, from: data)
        }
        guard let core = decode("core", as: CoreContent.self) else { return nil }
        return ContentLibrary(core: core, book: decode("book", as: BookContent.self),
                              cantodict: decode("cantodict-personal", as: CantoDictPack.self))
    }

    /// Whole words beat word prefixes, which beat substrings.
    static func englishScore(_ query: String, _ english: String) -> Double? {
        let words = english.lowercased().split { !$0.isLetter && $0 != "'" }.map(String.init)
        let queryWords = query.split { !$0.isLetter && $0 != "'" }.map(String.init)
        guard !queryWords.isEmpty, !words.isEmpty else { return nil }
        var best: Double?
        for start in 0...(max(0, words.count - queryWords.count)) where start + queryWords.count <= words.count {
            let window = Array(words[start..<(start + queryWords.count)])
            if window == queryWords { return 0.08 }
            if zip(window, queryWords).allSatisfy({ $0.0.hasPrefix($0.1) }) { best = 0.12 }
        }
        if best == nil && query.count >= 3 && english.lowercased().contains(query) { best = 0.3 }
        return best
    }

    public func phrase(_ id: String) -> Phrase? { phrasesByID[id] }

    /// Searches characters, English and Jyutping, including informal spellings like "dor jeh".
    public func search(_ query: String, limit: Int = 60) -> [SearchHit] {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return [] }
        let hasHan = trimmed.unicodeScalars.contains { (0x3400...0x9FFF).contains($0.value) }
        let lower = trimmed.lowercased()
        var best: [String: SearchHit] = [:]
        for (phrase, source) in index {
            var score: Double?
            if hasHan {
                if phrase.chinese.contains(trimmed) { score = phrase.chinese == trimmed ? 0 : 0.1 }
            } else {
                score = LooseSpelling.distance(query: trimmed, jyutping: phrase.jyutping)
                if let english = Self.englishScore(lower, phrase.english) {
                    score = min(score ?? 1, english)
                }
            }
            guard let score else { continue }
            let hit = SearchHit(phrase: phrase, source: source, score: score)
            if let existing = best[phrase.id], existing.score <= score { continue }
            best[phrase.id] = hit
        }
        return best.values.sorted {
            $0.score != $1.score ? $0.score < $1.score : $0.phrase.jyutping.count < $1.phrase.jyutping.count
        }.prefix(limit).map { $0 }
    }
}
