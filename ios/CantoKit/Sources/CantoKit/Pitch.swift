import Foundation

/// YIN fundamental-frequency estimator (de Cheveigné & Kawahara, 2002), tuned for speech.
public struct PitchDetector: Sendable {
    public var sampleRate: Double
    public var minimumHz: Double = 60
    public var maximumHz: Double = 500
    public var threshold: Float = 0.15
    /// Frames quieter than this RMS are treated as silence.
    public var silenceRMS: Float = 0.01

    public init(sampleRate: Double) { self.sampleRate = sampleRate }

    /// Estimated pitch in Hz, or nil for silence and unvoiced sounds.
    public func detect(_ frame: [Float]) -> Double? {
        let window = frame.count / 2
        let tauMin = max(2, Int(sampleRate / maximumHz))
        let tauMax = min(window - 1, Int(sampleRate / minimumHz))
        guard tauMax > tauMin + 2 else { return nil }

        var energy: Float = 0
        for value in frame { energy += value * value }
        guard (energy / Float(frame.count)).squareRoot() >= silenceRMS else { return nil }

        var difference = [Float](repeating: 0, count: tauMax + 1)
        frame.withUnsafeBufferPointer { x in
            for tau in 1...tauMax {
                var sum: Float = 0
                for j in 0..<window {
                    let delta = x[j] - x[j + tau]
                    sum += delta * delta
                }
                difference[tau] = sum
            }
        }
        var normalised = [Float](repeating: 1, count: tauMax + 1)
        var running: Float = 0
        for tau in 1...tauMax {
            running += difference[tau]
            normalised[tau] = running > 0 ? difference[tau] * Float(tau) / running : 1
        }

        var tau = tauMin
        var found = false
        while tau <= tauMax {
            if normalised[tau] < threshold {
                while tau + 1 <= tauMax && normalised[tau + 1] < normalised[tau] { tau += 1 }
                found = true
                break
            }
            tau += 1
        }
        guard found else { return nil }

        var refined = Double(tau)
        if tau > 1 && tau < tauMax {
            let s0 = Double(normalised[tau - 1]), s1 = Double(normalised[tau]), s2 = Double(normalised[tau + 1])
            let denominator = 2 * (2 * s1 - s2 - s0)
            if abs(denominator) > 1e-9 { refined += (s0 - s2) / denominator }
        }
        return sampleRate / refined
    }

    /// Pitch track over a whole recording, one estimate per hop.
    public func track(_ samples: [Float], frameSize: Int = 2048, hop: Int = 512) -> [PitchSample] {
        guard samples.count >= frameSize else { return [] }
        var out: [PitchSample] = []
        var start = 0
        while start + frameSize <= samples.count {
            let frame = Array(samples[start..<(start + frameSize)])
            out.append(PitchSample(time: Double(start + frameSize / 2) / sampleRate, hz: detect(frame)))
            start += hop
        }
        return out
    }
}

public struct PitchSample: Codable, Hashable, Sendable {
    public var time: Double
    public var hz: Double?

    public init(time: Double, hz: Double?) {
        self.time = time
        self.hz = hz
    }
}

/// Start, middle and end pitch of one syllable in semitones above your "do".
public struct ContourSummary: Hashable, Sendable {
    public var start: Double
    public var middle: Double
    public var end: Double
    public var voicedSeconds: Double

    public var movement: Double { end - start }
}

public enum ToneMatcher {
    public static func semitones(_ hz: Double, above doHz: Double) -> Double {
        12 * log2(hz / doHz)
    }

    /// Summarises the voiced part of a track; nil when there is too little voice to judge.
    public static func summarize(_ track: [PitchSample], doHz: Double) -> ContourSummary? {
        let voiced = track.compactMap { sample in sample.hz.map { (sample.time, semitones($0, above: doHz)) } }
        guard voiced.count >= 5 else { return nil }
        let smoothed = medianFilter(voiced.map(\.1), width: 5)
        let trim = max(1, smoothed.count / 10)
        let core = Array(smoothed.dropFirst(trim).dropLast(trim))
        guard core.count >= 3 else { return nil }
        let quarter = max(1, core.count / 4)
        let duration = (voiced.last!.0 - voiced.first!.0)
        return ContourSummary(
            start: median(Array(core.prefix(quarter))),
            middle: median(Array(core[(core.count / 2 - quarter / 2)..<min(core.count, core.count / 2 - quarter / 2 + quarter)])),
            end: median(Array(core.suffix(quarter))),
            voicedSeconds: duration
        )
    }

