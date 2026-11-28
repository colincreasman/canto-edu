import Foundation

/// A word the Sentence Builder can put into a slot. Loaded from `builder.md` via the content export.
public struct LexItem: Codable, Hashable, Identifiable, Sendable {
    public enum Slot: String, Codable, Sendable, CaseIterable {
        case subject = "SUBJ", time = "TIME", place = "PLACE", verb = "VERB", object = "OBJ", adjective = "ADJ"
    }

    public var id: String
    public var chinese: String
    public var jyutping: String
    public var slot: Slot
    public var english: String
    public var info: [String: String]

    public init(id: String? = nil, chinese: String, jyutping: String, slot: Slot, english: String, info: [String: String] = [:]) {
        self.id = id ?? "\(slot.rawValue):\(jyutping)"
        self.chinese = chinese
        self.jyutping = jyutping
        self.slot = slot
        self.english = english
        self.info = info
    }

    public var characters: [String] { chinese.map(String.init) }
    public var syllables: [String] { jyutping.split(separator: " ").map(String.init) }

    var person: Person { Person(rawValue: info["person"] ?? "3s") ?? .thirdSingular }
    var tense: TimeTense { TimeTense(rawValue: info["tense"] ?? "neutral") ?? .neutral }
    var classes: Set<String> {
        Set((info["obj"] ?? info["class"] ?? "").split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty })
    }
    var isMotion: Bool { info["motion"] == "1" }
    var isStative: Bool { info["stative"] == "1" }
    var copula: String? { info["copula"] }
    /// Number of leading characters that form the verb inside a verb-object pair (返|工).
    var split: Int { Int(info["split"] ?? "") ?? characters.count }
    var isVerbObject: Bool { info["vo"] != nil }
    var forms: [String] { (info["forms"] ?? english).split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) } }
    var rest: String { info["vo"] ?? "" }
    var atPhrase: String { info["at"] ?? "at \(english)" }
    var toPhrase: String { info["to"] ?? "to \(english)" }
}

enum Person: String {
    case firstSingular = "1s", secondSingular = "2s", thirdSingular = "3s"
    case firstPlural = "1p", secondPlural = "2p", thirdPlural = "3p"

    var isThirdSingular: Bool { self == .thirdSingular }
    var be: String { self == .firstSingular ? "am" : (isThirdSingular ? "is" : "are") }
    var bePast: String { (self == .firstSingular || isThirdSingular) ? "was" : "were" }
    var doAux: String { isThirdSingular ? "does" : "do" }
    var haveAux: String { isThirdSingular ? "has" : "have" }
}

public enum TimeTense: String, Codable, Sendable {
    case past, now, future, neutral, habit
}

public enum Aspect: String, Codable, CaseIterable, Sendable, Identifiable {
    case none, done, experienced, progressive
    public var id: String { rawValue }

    public var marker: Spoken.Piece? {
        switch self {
        case .none: return nil
        case .done: return .init("咗", "zo2")
        case .experienced: return .init("過", "gwo3")
        case .progressive: return .init("緊", "gan2")
        }
    }

    public var label: String {
        switch self {
        case .none: return "no flag"
        case .done: return "咗 done"
        case .experienced: return "過 ever"
        case .progressive: return "緊 -ing"
        }
    }
}

public enum Polarity: String, Codable, CaseIterable, Sendable { case positive, negative }
public enum NegationStyle: String, Codable, CaseIterable, Sendable { case didnt, notYet }
public enum QuestionStyle: String, Codable, CaseIterable, Sendable { case automatic, yet, didYou }
public enum SentenceMode: String, Codable, CaseIterable, Sendable, Identifiable {
    case statement, question, suggestion
    public var id: String { rawValue }
}

public enum SentenceParticle: String, Codable, CaseIterable, Sendable, Identifiable {
    case none, aa3, laa1, laa3, gaa3, me1
    public var id: String { rawValue }

