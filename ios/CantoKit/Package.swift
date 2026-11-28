// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "CantoKit",
    platforms: [.iOS(.v17), .macOS(.v14), .macCatalyst(.v17)],
    products: [
        .library(name: "CantoKit", targets: ["CantoKit"]),
    ],
    targets: [
        .target(name: "CantoKit"),
        .testTarget(name: "CantoKitTests", dependencies: ["CantoKit"]),
    ],
    swiftLanguageModes: [.v5]
)
