import Foundation
import Testing
@testable import CantoKit

@Suite struct JyutpingTests {
    @Test func parsesInitialFinalTone() throws {
        let ngo = try #require(Syllable.parse("ngo5"))
        #expect(ngo.initial == "ng" && ngo.final == "o" && ngo.tone == 5)
        let gwong = try #require(Syllable.parse("gwong2"))
        #expect(gwong.initial == "gw" && gwong.final == "ong")
        let m = try #require(Syllable.parse("m4"))
        #expect(m.isSyllabicNasal && !m.isChecked)
        #expect(Syllable.parse("ng5")?.isSyllabicNasal == true)
        #expect(Syllable.parse("sik6")?.isChecked == true)
        #expect(Syllable.parse("xyz1") == nil)
        #expect(Syllable.parse("si7") == nil)
    }

    @Test func tokenisesSentences() {
        #expect(Jyutping.tones(in: "sik6 zo2 faan6 mei6 aa3?") == [6, 2, 6, 6, 3])
        #expect(Jyutping.stripTones("do1 ze6.") == "do ze")
        #expect(Jyutping.isValid("hou2 hou2 sik6"))
        #expect(!Jyutping.isValid("hou2 busy"))
        #expect(Jyutping.looksLikeJyutping("sik faan"))
        #expect(!Jyutping.looksLikeJyutping("dor jeh"))
    }
}

@Suite struct LooseSpellingTests {
    @Test(arguments: [
        ("dor jeh", "do1 ze6"), ("do che", "do1 ze6"), ("m goi", "m4 goi1"), ("lei ho", "nei5 hou2"),
        ("siik faan", "sik6 faan6"), ("sik fan", "sik6 faan6"), ("ngoh", "ngo5"), ("yum cha", "jam2 caa4"),
        ("kwong tung wa", "gwong2 dung1 waa2"), ("sik6 faan6", "sik6 faan6"), ("faan", "sik6 zo2 faan6 mei6"),
    ])
    func matchesInformalSpellings(query: String, jyutping: String) {
        #expect(LooseSpelling.distance(query: query, jyutping: jyutping) != nil, "\(query) should match \(jyutping)")
    }

    @Test func toleratesADroppedSyllable() throws {
        let eatenYet = try #require(LooseSpelling.distance(query: "sik fan mei", jyutping: "sik6 zo2 faan6 mei6 aa3?"))
        let other = try #require(LooseSpelling.distance(query: "sik fan mei", jyutping: "keoi5 sik6 faan6 me1?"))
        #expect(eatenYet < other)
    }

    @Test func rejectsUnrelatedWords() {
        #expect(LooseSpelling.distance(query: "hello world", jyutping: "do1 ze6") == nil)
        #expect(LooseSpelling.distance(query: "baak", jyutping: "do1 ze6") == nil)
    }

    @Test func exactToneMatchBeatsWrongTone() throws {
        let right = try #require(LooseSpelling.distance(query: "maai5", jyutping: "maai5"))
        let wrong = try #require(LooseSpelling.distance(query: "maai5", jyutping: "maai6"))
        #expect(right < wrong)
    }
}

@Suite struct ToneTests {
    @Test func solfegeFollowsTheBook() {
        #expect(Tones.solfegeLine(for: "do1 ze6") == "sol · re")
        #expect(Tones.info(2).startSemitone == 2 && Tones.info(2).endSemitone == 7)
        #expect(Tones.info(4).endSemitone == 0)
        #expect(Tones.info(3).startSemitone - Tones.info(6).startSemitone == 2, "3 vs 6 is a whole step")
    }

    @Test func checkedSyllablesAreStaccato() {
        let notes = Tones.melody(for: "sik6 faan6")
        #expect(notes[0].duration < notes[1].duration)
    }
}

