import CantoKit
import SwiftUI

struct LabsView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        List {
            Section("Tones (for musicians)") {
                NavigationLink { ToneLabView() } label: { Label("Tone lab: the six tones as solfège", systemImage: "music.quarternote.3") }
                NavigationLink { ToneQuizView() } label: { Label("Ear training: name the tone", systemImage: "ear") }
                NavigationLink { PitchMirrorView() } label: { Label("Pitch mirror: see your tone", systemImage: "waveform.path.ecg") }
            }
            Section("Sounds") {
                ForEach(model.library?.core.sounds ?? []) { lesson in
                    NavigationLink { SoundLessonView(lesson: lesson) } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(lesson.title)
                            Text(lesson.tagline).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            Section("Make your own sentences") {
                NavigationLink { BuilderView() } label: { Label("Sentence builder", systemImage: "square.stack.3d.up") }
                NavigationLink { NumbersView() } label: { Label("Numbers, prices and times", systemImage: "number") }
            }
        }
        .navigationTitle("Labs")
    }
}

struct ToneLabView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Local private var melodyInput = "do1 ze6"
    private let player = TonePlayer()

    var body: some View {
        List {
            Section {
                Text("Each tone is a relative pitch above your own \"do\" (the floor of your speaking voice). Tone 1 sits a perfect fifth up on sol; 3 is mi; 6 is re, a whole step under 3; 4 sinks from re to do; 2 and 5 both rise from re, to sol and to mi. The intervals are a teaching approximation: speakers differ, and listeners judge tones against the speaker's own range.")
                    .font(.callout)
            }
            Section("The six tones") {
                ForEach(Tones.all) { info in
                    HStack(spacing: 12) {
                        Text("\(info.number)").font(.title.weight(.bold).monospacedDigit()).foregroundStyle(Color.tone(info.number))
                            .frame(width: 28)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("\(info.name) · \(info.solfege)").font(.headline)
                            Text(info.hint).font(.caption).foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button {
                            player.play([MelodyNote(syllable: Syllable(initial: "s", final: "i", tone: info.number))], doHz: model.voiceDoHz * 2)
                        } label: { Image(systemName: "music.note") }
                        .buttonStyle(.borderless)
                        .accessibilityLabel("Hum tone \(info.number)")
                    }
                }
            }
            ForEach(model.library?.core.tones.ladders ?? []) { ladder in
                Section("Ladder: \(ladder.title)") {
                    ToneStaffView(notes: ladder.phrases.flatMap { Tones.melody(for: $0.jyutping) }).frame(height: 130)
                    Button {
                        speaker.speak(ladder.phrases.map(\.chinese).joined(separator: "，"), id: ladder.id, slow: true)
                    } label: { Label("Hear the ladder 1 → 6", systemImage: "play.fill") }
                    ForEach(ladder.phrases) { PhraseRow(phrase: $0) }
                }
            }
            if let checked = model.library?.core.tones.checked {
                Section("Checked syllables: staccato on 1, 3, 6") {
                    ForEach(checked.phrases) { PhraseRow(phrase: $0) }
                }
            }
            ForEach(model.library?.core.tones.pairs ?? []) { PhraseSectionView(section: $0) }
            ForEach(model.library?.core.tones.melodies ?? []) { section in
                Section("Melody \(section.title)") { ForEach(section.phrases) { PhraseRow(phrase: $0) } }
            }
            Section("Any melody") {
                TextField("Jyutping, e.g. sik6 zo2 faan6 mei6", text: $melodyInput)
                    .autocorrectionDisabled()
                    .font(.body.monospaced())
                let notes = Tones.melody(for: melodyInput)
                if notes.isEmpty {
                    Text("Type Jyutping with tone numbers.").font(.caption).foregroundStyle(.secondary)
                } else {
                    ToneStaffView(notes: notes).frame(height: 140)
                    Text(Tones.solfegeLine(for: melodyInput)).font(.callout.monospaced())
                    Button { player.play(notes, doHz: model.voiceDoHz * 2) } label: { Label("Hum it", systemImage: "music.note") }
                }
            }
        }
        .navigationTitle("Tone lab")
    }
}

