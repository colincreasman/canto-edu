import CantoKit
import SwiftUI

struct SoundLessonView: View {
    @Environment(Speaker.self) private var speaker
    let lesson: SoundLesson
    @Local private var quizPair: (Phrase, Phrase)?
    @Local private var quizAnswer: Phrase?
    @Local private var quizResult: String?
    @Local private var quizScore = (right: 0, total: 0)

    var body: some View {
        let pairs = lesson.sections.filter { $0.kind == .pairs }.flatMap(\.pairs)
        List {
            Section {
                RichText(lesson.tagline).font(.title3.weight(.semibold))
                if !lesson.target.isEmpty {
                    Text("Jyutping: " + lesson.target).font(.callout.monospaced()).foregroundStyle(.secondary)
                }
            }
            if !lesson.steps.isEmpty {
                Section("How to make it") {
                    ForEach(Array(lesson.steps.enumerated()), id: \.offset) { index, step in
                        HStack(alignment: .top, spacing: 10) {
                            Text("\(index + 1)").font(.headline.monospacedDigit()).foregroundStyle(.teal)
                            RichText(step).font(.callout)
                        }
                    }
                }
            }
            if !lesson.misleads.isEmpty {
                Section("Where English misleads you") { RichText(lesson.misleads).font(.callout) }
            }
            ForEach(lesson.sections) { PhraseSectionView(section: $0) }
            if !pairs.isEmpty {
                Section("Which one did you hear?") {
                    Button {
                        quizPair = pairs.randomElement()
                        quizAnswer = Bool.random() ? quizPair?.0 : quizPair?.1
                        quizResult = nil
                        if let quizAnswer { speaker.speak(quizAnswer.chinese, id: quizAnswer.id) }
                    } label: { Label(quizPair == nil ? "Play a mystery word" : "Next mystery word", systemImage: "questionmark.circle.fill") }
                    if let pair = quizPair, let answer = quizAnswer {
                        Button { speaker.speak(answer.chinese, id: answer.id) } label: { Label("Hear it again", systemImage: "arrow.counterclockwise") }
                        HStack {
                            ForEach([pair.0, pair.1]) { option in
                                Button {
                                    quizScore.total += 1
                                    if option.id == answer.id {
                                        quizScore.right += 1
                                        quizResult = "Right: \(answer.jyutping) (\(answer.english))."
                                    } else {
                                        quizResult = "It was \(answer.jyutping) (\(answer.english))."
                                    }
                                } label: {
                                    Text(JyutpingFormatter.attributed(option.jyutping, size: 18)).frame(maxWidth: .infinity, minHeight: 40)
                                }
                                .buttonStyle(.bordered)
                                .disabled(quizResult != nil)
                            }
                        }
                        if let quizResult { Text(quizResult).font(.callout) }
                    }
                    Text("Score: \(quizScore.right) / \(quizScore.total)").font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        .navigationTitle(lesson.title)
        .inlineTitle()
    }
}

/// The book's sentence skeleton as a machine: pick typed words, flip flags, hear the result.
struct BuilderView: View {
    @Environment(AppModel.self) private var model
    @Environment(Speaker.self) private var speaker
    @Environment(Settings.self) private var settings
    @Local private var spec = SentenceSpec()
    @Local private var challenge: BuiltSentence?
    @Local private var challengeSpec: SentenceSpec?
    @Local private var challengeResult: String?

    private var words: [LexItem.Slot: [LexItem]] {
        Dictionary(grouping: model.library?.core.builder ?? [], by: \.slot)
    }

    var body: some View {
        let built = SentenceBuilder.build(spec)
        List {
            if let challenge {
                Section("Challenge: build this") {
                    Text(challenge.english).font(.title3.weight(.semibold))
                    HStack {
                        Button("Check") { check(built) }.buttonStyle(.borderedProminent)
                        Button("Show me") { if let challengeSpec { spec = challengeSpec }; challengeResult = "Here it is. Now say it three times." }
                        Spacer()
                        Button("Stop") { self.challenge = nil; challengeSpec = nil; challengeResult = nil }
                    }
                    if let challengeResult { Text(challengeResult).font(.callout) }
                }
            }

            Section {
                if built.tokens.isEmpty {
                    Text("Pick a verb or an adjective to start.").foregroundStyle(.secondary)
                } else {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 4) {
                            ForEach(Array(built.tokens.enumerated()), id: \.offset) { _, token in
                                VStack(spacing: 2) {
                                    Text(JyutpingFormatter.attributed(token.jyutping, size: 17))
                                    if settings.showCharacters { Text(token.chinese).font(.caption).foregroundStyle(.secondary) }
                                    Text(token.role.rawValue).font(.system(size: 9)).foregroundStyle(.secondary)
                                }
                                .padding(.horizontal, 6).padding(.vertical, 4)
                                .background(Self.roleColor(token.role).opacity(0.15), in: RoundedRectangle(cornerRadius: 8))
                            }
                        }
                    }
                    Text(built.english).font(.title3)
                    HStack {
                        Button { speaker.speak(built.chinese) } label: { Label("Play", systemImage: "play.fill") }
                        Button { speaker.speak(built.chinese, slow: true) } label: { Label("Slow", systemImage: "tortoise.fill") }
                        Spacer()
                        Button {
                            model.saveBuilt(Phrase(id: "built:" + built.jyutping, chinese: built.chinese,
                                                   jyutping: built.jyutping, english: built.english))
                        } label: {
                            Label(model.isInDeck("built:" + built.jyutping) ? "Saved" : "Save",
                                  systemImage: model.isInDeck("built:" + built.jyutping) ? "checkmark" : "rectangle.stack.badge.plus")
                        }
                        .disabled(!built.isValid || model.isInDeck("built:" + built.jyutping))
                    }
                    .buttonStyle(.bordered)
                }
                ForEach(built.issues, id: \.self) { issue in
                    Label(issue.message, systemImage: issue.severity == .error ? "xmark.octagon.fill"
                          : (issue.severity == .warning ? "exclamationmark.triangle.fill" : "lightbulb"))
                        .font(.footnote)
                        .foregroundStyle(issue.severity == .error ? .red : (issue.severity == .warning ? .orange : .secondary))
                }
            } header: {
                Text("[who] [when] [hai2 + where] [doing] [flag] [what] [particle]")
            }

            Section("Sentence type") {
                Picker("Type", selection: $spec.mode) {
                    Text("Statement").tag(SentenceMode.statement)
                    Text("Question").tag(SentenceMode.question)
                    Text("Let's…").tag(SentenceMode.suggestion)
                }
                .pickerStyle(.segmented)
                Toggle("Negative (not / didn't / don't)", isOn: Binding(get: { spec.polarity == .negative },
                                                                        set: { spec.polarity = $0 ? .negative : .positive }))
                Picker("Flag", selection: $spec.aspect) {
                    ForEach(Aspect.allCases) { Text($0.label).tag($0) }
                }
                .pickerStyle(.segmented)
                if spec.polarity == .negative && (spec.aspect == .done || spec.aspect == .experienced) {
                    Picker("Negative", selection: $spec.negationStyle) {
                        Text("冇 didn't").tag(NegationStyle.didnt)
                        Text("未 not yet").tag(NegationStyle.notYet)
                    }
                    .pickerStyle(.segmented)
                }
                if spec.mode == .statement {
                    Picker("Particle", selection: $spec.particle) {
                        ForEach([SentenceParticle.none, .aa3, .laa3, .gaa3]) { particle in
                            Text(particle.piece.map { "\($0.chinese) \($0.jyutping)" } ?? "none").tag(particle)
                        }
                    }
                    Text(spec.particle.meaning).font(.caption).foregroundStyle(.secondary)
                }
            }

            Section("Words") {
                slotPicker("Who", slot: .subject, selection: $spec.subject)
                slotPicker("When", slot: .time, selection: $spec.time)
                slotPicker("Where", slot: .place, selection: $spec.place)
                predicatePicker
                if let predicate = spec.predicate, predicate.slot == .verb, predicate.info["vo"] == nil, predicate.info["motion"] == nil {
                    objectPicker(for: predicate)
                }
            }

            Section {
                Button { randomise() } label: { Label("Surprise me", systemImage: "dice") }
                Button { startChallenge() } label: { Label("Challenge: English → you build it", systemImage: "target") }
            }
        }
        .navigationTitle("Sentence builder")
        .inlineTitle()
        .onAppear {
            if spec.predicate == nil {
                spec.subject = words[.subject]?.first
                spec.predicate = words[.verb]?.first { $0.chinese == "食飯" }
            }
        }
    }

    private func slotPicker(_ title: String, slot: LexItem.Slot, selection: Binding<LexItem?>) -> some View {
        Picker(title, selection: selection) {
            Text("—").tag(LexItem?.none)
            ForEach(words[slot] ?? []) { item in
                Text("\(item.jyutping) · \(item.english)").tag(LexItem?.some(item))
            }
        }
    }

    private var predicatePicker: some View {
        Picker("Doing / describing", selection: $spec.predicate) {
            Text("—").tag(LexItem?.none)
            Section("Verbs") {
                ForEach(words[.verb] ?? []) { Text("\($0.jyutping) · \($0.english)").tag(LexItem?.some($0)) }
            }
            Section("Adjectives") {
                ForEach(words[.adjective] ?? []) { Text("\($0.jyutping) · \($0.english)").tag(LexItem?.some($0)) }
            }
        }
    }

    private func objectPicker(for predicate: LexItem) -> some View {
        let classes = Set((predicate.info["obj"] ?? "").split(separator: ",").map { String($0) })
        let fitting = (words[.object] ?? []).filter { item in
            !classes.isDisjoint(with: (item.info["class"] ?? "").split(separator: ",").map(String.init))
        }
        return Picker("What", selection: $spec.object) {
            Text("—").tag(LexItem?.none)
            ForEach(fitting) { Text("\($0.jyutping) · \($0.english)").tag(LexItem?.some($0)) }
        }
    }

    private func randomSpec() -> SentenceSpec? {
        for _ in 0..<200 {
            let predicates = (words[.verb] ?? []) + (words[.adjective] ?? [])
            guard let predicate = predicates.randomElement() else { return nil }
            let classes = Set((predicate.info["obj"] ?? "").split(separator: ",").map(String.init))
            let objects = (words[.object] ?? []).filter { !classes.isDisjoint(with: ($0.info["class"] ?? "").split(separator: ",").map(String.init)) }
            let candidate = SentenceSpec(
                subject: words[.subject]?.filter { $0.info["thing"] == nil }.randomElement(),
                time: Bool.random() ? words[.time]?.randomElement() : nil,
                place: Int.random(in: 0..<3) == 0 ? words[.place]?.randomElement() : nil,
                predicate: predicate, object: objects.randomElement(),
                aspect: Aspect.allCases.randomElement()!, polarity: Int.random(in: 0..<4) == 0 ? .negative : .positive,
                negationStyle: Bool.random() ? .didnt : .notYet,
                mode: [.statement, .statement, .question, .suggestion].randomElement()!)
            let built = SentenceBuilder.build(candidate)
            if built.isValid && !built.issues.contains(where: { $0.severity == .warning }) { return candidate }
        }
        return nil
    }

    private func randomise() {
        if let random = randomSpec() { spec = random }
    }

    private func startChallenge() {
        guard let target = randomSpec() else { return }
        challengeSpec = target
        challenge = SentenceBuilder.build(target)
        challengeResult = nil
        spec = SentenceSpec(mode: .statement)
    }

    private func check(_ built: BuiltSentence) {
        guard let challenge else { return }
        if built.chinese == challenge.chinese {
            challengeResult = "Exactly right. Say it out loud three times, then try another."
            speaker.speak(built.chinese)
        } else if built.isValid {
            challengeResult = "Close: yours means \"\(built.english)\". Compare each slot with the English."
        } else {
            challengeResult = "Not a full sentence yet; fix the red notes first."
        }
    }

    static func roleColor(_ role: BuiltToken.Role) -> Color {
        switch role {
        case .subject: return .blue
        case .time: return .orange
        case .place: return .brown
        case .negation, .question: return .red
        case .verb: return .green
        case .aspect: return .purple
        case .object: return .teal
        case .particle: return .pink
        case .degree: return .gray
        }
    }
}

struct NumbersView: View {
    @Environment(Speaker.self) private var speaker
    @Local private var mode = "number"
    @Local private var numberText = "2026"
    @Local private var dollars = 38
    @Local private var cents = 50
    @Local private var time = Calendar.current.date(bySettingHour: 18, minute: 30, second: 0, of: Date()) ?? Date()
    @Local private var withPeriod = false
    @Local private var quizValue: Int?
    @Local private var quizGuess = ""
    @Local private var quizResult: String?
    @Local private var quizRange = 2

