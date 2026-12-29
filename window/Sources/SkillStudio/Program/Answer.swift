import Foundation

/// The frame around every answer of the Blood program (section 3 of `docs/parity/plan.md`).
nonisolated struct Answer<Content: Decodable & Sendable>: Decodable, Sendable {
    /// The newest form this window can read.
    static var knownForm: Int { 1 }

    enum End: String, Decodable, Sendable {
        case done = "Done", failed = "Failed", wrongUse = "WrongUse", busy = "Busy", partial = "Partial"
    }

    var form: Int
    var end: End
    var said: String
    /// Only there when the program did something: a refusal has nothing to show but its words.
    var content: Content?

    private enum Key: String, CodingKey { case form, end, said, data }

    init(from decoder: any Decoder) throws {
        let fields = try decoder.container(keyedBy: Key.self)
        form = try fields.decode(Int.self, forKey: .form)
        // A newer form may give any other field a new meaning, so nothing after it is read.
        guard form <= Self.knownForm else {
            (end, said, content) = (.failed, "", nil)
            return
        }
        end = try fields.decode(End.self, forKey: .end)
        said = try fields.decode(String.self, forKey: .said)
        content = end == .done || end == .partial ? try fields.decode(Content.self, forKey: .data) : nil
    }
}

/// How an agent may use a skill.
nonisolated enum Want: String, Decodable, CaseIterable, Sendable {
    case automatic = "Auto", ask = "Ask", off = "Off"

    var title: String {
        switch self {
        case .automatic: "Automatic"
        case .ask: "Only when I ask"
        case .off: "Off"
        }
    }

    /// The word the program's `set` takes.
    var word: String {
        switch self {
        case .automatic: "auto"
        case .ask: "ask"
        case .off: "off"
        }
    }
}

nonisolated struct Agent: Decodable, Identifiable, Hashable, Sendable {
    var id: String
    var name: String
}

/// How one agent, or all of them together, stands to a skill.
nonisolated struct Stand: Decodable, Hashable, Sendable {
    /// Empty for all agents together.
    var agent: Agent.ID
    /// Nothing when the agents differ, or when this agent does not load the skill. `why` then says which.
    var state: Want?
    var why: String
    /// What the program would accept now.
    var can: [Want]
}

nonisolated struct Skill: Decodable, Identifiable, Hashable, Sendable {
    /// What `show` and `set` take. The name is not enough: two folders can hold a skill of one name.
    var id: String
    var name: String
    var about: String
    var folder: String
    /// The repo the skill belongs to, or nothing for a skill of the whole Mac.
    var repo: String?
    var all: Stand
    var agents: [Stand]
}

nonisolated struct SkillList: Decodable, Sendable {
    var agents: [Agent]
    var skills: [Skill]
}

nonisolated struct SkillText: Decodable, Sendable {
    var text: String
}

/// Every skill a `set` changed, as it is now.
nonisolated struct ChangedSkills: Decodable, Sendable {
    var skills: [Skill]
}
