import Foundation

/// One answer of the Blood program, in the frame of `docs/json.md`.
nonisolated struct Answer<Content: Decodable & Sendable>: Decodable, Sendable {
    /// The newest form this window can read.
    static var knownForm: Int { 1 }

    enum End: String, Decodable, Sendable {
        case done = "Done", failed = "Failed", wrongUse = "WrongUse", busy = "Busy", partial = "Partial"

        /// The number the program exits with when it ends this way.
        var exit: Int32 {
            switch self {
            case .done: 0
            case .failed: 1
            case .wrongUse: 2
            case .busy: 3
            case .partial: 4
            }
        }
    }

    var form: Int
    var command: String
    var end: End
    var said: String
    var undo: String?
    var next: [Past.Way] = []
    /// In a preview, the words that do exactly what it told.
    var confirm: [String]?
    /// Whether it writes settings that other people get from Git. A change then waits for `--allow-shared`.
    var isShared = false
    /// What holds now, at `done` and `partial`. Nothing when a change cannot name all that it changed.
    var content: Content?

    private enum Key: String, CodingKey { case form, command, end, said, undo, next, confirm, data, shared = "shared_settings" }

    init(from decoder: any Decoder) throws {
        let fields = try decoder.container(keyedBy: Key.self)
        form = try fields.decode(Int.self, forKey: .form)
        // A newer form may give any other field a new meaning, so nothing after it is read.
        guard form <= Self.knownForm else {
            (command, end, said) = ("", .failed, "")
            return
        }
        command = try fields.decode(String.self, forKey: .command)
        end = try fields.decode(End.self, forKey: .end)
        said = try fields.decode(String.self, forKey: .said)
        undo = try fields.decodeIfPresent(String.self, forKey: .undo)
        next = try fields.decode([Past.Way].self, forKey: .next)
        confirm = try fields.decodeIfPresent([String].self, forKey: .confirm)
        isShared = fields.contains(.shared)
        // The field is always there, also as null. Without it this is no answer.
        let isEmpty = try fields.decodeNil(forKey: .data)
        if !isEmpty, end == .done || end == .partial { content = try fields.decode(Content.self, forKey: .data) }
    }
}

/// An answer that holds something, checked.
nonisolated struct Reply<Content: Sendable>: Sendable {
    var said: String
    /// The change this command made, for `undo`.
    var undo: String?
    /// Whether some of what was asked for was not done. `said` then names it.
    var isPartial: Bool
    /// The commands it offers.
    var next: [Past.Way] = []
    /// Whether it writes settings that other people get from Git.
    var isShared = false
    var content: Content
}

/// What a command would do, or why it would not.
nonisolated struct Weighed: Hashable, Sendable {
    var said: String
    var next: [Past.Way]
    /// The words that do exactly this, and nothing once it would be something else. Nothing when there is nothing to do, or nothing that can be taken back.
    var confirm: [String]?
    /// Whether it writes settings that other people get from Git.
    var isShared: Bool
}

/// What an agent does with a skill.
nonisolated enum Want: String, Decodable, Sendable {
    case automatic = "auto", ask, off
    /// Only the agent may start it. The window shows this one and does not offer it.
    case agentOnly = "agent-only"

    /// Those a person can choose here, in the order of the switch.
    static let choices: [Want] = [.automatic, .ask, .off]

    var title: String {
        switch self {
        case .automatic: "Automatic"
        case .ask: "Only when I ask"
        case .off: "Off"
        case .agentOnly: "Agent only"
        }
    }
}

nonisolated struct Agent: Decodable, Identifiable, Hashable, Sendable {
    var id: String
    var name: String
}

/// What `agents` answers: also those that no other answer names.
nonisolated struct AgentNames: Decodable, Sendable {
    var agents: [Agent]
    var hidden: [Agent]
    var absent: [Agent]
}

