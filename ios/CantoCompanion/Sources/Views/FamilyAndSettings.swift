import AVFoundation
import CantoKit
import SwiftUI

struct FamilyView: View {
    @Environment(AppModel.self) private var model
    @Local private var editing: FamilyEntry?

    var body: some View {
        List {
            Section {
                Button {
                    editing = FamilyEntry()
                } label: {
                    Label("Log something you heard", systemImage: "plus.bubble.fill").font(.headline)
                }
            } footer: {
                Text("Your family is the spec; the book is the reference implementation. Log the diffs: their words, their pronunciations, Vietnamese or Hakka words, English mixed in.")
            }
            if !model.family.entries.isEmpty {
                Section("Family Dialect Log") {
                    ForEach(model.family.entries) { entry in
                        Button { editing = entry } label: { FamilyEntryRow(entry: entry) }
                            .buttonStyle(.plain)
                    }
                    .onDelete { offsets in
                        for index in offsets { model.delete(model.family.entries[index]) }
                    }
                }
            }
            Section("Sunday Dinner Project") {
                ForEach(Checkpoint.all) { checkpoint in
                    NavigationLink { CheckpointDetailView(checkpoint: checkpoint) } label: {
                        HStack {
                            Image(systemName: model.progress.checkpointsDone[checkpoint.number] != nil ? "checkmark.circle.fill" : "circle")
                                .foregroundStyle(model.progress.checkpointsDone[checkpoint.number] != nil ? .green : .secondary)
                            VStack(alignment: .leading) {
                                Text("\(checkpoint.number). \(checkpoint.name)")
                                Text("Chapter \(checkpoint.chapter)").font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
        }
        .navigationTitle("Family")
        .sheet(item: $editing) { entry in
            NavigationStack { FamilyEntryEditor(entry: entry) }
        }
    }
}

struct FamilyEntryRow: View {
    let entry: FamilyEntry

    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack {
                Text(entry.heard.isEmpty ? "(untitled)" : entry.heard).font(.headline)
                if entry.audioFile != nil { Image(systemName: "waveform").foregroundStyle(.teal) }
                Spacer()
                Text(entry.variant.label).font(.caption2).padding(.horizontal, 6).padding(.vertical, 2)
                    .background(.teal.opacity(0.12), in: Capsule())
            }
            if !entry.meaning.isEmpty { Text(entry.meaning).font(.subheadline) }
            HStack(spacing: 8) {
                if !entry.who.isEmpty { Text(entry.who) }
                if !entry.bookVersion.isEmpty { Text("book: \(entry.bookVersion)") }
                Text(entry.created, style: .date)
            }
            .font(.caption).foregroundStyle(.secondary)
        }
        .contentShape(Rectangle())
    }
}

struct FamilyEntryEditor: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Environment(\.dismiss) private var dismiss
    @Local var entry: FamilyEntry
    @Local private var recorder = Recorder()

    init(entry: FamilyEntry) {
        _entry = Local(initialValue: entry)
    }

    var body: some View {
        let suggestions = entry.heard.count >= 2 ? Array((model.library?.search(entry.heard) ?? []).prefix(4)) : []
        Form {
            Section("What you heard") {
                TextField("Your spelling, e.g. \"sik fan mei\" or Jyutping", text: $entry.heard)
                    .autocorrectionDisabled()
                    #if os(iOS)
                    .textInputAutocapitalization(.never)
                    #endif
                TextField("What it means (as far as you know)", text: $entry.meaning)
            }
            if !suggestions.isEmpty {
                Section("Looks like…") {
                    ForEach(suggestions) { hit in
                        Button {
                            entry.bookVersion = hit.phrase.jyutping
                            if entry.meaning.isEmpty { entry.meaning = hit.phrase.english }
                            speaker.speak(hit.phrase.chinese, id: hit.phrase.id)
                        } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(JyutpingFormatter.attributed(hit.phrase.jyutping, size: 16))
                                Text(hit.phrase.english).font(.caption)
                                Text(hit.source).font(.caption2).foregroundStyle(.secondary)
                            }
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            Section("Context") {
                TextField("Who said it", text: $entry.who)
                TextField("When, and what was happening", text: $entry.context, axis: .vertical)
                Picker("What kind of word", selection: $entry.variant) {
                    ForEach(FamilyEntry.Variant.allCases) { Text($0.label).tag($0) }
                }
                TextField("Book / dictionary version (Jyutping)", text: $entry.bookVersion)
                    .autocorrectionDisabled()
            }
            Section {
                HStack {
                    Button {
                        if recorder.isRecording {
                            recorder.stop()
                        } else {
                            let name = entry.audioFile ?? "\(entry.id.uuidString).m4a"
                            entry.audioFile = name
                            recorder.start(to: AppModel.familyAudioURL(name))
                        }
                    } label: {
                        Label(recorder.isRecording ? "Stop" : (entry.audioFile == nil ? "Record it (ask first!)" : "Record again"),
                              systemImage: recorder.isRecording ? "stop.circle.fill" : "mic.circle.fill")
                    }
                    .tint(recorder.isRecording ? .red : .teal)
                    Spacer()
                    if let file = entry.audioFile, !recorder.isRecording {
                        Button { recorder.play(AppModel.familyAudioURL(file)) } label: { Label("Play", systemImage: "play.circle") }
                    }
                }
                .buttonStyle(.bordered)
                Toggle("Practise this", isOn: $entry.practise)
            } header: {
                Text("Audio")
            } footer: {
                Text("A relative saying it once is worth ten synthetic voices. Recordings stay on this phone.")
            }
        }
        .navigationTitle(entry.heard.isEmpty ? "New entry" : entry.heard)
        .inlineTitle()
        .toolbar {
            ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            ToolbarItem(placement: .confirmationAction) {
                Button("Save") {
                    if recorder.isRecording { recorder.stop() }
                    model.save(entry)
                    dismiss()
                }
                .disabled(entry.heard.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
    }
}

struct CheckpointDetailView: View {
    @Environment(AppModel.self) private var model
    let checkpoint: Checkpoint
    @Local private var note = ""

    var body: some View {
        let done = model.progress.checkpointsDone[checkpoint.number]
        List {
            Section("Goal") {
                Text(checkpoint.goal)
                Text("Book chapter \(checkpoint.chapter) has the script frames and the rehearsal plan.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("Rehearse") {
                ForEach(checkpoint.deckIDs, id: \.self) { id in
                    if let deck = model.library?.core.decks.first(where: { $0.id == id }) {
                        NavigationLink { DeckView(deck: deck) } label: { Label(deck.title, systemImage: deck.icon) }
                    }
                }
                if let lab = checkpoint.lab {
                    NavigationLink {
                        switch lab {
                        case "Numbers": NumbersView()
                        case "Sentence builder": BuilderView()
                        default: PitchMirrorView()
                        }
                    } label: { Label(lab, systemImage: "waveform") }
                }
                Text("Rehearse three times: slow (one syllable per beat at 80 bpm), natural speed, then without looking.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("Field test at the next family meal") {
                Toggle("Done for real", isOn: Binding(get: { done != nil }, set: { model.setCheckpoint(checkpoint.number, done: $0) }))
                if let done { Text("Completed \(done.formatted(date: .abbreviated, time: .omitted))").font(.caption) }
                TextField("What happened? What did they say back?", text: $note, axis: .vertical)
                    .onSubmit { model.setCheckpointNote(checkpoint.number, note) }
                Button("Save note") { model.setCheckpointNote(checkpoint.number, note) }
            }
        }
        .navigationTitle("Checkpoint \(checkpoint.number)")
        .onAppear { note = model.progress.checkpointNotes[checkpoint.number] ?? "" }
    }
}

struct SettingsView: View {
    @Environment(AppModel.self) private var model
    @Environment(Settings.self) private var settings
    @Environment(Speaker.self) private var speaker
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        @Bindable var settings = settings
        Form {
            Section("Reading") {
                Toggle("Show Chinese characters", isOn: $settings.showCharacters)
                Toggle("Show solfège under Jyutping", isOn: $settings.showSolfege)
            }
            Section("Voice") {
                if Speaker.cantoneseVoices.isEmpty {
                    Text("No Cantonese voice is installed. Go to Settings › Accessibility › Spoken Content › Voices › Chinese (Hong Kong) and download one (the Enhanced voice sounds best).")
                        .font(.callout).foregroundStyle(.orange)
                } else {
                    Picker("Voice", selection: $settings.voiceIdentifier) {
                        Text("Best available").tag("")
                        ForEach(Speaker.cantoneseVoices, id: \.identifier) { voice in
                            Text("\(voice.name) (\(Self.quality(voice)))").tag(voice.identifier)
                        }
                    }
                }
                VStack(alignment: .leading) {
                    Text("Normal speed")
                    Slider(value: $settings.speechRate, in: 0.3...0.6)
                }
                VStack(alignment: .leading) {
                    Text("Slow speed")
                    Slider(value: $settings.slowRate, in: 0.15...0.4)
                }
                Button("Test the voice (do1 ze6 saai3!)") { speaker.speak("多謝晒！") }
            }
            Section("Practice") {
                Stepper("New cards per day: \(settings.newCardsPerDay)", value: $settings.newCardsPerDay, in: 0...40)
                LabeledContent("Cards in your deck", value: "\(model.progress.deck.count)")
                LabeledContent("Pitch-mirror \"do\"", value: "\(Int(model.voiceDoHz.rounded())) Hz")
            }
            Section("Backup") {
                if let url = model.exportBackup() {
                    ShareLink(item: url) { Label("Export progress and family log (JSON)", systemImage: "square.and.arrow.up") }
                }
                Text("Recordings live in the app's Documents folder (FamilyLog). Re-installing over the app keeps everything; deleting the app removes it.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Section("About") {
                Text("A personal companion to the ebook *Cantonese Out Loud*. Jyutping readings are checked against rime-cantonese (CC BY 4.0). Audio is synthetic (Apple's Hong Kong Cantonese voices); your family is the real reference. CantoDict sentences, if present, come from your own local cache for personal study and are never shared.")
                    .font(.caption)
            }
        }
        .navigationTitle("Settings")
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } } }
    }

    static func quality(_ voice: AVSpeechSynthesisVoice) -> String {
        switch voice.quality {
        case .premium: return "premium"
        case .enhanced: return "enhanced"
        default: return "compact"
        }
    }
}
