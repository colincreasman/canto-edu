import Foundation

/// How well you recalled a card.
public enum Grade: Int, Codable, CaseIterable, Sendable, Identifiable {
    case again = 0, hard, good, easy
    public var id: Int { rawValue }

    public var label: String {
        switch self {
        case .again: return "Again"
        case .hard: return "Hard"
        case .good: return "Good"
        case .easy: return "Easy"
        }
    }
}

/// Spaced-repetition state for one card (an SM-2 variant, close to what Anki does).
public struct CardState: Codable, Hashable, Sendable {
    public var ease: Double = 2.5
    /// Days until the next review once the card has graduated.
    public var interval: Double = 0
    public var reps: Int = 0
    public var lapses: Int = 0
    public var due: Date
    public var lastReviewed: Date?

    public init(due: Date) { self.due = due }

    public var isNew: Bool { lastReviewed == nil }
}

public enum Scheduler {
    public static let minimumEase = 1.3
    /// A failed card comes back within the same session.
    public static let relearnDelay: TimeInterval = 10 * 60

    public static func review(_ state: CardState, grade: Grade, now: Date = Date()) -> CardState {
        var next = state
        next.lastReviewed = now
        switch grade {
        case .again:
            next.reps = 0
            next.lapses += state.isNew ? 0 : 1
            next.interval = 0
            next.ease = max(minimumEase, state.ease - 0.2)
            next.due = now.addingTimeInterval(relearnDelay)
            return next
        case .hard:
            next.ease = max(minimumEase, state.ease - 0.15)
            next.interval = state.reps == 0 ? 1 : max(1, state.interval * 1.2)
        case .good:
            switch state.reps {
            case 0: next.interval = 1
            case 1: next.interval = 3
            default: next.interval = max(state.interval + 1, state.interval * state.ease)
            }
        case .easy:
            next.ease = state.ease + 0.15
            next.interval = state.reps == 0 ? 4 : max(state.interval + 1, state.interval * state.ease * 1.3)
        }
        next.reps += 1
        next.due = now.addingTimeInterval(next.interval * 86_400)
        return next
    }

    /// Cards due now (oldest first) followed by up to `newLimit` unseen cards, in content order.
    public static func queue(ids: [String], states: [String: CardState], newLimit: Int, now: Date = Date()) -> [String] {
        var due: [(String, Date)] = []
        var fresh: [String] = []
        for id in ids {
            if let state = states[id] {
                if state.due <= now { due.append((id, state.due)) }
            } else if fresh.count < newLimit {
                fresh.append(id)
            }
        }
        return due.sorted { $0.1 < $1.1 }.map(\.0) + fresh
    }
}

public struct ReviewEvent: Codable, Hashable, Sendable {
    public var cardID: String
    public var grade: Grade
    public var date: Date

    public init(cardID: String, grade: Grade, date: Date) {
        self.cardID = cardID
        self.grade = grade
        self.date = date
    }
}

/// Everything the app learns about you, saved as one JSON file.
public struct ProgressData: Codable, Sendable {
    public var cards: [String: CardState] = [:]
    /// Cards you chose to practise (phrase IDs).
    public var deck: [String] = []
    public var reviews: [ReviewEvent] = []
    /// 6x6 counts: row = tone played, column = tone you picked.
    public var toneConfusion: [[Int]] = Array(repeating: Array(repeating: 0, count: 6), count: 6)
    public var checkpointsDone: [Int: Date] = [:]
    public var checkpointNotes: [Int: String] = [:]
    /// Your comfortable low speaking pitch ("do") for the pitch mirror, in Hz.
    public var voiceDoHz: Double?
    /// Sentences you built yourself and chose to practise.
    public var saved: [Phrase] = []

    public init() {}

    /// Tolerates missing keys so adding a field never wipes saved progress.
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        cards = try c.decodeIfPresent([String: CardState].self, forKey: .cards) ?? [:]
        deck = try c.decodeIfPresent([String].self, forKey: .deck) ?? []
        reviews = try c.decodeIfPresent([ReviewEvent].self, forKey: .reviews) ?? []
        toneConfusion = try c.decodeIfPresent([[Int]].self, forKey: .toneConfusion)
            ?? Array(repeating: Array(repeating: 0, count: 6), count: 6)
        checkpointsDone = try c.decodeIfPresent([Int: Date].self, forKey: .checkpointsDone) ?? [:]
        checkpointNotes = try c.decodeIfPresent([Int: String].self, forKey: .checkpointNotes) ?? [:]
        voiceDoHz = try c.decodeIfPresent(Double.self, forKey: .voiceDoHz)
        saved = try c.decodeIfPresent([Phrase].self, forKey: .saved) ?? []
    }

    /// Days in a row (ending today or yesterday) with at least one review.
    public func streak(now: Date = Date(), calendar: Calendar = .current) -> Int {
        let days = Set(reviews.map { calendar.startOfDay(for: $0.date) })
        var day = calendar.startOfDay(for: now)
        if !days.contains(day) {
            guard let yesterday = calendar.date(byAdding: .day, value: -1, to: day), days.contains(yesterday) else { return 0 }
            day = yesterday
        }
        var count = 0
        while days.contains(day) {
            count += 1
            guard let previous = calendar.date(byAdding: .day, value: -1, to: day) else { break }
            day = previous
        }
        return count
    }

    public func reviewedToday(now: Date = Date(), calendar: Calendar = .current) -> Int {
        reviews.filter { calendar.isDate($0.date, inSameDayAs: now) }.count
    }
}

/// A word or phrase you heard from family, logged with your own spelling and an optional recording.
public struct FamilyEntry: Codable, Hashable, Identifiable, Sendable {
    public enum Variant: String, Codable, CaseIterable, Sendable, Identifiable {
        case standard, family, vietnamese, hakka, english, unsure
        public var id: String { rawValue }
        public var label: String {
            switch self {
            case .standard: return "Same as the book"
            case .family: return "Family way of saying it"
            case .vietnamese: return "Vietnamese word"
            case .hakka: return "Hakka word"
            case .english: return "English mixed in"
            case .unsure: return "Not sure yet"
            }
        }
    }

    public var id: UUID
    public var created: Date
    public var heard: String
    public var meaning: String
    public var who: String
    public var context: String
    public var variant: Variant
    public var bookVersion: String
    public var audioFile: String?
    public var practise: Bool

    public init(id: UUID = UUID(), created: Date = Date(), heard: String = "", meaning: String = "", who: String = "",
                context: String = "", variant: Variant = .unsure, bookVersion: String = "", audioFile: String? = nil,
                practise: Bool = true) {
        self.id = id
        self.created = created
        self.heard = heard
        self.meaning = meaning
        self.who = who
        self.context = context
        self.variant = variant
        self.bookVersion = bookVersion
        self.audioFile = audioFile
        self.practise = practise
    }

    public var cardID: String { "family:\(id.uuidString)" }
}

public struct FamilyLogData: Codable, Sendable {
    public var entries: [FamilyEntry] = []
    public init() {}
}

/// Small JSON file persistence in the app's Application Support directory.
public struct JSONFileStore<Value: Codable> {
    public let url: URL

    public init(filename: String, directory: URL? = nil) {
        let base = directory ?? (FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? FileManager.default.temporaryDirectory)
        url = base.appendingPathComponent(filename)
    }

    public func load() -> Value? {
        guard let data = try? Data(contentsOf: url) else { return nil }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try? decoder.decode(Value.self, from: data)
    }

    public func save(_ value: Value) throws {
        try FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        try encoder.encode(value).write(to: url, options: .atomic)
    }
}
