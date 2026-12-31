import Foundation

/// The copy of the app that runs: where it lies says who may put a newer one in its place.
nonisolated struct Copy: Sendable {
    enum Place: Hashable, Sendable {
        /// A folder where the app may put a newer version itself.
        case ours
        /// A folder of this name, which only an administrator can change. macOS then asks for a password.
        case locked(String)
        /// Homebrew put it here and notes its version. A newer one that did not come from Homebrew would confuse it.
        case homebrew
        /// The disk image it came in, or the place where macOS runs what was loaded and never moved.
        case notInstalled
    }

    var place: Place
    var version: String

    init(of bundle: Bundle) {
        version = bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
        let app = bundle.bundleURL.resolvingSymlinksInPath()
        let folder = app.deletingLastPathComponent()
        var disk = statfs()
        if app.path.contains("/AppTranslocation/") || (statfs(app.path, &disk) == 0 && disk.f_flags & UInt32(MNT_RDONLY) != 0) {
            place = .notInstalled
        } else if Self.isHomebrews(app) {
            place = .homebrew
        } else if [folder, app].contains(where: { access($0.path, W_OK) != 0 }) {
            place = .locked(folder.lastPathComponent)
        } else {
            place = .ours
        }
    }

    /// Homebrew keeps a link to the app in a folder for each version: `Caskroom/skill-studio/0.6.0/Skill Studio.app`. The app may have
    /// another name than the link, so only where a link leads counts.
    private static func isHomebrews(_ app: URL) -> Bool {
        func inside(_ folder: URL) -> [URL] { (try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? [] }
        let own = ProcessInfo.processInfo.environment["HOMEBREW_PREFIX"].map { [$0] } ?? []
        return (own + ["/opt/homebrew", "/usr/local"]).contains { prefix in
            inside(URL(filePath: prefix).appending(path: "Caskroom/skill-studio")).flatMap(inside).contains { $0.resolvingSymlinksInPath().path == app.path }
        }
    }
}
