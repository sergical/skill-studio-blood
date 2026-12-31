/// Only Blood decides which folders count, including worktrees and repos found in sessions.
nonisolated struct Repos: Decodable, Sendable {
    struct Row: Decodable, Identifiable, Sendable {
        var repo, folder: String
        var skills: Int
        var added: Bool
        var id: String { repo }
    }

    var counted: String?
    var repos: [Row]
    var empty, hidden: [String]
    var unread: [SkillList.Unread]
}