    public var piece: Spoken.Piece? {
        switch self {
        case .none: return nil
        case .aa3: return .init("呀", "aa3")
        case .laa1: return .init("啦", "laa1")
        case .laa3: return .init("喇", "laa3")
        case .gaa3: return .init("㗎", "gaa3")
        case .me1: return .init("咩", "me1")
        }
    }

    public var meaning: String {
        switch self {
        case .none: return "plain, a little blunt"
        case .aa3: return "softens a statement; the default question ending"
        case .laa1: return "suggesting or urging: let's, go on"
        case .laa3: return "something has changed: now, already"
        case .gaa3: return "explaining how things are, \"you know\""
        case .me1: return "surprised question: really?"
        }
    }
}

public struct SentenceSpec: Hashable, Codable, Sendable {
    public var subject: LexItem?
    public var time: LexItem?
    public var place: LexItem?
    public var predicate: LexItem?
    public var object: LexItem?
    public var aspect: Aspect = .none
    public var polarity: Polarity = .positive
    public var negationStyle: NegationStyle = .didnt
    public var mode: SentenceMode = .statement
    public var questionStyle: QuestionStyle = .automatic
    public var particle: SentenceParticle = .none

    public init(subject: LexItem? = nil, time: LexItem? = nil, place: LexItem? = nil, predicate: LexItem? = nil,
                object: LexItem? = nil, aspect: Aspect = .none, polarity: Polarity = .positive,
                negationStyle: NegationStyle = .didnt, mode: SentenceMode = .statement,
                questionStyle: QuestionStyle = .automatic, particle: SentenceParticle = .none) {
        self.subject = subject
        self.time = time
        self.place = place
        self.predicate = predicate
        self.object = object
        self.aspect = aspect
        self.polarity = polarity
        self.negationStyle = negationStyle
        self.mode = mode
        self.questionStyle = questionStyle
        self.particle = particle
    }
}

public struct BuiltToken: Hashable, Sendable {
    public enum Role: String, Sendable {
        case subject, time, place, negation, verb, aspect, object, particle, question, degree
    }

    public let chinese: String
    public let jyutping: String
    public let role: Role
}

public struct BuildIssue: Hashable, Sendable {
    public enum Severity: Int, Sendable, Comparable {
        case tip, warning, error
        public static func < (lhs: Self, rhs: Self) -> Bool { lhs.rawValue < rhs.rawValue }
    }

    public let severity: Severity
    public let message: String
}

public struct BuiltSentence: Sendable {
    public var tokens: [BuiltToken] = []
    public var issues: [BuildIssue] = []
    public var english = ""

    public var chinese: String {
        var text = ""
        for token in tokens {
            if let last = text.last, last.isASCII, last.isLetter, token.chinese.first?.isASCII == true { text += " " }
            text += token.chinese
        }
        return text + (isQuestion ? "？" : "。")
    }

    public var jyutping: String {
        tokens.map(\.jyutping).joined(separator: " ") + (isQuestion ? "?" : ".")
    }

    public var isValid: Bool { !tokens.isEmpty && !issues.contains { $0.severity == .error } }
    var isQuestion = false
}

/// Assembles Cantonese sentences from typed slots in the book's skeleton order:
/// [Subject] [Time] [喺 + Place] [Negation] [Verb] [Aspect] [Object] [Particle]
public enum SentenceBuilder {
    static let m4 = Spoken.Piece("唔", "m4")
    static let mou5 = Spoken.Piece("冇", "mou5")
    static let mei6 = Spoken.Piece("未", "mei6")
    static let hai2 = Spoken.Piece("喺", "hai2")
    static let hou2 = Spoken.Piece("好", "hou2")
    static let jauMou = [Spoken.Piece("有", "jau5"), Spoken.Piece("冇", "mou5")]
    static let haiMai = [Spoken.Piece("係", "hai6"), Spoken.Piece("咪", "mai6")]
    static let mHou = [Spoken.Piece("唔", "m4"), Spoken.Piece("好", "hou2")]
    static let ngoDei = LexItem(chinese: "我哋", jyutping: "ngo5 dei6", slot: .subject, english: "we", info: ["person": "1p"])

