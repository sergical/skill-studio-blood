import AppKit
import Observation
import UniformTypeIdentifiers

/// What the window keeps for itself on this Mac: how it looks, what opens a skill, whether it looks for new versions, and whether it sends crash reports.
/// It is in macOS's settings of the app, not with the choices about agents, which every window and command shares.
@Observable
final class AppSettings {
    enum Look: String, CaseIterable {
        case system, light, dark

        var title: String {
            switch self {
            case .system: "Same as the Mac"
            case .light: "Light"
            case .dark: "Dark"
            }
        }

        fileprivate var appearance: NSAppearance? {
            switch self {
            case .system: nil
            case .light: NSAppearance(named: .aqua)
            case .dark: NSAppearance(named: .darkAqua)
            }
        }
    }

    struct Choices: Equatable {
        var look: Look
        /// The app that opens a skill. Nothing for the one that the Mac uses for Markdown.
        var editor: URL?
        var looksForVersions: Bool
        var sendsCrashes: Bool
    }

    let updates: Updates
    let crashes: CrashReports
    private(set) var choices: Choices
    /// Why a skill did not open.
    var problem: String?

    init(updates: Updates, crashes: CrashReports = .init()) {
        (self.updates, self.crashes) = (updates, crashes)
        let kept = UserDefaults.standard
        choices = Choices(look: kept.string(forKey: "look").flatMap(Look.init) ?? .system, editor: kept.string(forKey: "editor").map { URL(filePath: $0) },
                          looksForVersions: updates.looksByItself, sendsCrashes: crashes.isOn)
    }

    func start() { NSApp.appearance = choices.look.appearance }

    func keep(_ new: Choices) {
        if new.looksForVersions != choices.looksForVersions { updates.looksByItself = new.looksForVersions }
        crashes.isOn = new.sendsCrashes
        choices = new
        UserDefaults.standard.set(new.look.rawValue, forKey: "look")
        UserDefaults.standard.set(new.editor?.path, forKey: "editor")
        start()
    }

    static let markdown = UTType(filenameExtension: "md") ?? .plainText

    /// A page where the person writes to us themselves. Nothing of theirs is put into it.
    static func sendFeedback() { NSWorkspace.shared.open(URL(string: "https://github.com/sergical/skill-studio/issues/new")!) }

    /// Opens the file itself. No shell sees its path, so nothing in the name of a folder runs.
    func open(_ skill: Skill) {
        let file = URL(filePath: skill.path).appending(path: "SKILL.md")
        let editor = choices.editor
        Task {
            do {
                if let editor {
                    try await NSWorkspace.shared.open([file], withApplicationAt: editor, configuration: .init())
                } else {
                    try await NSWorkspace.shared.open(file, configuration: .init())
                }
            } catch { problem = "\(error.localizedDescription) You can choose another editor in Settings." }
        }
    }
}
