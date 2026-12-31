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
        .package(url: "https://github.com/swiftlang/swift-subprocess", from: "1.0.3"),
        // Finds, checks and installs a new version of the app. A newer one is taken by hand, after its notes were read.
        .package(url: "https://github.com/sparkle-project/Sparkle", exact: "2.11.2"),
    ],
    targets: [
        .executableTarget(
            name: "SkillStudio",
            dependencies: [.product(name: "Subprocess", package: "swift-subprocess"), .product(name: "Sparkle", package: "Sparkle")],
            swiftSettings: settings,
            linkerSettings: [.unsafeFlags(["-Xlinker", "-rpath", "-Xlinker", "@executable_path/../Frameworks"])]),
        .testTarget(name: "SkillStudioTests", dependencies: ["SkillStudio"], swiftSettings: settings),
    ]
)