    /// Tones ordered from the best to the worst match, with RMS distance in semitones.
    public static func rank(_ summary: ContourSummary) -> [(tone: Int, distance: Double)] {
        Tones.all.map { info in
            let start = info.startSemitone, end = info.endSemitone
            let middle = (start + end) / 2
            let distance = ((pow(summary.start - start, 2) + pow(summary.middle - middle, 2) + pow(summary.end - end, 2)) / 3).squareRoot()
            return (info.number, distance)
        }.sorted { $0.distance < $1.distance }
    }

    /// Plain-English coaching for one attempt at `target`.
    public static func feedback(_ summary: ContourSummary, target: Int) -> String {
        let info = Tones.info(target)
        let heard = rank(summary).first?.tone ?? target
        let wantedMovement = info.endSemitone - info.startSemitone
        var notes: [String] = []
        if heard == target {
            notes.append("That sounded like tone \(target) (\(info.solfege)).")
        } else {
            notes.append("That sounded closer to tone \(heard) (\(Tones.info(heard).solfege)) than tone \(target) (\(info.solfege)).")
        }
        let movement = summary.movement
        if wantedMovement > 1.5 && movement < wantedMovement / 2 {
            notes.append("Let it rise more: about \(Int(wantedMovement.rounded())) semitones from start to end.")
        } else if wantedMovement < -1 && movement > wantedMovement / 2 {
            notes.append("Let it sink a little at the end.")
        } else if abs(wantedMovement) < 1 && abs(movement) > 2 {
            notes.append("Keep it flatter: this tone holds one note.")
        }
        let height = (summary.start + summary.end) / 2
        let wantedHeight = (info.startSemitone + info.endSemitone) / 2
        if height - wantedHeight > 1.5 {
            notes.append("You're about \(Int((height - wantedHeight).rounded())) semitones too high.")
        } else if wantedHeight - height > 1.5 {
            notes.append("You're about \(Int((wantedHeight - height).rounded())) semitones too low.")
        }
        return notes.joined(separator: " ")
    }

    static func median(_ values: [Double]) -> Double {
        guard !values.isEmpty else { return 0 }
        let sorted = values.sorted()
        let middle = sorted.count / 2
        return sorted.count.isMultiple(of: 2) ? (sorted[middle - 1] + sorted[middle]) / 2 : sorted[middle]
    }

    static func medianFilter(_ values: [Double], width: Int) -> [Double] {
        let half = width / 2
        return values.indices.map { index in
            median(Array(values[max(0, index - half)...min(values.count - 1, index + half)]))
        }
    }
}

/// Hums tone melodies: a soft harmonic tone that glides along each tone's contour.
public enum ToneSynth {
    public static func render(_ notes: [MelodyNote], doHz: Double, sampleRate: Double = 44_100,
                              gap: Double = 0.07, tempo: Double = 1) -> [Float] {
        var out: [Float] = []
        var phase = 0.0
        for (index, note) in notes.enumerated() {
            let duration = note.duration / tempo
            let count = Int(duration * sampleRate)
            let startHz = doHz * pow(2, note.startSemitone / 12)
            let endHz = doHz * pow(2, note.endSemitone / 12)
            let attack = 0.02 * sampleRate
            let release = (note.syllable.isChecked ? 0.012 : 0.06) * sampleRate
            for i in 0..<count {
                let progress = Double(i) / Double(max(count - 1, 1))
                let eased = progress * progress * (3 - 2 * progress)
                let hz = startHz * pow(endHz / startHz, eased)
                phase += 2 * Double.pi * hz / sampleRate
                if phase > 2 * Double.pi * 1000 { phase -= 2 * Double.pi * 1000 }
                var value = sin(phase) + 0.45 * sin(2 * phase) + 0.22 * sin(3 * phase) + 0.1 * sin(4 * phase)
                let fromEnd = Double(count - i)
                let envelope = min(1, Double(i) / attack) * min(1, fromEnd / release)
                value *= 0.33 * envelope
                out.append(Float(value))
            }
            if index < notes.count - 1 {
                out.append(contentsOf: [Float](repeating: 0, count: Int(gap / tempo * sampleRate)))
            }
        }
        return out
    }

    public static func render(tone: Int, doHz: Double, checked: Bool = false, sampleRate: Double = 44_100) -> [Float] {
        let syllable = Syllable(initial: "s", final: checked ? "ik" : "i", tone: tone)
        return render([MelodyNote(syllable: syllable)], doHz: doHz, sampleRate: sampleRate)
    }
}
