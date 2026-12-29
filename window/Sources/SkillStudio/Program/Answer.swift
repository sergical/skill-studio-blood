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
    /// There when something holds now that was asked for: at `done` and `partial`.
    var content: Content?

    private enum Key: String, CodingKey { case form, command, end, said, undo, data }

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
        if end == .done || end == .partial { content = try fields.decode(Content.self, forKey: .data) }
    }
}

/// An answer that holds something, checked.
nonisolated struct Reply<Content: Sendable>: Sendable {
    var said: String
    /// The change this command made, for `undo`.
    var undo: String?
    /// Whether some of what was asked for was not done. `said` then names it.
    var isPartial: Bool
    var content: Content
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
        var state: Want?
        var why: String?
        var can: [Want]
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
    /// Changes whenever SKILL.md does.
    var mark: String
    var all: Together
    var each: [One]
}

/// What `list` answers.
nonisolated struct SkillList: Decodable, Sendable {
    /// Something that may hold skills and could not be read.
    struct Unread: Decodable, Hashable, Sendable {
        var path: String
        var why: String

        func holds(_ skill: Skill) -> Bool { skill.path == path || skill.path.hasPrefix(path + "/") }
    }

    var agents: [Agent]
    var skills: [Skill]
    var unread: [Unread]
}

/// What `show` answers: one skill, of which the window takes the text.
nonisolated struct Page: Decodable, Sendable {
    struct Body: Decodable, Sendable {
        var id: Skill.ID
        /// SKILL.md without its header.
        var text: String
    }

    var skills: [Body]
}

/// What `set` and `undo` changed, and what they did not.
nonisolated struct Change: Decodable, Sendable {
    struct Left: Decodable, Hashable, Sendable {
        var id: Skill.ID
        /// Nothing when it concerns all of them.
        var agent: Agent.ID?
        var why: String
    }

    /// Every changed skill, whole, as it is now.
    var skills: [Skill]
    var gone: [Skill.ID]
    /// What a `Partial` did not do.
    var left: [Left]?
}
