// swift-tools-version: 6.2
import PackageDescription

let settings: [SwiftSetting] = [
    .swiftLanguageMode(.v6),
    .defaultIsolation(MainActor.self),
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
    .enableUpcomingFeature("InferIsolatedConformances"),
]

let package = Package(
    name: "SkillStudio",
    platforms: [.macOS(.v15)],
    targets: [
        .executableTarget(name: "SkillStudio", swiftSettings: settings),
        .testTarget(name: "SkillStudioTests", dependencies: ["SkillStudio"], swiftSettings: settings),
    ]
)
