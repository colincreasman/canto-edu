import CantoKit
import SwiftUI

/// Draws a tone melody on a five-line pitch staff (do re mi fa sol), optionally with your voice on top.
struct ToneStaffView: View {
    let notes: [MelodyNote]
    /// Your pitch, already converted to semitones above your "do", over normalised time 0...1.
    var voice: [(x: Double, semitone: Double)] = []
    var highlight: Int? = nil

    private let levels: [(Double, String)] = [(0, "do"), (2, "re"), (4, "mi"), (5, "fa"), (7, "sol")]
    private let range = (-2.0, 9.0)

    var body: some View {
        Canvas { context, size in
            let left: CGFloat = 30
            let width = size.width - left - 6
            func y(_ semitone: Double) -> CGFloat {
                let clamped = min(max(semitone, range.0), range.1)
                return size.height * CGFloat(1 - (clamped - range.0) / (range.1 - range.0))
            }
            for (semitone, name) in levels {
                var line = Path()
                line.move(to: CGPoint(x: left, y: y(semitone)))
                line.addLine(to: CGPoint(x: size.width, y: y(semitone)))
                context.stroke(line, with: .color(.secondary.opacity(0.25)), lineWidth: 1)
                context.draw(Text(name).font(.system(size: 9, design: .rounded)).foregroundStyle(.secondary),
                             at: CGPoint(x: 13, y: y(semitone)))
            }
            guard !notes.isEmpty else { return }
            let totalWeight = notes.reduce(0) { $0 + $1.duration } + Double(notes.count - 1) * 0.07
            var cursor = 0.0
            for (index, note) in notes.enumerated() {
                let x0 = left + CGFloat(cursor / totalWeight) * width
                let x1 = left + CGFloat((cursor + note.duration) / totalWeight) * width
                var path = Path()
                let steps = 16
                for step in 0...steps {
                    let t = Double(step) / Double(steps)
                    let eased = t * t * (3 - 2 * t)
                    let semitone = note.startSemitone + (note.endSemitone - note.startSemitone) * eased
                    let point = CGPoint(x: x0 + (x1 - x0) * CGFloat(t), y: y(semitone))
                    step == 0 ? path.move(to: point) : path.addLine(to: point)
                }
                let color = Color.tone(note.syllable.tone)
                let emphasised = highlight == nil || highlight == index
                context.stroke(path, with: .color(color.opacity(emphasised ? 0.9 : 0.35)),
                               style: StrokeStyle(lineWidth: voice.isEmpty ? 6 : 10, lineCap: .round))
                context.draw(Text(note.syllable.description).font(.system(size: 11, weight: .semibold, design: .rounded))
                    .foregroundStyle(color), at: CGPoint(x: (x0 + x1) / 2, y: max(10, y(max(note.startSemitone, note.endSemitone)) - 14)))
                cursor += note.duration + 0.07
            }
            if !voice.isEmpty {
                for point in voice {
                    let center = CGPoint(x: left + CGFloat(point.x) * width, y: y(point.semitone))
                    context.fill(Path(ellipseIn: CGRect(x: center.x - 2.5, y: center.y - 2.5, width: 5, height: 5)),
                                 with: .color(.primary.opacity(0.75)))
                }
            }
        }
        .frame(minHeight: 120)
        .accessibilityLabel("Tone melody: " + notes.map { Tones.info($0.syllable.tone).solfege }.joined(separator: ", "))
    }
}

/// One phrase in a list: tone-coloured Jyutping first, English under it, a play button.
struct PhraseRow: View {
    @Environment(Speaker.self) private var speaker
    @Environment(AppModel.self) private var model
    let phrase: Phrase
    var source: String? = nil
    @Local private var showDetail = false

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                if let speaker = phrase.speaker {
                    Text(speaker).font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                }
                JyutpingText(jyutping: phrase.jyutping, size: 18, showSolfege: false)
                CharactersText(chinese: phrase.chinese)
                Text(phrase.english).font(.subheadline)
                if let source {
                    Text(source).font(.caption2).foregroundStyle(.tertiary)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .contentShape(Rectangle())
            .onTapGesture { showDetail = true }
            VStack(spacing: 10) {
                Button {
                    speaker.speak(phrase.chinese, id: phrase.id)
                } label: {
                    Image(systemName: speaker.speakingID == phrase.id ? "speaker.wave.3.fill" : "play.circle.fill")
                        .font(.title2)
                        .symbolEffect(.variableColor, isActive: speaker.speakingID == phrase.id)
                }
                .buttonStyle(.borderless)
                .accessibilityLabel("Play")
                if model.isInDeck(phrase.id) {
                    Image(systemName: "rectangle.stack.badge.person.crop").font(.caption).foregroundStyle(.teal)
                        .accessibilityLabel("In your practice deck")
                }
            }
        }
        .padding(.vertical, 2)
        .sheet(isPresented: $showDetail) {
            NavigationStack { PhraseDetailView(phrase: phrase) }
        }
    }
}

/// Renders a content section: examples, A/B pairs, a dialogue or a word table.
struct PhraseSectionView: View {
    @Environment(Speaker.self) private var speaker
    let section: PhraseSection

    var body: some View {
        Section {
            if section.kind == .pairs {
                ForEach(Array(section.pairs.enumerated()), id: \.offset) { _, pair in
                    HStack(spacing: 10) {
                        PairCell(phrase: pair.0)
                        Image(systemName: "arrow.left.arrow.right").font(.caption).foregroundStyle(.secondary)
                        PairCell(phrase: pair.1)
                    }
                }
            } else {
                ForEach(section.phrases) { phrase in PhraseRow(phrase: phrase) }
            }
        } header: {
            HStack {
                Text(sectionTitle)
                Spacer()
                if section.kind == .dialogue {
                    Button {
                        speaker.speak(section.phrases.map(\.chinese).joined(separator: "，"), id: section.id)
                    } label: {
                        Label("Play scene", systemImage: "play.fill").font(.caption)
                    }
                    .buttonStyle(.borderless)
                }
            }
        }
    }

    private var sectionTitle: String {
        switch section.kind {
        case .dialogue: return "Scene: " + section.title
        case .pairs: return "Pairs: " + section.title
        default: return section.title
        }
    }
}

struct PairCell: View {
    @Environment(Speaker.self) private var speaker
    let phrase: Phrase

    var body: some View {
        Button {
            speaker.speak(phrase.chinese, id: phrase.id)
        } label: {
            VStack(alignment: .leading, spacing: 2) {
                JyutpingText(jyutping: phrase.jyutping, size: 17, showSolfege: false)
                CharactersText(chinese: phrase.chinese)
                Text(phrase.english).font(.caption).foregroundStyle(.secondary).lineLimit(2)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .buttonStyle(.borderless)
    }
}
