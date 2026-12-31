import SwiftUI

/// What can be done with the files of a skill, or of several, and what came of it.
struct SkillActs: View {
    let skills: [Skill]
    let place: Library.Place
    /// Where it comes from. Empty for one made by hand, and nothing until that is known.
    let sources: [String]?
    var plugin: Page.Plugin?
    let library: Library
    let history: History

    /// Where the last one went, since the app was opened. The Mac's panel by itself goes to the folders of who is logged in, also in a test's home.
    private static var exports = URL.documentsDirectory
    /// What came of the last export, and the folder it made.
    @State private var exported: (place: Library.Place, words: String, folder: URL?)?

    var body: some View {
        // Of several only those that came from somewhere have a newer version or an original.
        let installed = skills.count == 1 ? skills : skills.filter { $0.record?.sources?.isEmpty == false }
        let other = library.hasOther(skills)
        let twin = other ?? library.twinned(skills)
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                if let plugin, plugin.canTurn { Button("Turn \(plugin.isOff ? "On" : "Off") \(plugin.name)") { library.turn(plugin, at: place) } }
                // The agent itself updates and removes what a plugin brings, with no way back.
                if plugin == nil, sources?.isEmpty == false {
                    Group {
                        Button("Update…") { library.plan(.update, for: installed, of: skills, at: place) }
                        Button("Keep as My Own…") { library.plan(.own, for: installed, of: skills, at: place) }
                        Button("Back to the Original…") { library.plan(.original, for: installed, of: skills, at: place) }
                    }
                    .disabled(other != nil)
                }
                if plugin == nil {
                    Button("Export…") { export() }.disabled(twin != nil)
                    Button("Remove…") { library.plan(.remove, for: skills, at: place) }.disabled(skills.count > 1 && other != nil)
                }
                if let progress = library.progress(at: place) {
                    ProgressView().controlSize(.small)
                    Text(progress == .working ? "Still working" : "Waiting").font(.callout).foregroundStyle(.secondary)
                }
            }
            .disabled(!library.canChange || library.progress(at: place) != nil)
            if plugin == nil, let twin {
                Text(other == nil || sources?.isEmpty != false && skills.count == 1 ? "There are several copies of \(twin.name). Export goes by name and would take only one of them." : "There is another copy of \(twin.name), and what is gray here would change it too. Choose all its copies in the list to go on. Export takes only one of them.")
                    .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            // For several the switch above says it.
            if case .page = place { SaidAtSwitch(place: place, library: library, history: history) }
            if let exported, exported.place == place {
                Text(exported.words).font(.callout).foregroundStyle(.secondary).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                    .onAppear { AccessibilityNotification.Announcement(exported.words).post() }
                if let folder = exported.folder { Button("Show in Finder") { NSWorkspace.shared.activateFileViewerSelecting([folder]) }.controlSize(.small) }
            }
        }
    }

    /// Asks where the folder is to be. It is the person's own, so it is no change that Undo knows.
    private func export() {
        let panel = NSSavePanel()
        (panel.prompt, panel.nameFieldLabel, panel.nameFieldStringValue) = ("Export", "New folder:", skills.count == 1 ? skills[0].name : "Skills")
        panel.message = "Copies \(skills.count == 1 ? skills[0].name : "\(skills.count) skills") and a README into a new folder that you can share."
        panel.directoryURL = Self.exports
        guard let window = NSApp.keyWindow ?? NSApp.mainWindow ?? NSApp.windows.first else { return }
        let (skills, place) = (skills, place)
        exported = nil
        panel.beginSheetModal(for: window) { answer in
            guard answer == .OK, let folder = panel.url else { return }
            Self.exports = folder.deletingLastPathComponent()
            Task {
                do throws(Trouble) { exported = (place, try await library.export(skills, to: folder), folder) } catch { exported = (place, error.words, nil) }
            }
        }
    }
}

/// What a command about a skill would do, in the program's own words, before it runs.
struct ReviewAct: View {
    let plan: Library.Plan
    let browser: Browser

    /// The command that is shown now: the one that was pressed, or a way out that the program offered.
    @State private var shown: Library.Plan?
    @State private var told: Weighed?
    /// How often it was asked for: the same command can be read again.
    @State private var round = 0
    @State private var problem: String?

    var body: some View {
        let plan = shown ?? plan
        VStack(alignment: .leading, spacing: 14) {
            Text(title(told?.confirm ?? plan.args)).font(.title2).bold()
            ScrollView {
                if let text = told?.said ?? problem {
                    Text(text).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading)
                } else { ProgressView("Checking…").frame(maxWidth: .infinity) }
            }
            if let told {
                ForEach(plan.toDo(after: told), id: \.self) { Text($0).textSelection(.enabled) }
                ForEach(plan.ways(after: told), id: \.self) { way in
                    Button(way.say) {
                        var other = plan
                        other.args = way.args
                        (shown, self.told, problem, round) = (other, nil, nil, round + 1)
                    }
                }
            }
            HStack {
                Spacer()
                let command = told?.confirm
                Button(command == nil && told != nil ? "Close" : "Cancel") { browser.library.plan = nil }.keyboardShortcut(.cancelAction)
                if told == nil || command != nil {
                    Button(verb(command ?? plan.args)) {
                        if let command { browser.confirm(self.plan, command, allowing: told?.isShared == true) }
                    }
                    .disabled(command == nil)
                    .buttonStyle(.borderedProminent)
                }
            }
        }
        .padding(24)
        .frame(width: 560, height: 440)
        .task(id: round) {
            do throws(Trouble) { told = try await browser.library.weigh(plan) } catch { problem = error.words }
        }
    }

    /// The title says what is asked now. That can be a way out, which is another command than the one that was pressed.
    private func title(_ args: [String]) -> String {
        let named = args.dropFirst().prefix { !$0.hasPrefix("--") }.map { browser.library.skill($0)?.name ?? $0 }
        let name = named.count == 1 ? named[0] : "\(named.count) skills"
        return switch args.first {
        case "fix": "Mend \(name)?"
        case "own": "Keep \(name) as your own?"
        case "remove": "Remove \(name)?"
        default: !args.contains("--original") ? "Update \(name)?" : named.count == 1 ? "Take \(name) as its source has it?" : "Take \(name) as their sources have them?"
        }
    }

    /// The button says what its command does, and that it takes trust.
    private func verb(_ args: [String]) -> String {
        let does = switch args.first {
        case "fix": "Mend"
        case "own": "Keep as My Own"
        case "remove": "Remove"
        default: args.contains("--original") ? "Take the Original" : "Update"
        }
        return args.contains("--trust") ? "Trust and \(does)" : does
    }
}
