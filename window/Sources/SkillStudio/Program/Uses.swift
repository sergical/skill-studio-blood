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
    }

    struct Use: Decodable, Hashable, Sendable {
        var skill: String
        var agent: Agent.ID
        /// The repo it was in, or the folder outside a repo. Nothing when that is not known.
        var place: String?
        /// The day on the clock of this Mac, as 2026-12-28, and the hour of the last use on it.
        var day: String
        var hour: Int
        /// A session can have typed and read the same skill.
        var kinds: [Kind]

        private enum Key: String, CodingKey { case skill, agent, folder, repo, at, kinds }

        init(from decoder: any Decoder) throws {
            let fields = try decoder.container(keyedBy: Key.self)
            skill = try fields.decode(String.self, forKey: .skill)
            agent = try fields.decode(String.self, forKey: .agent)
            place = try fields.decodeIfPresent(String.self, forKey: .repo) ?? fields.decodeIfPresent(String.self, forKey: .folder)
            kinds = try fields.decode([Kind].self, forKey: .kinds)
            // 2026-12-28T09:15:00+01:00: each time stands with its own distance to UTC, so nothing is to be converted.
            let at = try fields.decode(String.self, forKey: .at)
            day = String(at.prefix(10))
            guard at.count > 13, let hour = Int(at.dropFirst(11).prefix(2)), 0..<24 ~= hour else {
                throw DecodingError.dataCorruptedError(forKey: .at, in: fields, debugDescription: at)
            }
            self.hour = hour
        }
    }

    /// The first and the last day, both counted.
    var from: String
    var to: String
    var agents: [Heard]
    var uses: [Use]
    var unread: [SkillList.Unread]
}
