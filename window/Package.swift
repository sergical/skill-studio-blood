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
    dependencies: [
        // Apple's own way to run a program: process groups, stopping and cancelling.
        .package(url: "https://github.com/swiftlang/swift-subprocess", from: "1.0.3")
    ],
    targets: [
        .executableTarget(
            name: "SkillStudio", dependencies: [.product(name: "Subprocess", package: "swift-subprocess")], swiftSettings: settings),
        .testTarget(name: "SkillStudioTests", dependencies: ["SkillStudio"], swiftSettings: settings),
    ]
)