@Suite struct NumberTests {
    @Test(arguments: [
        (0, "零"), (2, "二"), (10, "十"), (12, "十二"), (15, "十五"), (20, "二十"), (105, "一百零五"),
        (110, "一百一十"), (150, "一百五十"), (200, "兩百"), (1_005, "一千零五"), (1_050, "一千零五十"),
        (1_200, "一千二百"), (2_000, "兩千"), (4_305, "四千三百零五"), (10_005, "一萬零五"),
        (20_200, "兩萬零兩百"), (22_000, "兩萬二千"), (100_000, "十萬"), (120_000, "十二萬"),
        (1_000_000, "一百萬"), (1_005_000, "一百萬零五千"), (2_000_000, "兩百萬"), (100_010_000, "一億零一萬"),
    ])
    func cardinalForms(value: Int, expected: String) {
        #expect(CantoneseNumbers.number(value).chinese == expected)
    }

    @Test func jyutpingMatchesCharacters() {
        #expect(CantoneseNumbers.number(105).jyutping == "jat1 baak3 ling4 ng5")
        #expect(CantoneseNumbers.number(20_200).jyutping == "loeng5 maan6 ling4 loeng5 baak3")
        #expect(CantoneseNumbers.count(2).chinese == "兩")
        #expect(CantoneseNumbers.count(12).chinese == "十二")
    }

    @Test(arguments: [
        (25, "廿五"), (32, "卅二"), (41, "四呀一"), (110, "百一"), (150, "百五"), (250, "兩百五"),
        (1_500, "千五"), (12_000, "萬二"), (22_000, "兩萬二"),
    ])
    func casualForms(value: Int, expected: String) {
        #expect(CantoneseNumbers.casual(value)?.chinese == expected)
    }

    @Test func noCasualFormWhenItWouldBeAmbiguous() {
        #expect(CantoneseNumbers.casual(105) == nil)
        #expect(CantoneseNumbers.casual(20_200) == nil)
        #expect(CantoneseNumbers.casual(40) == nil)
    }

    @Test func clockTimes() {
        #expect(CantoneseNumbers.time(hour: 15, minute: 15).map(\.chinese) == ["三點三", "三點三個字", "三點一個骨"])
        #expect(CantoneseNumbers.time(hour: 3, minute: 20).first?.chinese == "三點四")
        #expect(CantoneseNumbers.time(hour: 14, minute: 0).first?.chinese == "兩點")
        #expect(CantoneseNumbers.time(hour: 2, minute: 30).first?.chinese == "兩點半")
        #expect(CantoneseNumbers.time(hour: 9, minute: 7).first?.chinese == "九點零七分")
        #expect(CantoneseNumbers.time(hour: 19, minute: 10, withPeriod: true).first?.chinese == "夜晚七點二")
    }

    @Test func prices() {
        #expect(CantoneseNumbers.price(cents: 350)?.first?.chinese == "三蚊半")
        #expect(CantoneseNumbers.price(cents: 360)?.first?.chinese == "三個六")
        #expect(CantoneseNumbers.price(cents: 200)?.first?.chinese == "兩蚊")
        #expect(CantoneseNumbers.price(cents: 15_000)?.map(\.chinese) == ["一百五十蚊", "百五蚊"])
        #expect(CantoneseNumbers.price(cents: 50)?.first?.chinese == "五毫")
        #expect(CantoneseNumbers.price(cents: 399) == nil)
    }

    @Test func digitsAndYears() {
        #expect(CantoneseNumbers.digitString("2026").chinese == "二零二六")
        #expect(CantoneseNumbers.year(2026).jyutping == "ji6 ling4 ji6 luk6 nin4")
        #expect(CantoneseNumbers.ordinal(2).chinese == "第二")
    }
}