/// Hear a syllable from a tone ladder, name its tone, and track which tones you confuse.
struct ToneQuizView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Local private var current: Phrase?
    @Local private var answer: Int?
    @Local private var useHum = false
    @Local private var score = (right: 0, total: 0)
    private let player = TonePlayer()

    var body: some View {
        List {
            Section {
                Picker("Sound", selection: $useHum) {
                    Text("Voice").tag(false)
                    Text("Hum only").tag(true)
                }
                .pickerStyle(.segmented)
                Button { play() } label: {
                    Label(current == nil ? "Start" : "Play again", systemImage: "play.circle.fill").font(.title3)
                }
                if current != nil {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 3), spacing: 10) {
                        ForEach(1...6, id: \.self) { tone in
                            Button { pick(tone) } label: {
                                VStack {
                                    Text("\(tone)").font(.title2.weight(.bold))
                                    Text(Tones.info(tone).solfege).font(.caption2)
                                }
                                .frame(maxWidth: .infinity, minHeight: 52)
                            }
                            .buttonStyle(.bordered)
                            .tint(answer == nil ? .tone(tone) : (tone == playedTone ? .green : (tone == answer ? .red : .gray)))
                            .disabled(answer != nil)
                        }
                    }
                }
                if let answer, let current {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(answer == playedTone ? "Yes: tone \(playedTone)." : "That was tone \(playedTone), not \(answer).")
                            .font(.headline)
                        JyutpingText(jyutping: current.jyutping, size: 22)
                        Text(current.english).font(.callout)
                        Button("Next") { play() }.buttonStyle(.borderedProminent)
                    }
                }
                Text("Score: \(score.right) / \(score.total)").font(.caption).foregroundStyle(.secondary)
            }
            Section("Your confusions (all time)") {
                ConfusionGrid(matrix: model.progress.toneConfusion)
                Button("Reset", role: .destructive) { model.resetToneStats() }
            }
        }
        .navigationTitle("Name the tone")
    }

    private var playedTone: Int { current.flatMap { Jyutping.tones(in: $0.jyutping).last } ?? 0 }

    private func play() {
        if answer != nil || current == nil {
            let ladders = model.library?.core.tones.ladders ?? []
            current = ladders.randomElement()?.phrases.randomElement()
            answer = nil
        }
        guard let current else { return }
        if useHum {
            player.play(Tones.melody(for: current.jyutping), doHz: model.voiceDoHz * 2)
        } else {
            speaker.speak(current.chinese, id: current.id)
        }
    }

    private func pick(_ tone: Int) {
        answer = tone
        score.total += 1
        if tone == playedTone { score.right += 1 }
        model.recordToneAnswer(played: playedTone, picked: tone)
    }
}

struct ConfusionGrid: View {
    let matrix: [[Int]]

    var body: some View {
        Grid(horizontalSpacing: 6, verticalSpacing: 4) {
            GridRow {
                Text("heard ↓ / picked →").font(.caption2).foregroundStyle(.secondary)
                ForEach(1...6, id: \.self) { Text("\($0)").font(.caption.weight(.bold)).foregroundStyle(Color.tone($0)) }
            }
            ForEach(0..<6, id: \.self) { row in
                GridRow {
                    Text("\(row + 1)").font(.caption.weight(.bold)).foregroundStyle(Color.tone(row + 1))
                    ForEach(0..<6, id: \.self) { column in
                        let value = matrix[row][column]
                        Text(value == 0 ? "·" : "\(value)")
                            .font(.caption.monospacedDigit())
                            .frame(maxWidth: .infinity, minHeight: 22)
                            .background(row == column ? Color.green.opacity(value > 0 ? 0.25 : 0.06)
                                        : Color.red.opacity(value > 0 ? min(0.5, 0.12 * Double(value)) : 0.03),
                                        in: RoundedRectangle(cornerRadius: 4))
                    }
                }
            }
        }
    }
}

