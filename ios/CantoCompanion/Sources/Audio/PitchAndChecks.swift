import AVFoundation
import CantoKit
import Observation
import Speech

/// Live pitch from the microphone: the "tuner for tones" behind the pitch mirror.
@Observable
final class PitchTracker {
    private(set) var samples: [PitchSample] = []
    private(set) var isRunning = false
    private(set) var level: Float = 0
    var errorMessage: String?

    @ObservationIgnored private let engine = AVAudioEngine()
    @ObservationIgnored private let queue = DispatchQueue(label: "pitch-tracker")
    @ObservationIgnored private var pending: [Float] = []
    @ObservationIgnored private var consumed = 0
    @ObservationIgnored private var detector: PitchDetector?
    @ObservationIgnored private var sampleRate: Double = 44_100
    private let frameSize = 2048
    private let hop = 512

    func start() {
        Recorder().requestPermission { granted in
            guard granted else {
                self.errorMessage = "Microphone access is off. Turn it on in Settings › Privacy & Security › Microphone."
                return
            }
            self.begin()
        }
    }

    private func begin() {
        AudioSessionMode.record.activate()
        let input = engine.inputNode
        let format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0 else {
            errorMessage = "No microphone input is available."
            return
        }
        sampleRate = format.sampleRate
        detector = PitchDetector(sampleRate: format.sampleRate)
        samples = []
        queue.sync {
            pending = []
            consumed = 0
        }
        input.removeTap(onBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
            guard let self, let channel = buffer.floatChannelData?[0] else { return }
            let chunk = Array(UnsafeBufferPointer(start: channel, count: Int(buffer.frameLength)))
            self.queue.async { self.process(chunk) }
        }
        do {
            try engine.start()
            isRunning = true
            errorMessage = nil
        } catch {
            errorMessage = "Couldn't start the microphone: \(error.localizedDescription)"
        }
    }

    private func process(_ chunk: [Float]) {
        pending += chunk
        var fresh: [PitchSample] = []
        var peak: Float = 0
        while pending.count >= frameSize, let detector {
            let frame = Array(pending.prefix(frameSize))
            let time = Double(consumed + frameSize / 2) / sampleRate
            fresh.append(PitchSample(time: time, hz: detector.detect(frame)))
            peak = max(peak, frame.map(abs).max() ?? 0)
            pending.removeFirst(hop)
            consumed += hop
        }
        guard !fresh.isEmpty else { return }
        DispatchQueue.main.async {
            self.samples += fresh
            self.level = peak
        }
    }

    func stop() {
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
        isRunning = false
    }

    /// Median pitch of what was just recorded, for calibrating your "do".
    var medianHz: Double? {
        let voiced = samples.compactMap(\.hz).sorted()
        return voiced.isEmpty ? nil : voiced[voiced.count / 2]
    }
}

/// Hums tone melodies through a small audio engine.
final class TonePlayer {
    private let engine = AVAudioEngine()
    private let node = AVAudioPlayerNode()
    private let sampleRate = 44_100.0

    init() {
        engine.attach(node)
        let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 1)!
        engine.connect(node, to: engine.mainMixerNode, format: format)
    }

    func play(_ notes: [MelodyNote], doHz: Double, tempo: Double = 1) {
        play(ToneSynth.render(notes, doHz: doHz, sampleRate: sampleRate, tempo: tempo))
    }

    func play(_ samples: [Float]) {
        guard !samples.isEmpty,
              let format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 1),
              let buffer = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(samples.count)),
              let channel = buffer.floatChannelData?[0] else { return }
        buffer.frameLength = AVAudioFrameCount(samples.count)
        samples.withUnsafeBufferPointer { source in
            channel.update(from: source.baseAddress!, count: samples.count)
        }
        AudioSessionMode.playback.activate()
        if !engine.isRunning { try? engine.start() }
        node.stop()
        node.scheduleBuffer(buffer, completionHandler: nil)
        node.play()
    }
}

/// "Would Siri understand you?": runs Hong Kong Cantonese speech recognition on a recording.
enum SpeechCheck {
    enum Outcome {
        case heard(String, score: Double)
        case unavailable(String)
    }

    static func check(_ url: URL, expected chinese: String, completion: @escaping (Outcome) -> Void) {
        SFSpeechRecognizer.requestAuthorization { status in
            guard status == .authorized else {
                DispatchQueue.main.async { completion(.unavailable("Speech recognition is turned off for this app in Settings.")) }
                return
            }
            let recognizer = ["zh-HK", "yue-CN"].lazy
                .compactMap { SFSpeechRecognizer(locale: Locale(identifier: $0)) }
                .first { $0.isAvailable }
            guard let recognizer else {
                DispatchQueue.main.async { completion(.unavailable("Cantonese (Hong Kong) recognition isn't available right now.")) }
                return
            }
            let request = SFSpeechURLRecognitionRequest(url: url)
            request.shouldReportPartialResults = false
            if recognizer.supportsOnDeviceRecognition { request.requiresOnDeviceRecognition = true }
            recognizer.recognitionTask(with: request) { result, error in
                if let result, result.isFinal {
                    let heard = result.bestTranscription.formattedString
                    DispatchQueue.main.async { completion(.heard(heard, score: overlap(heard, chinese))) }
                } else if let error {
                    DispatchQueue.main.async { completion(.unavailable(error.localizedDescription)) }
                }
            }
        }
    }

    /// Share of the expected characters that were recognised, in order (longest common subsequence).
    static func overlap(_ heard: String, _ expected: String) -> Double {
        let a = Array(heard.filter { $0.unicodeScalars.allSatisfy { (0x3400...0x9FFF).contains($0.value) } })
        let b = Array(expected.filter { $0.unicodeScalars.allSatisfy { (0x3400...0x9FFF).contains($0.value) } })
        guard !b.isEmpty else { return 0 }
        guard !a.isEmpty else { return 0 }
        var table = Array(repeating: Array(repeating: 0, count: b.count + 1), count: a.count + 1)
        for i in 1...a.count {
            for j in 1...b.count {
                table[i][j] = a[i - 1] == b[j - 1] ? table[i - 1][j - 1] + 1 : max(table[i - 1][j], table[i][j - 1])
            }
        }
        return Double(table[a.count][b.count]) / Double(b.count)
    }
}