/// A row with a switch: how one agent, or all of them together, stand to a skill.
nonisolated protocol Stand: Sendable {
    /// Nothing when the agents differ, or when this agent does not load the skill. `why` then says which.
    var state: Want? { get }
    var why: String? { get }
    /// What `set` accepts here.
    var can: [Want] { get }
}

nonisolated struct Skill: Decodable, Identifiable, Hashable, Sendable {
    struct Together: Stand, Decodable, Hashable {
        var state: Want?
        var why: String?
        var can: [Want]
    }

    struct One: Stand, Decodable, Hashable {
        var agent: Agent.ID
        /// Whether this agent sees this copy of the skill at all.
        var loads: Bool
        /// Whether this agent looks at this copy and cannot load it, for a fault in its header.
        var refuses: Bool
        var state: Want?
        var why: String?
        var can: [Want]
    }

    /// Why some agents cannot load this copy.
    struct Header: Decodable, Hashable {
        struct Fault: Decodable, Hashable {
            /// From the top of SKILL.md.
            var line: Int
            var why: String
            var toDo: String
            var agents: [Agent.ID]

            private enum CodingKeys: String, CodingKey { case line, why, toDo = "to_do", agents }
        }

        var faults: [Fault]
    }

    /// What `show` and `set` take. The name is not enough: two folders can hold a skill of one name.
    var id: String
    var name: String
    var about: String
    var folder: String
    /// `folder` in full.
    var path: String
    /// The repo the skill belongs to, or nothing for a skill of the whole Mac.
    var repo: String?
    /// Changes whenever SKILL.md does. Nothing when that cannot be read.
    var mark: String?
    var all: Together
    var each: [One]
    /// Nothing when no agent refuses this copy for its header.
    var header: Header?
    /// Its sources, and its uses in the last 30 days. Only `list` tells it so.
    var record: Page.Record?

    /// Whether a plugin brings it: `tools:pdf` is `pdf` of the plugin `tools`.
    var isOfPlugin: Bool { name.contains(":") }
}

/// What `list` answers.
nonisolated struct SkillList: Decodable, Sendable {
    /// Something that may hold skills and could not be read.
    struct Unread: Decodable, Hashable, Sendable {
        var path: String
        var why: String
        /// Those that may see more, or stand otherwise, than the answer says.
        var agents: [Agent.ID]
        /// Whether macOS keeps the program out, which only a person can change, in System Settings.
        var privacy: Bool
        /// The path as a person reads it.
        var place: String { (path as NSString).abbreviatingWithTildeInPath }

        /// Whether this may be why the skill is missing: a folder it lies in, or something in its own folder.
        func holds(_ skill: Skill) -> Bool {
            skill.path == path || skill.path.hasPrefix(path + "/") || path.hasPrefix(skill.path + "/")
        }
    }

    /// What the last count of uses knew. Nothing when there was none.
    struct Counted: Decodable, Sendable { var agents: [Uses.Heard] }

    /// The folder Blood uses for repo preferences, including the main folder of a worktree.
    var repo: String?
    var agents: [Agent]
    var skills: [Skill]
    /// Which agents' history the program may read.
    var history: [Agent.ID]
    var counted: Counted?
    var unread: [Unread]
    /// Where a change, there or below, can change this answer.
    var watch: [String]
}