    var body: some View {
        List {
            Section {
                Picker("Kind", selection: $mode) {
                    Text("Number").tag("number")
                    Text("Price").tag("price")
                    Text("Time").tag("time")
                    Text("Digits").tag("digits")
                }
                .pickerStyle(.segmented)
                switch mode {
                case "price":
                    Stepper("Dollars: \(dollars)", value: $dollars, in: 0...100_000)
                    Picker("Cents", selection: $cents) {
                        ForEach([0, 10, 20, 30, 40, 50, 60, 70, 80, 90], id: \.self) { Text(".\(String(format: "%02d", $0))").tag($0) }
                    }
                case "time":
                    DatePicker("Time", selection: $time, displayedComponents: .hourAndMinute)
                    Toggle("Say the part of the day", isOn: $withPeriod)
                default:
                    TextField(mode == "digits" ? "Phone number or year" : "Number", text: $numberText)
                        #if os(iOS)
                        .keyboardType(.numberPad)
                        #endif
                        .font(.title3.monospacedDigit())
                }
            }
            Section("Say it") {
                ForEach(Array(forms.enumerated()), id: \.offset) { index, form in
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            if index == 1 && mode == "number" { Text("casual").font(.caption2).foregroundStyle(.secondary) }
                            JyutpingText(jyutping: form.jyutping, size: 19, showSolfege: false)
                            CharactersText(chinese: form.chinese)
                        }
                        Spacer()
                        Button { speaker.speak(form.chinese) } label: { Image(systemName: "play.circle.fill").font(.title2) }
                            .buttonStyle(.borderless)
                    }
                }
                if forms.isEmpty {
                    Text(mode == "price" ? "Pick a whole-dollar, 50-cent or 10-cent amount." : "Type a number.")
                        .foregroundStyle(.secondary)
                }
            }
            Section("Listening quiz") {
                Picker("Range", selection: $quizRange) {
                    Text("0-99").tag(2)
                    Text("to 9,999").tag(4)
                    Text("to 999,999").tag(6)
                }
                .pickerStyle(.segmented)
                Button {
                    let upper = Int(pow(10.0, Double(quizRange))) - 1
                    let value = Int.random(in: 0...upper)
                    quizValue = value
                    quizGuess = ""
                    quizResult = nil
                    speaker.speak(CantoneseNumbers.number(value).chinese)
                } label: { Label(quizValue == nil ? "Play a number" : "Next number", systemImage: "play.circle") }
                if let value = quizValue {
                    Button { speaker.speak(CantoneseNumbers.number(value).chinese, slow: true) } label: { Label("Again, slowly", systemImage: "tortoise") }
                    TextField("What did you hear?", text: $quizGuess)
                        #if os(iOS)
                        .keyboardType(.numberPad)
                        #endif
                        .onSubmit { grade(value) }
                    Button("Check") { grade(value) }
                    if let quizResult { Text(quizResult).font(.callout) }
                }
            }
        }
        .navigationTitle("Numbers")
    }

    private var forms: [Spoken] {
        switch mode {
        case "price":
            return CantoneseNumbers.price(cents: dollars * 100 + cents) ?? []
        case "time":
            let parts = Calendar.current.dateComponents([.hour, .minute], from: time)
            return CantoneseNumbers.time(hour: parts.hour ?? 0, minute: parts.minute ?? 0, withPeriod: withPeriod)
        case "digits":
            let digits = numberText.filter(\.isNumber)
            return digits.isEmpty ? [] : [CantoneseNumbers.digitString(digits)]
        default:
            guard let value = Int(numberText.filter(\.isNumber)), value <= CantoneseNumbers.maximum else { return [] }
            return [CantoneseNumbers.number(value)] + [CantoneseNumbers.casual(value)].compactMap { $0 }
        }
    }

    private func grade(_ value: Int) {
        let guess = Int(quizGuess.filter(\.isNumber))
        let spoken = CantoneseNumbers.number(value)
        quizResult = guess == value
            ? "Yes, \(value): \(spoken.jyutping)."
            : "It was \(value): \(spoken.jyutping). Listen for the unit words (sap6, baak3, cin1, maan6) and ling4 for gaps."
    }
}
