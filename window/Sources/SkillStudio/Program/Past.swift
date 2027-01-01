/// What `history` answers: the changes this program made, the newest first.
nonisolated struct Pasts: Decodable, Sendable { var changes: [Past] }

/// One command that changed something, how it stands now, and what can be done about it. All of that is the program's own judgement.
nonisolated struct Past: Decodable, Identifiable, Hashable, Sendable {
    enum State: String, Decodable, Sendable {
        case inEffect = "in-effect", takenBack = "taken-back", unfinished, letGo = "let-go"

        var title: String {
            switch self {
            case .inEffect: "In effect"
            case .takenBack: "Taken back"
            case .unfinished: "Not finished"
            case .letGo: "Let go"
            }
        }
    }

    /// Something to do about it: the words of a button, and what the program is started with.
    struct Way: Decodable, Hashable, Sendable {
        var say: String
        var args: [String]
    }

    var id: String
    /// As 2026-12-28T09:15:02+01:00.
    var at: String?
    /// The command, as it can be typed. Nothing when the record cannot be read.
    var asked: String?
    /// The names it was about. For `agents` and `repo` those of agents and folders.
    var skills: [String]
    var agents: [Agent.ID]
    var state: State
    /// Why nothing or not all can be done about it.
    var why: String?
    var next: [Way]

    var day: String { at.map { String($0.prefix(10)) } ?? "" }

    /// The command as a person says it.
    struct Words: Equatable, Sendable {
        /// What was done. The command itself, when this window does not know it.
        var title: String
        /// The skills it was done to, by name.
        var skills: [String] = []
        /// Where from, or which copy, or in which repo.
        var place: String?

        var whole: String { ([title] + skills).joined(separator: " ") }
    }

    /// The agents that its words name.
    var named: [Agent.ID] {
        let words = asked?.split(separator: " ").map(String.init) ?? []
        return agents + (words.first == "agents" ? skills : words.first == "limit" ? Array(words.dropFirst().prefix(1)) : [])
    }

    /// Whether it is about which agents count or which repos are looked at.
    var isAboutList: Bool { ["agents", "repo"].contains(asked?.split(separator: " ").first) }

    func words(_ name: (Agent.ID) -> String) -> Words {
        asked.map { Self.words($0, skills: skills, name) } ?? Words(title: "A change whose record cannot be read")
    }

    /// A word of a command without the mark that makes it the ID of a source, which says nothing to a person.
    private static func name(_ word: String) -> String { word.replacing(/^source-[0-9a-f]{8}:/, with: "") }

    /// The same for a command that is still to be run.
    static func words(_ asked: String, skills: [String], _ name: (Agent.ID) -> String) -> Words {
        // `set pdf off --agent codex --here, in ~/src/shop`
        let parts = asked.split(separator: " --here, in ", maxSplits: 1).map(String.init)
        let isHere = parts.count > 1 || asked.hasSuffix(" --here")
        let repo = isHere ? "in \(parts.count > 1 ? parts[1] : "one repo")" : nil
        let typed = parts[0].split(separator: " ").map(String.init)
        // An option ends what the command is about, but for `--history` it only takes a word or none.
        let about = Array(typed.dropFirst().prefix { !$0.hasPrefix("--") })
        /// What it was asked with, when that is more than the names of the skills.
        func places() -> String? {
            let given = about == skills ? nil : about.map(Self.name).joined(separator: " ")
            let both = [given, repo].compactMap(\.self).filter { !$0.isEmpty }.joined(separator: " ")
            return both.isEmpty ? nil : both
        }
        switch typed.first {
        case "set":
            guard let want = about.last.flatMap(Want.init) else { break }
            let title = switch want {
            case .automatic: "Set to automatic"
            case .ask: "Set to only when I ask"
            case .off: "Turned off"
            case .agentOnly: "Set to agent only"
            }
            return Words(title: title, skills: skills, place: repo)
        case "add": return Words(title: "Added", skills: skills, place: places())
        case "skill": return Words(title: "Installed or refreshed the guide")
        case "new": return Words(title: "Created", skills: skills, place: repo)
        case "fix": return Words(title: "Mended the header", skills: skills, place: places())
        case "update": return Words(title: "Updated", skills: skills, place: places())
        case "own": return Words(title: "Kept as your own", skills: skills, place: places())
        // Only a change of the earlier app is taken back by one of its own.
        case "undo": return Words(title: "Took back a change of the earlier app", skills: skills)
        case "remove": return Words(title: "Removed", skills: skills, place: places())
        case "apply" where isHere: return Words(title: "Restored", skills: skills, place: repo)
        case "apply": return Words(title: "Put my choices back", skills: skills)
        case "agents":
            if about.first == "settings" { return Words(title: "Changed agent settings", place: asked) }
            let who = skills.map(name).formatted(.list(type: .and))
            if typed.contains("--history") { return Words(title: "Stopped reading the history of \(who)") }
            if about.first == "hide" { return Words(title: "Hid \(who)") }
            if about.first == "show" { return Words(title: "Showed \(who) again") }
        case "limit":
            guard about.count == 2 else { break }
            let list = "\(name(about[0]))’s list"
            let title = switch about[1] {
            case "all": "Made room for all of \(list)"
            case "default": "Back to the usual limit of \(list)"
            case "none": "Took your own limit of \(list) out"
            default: "Set the limit of \(list) to \(about[1])"
            }
            return Words(title: title)
        case "repo":
            let folders = skills.formatted(.list(type: .and))
            if about.first == "add" { return Words(title: "Added \(skills.count == 1 ? "a repo" : "repos") to look at", place: folders) }
            if about.first == "hide" { return Words(title: "Hid \(skills.count == 1 ? "a repo" : "repos")", place: folders) }
        default: break
        }
        return Words(title: asked, skills: skills)
    }
}
