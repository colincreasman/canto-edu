import Foundation
import Observation

/// User preferences, persisted in UserDefaults.
@Observable
final class Settings {
    @ObservationIgnored private let defaults = UserDefaults.standard

    /// Characters are for audio and showing family a phrase; Jyutping is what you read.
    var showCharacters: Bool { didSet { defaults.set(showCharacters, forKey: "showCharacters") } }
    var showSolfege: Bool { didSet { defaults.set(showSolfege, forKey: "showSolfege") } }
    var speechRate: Double { didSet { defaults.set(speechRate, forKey: "speechRate") } }
    var slowRate: Double { didSet { defaults.set(slowRate, forKey: "slowRate") } }
    var voiceIdentifier: String { didSet { defaults.set(voiceIdentifier, forKey: "voiceIdentifier") } }
    var newCardsPerDay: Int { didSet { defaults.set(newCardsPerDay, forKey: "newCardsPerDay") } }
    var practiceMode: String { didSet { defaults.set(practiceMode, forKey: "practiceMode") } }

    init() {
        showCharacters = defaults.object(forKey: "showCharacters") as? Bool ?? false
        showSolfege = defaults.object(forKey: "showSolfege") as? Bool ?? true
        speechRate = defaults.object(forKey: "speechRate") as? Double ?? 0.45
        slowRate = defaults.object(forKey: "slowRate") as? Double ?? 0.28
        voiceIdentifier = defaults.string(forKey: "voiceIdentifier") ?? ""
        newCardsPerDay = defaults.object(forKey: "newCardsPerDay") as? Int ?? 8
        practiceMode = defaults.string(forKey: "practiceMode") ?? "say"
    }
}

/// The Sunday Dinner Project: the book's seven staged, real-world checkpoints.
struct Checkpoint: Identifiable {
    let number: Int
    let name: String
    let chapter: Int
    let goal: String
    let deckIDs: [String]
    let lab: String?

    var id: Int { number }

    static let all: [Checkpoint] = [
        Checkpoint(number: 1, name: "Five clean lines", chapter: 5,
                   goal: "Say five high-frequency lines with clean sounds and tones: thank you, please, it's delicious, I'm full, I don't understand.",
                   deckIDs: ["table-survival"], lab: "Pitch mirror"),
        Checkpoint(number: 2, name: "Arrive right", chapter: 16,
                   goal: "Greet every relative by the right title when you arrive and leave, and handle the arrival small talk.",
                   deckIDs: ["arrivals-and-goodbyes", "family-and-kinship"], lab: nil),
        Checkpoint(number: 3, name: "Work the table", chapter: 17,
                   goal: "Compliment the food, ask about a dish, accept or refuse more, and offer to wash up.",
                   deckIDs: ["at-the-table"], lab: nil),
        Checkpoint(number: 4, name: "Numbers in the wild", chapter: 15,
                   goal: "Talk times, plans, prices and quantities during a grocery run or dinner chat.",
                   deckIDs: [], lab: "Numbers"),
        Checkpoint(number: 5, name: "Tell your week", chapter: 18,
                   goal: "Tell a six-to-eight sentence story about your week with done/ever/-ing markers and connectors.",
                   deckIDs: ["small-talk-and-feelings"], lab: "Sentence builder"),
        Checkpoint(number: 6, name: "Ten minutes, no English", chapter: 23,
                   goal: "Hold a ten-minute conversation, using repair phrases instead of switching to English.",
                   deckIDs: ["repair-and-confidence"], lab: nil),
        Checkpoint(number: 7, name: "Cantonese hour at home", chapter: 24,
                   goal: "Keep a daily Cantonese hour with your wife: rehearsal for a bilingual home.",
                   deckIDs: ["couple-talk", "baby-and-toddler"], lab: nil),
    ]
}
