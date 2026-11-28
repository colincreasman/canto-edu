import CantoKit
import Foundation
import Observation

/// Everything the views share: content, your progress, the family log and settings.
@Observable
final class AppModel {
    let library: ContentLibrary?
    let settings = Settings()
    let speaker = Speaker()
    private(set) var progress: ProgressData
    private(set) var family: FamilyLogData

    @ObservationIgnored private let progressStore = JSONFileStore<ProgressData>(filename: "progress.json")
    @ObservationIgnored private let familyStore = JSONFileStore<FamilyLogData>(filename: "family-log.json")

    init(bundle: Bundle = .main) {
        library = ContentLibrary.load(from: bundle)
        progress = progressStore.load() ?? ProgressData()
        family = familyStore.load() ?? FamilyLogData()
        if progress.deck.isEmpty, let starter = library?.core.decks.first {
            progress.deck = starter.phrases.map(\.id)
            saveProgress()
        }
        speaker.settings = settings
    }

    // MARK: Practice deck

    func isInDeck(_ id: String) -> Bool { progress.deck.contains(id) }

    func toggleDeck(_ id: String) {
        if let index = progress.deck.firstIndex(of: id) {
            progress.deck.remove(at: index)
        } else {
            progress.deck.append(id)
        }
        saveProgress()
    }

    /// Adds phrases you don't already practise; returns how many were new.
    @discardableResult
    func addToDeck(_ phrases: [Phrase]) -> Int {
        let fresh = phrases.map(\.id).filter { !progress.deck.contains($0) }
        progress.deck += fresh
        saveProgress()
        return fresh.count
    }

    /// Saves a sentence you built so it shows up in practice like any other phrase.
    func saveBuilt(_ phrase: Phrase) {
        if !progress.saved.contains(where: { $0.id == phrase.id }) { progress.saved.append(phrase) }
        if !progress.deck.contains(phrase.id) { progress.deck.append(phrase.id) }
        saveProgress()
    }

    var familyCardIDs: [String] { family.entries.filter(\.practise).map(\.cardID) }

    func newCardsIntroducedToday(now: Date = Date()) -> Int {
        let calendar = Calendar.current
        let firstSeen = Dictionary(grouping: progress.reviews, by: \.cardID).compactMap { $0.value.map(\.date).min() }
        return firstSeen.filter { calendar.isDate($0, inSameDayAs: now) }.count
    }

    func dueQueue(now: Date = Date()) -> [String] {
        let limit = max(0, settings.newCardsPerDay - newCardsIntroducedToday(now: now))
        return Scheduler.queue(ids: progress.deck + familyCardIDs, states: progress.cards, newLimit: limit, now: now)
    }

    func card(for id: String) -> PracticeCard? {
        if id.hasPrefix("family:") {
            return family.entries.first { $0.cardID == id }.map(PracticeCard.family)
        }
        if let saved = progress.saved.first(where: { $0.id == id }) { return .phrase(saved) }
        return library?.phrase(id).map(PracticeCard.phrase)
    }

    func review(_ id: String, grade: Grade, now: Date = Date()) {
        let state = progress.cards[id] ?? CardState(due: now)
        progress.cards[id] = Scheduler.review(state, grade: grade, now: now)
        progress.reviews.append(ReviewEvent(cardID: id, grade: grade, date: now))
        saveProgress()
    }

    // MARK: Tones, checkpoints, voice

    func recordToneAnswer(played: Int, picked: Int) {
        guard (1...6).contains(played), (1...6).contains(picked) else { return }
        progress.toneConfusion[played - 1][picked - 1] += 1
        saveProgress()
    }

    func resetToneStats() {
        progress.toneConfusion = Array(repeating: Array(repeating: 0, count: 6), count: 6)
        saveProgress()
    }

    func setCheckpoint(_ number: Int, done: Bool) {
        progress.checkpointsDone[number] = done ? Date() : nil
        saveProgress()
    }

    func setCheckpointNote(_ number: Int, _ note: String) {
        progress.checkpointNotes[number] = note.isEmpty ? nil : note
        saveProgress()
    }

    var voiceDoHz: Double { progress.voiceDoHz ?? 98 }

    func setVoiceDo(_ hz: Double) {
        progress.voiceDoHz = hz
        saveProgress()
    }

    // MARK: Family log

    func save(_ entry: FamilyEntry) {
        if let index = family.entries.firstIndex(where: { $0.id == entry.id }) {
            family.entries[index] = entry
        } else {
            family.entries.insert(entry, at: 0)
        }
        try? familyStore.save(family)
    }

    func delete(_ entry: FamilyEntry) {
        family.entries.removeAll { $0.id == entry.id }
        if let file = entry.audioFile { try? FileManager.default.removeItem(at: Self.familyAudioURL(file)) }
        progress.cards[entry.cardID] = nil
        try? familyStore.save(family)
        saveProgress()
    }

    static func familyAudioURL(_ name: String) -> URL {
        let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        let folder = documents.appendingPathComponent("FamilyLog", isDirectory: true)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        return folder.appendingPathComponent(name)
    }

    /// A JSON backup of your progress and family log, for the share sheet.
    func exportBackup() -> URL? {
        struct Backup: Codable { let progress: ProgressData; let family: FamilyLogData; let exported: Date }
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("canto-companion-backup.json")
        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        guard let data = try? encoder.encode(Backup(progress: progress, family: family, exported: Date())) else { return nil }
        try? data.write(to: url, options: .atomic)
        return url
    }

    private func saveProgress() {
        try? progressStore.save(progress)
    }
}

/// Something you can review: a phrase from the book or decks, or a word from your family log.
enum PracticeCard: Identifiable {
    case phrase(Phrase)
    case family(FamilyEntry)

    var id: String {
        switch self {
        case .phrase(let phrase): return phrase.id
        case .family(let entry): return entry.cardID
        }
    }

    var prompt: String {
        switch self {
        case .phrase(let phrase): return phrase.english
        case .family(let entry): return entry.meaning.isEmpty ? "(family word)" : entry.meaning
        }
    }
}