    public static func build(_ input: SentenceSpec) -> BuiltSentence {
        var spec = input
        var out = BuiltSentence()
        guard let predicate = spec.predicate else {
            out.issues.append(.init(severity: .error, message: "Pick a verb or an adjective: every sentence needs something that happens or a description."))
            return out
        }
        let isAdjective = predicate.slot == .adjective
        let copula = predicate.copula
        let timeTense = spec.time?.tense ?? .neutral

        // Suggestions ("let's ...") are always about us, now or later, with no flags.
        if spec.mode == .suggestion {
            if isAdjective || copula != nil || predicate.isStative {
                out.issues.append(.init(severity: .error, message: "\"Let's ...\" needs an action verb, not a description or a feeling like \(predicate.chinese)."))
                return out
            }
            if let subject = spec.subject, subject.jyutping != ngoDei.jyutping {
                out.issues.append(.init(severity: .tip, message: "\"Let's\" suggestions are about 我哋 (we), so the subject switched to 我哋."))
            }
            if spec.subject != nil { spec.subject = ngoDei }
            if spec.aspect != .none {
                out.issues.append(.init(severity: .tip, message: "Suggestions don't take 咗/過/緊; the flag was dropped."))
                spec.aspect = .none
            }
            if timeTense == .past {
                out.issues.append(.init(severity: .error, message: "You can't suggest doing something yesterday. Pick a time that's now or later."))
            }
        }

        typeCheck(spec, predicate: predicate, into: &out)

        var tokens: [BuiltToken] = []
        func add(_ pieces: [Spoken.Piece], _ role: BuiltToken.Role) {
            tokens += pieces.map { BuiltToken(chinese: $0.chinese, jyutping: $0.jyutping, role: role) }
        }
        func pieces(_ item: LexItem, from: Int = 0, to: Int? = nil) -> [Spoken.Piece] {
            let chars = item.characters
            let sylls = item.syllables
            let end = min(to ?? chars.count, chars.count)
            guard chars.count == sylls.count else { return [Spoken.Piece(item.chinese, item.jyutping)] }
            return (from..<end).map { Spoken.Piece(chars[$0], sylls[$0]) }
        }

        if let subject = spec.subject { add(pieces(subject), .subject) }
        if let time = spec.time { add(pieces(time), .time) }
        let destination = predicate.isMotion ? spec.place : nil
        if let place = spec.place, !predicate.isMotion {
            add([hai2], .place)
            add(pieces(place), .place)
        }

        let negative = spec.polarity == .negative
        let question = spec.mode == .question
        let aspect = spec.aspect
        let verbEnd = predicate.isVerbObject ? predicate.split : predicate.characters.count
        let verbPart = pieces(predicate, to: verbEnd)
        let restPart = pieces(predicate, from: verbEnd)
        let firstSyllable = Array(verbPart.prefix(1))

        // How the question will be asked, decided before the verb is placed.
        var questionForm: QuestionStyle = .automatic
        if question && !negative {
            switch aspect {
            case .done, .experienced:
                if spec.questionStyle == .automatic {
                    questionForm = timeTense == .past ? .didYou : .yet
                } else {
                    questionForm = spec.questionStyle
                }
            case .none where timeTense == .past && copula == nil && !isAdjective && !predicate.isStative:
                questionForm = .didYou
            default:
                questionForm = .automatic
            }
        }

        // Negation, question words and the predicate itself.
        if spec.mode == .suggestion && negative {
            add(mHou, .negation)
            add(verbPart, .verb)
        } else if isAdjective {
            if negative {
                add([m4], .negation)
                add(verbPart, .verb)
            } else if question {
                add(firstSyllable, .verb)
                add([m4], .question)
                add(verbPart, .verb)
            } else {
                add([hou2], .degree)
                add(verbPart, .verb)
            }
        } else if copula == "jau" {
            if negative {
                add([mou5], .negation)
            } else if question {
                add(jauMou, .question)
            } else {
                add(verbPart, .verb)
            }
        } else if negative {
            switch aspect {
            case .none:
                let pastAction = timeTense == .past && copula == nil && !predicate.isStative
                add([pastAction ? mou5 : m4], .negation)
                if pastAction {
                    out.issues.append(.init(severity: .tip, message: "For a past \"didn't\", Cantonese uses 冇, not 唔."))
                }
            case .done, .experienced:
                add([spec.negationStyle == .notYet ? mei6 : mou5], .negation)
            case .progressive:
                break
            }
            add(verbPart, .verb)
            if aspect == .experienced { add([Spoken.Piece("過", "gwo3")], .aspect) }
        } else if question && questionForm == .didYou {
            add(jauMou, .question)
            add(verbPart, .verb)
            if aspect == .experienced { add([Spoken.Piece("過", "gwo3")], .aspect) }
        } else if question && aspect == .progressive {
            add(haiMai, .question)
            add(verbPart, .verb)
            add([Aspect.progressive.marker!], .aspect)
        } else if question && aspect == .none {
            add(firstSyllable, .verb)
            add([m4], .question)
            add(verbPart, .verb)
        } else {
            add(verbPart, .verb)
            if let marker = aspect.marker { add([marker], .aspect) }
        }

        if !restPart.isEmpty { add(restPart, .object) }
        if let destination { add(pieces(destination), .object) }
        if let object = spec.object, !predicate.isVerbObject { add(pieces(object), .object) }

        if question && !negative && (questionForm == .yet) && (aspect == .done || aspect == .experienced) {
            add([mei6], .question)
        }

        // The particle closes the sentence.
        var particle = spec.particle
        switch spec.mode {
        case .suggestion: particle = .laa1
        case .question:
            if negative {
                particle = .me1
            } else if particle != .me1 {
                particle = .aa3
            } else {
                out.issues.append(.init(severity: .tip, message: "咩 marks surprise at a negative (\"you're NOT eating?\"); a neutral question ends in 呀."))
                particle = .aa3
            }
        case .statement:
            if particle == .me1 || particle == .laa1 {
                out.issues.append(.init(severity: .tip, message: "\(particle.piece!.chinese) belongs to questions or suggestions; a statement ends plain, or with 呀, 喇 or 㗎."))
                particle = .none
            }
        }
        if let piece = particle.piece { add([piece], .particle) }

        out.isQuestion = question
        if out.issues.contains(where: { $0.severity == .error }) { return out }
        out.tokens = tokens
        out.english = English.render(spec, predicate: predicate, questionForm: questionForm)
        return out
    }