/// What `show` answers of one copy: its text, and what only a closer look finds.
nonisolated struct Page: Decodable, Hashable, Sendable {
    struct Record: Decodable, Hashable, Sendable {
        /// Empty for a skill made by hand, and nothing when that is not known.
        var sources: [String]?
        /// Nothing when that is not known, which is never the same as not used.
        var used: Used?
        /// The same of each agent alone, from `list`.
        var byAgent: [By]?

        private enum CodingKeys: String, CodingKey { case sources, used, byAgent = "by_agent" }

        /// The uses by this agent, or by all.
        func used(by agent: Agent.ID?) -> Used? {
            guard let agent else { return used }
            return byAgent?.first { $0.agent == agent }?.used
        }
    }

    struct By: Decodable, Hashable, Sendable {
        var agent: Agent.ID
        var used: Used?
    }

    struct Used: Decodable, Hashable, Sendable {
        var sessions: Int
        var agents: [Agent.ID]
        /// The first day from which the number is whole, as 2026-12-01.
        var since: String?
        /// The time of the last use. Its first ten letters are the day.
        var last: String?
    }

    struct Size: Decodable, Hashable, Sendable {
        var files: Int
        var bytes: Int64
    }

    struct Scripts: Decodable, Hashable, Sendable {
        struct Hiding: Decodable, Hashable, Sendable { var file: String, line: Int, why: String }
        struct Unseen: Decodable, Hashable, Sendable { var file: String, why: String }

        var mayHide: [Hiding]
        var notLookedAt: [Unseen]

        private enum CodingKeys: String, CodingKey { case mayHide = "may_hide", notLookedAt = "not_looked_at" }
    }

    struct Missing: Decodable, Hashable, Sendable {
        var skill: String
        var file: String
        var line: Int
        var why: String
    }

    var id: Skill.ID
    /// The same switches for this repo alone, only known after asking for the page.
    struct Options: Decodable, Hashable {
        var agent: Agent.ID?
        var here: [Want]?
        private enum CodingKeys: String, CodingKey { case agent, here = "can_here" }
    }

    var all: Options
    var each: [Options]
    /// SKILL.md without its header.
    var text: String
    var record: Record
    /// Nothing when a folder in it cannot be read.
    var size: Size?
    var scripts: Scripts
    var missing: [Missing]?
    /// The last changes to a skill of this name or to its plugin, which `show` tells once for all copies. Nothing when they cannot be read.
    var changes: [Past]?
    /// The plugin that brings it.
    var plugin: Plugin?

    struct Plugin: Hashable { var name: String, isOff: Bool, canTurn: Bool }

    private enum CodingKeys: String, CodingKey { case id, text, record, size, scripts, missing, all, each }
}

/// What `show` answers: a page for each copy that was asked for, and its row as `list` has it.
nonisolated struct Pages: Decodable, Sendable {
    var pages: [Page]
    var rows: [Skill]
    var unread: [SkillList.Unread]

    private enum Key: String, CodingKey { case skills, unread, changes, sources }
    private struct Source: Decodable {
        struct Plugin: Decodable { var state: Want?, can: [Want] }
        var name: String
        var plugin: Plugin?
    }

    init(from decoder: any Decoder) throws {
        let fields = try decoder.container(keyedBy: Key.self)
        pages = try fields.decode([Page].self, forKey: .skills)
        let changes = try fields.decodeIfPresent([Past].self, forKey: .changes)
        let plugins = try (fields.decodeIfPresent([Source].self, forKey: .sources) ?? []).filter { $0.plugin != nil }
        for at in pages.indices {
            pages[at].changes = changes
            let from = pages[at].record.sources ?? []
            pages[at].plugin = plugins.first { from.contains($0.name) }.map { Page.Plugin(name: $0.name, isOff: $0.plugin?.state == .off, canTurn: $0.plugin?.can.contains($0.plugin?.state == .off ? .automatic : .off) == true) }
        }
        rows = try fields.decode([Skill].self, forKey: .skills)
        // That of a page is for all known time.
        for at in rows.indices { rows[at].record = nil }
        unread = try fields.decode([SkillList.Unread].self, forKey: .unread)
    }
}

/// What `set`, `undo` and `redo` changed, and what they did not.
nonisolated struct Change: Decodable, Sendable {
    struct Left: Decodable, Hashable, Sendable {
        /// Nothing when it is about no skill on this Mac.
        var id: Skill.ID?
        /// Nothing when it concerns all of them.
        var agent: Agent.ID?
        var why: String
    }

    /// Every changed skill, whole, as it is now.
    var skills: [Skill]
    var gone: [Skill.ID]
    /// What a `Partial` did not do.
    var left: [Left]
}
