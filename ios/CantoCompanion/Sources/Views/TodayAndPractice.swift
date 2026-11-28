import CantoKit
import SwiftUI

struct TodayView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Local private var showSettings = false

    private var nextCheckpoint: Checkpoint? {
        Checkpoint.all.first { model.progress.checkpointsDone[$0.number] == nil }
    }

    var body: some View {
        let due = model.dueQueue()
        List {
            Section {
                VStack(alignment: .leading, spacing: 8) {
                    JyutpingText(jyutping: greeting.jyutping, size: 24, showSolfege: false)
                    Text(greeting.english).font(.subheadline).foregroundStyle(.secondary)
                    HStack(spacing: 18) {
                        stat("\(model.progress.streak())", "day streak", "flame.fill", .orange)
                        stat("\(model.progress.reviewedToday())", "reviewed today", "checkmark.circle.fill", .green)
                        stat("\(model.progress.deck.count + model.familyCardIDs.count)", "in your deck", "rectangle.stack.fill", .teal)
                    }
                }
                .padding(.vertical, 6)
                NavigationLink {
                    PracticeSessionView(queue: due)
                } label: {
                    Label(due.isEmpty ? "Nothing due: practise anyway" : "Practise \(due.count) card\(due.count == 1 ? "" : "s")",
                          systemImage: "play.circle.fill")
                        .font(.headline)
                }
                if !speaker.hasCantoneseVoice {
                    Label("Download a Cantonese voice: Settings › Accessibility › Spoken Content › Voices › Chinese (Hong Kong).",
                          systemImage: "speaker.slash")
                        .font(.footnote).foregroundStyle(.orange)
                }
            }

            if let checkpoint = nextCheckpoint {
                Section("Sunday Dinner Project") {
                    NavigationLink {
                        CheckpointDetailView(checkpoint: checkpoint)
                    } label: {
                        VStack(alignment: .leading, spacing: 4) {
                            Text("Checkpoint \(checkpoint.number): \(checkpoint.name)").font(.headline)
                            Text(checkpoint.goal).font(.subheadline).foregroundStyle(.secondary)
                            Text("Book chapter \(checkpoint.chapter)").font(.caption).foregroundStyle(.tertiary)
                        }
                    }
                }
            }

            Section("Ten-minute warm-up") {
                NavigationLink { ToneQuizView() } label: {
                    Label("Ear training: name the tone", systemImage: "ear")
                }
                NavigationLink { PitchMirrorView() } label: {
                    Label("Pitch mirror: sing a tone, see it", systemImage: "waveform.path.ecg")
                }
                NavigationLink { BuilderView() } label: {
                    Label("Build three new sentences", systemImage: "square.stack.3d.up")
                }
                if let sounds = model.library?.core.sounds, !sounds.isEmpty {
                    let lesson = sounds[(Calendar.current.ordinality(of: .day, in: .era, for: Date()) ?? 0) % sounds.count]
                    NavigationLink { SoundLessonView(lesson: lesson) } label: {
                        Label("Sound of the day: \(lesson.title)", systemImage: "mouth")
                    }
                }
            }

            if let phrase = phraseOfTheDay {
                Section("Say it at the table today") {
                    PhraseRow(phrase: phrase)
                }
            }
        }
        .navigationTitle("Today")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { showSettings = true } label: { Image(systemName: "gearshape") }
                    .accessibilityLabel("Settings")
            }
        }
        .sheet(isPresented: $showSettings) { NavigationStack { SettingsView() } }
    }

    private var greeting: (jyutping: String, english: String) {
        let hour = Calendar.current.component(.hour, from: Date())
        if (4..<12).contains(hour) { return ("zou2 san4!", "Good morning!") }
        if (12..<21).contains(hour) { return ("sik6 zo2 faan6 mei6 aa3?", "Eaten yet? (the classic hello)") }
        return ("zou2 tau2!", "Good night!")
    }

    private var phraseOfTheDay: Phrase? {
        guard let decks = model.library?.core.decks else { return nil }
        let phrases = decks.flatMap(\.phrases)
        guard !phrases.isEmpty else { return nil }
        let day = Calendar.current.ordinality(of: .day, in: .era, for: Date()) ?? 0
        return phrases[day % phrases.count]
    }

    private func stat(_ value: String, _ label: String, _ symbol: String, _ color: Color) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Label(value, systemImage: symbol).font(.title3.weight(.bold)).foregroundStyle(color)
            Text(label).font(.caption).foregroundStyle(.secondary)
        }
    }
}

/// A spaced-repetition session. "Say it": read the English, say it out loud, then check.
/// "Hear it": listen first, understand, then check.
struct PracticeSessionView: View {
    @Environment(AppModel.self) private var model
    @Environment(Settings.self) private var settings
    @Environment(Speaker.self) private var speaker
    let queue: [String]
    @Local private var remaining: [String] = []
    @Local private var revealed = false
    @Local private var reviewed = 0
    @Local private var started = false
    @Local private var recorder = Recorder()

