#if SNAPSHOTS
import CantoKit
import SwiftUI
import UIKit

/// Verification-only (compiled with -D SNAPSHOTS in the Catalyst build, never in the iPhone app):
/// shows one screen, renders the app's own window to a PNG, then quits.
///   CANTO_SCREEN=builder CANTO_SNAPSHOT=/tmp/builder.png CantoCompanion
enum SnapshotScreen: String, CaseIterable {
    case today, learn, deck, chapter, phrase, labs, toneLab, toneQuiz, pitch, sound, builder, numbers, family, editor, checkpoint, settings, search
}

struct SnapshotRoot: View {
    @Environment(AppModel.self) private var model
    let screen: SnapshotScreen

    var body: some View {
        let library = model.library!
        switch screen {
        case .today: RootView()
        case .learn: NavigationStack { LearnView() }
        case .search: NavigationStack { SearchPreview(query: "dor jeh") }
        case .deck: NavigationStack { DeckView(deck: library.core.decks[0]) }
        case .chapter:
            NavigationStack {
                let wanted = Int(ProcessInfo.processInfo.environment["CANTO_CHAPTER"] ?? "") ?? 6
                if let chapter = library.book?.chapters.first(where: { $0.number == wanted }) ?? library.book?.chapters.first {
                    ChapterView(chapter: chapter)
                } else {
                    Text("No book.json")
                }
            }
        case .phrase: NavigationStack { PhraseDetailView(phrase: library.core.decks[0].phrases[0]) }
        case .labs: NavigationStack { LabsView() }
        case .toneLab: NavigationStack { ToneLabView() }
        case .toneQuiz: NavigationStack { ToneQuizView() }
        case .pitch: NavigationStack { PitchMirrorView() }
        case .sound: NavigationStack { SoundLessonView(lesson: library.core.sounds[1]) }
        case .builder: NavigationStack { BuilderView() }
        case .numbers: NavigationStack { NumbersView() }
        case .family: NavigationStack { FamilyView() }
        case .editor:
            NavigationStack { FamilyEntryEditor(entry: FamilyEntry(heard: "sik fan mei", who: "Mum", context: "At the door")) }
        case .checkpoint: NavigationStack { CheckpointDetailView(checkpoint: Checkpoint.all[0]) }
        case .settings: NavigationStack { SettingsView() }
        }
    }
}

/// The Learn tab's search results, with a query already typed.
private struct SearchPreview: View {
    @Environment(AppModel.self) private var model
    let query: String

    var body: some View {
        List {
            Section("Results for \"\(query)\"") {
                ForEach(model.library?.search(query).prefix(8).map { $0 } ?? []) { PhraseRow(phrase: $0.phrase, source: $0.source) }
            }
        }
        .navigationTitle("Search")
    }
}

enum SnapshotRunner {
    static var screen: SnapshotScreen? {
        ProcessInfo.processInfo.environment["CANTO_SCREEN"].flatMap(SnapshotScreen.init(rawValue:))
    }

    static func captureLater() {
        guard let path = ProcessInfo.processInfo.environment["CANTO_SNAPSHOT"] else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.5) {
            let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows)
            guard let window = windows.first(where: \.isKeyWindow) ?? windows.first else { exit(2) }
            let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
                window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
            }
            try? image.pngData()?.write(to: URL(fileURLWithPath: path))
            exit(0)
        }
    }
}
#endif
