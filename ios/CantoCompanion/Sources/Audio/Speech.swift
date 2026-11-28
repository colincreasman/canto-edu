import AVFoundation
import Observation

enum AudioSessionMode {
    case playback, record

    func activate() {
        #if os(iOS)
        let session = AVAudioSession.sharedInstance()
        switch self {
        case .playback:
            try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        case .record:
            try? session.setCategory(.playAndRecord, mode: .measurement, options: [.defaultToSpeaker, .allowBluetoothHFP])
        }
        try? session.setActive(true)
        #endif
    }
}

/// Hong Kong Cantonese text-to-speech (the same "Sinji"-style voices the book's audio uses).
@Observable
final class Speaker: NSObject, AVSpeechSynthesizerDelegate {
    private(set) var speakingID: String?
    @ObservationIgnored weak var settings: Settings?
    @ObservationIgnored private let synthesizer = AVSpeechSynthesizer()

    override init() {
        super.init()
        synthesizer.delegate = self
    }

    /// Recent systems label the Hong Kong voices "yue-HK"; older ones used "zh-HK".
    static var cantoneseVoices: [AVSpeechSynthesisVoice] {
        AVSpeechSynthesisVoice.speechVoices()
            .filter { $0.language == "zh-HK" || $0.language.hasPrefix("yue") || $0.identifier.contains("zh-HK") }
            .sorted { $0.quality.rawValue > $1.quality.rawValue }
    }

    var hasCantoneseVoice: Bool { !Self.cantoneseVoices.isEmpty }

    private var voice: AVSpeechSynthesisVoice? {
        if let id = settings?.voiceIdentifier, !id.isEmpty, let chosen = AVSpeechSynthesisVoice(identifier: id) { return chosen }
        return Self.cantoneseVoices.first ?? AVSpeechSynthesisVoice(language: "yue-HK") ?? AVSpeechSynthesisVoice(language: "zh-HK")
    }

    /// Speaks Chinese characters; `id` lets a row show that it is the one playing.
    func speak(_ chinese: String, id: String? = nil, slow: Bool = false) {
        if synthesizer.isSpeaking { synthesizer.stopSpeaking(at: .immediate) }
        AudioSessionMode.playback.activate()
        let utterance = AVSpeechUtterance(string: chinese)
        utterance.voice = voice
        utterance.rate = Float(slow ? (settings?.slowRate ?? 0.28) : (settings?.speechRate ?? 0.45))
        utterance.postUtteranceDelay = 0.05
        speakingID = id ?? chinese
        synthesizer.speak(utterance)
    }

    func stop() {
        synthesizer.stopSpeaking(at: .immediate)
        speakingID = nil
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        DispatchQueue.main.async { self.speakingID = nil }
    }

    func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        DispatchQueue.main.async { self.speakingID = nil }
    }
}

/// Record yourself, then play it back next to the model voice.
@Observable
final class Recorder: NSObject, AVAudioPlayerDelegate {
    private(set) var isRecording = false
    private(set) var isPlaying = false
    private(set) var lastRecording: URL?
    var permissionDenied = false
    @ObservationIgnored private var recorder: AVAudioRecorder?
    @ObservationIgnored private var player: AVAudioPlayer?

    func requestPermission(_ done: @escaping (Bool) -> Void) {
        #if os(iOS)
        AVAudioApplication.requestRecordPermission { granted in
            DispatchQueue.main.async {
                self.permissionDenied = !granted
                done(granted)
            }
        }
        #else
        done(true)
        #endif
    }

    func start(to url: URL = FileManager.default.temporaryDirectory.appendingPathComponent("attempt.m4a")) {
        requestPermission { granted in
            guard granted else { return }
            AudioSessionMode.record.activate()
            let settings: [String: Any] = [
                AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 44_100, AVNumberOfChannelsKey: 1,
                AVEncoderAudioQualityKey: AVAudioQuality.high.rawValue,
            ]
            self.recorder = try? AVAudioRecorder(url: url, settings: settings)
            self.isRecording = self.recorder?.record() ?? false
        }
    }

    func stop() {
        recorder?.stop()
        lastRecording = recorder?.url
        recorder = nil
        isRecording = false
    }

    func play(_ url: URL? = nil) {
        guard let url = url ?? lastRecording else { return }
        AudioSessionMode.playback.activate()
        player = try? AVAudioPlayer(contentsOf: url)
        player?.delegate = self
        isPlaying = player?.play() ?? false
    }

    func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        DispatchQueue.main.async { self.isPlaying = false }
    }
}
