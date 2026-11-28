import CantoKit
import SwiftUI

/// Everything you can do with one phrase: hear it, see and hum its tone melody,
/// record yourself, compare, ask Siri, add it to practice.
struct PhraseDetailView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Environment(\.dismiss) private var dismiss
    let phrase: Phrase
    @Local private var recorder = Recorder()
    @Local private var checkResult: String?
    @Local private var checking = false
    @Local private var showCharacters = false
    private let tonePlayer = TonePlayer()

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: 10) {
                    JyutpingText(jyutping: phrase.jyutping, size: 28)
                    Text(phrase.english).font(.title3)
                    if let note = phrase.note, !note.isEmpty {
                        RichText(note).font(.callout).foregroundStyle(.secondary)
                    }
                    CharactersText(chinese: phrase.chinese, force: showCharacters)
                        .font(.title2)
                }
                .padding(.vertical, 4)
                HStack(spacing: 12) {
                    Button { speaker.speak(phrase.chinese, id: phrase.id) } label: {
                        Label("Play", systemImage: "play.fill")
                    }
                    Button { speaker.speak(phrase.chinese, id: phrase.id, slow: true) } label: {
                        Label("Slow", systemImage: "tortoise.fill")
                    }
                    Spacer()
                    Button { showCharacters.toggle() } label: {
                        Label("Characters", systemImage: "character.book.closed")
                            .labelStyle(.iconOnly)
                    }
                    .accessibilityLabel("Show characters to family")
                }
                .buttonStyle(.bordered)
            }

            Section("Tone melody") {
                ToneStaffView(notes: Tones.melody(for: phrase.jyutping))
                    .frame(height: 150)
                Text(Tones.solfegeLine(for: phrase.jyutping))
                    .font(.callout.monospaced())
                Button {
                    tonePlayer.play(Tones.melody(for: phrase.jyutping), doHz: model.voiceDoHz * 2)
                } label: {
                    Label("Hum the melody", systemImage: "music.note")
                }
                Text("Hum it first, then say it on the same notes. Checked syllables (-p, -t, -k) are short, like staccato.")
                    .font(.caption).foregroundStyle(.secondary)
            }

            Section("Your turn") {
                HStack {
                    Button {
                        recorder.isRecording ? recorder.stop() : recorder.start()
                    } label: {
                        Label(recorder.isRecording ? "Stop" : "Record yourself",
                              systemImage: recorder.isRecording ? "stop.circle.fill" : "mic.circle.fill")
                    }
                    .tint(recorder.isRecording ? .red : .teal)
                    Spacer()
                    Button { recorder.play() } label: { Label("Play back", systemImage: "play.circle") }
                        .disabled(recorder.lastRecording == nil || recorder.isRecording)
                }
                .buttonStyle(.bordered)
                if recorder.lastRecording != nil && !recorder.isRecording {
                    Button {
                        speaker.speak(phrase.chinese, id: phrase.id)
                        DispatchQueue.main.asyncAfter(deadline: .now() + Double(phrase.chinese.count) * 0.32 + 0.6) {
                            recorder.play()
                        }
                    } label: { Label("Model, then you", systemImage: "arrow.triangle.swap") }
                    Button {
                        guard let url = recorder.lastRecording else { return }
                        checking = true
                        SpeechCheck.check(url, expected: phrase.chinese) { outcome in
                            checking = false
                            switch outcome {
                            case .heard(let heard, let score):
                                let percent = Int((score * 100).rounded())
                                checkResult = "Siri heard \"\(heard)\": \(percent)% of the expected words. " +
                                    (score > 0.8 ? "Clear!" : "Try again, slower, with the tones exaggerated.")
                            case .unavailable(let reason):
                                checkResult = reason
                            }
                        }
                    } label: {
                        Label(checking ? "Listening…" : "Would Siri understand me?", systemImage: "ear")
                    }
                    .disabled(checking)
                }
                if let checkResult {
                    Text(checkResult).font(.callout)
                }
                if recorder.permissionDenied {
                    Text("Microphone access is off. Turn it on in Settings › Privacy & Security › Microphone.")
                        .font(.caption).foregroundStyle(.red)
                }
            }

            Section {
                Button {
                    model.toggleDeck(phrase.id)
                } label: {
                    Label(model.isInDeck(phrase.id) ? "Remove from practice" : "Add to practice",
                          systemImage: model.isInDeck(phrase.id) ? "minus.circle" : "plus.circle")
                }
            }
        }
        .navigationTitle(phrase.jyutping)
        .inlineTitle()
        .toolbar {
            ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
        }
        .onDisappear { if recorder.isRecording { recorder.stop() } }
    }
}