    var body: some View {
        @Bindable var settings = settings
        VStack(spacing: 18) {
            Picker("Mode", selection: $settings.practiceMode) {
                Text("Say it").tag("say")
                Text("Hear it").tag("hear")
            }
            .pickerStyle(.segmented)

            if let id = remaining.first, let card = model.card(for: id) {
                cardView(card)
                Spacer()
                if revealed {
                    HStack(spacing: 8) {
                        ForEach(Grade.allCases) { grade in
                            Button(grade.label) { answer(id, grade) }
                                .buttonStyle(.borderedProminent)
                                .tint(gradeColor(grade))
                        }
                    }
                } else {
                    Button { reveal(card) } label: {
                        Label("Show answer", systemImage: "eye").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent)
                    .controlSize(.large)
                }
                Text("\(remaining.count) left · \(reviewed) done").font(.caption).foregroundStyle(.secondary)
            } else {
                Spacer()
                ContentUnavailableView {
                    Label(reviewed == 0 ? "Nothing to review" : "Session done", systemImage: "checkmark.seal.fill")
                } description: {
                    Text(reviewed == 0
                         ? "Add phrases from Learn, or log a family word, to build your deck."
                         : "\(reviewed) reviews. Now say three of them to someone at the table.")
                } actions: {
                    Button("Practise ten more from your deck") {
                        remaining = Array(model.progress.deck.shuffled().prefix(10))
                    }
                }
                Spacer()
            }
        }
        .padding()
        .navigationTitle("Practice")
        .inlineTitle()
        .onAppear {
            guard !started else { return }
            started = true
            remaining = queue
            promptIfListening()
        }
    }

    @ViewBuilder
    private func cardView(_ card: PracticeCard) -> some View {
        VStack(spacing: 14) {
            if settings.practiceMode == "hear" {
                Button { play(card) } label: {
                    Label("Play again", systemImage: "speaker.wave.2.fill").font(.title3)
                }
                .buttonStyle(.bordered)
                if revealed { Text(card.prompt).font(.title3).multilineTextAlignment(.center) }
            } else {
                Text(card.prompt).font(.title2.weight(.semibold)).multilineTextAlignment(.center)
                if !revealed {
                    Text("Say it out loud, then check.").font(.callout).foregroundStyle(.secondary)
                    Button {
                        recorder.isRecording ? recorder.stop() : recorder.start()
                    } label: {
                        Label(recorder.isRecording ? "Stop" : "Record your answer",
                              systemImage: recorder.isRecording ? "stop.circle.fill" : "mic.circle")
                    }
                    .buttonStyle(.bordered)
                    .tint(recorder.isRecording ? .red : .teal)
                }
            }
            if revealed {
                switch card {
                case .phrase(let phrase):
                    JyutpingText(jyutping: phrase.jyutping, size: 26)
                    CharactersText(chinese: phrase.chinese)
                    if let note = phrase.note, !note.isEmpty {
                        RichText(note).font(.footnote).foregroundStyle(.secondary).multilineTextAlignment(.center)
                    }
                case .family(let entry):
                    Text(entry.heard).font(.title.weight(.semibold))
                    if !entry.who.isEmpty { Text("from \(entry.who)").font(.caption).foregroundStyle(.secondary) }
                }
                HStack {
                    Button { play(card) } label: { Label("Model", systemImage: "play.fill") }
                    if recorder.lastRecording != nil {
                        Button { recorder.play() } label: { Label("You", systemImage: "person.wave.2") }
                    }
                }
                .buttonStyle(.bordered)
            }
        }
        .frame(maxWidth: .infinity)
        .padding()
        .background(.background.secondary, in: RoundedRectangle(cornerRadius: 18))
    }

    private func reveal(_ card: PracticeCard) {
        if recorder.isRecording { recorder.stop() }
        revealed = true
        play(card)
    }

    private func play(_ card: PracticeCard) {
        switch card {
        case .phrase(let phrase): speaker.speak(phrase.chinese, id: phrase.id)
        case .family(let entry):
            if let file = entry.audioFile { recorder.play(AppModel.familyAudioURL(file)) }
        }
    }

    private func answer(_ id: String, _ grade: Grade) {
        model.review(id, grade: grade)
        reviewed += 1
        remaining.removeFirst()
        if grade == .again { remaining.insert(id, at: min(remaining.count, 4)) }
        revealed = false
        recorder = Recorder()
        promptIfListening()
    }

    private func promptIfListening() {
        guard settings.practiceMode == "hear", let id = remaining.first, let card = model.card(for: id) else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { play(card) }
    }

    private func gradeColor(_ grade: Grade) -> Color {
        switch grade {
        case .again: return .red
        case .hard: return .orange
        case .good: return .green
        case .easy: return .blue
        }
    }
}