    static func typeCheck(_ spec: SentenceSpec, predicate: LexItem, into out: inout BuiltSentence) {
        let tense = spec.time?.tense ?? .neutral
        let isAdjective = predicate.slot == .adjective
        if spec.aspect != .none && (isAdjective || predicate.isStative || predicate.copula != nil) {
            out.issues.append(.init(severity: .error, message: "\(predicate.chinese) describes a state, so it doesn't take 咗, 過 or 緊. Use the time word instead."))
        }
        if tense == .future && (spec.aspect == .done || spec.aspect == .experienced || spec.aspect == .progressive) {
            out.issues.append(.init(severity: .error, message: "\(spec.aspect.marker!.chinese) marks something already done or happening, which clashes with \(spec.time!.chinese) (\(spec.time!.english)). Drop the flag: the time word already says \"later\"."))
        }
        if tense == .past && spec.aspect == .progressive {
            out.issues.append(.init(severity: .warning, message: "緊 with a past time means \"was in the middle of\", which needs a second event to make sense. Try 咗 or 而家."))
        }
        if spec.aspect == .progressive && spec.polarity == .negative && spec.mode != .suggestion {
            out.issues.append(.init(severity: .error, message: "Denying something in progress is tricky; say what you ARE doing instead, or drop 緊."))
        }
        if let object = spec.object {
            if predicate.isVerbObject {
                out.issues.append(.init(severity: .tip, message: "\(predicate.chinese) already has its object built in, so \(object.chinese) was left out."))
            } else if isAdjective {
                out.issues.append(.init(severity: .error, message: "An adjective like \(predicate.chinese) can't take an object."))
            } else if predicate.isMotion {
                out.issues.append(.init(severity: .error, message: "\(predicate.chinese) takes a place, not an object. Use the Place slot."))
            } else if !predicate.classes.isEmpty && predicate.classes.isDisjoint(with: object.classes) {
                out.issues.append(.init(severity: .error, message: "\(predicate.chinese) (\(predicate.english)) doesn't go with \(object.chinese) (\(object.english))."))
            }
        } else if !predicate.classes.isEmpty && !predicate.isVerbObject && !predicate.isMotion && !isAdjective {
            out.issues.append(.init(severity: .tip, message: "No object: fine when it's obvious, e.g. answering a question."))
        }
        if predicate.isMotion && spec.place != nil {
            out.issues.append(.init(severity: .tip, message: "Motion verbs take the place straight after the verb, with no 喺."))
        }
        if let subject = spec.subject, subject.info["thing"] == "1", !isAdjective, predicate.copula == nil {
            out.issues.append(.init(severity: .error, message: "\(subject.chinese) (\(subject.english)) is a thing, so it can't \(predicate.english). Describe it with an adjective instead, e.g. 好食."))
        }
        if spec.subject == nil && spec.mode != .suggestion {
            out.issues.append(.init(severity: .tip, message: "No subject: normal in Cantonese when it's obvious who you mean."))
        }
    }
}