/// Sing or say a syllable and see your pitch contour against the target tone.
struct PitchMirrorView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Local private var tracker = PitchTracker()
    @Local private var target = 1
    @Local private var feedback: String?
    @Local private var calibrating = false
    private let player = TonePlayer()

    var body: some View {
        let ladder = model.library?.core.tones.ladders.first
        let example = ladder?.phrases.first { Jyutping.tones(in: $0.jyutping).last == target }
        List {
            Section {
                Picker("Target tone", selection: $target) {
                    ForEach(1...6, id: \.self) { Text("\($0)").tag($0) }
                }
                .pickerStyle(.segmented)
                if let example {
                    HStack {
                        JyutpingText(jyutping: example.jyutping, size: 22)
                        Spacer()
                        Button { speaker.speak(example.chinese, id: example.id) } label: { Image(systemName: "play.circle.fill").font(.title2) }
                            .buttonStyle(.borderless)
                        Button {
                            player.play([MelodyNote(syllable: Syllable(initial: "s", final: "i", tone: target))], doHz: model.voiceDoHz)
                        } label: { Image(systemName: "music.note").font(.title2) }
                        .buttonStyle(.borderless)
                    }
                }
                ToneStaffView(notes: [MelodyNote(syllable: Syllable(initial: "s", final: "i", tone: target))], voice: voicePoints)
                    .frame(height: 200)
                Button {
                    tracker.isRunning ? finish() : begin(calibration: false)
                } label: {
                    Label(tracker.isRunning && !calibrating ? "Stop" : "Say it",
                          systemImage: tracker.isRunning && !calibrating ? "stop.circle.fill" : "mic.circle.fill")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(tracker.isRunning && !calibrating ? .red : .teal)
                .disabled(calibrating)
                if let feedback { Text(feedback).font(.callout) }
                if let error = tracker.errorMessage { Text(error).font(.caption).foregroundStyle(.red) }
            } footer: {
                Text("Hold one syllable for about a second. Dots are your voice, in semitones above your \"do\". A tuner for tones: close is good, exact isn't the goal.")
            }

            Section("Your \"do\" (floor of your speaking voice)") {
                LabeledContent("Current", value: "\(Int(model.voiceDoHz.rounded())) Hz · \(Self.noteName(model.voiceDoHz))")
                Button {
                    calibrating ? finish() : begin(calibration: true)
                } label: {
                    Label(calibrating ? "Stop and save" : "Measure: say a low, relaxed \"aaa\"", systemImage: "tuningfork")
                }
                Stepper("Adjust by a semitone", onIncrement: { model.setVoiceDo(model.voiceDoHz * pow(2, 1.0 / 12)) },
                        onDecrement: { model.setVoiceDo(model.voiceDoHz / pow(2, 1.0 / 12)) })
            }
        }
        .navigationTitle("Pitch mirror")
        .onDisappear { tracker.stop() }
    }

    private var voicePoints: [(x: Double, semitone: Double)] {
        let voiced = tracker.samples.filter { $0.hz != nil }
        guard let first = voiced.first?.time, let last = voiced.last?.time, last > first else { return [] }
        return voiced.map { ((($0.time - first) / (last - first)), ToneMatcher.semitones($0.hz!, above: model.voiceDoHz)) }
    }

    private func begin(calibration: Bool) {
        feedback = nil
        calibrating = calibration
        tracker.start()
    }

    private func finish() {
        tracker.stop()
        if calibrating {
            calibrating = false
            if let hz = tracker.medianHz {
                model.setVoiceDo(hz)
                feedback = "Saved your \"do\": \(Int(hz.rounded())) Hz (\(Self.noteName(hz)))."
            } else {
                feedback = "Couldn't hear a steady pitch. Try a longer, louder \"aaa\"."
            }
            return
        }
        guard let summary = ToneMatcher.summarize(tracker.samples, doHz: model.voiceDoHz) else {
            feedback = "Too short or too quiet to judge. Hold the syllable for about a second."
            return
        }
        feedback = ToneMatcher.feedback(summary, target: target)
    }

    static func noteName(_ hz: Double) -> String {
        let names = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
        let midi = Int((69 + 12 * log2(hz / 440)).rounded())
        return names[((midi % 12) + 12) % 12] + String(midi / 12 - 1)
    }
}
