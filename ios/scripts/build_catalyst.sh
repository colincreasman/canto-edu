#!/bin/bash
# Build the iPhone app as a Mac Catalyst app with only the Command Line Tools
# (no Xcode), to type-check every iOS API it uses and to try the UI on a Mac.
#
#   ios/scripts/build_catalyst.sh          # build ios/build/catalyst/CantoCompanion.app
#   ios/scripts/build_catalyst.sh --run    # build, then open it
#   ios/scripts/build_catalyst.sh --snapshots [screen ...]
#                                          # render screens to ios/build/snapshots/*.png
#
# The real iPhone build uses the Xcode project (see ios/README.md).
set -euo pipefail

IOS="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$IOS/build/catalyst"
APP="$OUT/CantoCompanion.app"
SDK="$(xcrun --show-sdk-path)"
SUPPORT="$SDK/System/iOSSupport"
FLAGS=(
  -target arm64-apple-ios17.0-macabi -sdk "$SDK" -swift-version 5 -O
  -Fsystem "$SUPPORT/System/Library/Frameworks" -I "$SUPPORT/usr/lib/swift"
  -L "$SUPPORT/usr/lib" -L "$SUPPORT/usr/lib/swift"
)

mkdir -p "$OUT/modules"
echo "== CantoKit"
swiftc "${FLAGS[@]}" -parse-as-library -module-name CantoKit \
  -emit-module -emit-module-path "$OUT/modules/CantoKit.swiftmodule" \
  -emit-library -static -o "$OUT/libCantoKit.a" \
  "$IOS"/CantoKit/Sources/CantoKit/*.swift

echo "== CantoCompanion"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc "${FLAGS[@]}" -parse-as-library -module-name CantoCompanion -D SNAPSHOTS \
  -I "$OUT/modules" -L "$OUT" -lCantoKit \
  -o "$APP/Contents/MacOS/CantoCompanion" \
  $(find "$IOS/CantoCompanion/Sources" -name '*.swift' | sort)

cp -R "$IOS/CantoCompanion/Resources/Content" "$APP/Contents/Resources/Content"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleExecutable</key><string>CantoCompanion</string>
  <key>CFBundleIdentifier</key><string>io.github.colincreasman.cantoedu.companion.catalyst</string>
  <key>CFBundleName</key><string>Out Loud</string>
  <key>CFBundleDisplayName</key><string>Out Loud</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.1</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>UIDeviceFamily</key><array><integer>2</integer></array>
  <key>CFBundleSupportedPlatforms</key><array><string>MacOSX</string></array>
  <key>UIApplicationSceneManifest</key><dict><key>UIApplicationSupportsMultipleScenes</key><false/></dict>
  <key>NSMicrophoneUsageDescription</key><string>Record yourself and see your pitch to practise Cantonese sounds and tones.</string>
  <key>NSSpeechRecognitionUsageDescription</key><string>Check whether your Cantonese is understood by speech recognition.</string>
</dict></plist>
PLIST
codesign --force --sign - "$APP" >/dev/null
echo "built $APP"

if [[ "${1:-}" == "--run" ]]; then
  open "$APP"
elif [[ "${1:-}" == "--snapshots" ]]; then
  shift
  SCREENS=("$@")
  [[ ${#SCREENS[@]} -eq 0 ]] && SCREENS=(today learn search deck chapter phrase labs toneLab toneQuiz pitch sound builder numbers family editor checkpoint settings)
  mkdir -p "$IOS/build/snapshots"
  for screen in "${SCREENS[@]}"; do
    rm -f "$IOS/build/snapshots/$screen.png"
    CANTO_SCREEN="$screen" CANTO_SNAPSHOT="$IOS/build/snapshots/$screen.png" "$APP/Contents/MacOS/CantoCompanion" >/dev/null 2>&1 &
    pid=$!
    for _ in $(seq 1 40); do kill -0 "$pid" 2>/dev/null || break; sleep 0.25; done
    kill "$pid" 2>/dev/null || true
    [[ -f "$IOS/build/snapshots/$screen.png" ]] && echo "snapshot $screen" || echo "snapshot $screen FAILED"
  done
fi