/// English gloss for a built sentence. Deliberately plain: it shows what the
/// Cantonese means, not the only way to translate it.
enum English {
    static func render(_ spec: SentenceSpec, predicate: LexItem, questionForm: QuestionStyle) -> String {
        let person = spec.subject?.person ?? (spec.mode == .question ? .secondSingular : .firstSingular)
        let implied = spec.mode == .question ? "you" : "I"
        let subject = spec.subject.map { $0.english } ?? "(\(implied))"
        let tense = spec.time?.tense ?? .neutral
        let negative = spec.polarity == .negative
        let forms = predicate.forms
        func form(_ index: Int) -> String { index < forms.count ? forms[index] : forms.last ?? predicate.english }
        let base = form(0), third = form(1), past = form(2), participle = form(3), ing = form(4)
        let experiencedParticiple = predicate.info["been"] ?? participle

        var complement: [String] = []
        if !predicate.rest.isEmpty { complement.append(predicate.rest) }
        if predicate.isMotion, let place = spec.place { complement.append(place.toPhrase) }
        if let object = spec.object, !predicate.isVerbObject, !predicate.isMotion { complement.append(object.english) }
        if let place = spec.place, !predicate.isMotion { complement.append(place.atPhrase) }
        var trailing = complement.joined(separator: " ")
        if let time = spec.time {
            trailing += (trailing.isEmpty ? "" : " ") + time.english
        }
        func join(_ parts: String...) -> String {
            parts.filter { !$0.isEmpty }.joined(separator: " ")
        }
        func sentence(_ text: String, question: Bool = false, surprise: Bool = false) -> String {
            var capitalised = text.trimmingCharacters(in: .whitespaces)
            if let index = capitalised.firstIndex(where: { $0.isLetter }) {
                capitalised.replaceSubrange(index...index, with: String(capitalised[index]).uppercased())
            }
            return capitalised + (surprise ? "?!" : (question ? "?" : "."))
        }

        if spec.mode == .suggestion {
            return sentence(join("let's", negative ? "not" : "", base, trailing))
        }

        // Descriptions and copulas: be / have.
        if predicate.slot == .adjective || predicate.copula == "hai" {
            let value = predicate.slot == .adjective ? predicate.english : (spec.object?.english ?? "")
            let rest = join(value, spec.place.map { $0.atPhrase } ?? "", spec.time?.english ?? "")
            let be = tense == .past ? person.bePast : person.be
            if tense == .future {
                if spec.mode == .question && !negative { return sentence(join("will", subject, "be", rest), question: true) }
                return sentence(join(subject, negative ? "won't be" : "will be", rest), surprise: negative && spec.mode == .question)
            }
            if spec.mode == .question && !negative { return sentence(join(be, subject, rest), question: true) }
            return sentence(join(subject, be + (negative ? "n't" : ""), rest), surprise: negative && spec.mode == .question)
        }

        let question = spec.mode == .question && !negative
        let surprise = spec.mode == .question && negative

        switch spec.aspect {
        case .progressive:
            let be = tense == .past ? person.bePast : person.be
            if question { return sentence(join(be, subject, ing, trailing), question: true) }
            return sentence(join(subject, be, ing, trailing))
        case .done:
            if question {
                if questionForm == .didYou { return sentence(join("did", subject, base, trailing), question: true) }
                return sentence(join(person.haveAux, subject, participle, trailing, "yet"), question: true)
            }
            if negative {
                if spec.negationStyle == .notYet {
                    return sentence(join(subject, person.haveAux + "n't", participle, trailing, "yet"), surprise: surprise)
                }
                return sentence(join(subject, "didn't", base, trailing), surprise: surprise)
            }
            if tense == .past { return sentence(join(subject, past, trailing)) }
            return sentence(join(subject, person.haveAux, participle, trailing))
        case .experienced:
            if question {
                if questionForm == .didYou && tense == .past { return sentence(join("did", subject, base, trailing), question: true) }
                return sentence(join(person.haveAux, subject, "ever", experiencedParticiple, trailing), question: true)
            }
            if negative {
                if spec.negationStyle == .notYet {
                    return sentence(join(subject, person.haveAux + "n't", experiencedParticiple, trailing, "yet"), surprise: surprise)
                }
                return sentence(join(subject, person.haveAux, "never", experiencedParticiple, trailing), surprise: surprise)
            }
            if tense == .past { return sentence(join(subject, past, trailing)) }
            return sentence(join(subject, person.haveAux, experiencedParticiple, trailing, "before"))
        case .none:
            if predicate.copula == "jau" {
                switch (tense, question, negative) {
                case (.past, true, _): return sentence(join("did", subject, "have", trailing), question: true)
                case (.past, false, true): return sentence(join(subject, "didn't have", trailing), surprise: surprise)
                case (.past, false, false): return sentence(join(subject, "had", trailing))
                case (.future, true, _): return sentence(join("will", subject, "have", trailing), question: true)
                case (.future, false, _): return sentence(join(subject, negative ? "won't have" : "will have", trailing), surprise: surprise)
                case (_, true, _): return sentence(join(person.doAux, subject, "have", trailing), question: true)
                case (_, false, true): return sentence(join(subject, person.doAux + "n't", "have", trailing), surprise: surprise)
                default: return sentence(join(subject, person.haveAux, trailing))
                }
            }
            switch tense {
            case .past:
                if question { return sentence(join("did", subject, base, trailing), question: true) }
                if negative { return sentence(join(subject, "didn't", base, trailing), surprise: surprise) }
                return sentence(join(subject, past, trailing))
            case .future:
                if question { return sentence(join("will", subject, base, trailing), question: true) }
                return sentence(join(subject, negative ? "won't" : "will", base, trailing), surprise: surprise)
            case .now:
                if question { return sentence(join(person.be, subject, ing, trailing), question: true) }
                return sentence(join(subject, person.be + (negative ? " not" : ""), ing, trailing), surprise: surprise)
            case .neutral, .habit:
                if question { return sentence(join(person.doAux, subject, base, trailing), question: true) }
                if negative { return sentence(join(subject, person.doAux + "n't", base, trailing), surprise: surprise) }
                return sentence(join(subject, person.isThirdSingular ? third : base, trailing))
            }
        }
    }
}