enum Lex {
    static let ngo = LexItem(chinese: "我", jyutping: "ngo5", slot: .subject, english: "I", info: ["person": "1s"])
    static let nei = LexItem(chinese: "你", jyutping: "nei5", slot: .subject, english: "you", info: ["person": "2s"])
    static let keoi = LexItem(chinese: "佢", jyutping: "keoi5", slot: .subject, english: "she", info: ["person": "3s"])
    static let ngoDei = LexItem(chinese: "我哋", jyutping: "ngo5 dei6", slot: .subject, english: "we", info: ["person": "1p"])
    static let mum = LexItem(chinese: "外母", jyutping: "ngoi6 mou2", slot: .subject, english: "my mother-in-law", info: ["person": "3s"])
    static let tomorrow = LexItem(chinese: "聽日", jyutping: "ting1 jat6", slot: .time, english: "tomorrow", info: ["tense": "future"])
    static let yesterday = LexItem(chinese: "尋日", jyutping: "cam4 jat6", slot: .time, english: "yesterday", info: ["tense": "past"])
    static let now = LexItem(chinese: "而家", jyutping: "ji4 gaa1", slot: .time, english: "now", info: ["tense": "now"])
    static let home = LexItem(chinese: "屋企", jyutping: "uk1 kei2", slot: .place, english: "home", info: ["at": "at home", "to": "home"])
    static let market = LexItem(chinese: "超市", jyutping: "ciu1 si5", slot: .place, english: "the supermarket",
                                info: ["at": "at the supermarket", "to": "to the supermarket"])
    static let park = LexItem(chinese: "公園", jyutping: "gung1 jyun2", slot: .place, english: "the park",
                              info: ["at": "at the park", "to": "to the park"])
    static let sikFaan = LexItem(chinese: "食飯", jyutping: "sik6 faan6", slot: .verb, english: "eat",
                                 info: ["forms": "eat,eats,ate,eaten,eating", "vo": "", "split": "1"])
    static let zyuFaan = LexItem(chinese: "煮飯", jyutping: "zyu2 faan6", slot: .verb, english: "cook",
                                 info: ["forms": "cook,cooks,cooked,cooked,cooking", "vo": "", "split": "1"])
    static let jamCaa = LexItem(chinese: "飲茶", jyutping: "jam2 caa4", slot: .verb, english: "have dim sum",
                                info: ["forms": "have,has,had,had,having", "vo": "dim sum", "split": "1"])
    static let faanGung = LexItem(chinese: "返工", jyutping: "faan1 gung1", slot: .verb, english: "go to work",
                                  info: ["forms": "go,goes,went,gone,going", "vo": "to work", "split": "1"])
    static let heoi = LexItem(chinese: "去", jyutping: "heoi3", slot: .verb, english: "go",
                              info: ["forms": "go,goes,went,gone,going", "motion": "1", "been": "been"])
    static let jam = LexItem(chinese: "飲", jyutping: "jam2", slot: .verb, english: "drink",
                             info: ["forms": "drink,drinks,drank,drunk,drinking", "obj": "drink,soup"])
    static let zungJi = LexItem(chinese: "鍾意", jyutping: "zung1 ji3", slot: .verb, english: "like",
                                info: ["forms": "like,likes,liked,liked,liking", "obj": "food,drink", "stative": "1"])
    static let jau = LexItem(chinese: "有", jyutping: "jau5", slot: .verb, english: "have",
                             info: ["forms": "have,has,had,had,having", "obj": "food,soup,drink", "copula": "jau"])
    static let hai = LexItem(chinese: "係", jyutping: "hai6", slot: .verb, english: "be", info: ["obj": "role", "copula": "hai"])
    static let mong = LexItem(chinese: "忙", jyutping: "mong4", slot: .adjective, english: "busy")
    static let dakHaan = LexItem(chinese: "得閒", jyutping: "dak1 haan4", slot: .adjective, english: "free")
    static let fish = LexItem(chinese: "魚", jyutping: "jyu2", slot: .object, english: "fish", info: ["class": "food"])
    static let tea = LexItem(chinese: "茶", jyutping: "caa4", slot: .object, english: "tea", info: ["class": "drink"])
    static let rice = LexItem(chinese: "飯", jyutping: "faan6", slot: .object, english: "rice", info: ["class": "food"])
    static let soup = LexItem(chinese: "湯", jyutping: "tong1", slot: .object, english: "soup", info: ["class": "soup"])
    static let engineer = LexItem(chinese: "工程師", jyutping: "gung1 cing4 si1", slot: .object, english: "an engineer", info: ["class": "role"])
}

@Suite struct SentenceBuilderTests {
    func build(_ spec: SentenceSpec) -> BuiltSentence { SentenceBuilder.build(spec) }

