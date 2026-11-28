import CantoKit
import SwiftUI

extension Color {
    /// High tones warm, low tones cool, so the colour follows the pitch.
    static func tone(_ tone: Int) -> Color {
        switch tone {
        case 1: return Color(red: 0.86, green: 0.22, blue: 0.24)
        case 2: return Color(red: 0.93, green: 0.52, blue: 0.13)
        case 3: return Color(red: 0.20, green: 0.62, blue: 0.33)
        case 4: return Color(red: 0.31, green: 0.29, blue: 0.75)
        case 5: return Color(red: 0.62, green: 0.32, blue: 0.75)
        case 6: return Color(red: 0.10, green: 0.55, blue: 0.68)
        default: return .secondary
        }
    }
}

enum JyutpingFormatter {
    /// Jyutping with each syllable coloured by tone and its tone number raised.
    static func attributed(_ text: String, size: CGFloat = 20, weight: Font.Weight = .semibold) -> AttributedString {
        var out = AttributedString()
        var token = ""
        func flush() {
            guard !token.isEmpty else { return }
            if let syllable = Syllable.parse(token) {
                var body = AttributedString(syllable.toneless)
                body.font = .system(size: size, weight: weight, design: .rounded)
                body.foregroundColor = .tone(syllable.tone)
                var digit = AttributedString(String(syllable.tone))
                digit.font = .system(size: size * 0.55, weight: .bold, design: .rounded)
                digit.baselineOffset = size * 0.38
                digit.foregroundColor = .tone(syllable.tone)
                out += body + digit
            } else {
                var plain = AttributedString(token)
                plain.font = .system(size: size, weight: weight, design: .rounded)
                out += plain
            }
            token = ""
        }
        for character in text {
            if character.isLetter && character.isASCII || character.isNumber && character.isASCII {
                token.append(character)
            } else {
                flush()
                var other = AttributedString(String(character))
                other.font = .system(size: size, weight: weight, design: .rounded)
                other.foregroundColor = .secondary
                out += other
            }
        }
        flush()
        return out
    }
}

/// Jyutping, tone-coloured, with optional solfège underneath (the book's musician view).
struct JyutpingText: View {
    @Environment(Settings.self) private var settings
    let jyutping: String
    var size: CGFloat = 20
    var showSolfege: Bool? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(JyutpingFormatter.attributed(jyutping, size: size))
                .textSelection(.enabled)
            if showSolfege ?? settings.showSolfege {
                Text(Tones.solfegeLine(for: jyutping))
                    .font(.system(size: max(11, size * 0.55), design: .rounded))
                    .foregroundStyle(.secondary)
            }
        }
        .accessibilityLabel(jyutping)
    }
}

/// Small grey characters, shown only when you ask for them.
struct CharactersText: View {
    @Environment(Settings.self) private var settings
    let chinese: String
    var force = false

    var body: some View {
        if settings.showCharacters || force {
            Text(chinese)
                .font(.callout)
                .foregroundStyle(.secondary)
                .textSelection(.enabled)
        }
    }
}

extension View {
    /// Inline navigation titles on iPhone (a no-op where the modifier doesn't exist).
    func inlineTitle() -> some View {
        #if os(iOS)
        return navigationBarTitleDisplayMode(.inline)
        #else
        return self
        #endif
    }
}

/// Markdown-light text for lesson prose (bold Jyutping produced by the exporter).
struct RichText: View {
    let text: String
    init(_ text: String) { self.text = text }

    var body: some View {
        Text((try? AttributedString(markdown: text, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(text))
    }
}
