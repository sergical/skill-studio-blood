import Foundation

/// What `look` answers of what needs the person, the worst first.
nonisolated struct Problems: Decodable, Sendable { var problems: [Problem] }

/// One thing that needs the person, about one skill or none. The words, the order and what can be done are the program's.
nonisolated struct Problem: Decodable, Hashable, Sendable {
    var kind: String
    /// The same for all skills with the same reason.
    var say: String
    /// What there is to say of this one.
    var why: String
    /// Nothing when it is about no skill.
    var name: String?
    var ids: [Skill.ID]
    /// The files or folders, as a person reads a path.
    var at: [String]
    var agents: [Agent.ID]
    var next: [Past.Way]
}

/// What `advice` answers.
nonisolated struct Advised: Decodable, Sendable {
    /// A skill worth changing. `why` goes after its name.
    struct Advice: Decodable, Hashable, Sendable {
        var name: String
        var ids: [Skill.ID]
        var why: String
        var next: Past.Way
    }

    /// Skills that no agent started by itself either, and why nothing is advised for them.
    struct Held: Decodable, Hashable, Sendable {
        var names: [String]
        var why: String
    }

    /// Nothing when no count is new enough. Then there is no advice.
    struct Counted: Decodable, Sendable { var at: String }

    var advice: [Advice]
    var leftOut: [Held]
    var counted: Counted?

    private enum CodingKeys: String, CodingKey { case advice, leftOut = "left_out", counted }
}