    @Test func chapterSixWorkedBuilds() {
        let one = build(SentenceSpec(subject: Lex.ngo, time: Lex.tomorrow, place: Lex.home, predicate: Lex.sikFaan))
        #expect(one.chinese == "我聽日喺屋企食飯。")
        #expect(one.jyutping == "ngo5 ting1 jat6 hai2 uk1 kei2 sik6 faan6.")
        #expect(one.english == "I will eat at home tomorrow.")

        let three = build(SentenceSpec(subject: Lex.mum, time: Lex.yesterday, place: Lex.home, predicate: Lex.zyuFaan, aspect: .done))
        #expect(three.chinese == "外母尋日喺屋企煮咗飯。")
        #expect(three.english == "My mother-in-law cooked at home yesterday.")

        let busy = build(SentenceSpec(subject: Lex.keoi, predicate: Lex.mong))
        #expect(busy.chinese == "佢好忙。")
        #expect(busy.english == "She is busy.")
    }

    @Test func aspectSlipsInsideVerbObjectPairs() {
        let worked = build(SentenceSpec(subject: Lex.ngoDei, time: Lex.yesterday, predicate: Lex.faanGung, aspect: .done))
        #expect(worked.chinese == "我哋尋日返咗工。")
        #expect(worked.english == "We went to work yesterday.")
        let cooking = build(SentenceSpec(subject: Lex.ngo, time: Lex.now, predicate: Lex.zyuFaan, aspect: .progressive))
        #expect(cooking.chinese == "我而家煮緊飯。")
        #expect(cooking.english == "I am cooking now.")
    }

    @Test func negation() {
        #expect(build(SentenceSpec(subject: Lex.ngo, predicate: Lex.sikFaan, aspect: .done, polarity: .negative)).chinese == "我冇食飯。")
        let notYet = build(SentenceSpec(subject: Lex.ngo, predicate: Lex.sikFaan, aspect: .done, polarity: .negative, negationStyle: .notYet))
        #expect(notYet.chinese == "我未食飯。")
        #expect(notYet.english == "I haven't eaten yet.")
        #expect(build(SentenceSpec(subject: Lex.keoi, predicate: Lex.mong, polarity: .negative)).chinese == "佢唔忙。")
        #expect(build(SentenceSpec(subject: Lex.ngo, predicate: Lex.jau, object: Lex.soup, polarity: .negative)).chinese == "我冇湯。")
        let wasNot = build(SentenceSpec(subject: Lex.keoi, time: Lex.yesterday, predicate: Lex.hai, object: Lex.engineer, polarity: .negative))
        #expect(wasNot.chinese == "佢尋日唔係工程師。", "係 always negates with 唔")
        let pastDidnt = build(SentenceSpec(subject: Lex.ngo, time: Lex.yesterday, predicate: Lex.sikFaan, polarity: .negative))
        #expect(pastDidnt.chinese == "我尋日冇食飯。")
        let never = build(SentenceSpec(subject: Lex.ngo, place: Lex.park, predicate: Lex.heoi, aspect: .experienced, polarity: .negative))
        #expect(never.chinese == "我冇去過公園。")
        #expect(never.english == "I have never been to the park.")
    }

    @Test func questions() {
        let eaten = build(SentenceSpec(subject: Lex.nei, predicate: Lex.sikFaan, aspect: .done, mode: .question))
        #expect(eaten.chinese == "你食咗飯未呀？")
        #expect(eaten.jyutping == "nei5 sik6 zo2 faan6 mei6 aa3?")
        #expect(eaten.english == "Have you eaten yet?")

        let didYou = build(SentenceSpec(subject: Lex.nei, time: Lex.yesterday, predicate: Lex.sikFaan, mode: .question))
        #expect(didYou.chinese == "你尋日有冇食飯呀？")
        #expect(didYou.english == "Did you eat yesterday?")

        let going = build(SentenceSpec(subject: Lex.nei, time: Lex.tomorrow, place: Lex.market, predicate: Lex.heoi, mode: .question))
        #expect(going.chinese == "你聽日去唔去超市呀？")
        #expect(going.english == "Will you go to the supermarket tomorrow?")

        #expect(build(SentenceSpec(subject: Lex.keoi, predicate: Lex.mong, mode: .question)).chinese == "佢忙唔忙呀？")
        #expect(build(SentenceSpec(subject: Lex.nei, predicate: Lex.dakHaan, mode: .question)).chinese == "你得唔得閒呀？")
        #expect(build(SentenceSpec(subject: Lex.nei, predicate: Lex.zungJi, object: Lex.fish, mode: .question)).chinese == "你鍾唔鍾意魚呀？")
        #expect(build(SentenceSpec(subject: Lex.nei, predicate: Lex.jau, object: Lex.soup, mode: .question)).english == "Do you have soup?")
        #expect(build(SentenceSpec(subject: Lex.nei, predicate: Lex.hai, object: Lex.engineer, mode: .question)).chinese == "你係唔係工程師呀？")

        let busyCooking = build(SentenceSpec(subject: Lex.nei, predicate: Lex.zyuFaan, aspect: .progressive, mode: .question))
        #expect(busyCooking.chinese == "你係咪煮緊飯呀？")
        #expect(busyCooking.english == "Are you cooking?")

        let surprised = build(SentenceSpec(subject: Lex.nei, predicate: Lex.sikFaan, polarity: .negative, mode: .question))
        #expect(surprised.chinese == "你唔食飯咩？")
        #expect(surprised.english == "You don't eat?!")
    }

