import CantoKit
import SwiftUI

struct LearnView: View {
    @Environment(AppModel.self) private var model
    @Local private var query = ""

    var body: some View {
        let library = model.library!
        List {
            if !query.isEmpty {
                let hits = library.search(query)
                Section(hits.isEmpty ? "No matches" : "\(hits.count) matches") {
                    ForEach(hits) { hit in PhraseRow(phrase: hit.phrase, source: hit.source) }
                }
            } else {
                if let book = library.book {
                    ForEach(parts(book), id: \.0) { part, chapters in
                        Section(part.isEmpty ? "Cantonese Out Loud" : part) {
                            ForEach(chapters) { chapter in
                                NavigationLink { ChapterView(chapter: chapter) } label: {
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(chapter.number < 100 ? "Ch \(chapter.number). \(chapter.title)" : chapter.title)
                                        Text("\(chapter.phrases.count) phrases").font(.caption).foregroundStyle(.secondary)
                                    }
                                }
                            }
                        }
                    }
                } else {
                    Section("The book") {
                        Text("Book chapters appear here when the app is built on your Mac next to your local manuscript.")
                            .font(.callout).foregroundStyle(.secondary)
                    }
                }
                Section("Phrase decks") {
                    ForEach(library.core.decks) { deck in
                        NavigationLink { DeckView(deck: deck) } label: {
                            Label {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(deck.title)
                                    Text(deck.summary).font(.caption).foregroundStyle(.secondary).lineLimit(2)
                                }
                            } icon: { Image(systemName: deck.icon) }
                        }
                    }
                }
                if let pack = library.cantodict {
                    Section("CantoDict (personal)") {
                        ForEach([1, 2, 3], id: \.self) { level in
                            let examples = pack.examples.filter { $0.level == level }
                            NavigationLink {
                                CantoDictLevelView(level: level, examples: examples)
                            } label: {
                                LabeledContent("Level \(level) sentences", value: "\(examples.count)")
                            }
                        }
                    }
                }
            }
        }
        .navigationTitle("Learn")
        .searchable(text: $query, prompt: "dor jeh, thank you, 多謝…")
    }

    private func parts(_ book: BookContent) -> [(String, [BookChapter])] {
        var order: [String] = []
        var groups: [String: [BookChapter]] = [:]
        for chapter in book.chapters where !chapter.phrases.isEmpty || !chapter.missions.isEmpty {
            if groups[chapter.part] == nil { order.append(chapter.part) }
            groups[chapter.part, default: []].append(chapter)
        }
        return order.map { ($0, groups[$0]!) }
    }
}

struct ChapterView: View {
    @Environment(AppModel.self) private var model
    let chapter: BookChapter
    @Local private var added: Int?
    private let tonePlayer = TonePlayer()

    var body: some View {
        List {
            Section {
                Text(chapter.title).font(.title2.weight(.semibold))
                if !chapter.part.isEmpty { Text(chapter.part).font(.caption).foregroundStyle(.secondary) }
            }
            if !chapter.outcomes.isEmpty {
                Section("In this chapter") {
                    ForEach(chapter.outcomes, id: \.self) { RichText("• " + $0).font(.callout) }
                }
            }
            ForEach(chapter.hums ?? [], id: \.self) { hum in
                Section("Hum it: \(hum.jyutping)") {
                    ToneStaffView(notes: Tones.melody(for: hum.jyutping)).frame(height: 140)
                    if !hum.text.isEmpty { RichText(hum.text).font(.callout) }
                    Button { tonePlayer.play(Tones.melody(for: hum.jyutping), doHz: model.voiceDoHz * 2) } label: {
                        Label("Hum the melody", systemImage: "music.note")
                    }
                }
            }
            ForEach(chapter.sections) { PhraseSectionView(section: $0) }
            if let examples = cantodictExamples, !examples.isEmpty {
                Section("Real sentences (CantoDict, personal)") {
                    ForEach(examples) { PhraseRow(phrase: $0.phrase) }
                }
            }
            ForEach(chapter.checkpoints, id: \.self) { text in
                Section("Sunday Dinner checkpoint") { RichText(text).font(.callout) }
            }
            ForEach(chapter.missions, id: \.self) { text in
                Section("Family mission") { RichText(text).font(.callout) }
            }
            if !chapter.takeaways.isEmpty {
                Section("Takeaways") {
                    ForEach(chapter.takeaways, id: \.self) { RichText("• " + $0).font(.callout) }
                }
            }
        }
        .navigationTitle(chapter.number < 100 ? "Chapter \(chapter.number)" : "Appendix")
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { added = model.addToDeck(chapter.phrases) } label: {
                    Label("Practise all", systemImage: "rectangle.stack.badge.plus")
                }
            }
        }
        .alert("Added \(added ?? 0) new phrases to your deck", isPresented: Binding(get: { added != nil }, set: { if !$0 { added = nil } })) {
            Button("OK", role: .cancel) {}
        }
    }

    private var cantodictExamples: [CantoDictExample]? {
        guard let pack = model.library?.cantodict, !chapter.cantodict.isEmpty else { return nil }
        let wanted = Set(chapter.cantodict)
        return pack.examples.filter { wanted.contains($0.id) }
    }
}

struct DeckView: View {
    @Environment(AppModel.self) private var model
    let deck: Deck
    @Local private var added: Int?

    var body: some View {
        List {
            if !deck.intro.isEmpty {
                Section { RichText(deck.intro).font(.callout) }
            }
            ForEach(deck.sections) { PhraseSectionView(section: $0) }
            if !deck.chapters.isEmpty {
                Section { Text("Book chapters: " + deck.chapters.map(String.init).joined(separator: ", ")).font(.caption) }
            }
        }
        .navigationTitle(deck.title)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button { added = model.addToDeck(deck.phrases) } label: {
                    Label("Practise all", systemImage: "rectangle.stack.badge.plus")
                }
            }
        }
        .alert("Added \(added ?? 0) new phrases to your deck", isPresented: Binding(get: { added != nil }, set: { if !$0 { added = nil } })) {
            Button("OK", role: .cancel) {}
        }
    }
}

struct CantoDictLevelView: View {
    let level: Int
    let examples: [CantoDictExample]
    @Local private var shown = 60

    var body: some View {
        List {
            Section {
                Text("From your local CantoDict cache, for personal study only. Jyutping is derived automatically; check odd readings with family.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            ForEach(examples.prefix(shown)) { PhraseRow(phrase: $0.phrase) }
            if shown < examples.count {
                Button("Show more") { shown += 60 }
            }
        }
        .navigationTitle("CantoDict level \(level)")
    }
}
