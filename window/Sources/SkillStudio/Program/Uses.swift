import Foundation


/// What `uses` answers: every use of a skill in the last 30 days. One use is one skill in one session on one local day.
nonisolated struct Uses: Decodable, Hashable, Sendable {
    /// How a use came about, in the program's words.
    enum Kind: String, Decodable, CaseIterable, Sendable { case typed, called, read }

    /// What is known of the history of one agent.
    struct Heard: Decodable, Identifiable, Hashable, Sendable {
        var id: Agent.ID
        var name: String
        /// The first day from which all its uses are known, as 2026-12-01. Nothing when no day is.
        var since: String?
        /// What is missing, as words to put after its name.
        var why: String?
        /// Whether it may have used skills that are not told, as some of its history could not be read. If not, one of which nothing is known left no history here.
        var mayHaveMore: Bool

        private enum CodingKeys: String, CodingKey { case id, name, since, why, mayHaveMore = "may_have_more" }

        /// Whether there is, or may be, a use of it.
        var hasHistory: Bool { since != nil || mayHaveMore }
    }

    struct Use: Decodable, Hashable, Sendable {
        var skill: String
        var agent: Agent.ID
        var session: String
        /// The last use of that day, as the program writes a time.
        var at: String
        /// The repo it was in, or the folder outside a repo. Nothing when that is not known.
        var place: String?
        /// The day on the clock of this Mac, as 2026-12-28, and the hour of the last use on it.
        var day: String
        var hour: Int
        /// A session can have typed and read the same skill.
        var kinds: [Kind]

        private enum Key: String, CodingKey { case skill, agent, session, folder, repo, at, kinds }

        init(from decoder: any Decoder) throws {
            let fields = try decoder.container(keyedBy: Key.self)
            skill = try fields.decode(String.self, forKey: .skill)
            agent = try fields.decode(String.self, forKey: .agent)
            session = try fields.decode(String.self, forKey: .session)
            place = try fields.decodeIfPresent(String.self, forKey: .repo) ?? fields.decodeIfPresent(String.self, forKey: .folder)
            kinds = try fields.decode([Kind].self, forKey: .kinds)
            // 2026-12-28T09:15:00+01:00: each time stands with its own distance to UTC, so nothing is to be converted.
            at = try fields.decode(String.self, forKey: .at)
            day = String(at.prefix(10))
            guard at.count > 13, let hour = Int(at.dropFirst(11).prefix(2)), 0..<24 ~= hour else {
                throw DecodingError.dataCorruptedError(forKey: .at, in: fields, debugDescription: at)
            }
            self.hour = hour
        }
    }

    /// A session that used a skill, or several.
    struct Session: Identifiable, Hashable, Sendable {
        var id: String
        /// Its last use of a skill.
        var at: Date?
        var place: String?
        /// The one used last comes first.
        var skills: [String]
    }

    /// The last `count` sessions of `agent` that used a skill, the newest first, as `uses` has them.
    func sessions(of agent: Agent.ID, _ count: Int) -> [Session] {
        var (found, at) = ([Session](), [String: Int]())
        for use in uses where use.agent == agent {
            if let known = at[use.session] {
                if !found[known].skills.contains(use.skill) { found[known].skills.append(use.skill) }
            } else if found.count < count {
                at[use.session] = found.count
                found.append(Session(id: use.session, at: try? Date(use.at, strategy: .iso8601), place: use.place, skills: [use.skill]))
            }
        }
        return found
    }

    /// The first and the last day, both counted.
    var from: String
    var to: String
    /// No count is made when every selected agent has history turned off.
    var counted: String?
    var agents: [Heard]
    var uses: [Use]
    var unread: [SkillList.Unread]

    var countedAt: Date? { counted.flatMap { try? Date($0, strategy: .iso8601) } }
}