    @Test func suggestions() {
        let dimSum = build(SentenceSpec(subject: Lex.ngoDei, time: Lex.tomorrow, predicate: Lex.jamCaa, mode: .suggestion))
        #expect(dimSum.chinese == "我哋聽日飲茶啦。")
        #expect(dimSum.english == "Let's have dim sum tomorrow.")
        #expect(build(SentenceSpec(subject: Lex.ngoDei, predicate: Lex.heoi, polarity: .negative, mode: .suggestion)).chinese == "我哋唔好去啦。")
        let switched = build(SentenceSpec(subject: Lex.keoi, predicate: Lex.sikFaan, mode: .suggestion))
        #expect(switched.chinese == "我哋食飯啦。")
    }

    @Test func particles() {
        let full = build(SentenceSpec(subject: Lex.ngo, predicate: Lex.sikFaan, aspect: .done, particle: .laa3))
        #expect(full.chinese == "我食咗飯喇。")
    }

    @Test func typeCheckCatchesMistakes() {
        #expect(!build(SentenceSpec(subject: Lex.ngo, time: Lex.tomorrow, predicate: Lex.sikFaan, aspect: .done)).isValid)
        #expect(!build(SentenceSpec(subject: Lex.keoi, predicate: Lex.mong, aspect: .done)).isValid)
        #expect(!build(SentenceSpec(subject: Lex.ngo, predicate: Lex.zyuFaan, aspect: .progressive, polarity: .negative)).isValid)
        #expect(!build(SentenceSpec(subject: Lex.ngo, predicate: Lex.jam, object: Lex.rice)).isValid)
        #expect(!build(SentenceSpec(subject: Lex.ngoDei, time: Lex.yesterday, predicate: Lex.sikFaan, mode: .suggestion)).isValid)
        #expect(build(SentenceSpec(subject: Lex.ngo, predicate: Lex.jam, object: Lex.tea)).chinese == "我飲茶。")
        #expect(!build(SentenceSpec()).isValid)
    }
}

@Suite struct SchedulerTests {
    let start = Date(timeIntervalSince1970: 1_800_000_000)

    @Test func goodAnswersSpreadOut() {
        var state = CardState(due: start)
        state = Scheduler.review(state, grade: .good, now: start)
        #expect(state.interval == 1)
        state = Scheduler.review(state, grade: .good, now: state.due)
        #expect(state.interval == 3)
        state = Scheduler.review(state, grade: .good, now: state.due)
        #expect(abs(state.interval - 7.5) < 0.001)
    }

    @Test func lapsesComeBackSoonAndLowerEase() {
        var state = CardState(due: start)
        state = Scheduler.review(state, grade: .good, now: start)
        state = Scheduler.review(state, grade: .again, now: start)
        #expect(state.lapses == 1 && state.reps == 0)
        #expect(state.due == start.addingTimeInterval(Scheduler.relearnDelay))
        #expect(state.ease < 2.5)
    }

    @Test func queuePutsDueCardsBeforeNewOnes() {
        let states = ["b": CardState(due: start.addingTimeInterval(-60)), "c": CardState(due: start.addingTimeInterval(86_400))]
        let queue = Scheduler.queue(ids: ["a", "b", "c", "d", "e"], states: states, newLimit: 2, now: start)
        #expect(queue == ["b", "a", "d"])
    }

    @Test func streakCountsConsecutiveDays() {
        var progress = ProgressData()
        let day: TimeInterval = 86_400
        progress.reviews = [0, 1, 2].map { ReviewEvent(cardID: "x", grade: .good, date: start.addingTimeInterval(-Double($0) * day)) }
        #expect(progress.streak(now: start) == 3)
        #expect(progress.streak(now: start.addingTimeInterval(3 * day)) == 0)
    }
}

@Suite struct PitchTests {
    @Test func detectsASteadyTone() throws {
        let samples = ToneSynth.render(tone: 1, doHz: 150, sampleRate: 44_100)
        let middle = Array(samples[(samples.count / 2 - 1024)..<(samples.count / 2 + 1024)])
        let hz = try #require(PitchDetector(sampleRate: 44_100).detect(middle))
        let expected = 150 * pow(2, 7.0 / 12)
        #expect(abs(hz - expected) / expected < 0.02)
    }

    @Test func silenceHasNoPitch() {
        #expect(PitchDetector(sampleRate: 44_100).detect([Float](repeating: 0, count: 2048)) == nil)
    }

    @Test(arguments: 1...6)
    func hummedTonesAreRecognised(tone: Int) throws {
        let syllable = Syllable(initial: "s", final: "i", tone: tone)
        var note = ToneSynth.render([MelodyNote(syllable: syllable)], doHz: 120, sampleRate: 44_100, tempo: 0.5)
        note += [Float](repeating: 0, count: 4_096)
        let track = PitchDetector(sampleRate: 44_100).track(note, frameSize: 2048, hop: 256)
        let summary = try #require(ToneMatcher.summarize(track, doHz: 120))
        #expect(ToneMatcher.rank(summary).first?.tone == tone)
    }
}

@Suite struct ContentTests {
    static let json = """
    {"version":1,"generatedAt":"now","sounds":[],"builder":[],
     "tones":{"ladders":[],"checked":null,"pairs":[],"melodies":[]},
     "decks":[{"id":"table","title":"Survive the Table","summary":"s","icon":"fork.knife","chapters":[1],"intro":"",
       "sections":[{"title":"Five clean lines","kind":"ex","phrases":[
         {"id":"p1","chinese":"多謝。","jyutping":"do1 ze6.","english":"Thank you."},
         {"id":"p2","chinese":"唔該。","jyutping":"m4 goi1.","english":"Thanks / please / excuse me."},
         {"id":"p3","chinese":"我食飽喇。","jyutping":"ngo5 sik6 baau2 laa3.","english":"I'm full."}]}]}]}
    """

    @Test func searchFindsInformalSpellingsEnglishAndCharacters() throws {
        let core = try JSONDecoder().decode(CoreContent.self, from: Data(Self.json.utf8))
        let library = ContentLibrary(core: core)
        #expect(library.search("dor jeh").first?.phrase.id == "p1")
        #expect(library.search("thank").first?.phrase.id == "p1")
        #expect(library.search("多謝").first?.phrase.id == "p1")
        #expect(library.search("sik baau").first?.phrase.id == "p3")
        #expect(library.search("m goi").first?.phrase.id == "p2")
        #expect(library.search("zzzz").isEmpty)
    }
}

/// Contract tests against the JSON the exporter actually produced (skipped on a fresh clone).
@Suite struct ExportedContentTests {
    static let contentDirectory = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().appendingPathComponent("CantoCompanion/Resources/Content")
    static var coreExists: Bool { FileManager.default.fileExists(atPath: contentDirectory.appendingPathComponent("core.json").path) }

    static func decode<T: Decodable>(_ name: String, as type: T.Type) throws -> T? {
        let url = contentDirectory.appendingPathComponent(name)
        guard FileManager.default.fileExists(atPath: url.path) else { return nil }
        return try JSONDecoder().decode(type, from: Data(contentsOf: url))
    }

    @Test(.enabled(if: coreExists)) func everyExportedFileDecodes() throws {
        let core = try #require(try Self.decode("core.json", as: CoreContent.self))
        #expect(!core.decks.isEmpty && !core.sounds.isEmpty && core.tones.ladders.count >= 5)
        _ = try Self.decode("book.json", as: BookContent.self)
        _ = try Self.decode("cantodict-personal.json", as: CantoDictPack.self)
        for phrase in core.decks.flatMap(\.phrases) {
            #expect(!Jyutping.syllables(in: phrase.jyutping).isEmpty, "\(phrase.chinese)")
        }
    }

    @Test(.enabled(if: coreExists)) func builderNeverProducesMalformedSentences() throws {
        let core = try #require(try Self.decode("core.json", as: CoreContent.self))
        let words = Dictionary(grouping: core.builder, by: \.slot)
        let subjects: [LexItem?] = [nil] + (words[.subject] ?? []).prefix(4).map { $0 }
        let times: [LexItem?] = [nil] + (words[.time] ?? []).filter { ["past", "future", "now"].contains($0.info["tense"] ?? "") }.prefix(3).map { $0 }
        let places: [LexItem?] = [nil] + (words[.place] ?? []).prefix(2).map { $0 }
        let predicates = (words[.verb] ?? []) + (words[.adjective] ?? [])
        var built = 0, valid = 0
        for predicate in predicates {
            let objects: [LexItem?] = [nil] + (words[.object] ?? []).filter { !predicate.classes.isDisjoint(with: $0.classes) }.prefix(2).map { $0 }
            for subject in subjects { for time in times { for place in places { for object in objects {
                for aspect in Aspect.allCases { for polarity in Polarity.allCases { for mode in SentenceMode.allCases {
                    let sentence = SentenceBuilder.build(SentenceSpec(subject: subject, time: time, place: place, predicate: predicate,
                                                                      object: object, aspect: aspect, polarity: polarity, mode: mode))
                    built += 1
                    guard sentence.isValid else { continue }
                    valid += 1
                    let han = sentence.chinese.unicodeScalars.filter { (0x3400...0x9FFF).contains($0.value) }.count
                    let syllables = Jyutping.syllables(in: sentence.jyutping)
                    #expect(syllables.count == han, "\(sentence.chinese) | \(sentence.jyutping)")
                    #expect(Jyutping.isValid(sentence.jyutping), "\(sentence.jyutping)")
                    #expect(!sentence.english.isEmpty && !sentence.english.contains("  "), "\(sentence.chinese) -> \(sentence.english)")
                }}}
            }}}}
        }
        #expect(valid > 1_000, "built \(built), valid \(valid)")
    }
}

@Suite struct SentenceBuilderSemanticsTests {
    static let food = LexItem(chinese: "啲餸", jyutping: "di1 sung3", slot: .subject, english: "the food", info: ["person": "3s", "thing": "1"])
    static let tasty = LexItem(chinese: "好食", jyutping: "hou2 sik6", slot: .adjective, english: "tasty")
    static let lastWeek = LexItem(chinese: "上個禮拜", jyutping: "soeng6 go3 lai5 baai3", slot: .time, english: "last week", info: ["tense": "past"])

    @Test func thingsCanBeDescribedButCannotAct() {
        let tasty = SentenceBuilder.build(SentenceSpec(subject: Self.food, predicate: Self.tasty))
        #expect(tasty.chinese == "啲餸好好食。")
        #expect(tasty.english == "The food is tasty.")
        #expect(!SentenceBuilder.build(SentenceSpec(subject: Self.food, predicate: Lex.faanGung)).isValid)
    }

    @Test func suggestionsNeedActions() {
        #expect(!SentenceBuilder.build(SentenceSpec(subject: Lex.ngoDei, predicate: Lex.zungJi, object: Lex.tea, mode: .suggestion)).isValid)
    }

    @Test func progressiveInThePastReadsAsWas() {
        let washing = SentenceBuilder.build(SentenceSpec(subject: Lex.mum, time: Self.lastWeek, predicate: Lex.zyuFaan, aspect: .progressive))
        #expect(washing.english == "My mother-in-law was cooking last week.")
        let implied = SentenceBuilder.build(SentenceSpec(predicate: Lex.sikFaan, aspect: .experienced, polarity: .negative, mode: .question))
        #expect(implied.english.hasPrefix("(You)"))
    }
}
