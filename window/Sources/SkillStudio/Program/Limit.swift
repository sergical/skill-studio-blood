import Foundation

/// What `limit AGENT` answers: how much room the agent has for its list of skills, and what its newest list shows of that.
nonisolated struct Limit: Decodable, Hashable, Sendable {
    /// The newest list that the agent wrote down.
    struct Given: Decodable, Hashable, Sendable {
        var at: String
        /// Whether it is from the folder the window asks from: the one it was started in, or the home.
        var isHere: Bool
        var skills: Int
        var whole: Int
        var size: Int
        /// Shortened for want of room.
        var cut: Int
        /// Longer than the agent gives of any description, whatever room there is.
        var capped: Int
        var byName: Int
        /// Nothing when it is not known, here and below.
        var notByLimit: Int?
        var missing: Int?

        var writtenAt: Date? { (try? Date(at, strategy: Date.ISO8601FormatStyle(includingFractionalSeconds: true))) ?? (try? Date(at, strategy: .iso8601)) }

        private enum CodingKeys: String, CodingKey { case at, isHere = "in_folder", skills, whole, size, cut, capped, byName = "by_name", notByLimit = "not_by_limit", missing }
    }

    /// A skill with all of its description, and what it takes in the list.
    struct Filling: Decodable, Hashable, Sendable {
        var name: String
        var id: Skill.ID?
        var size: Int
    }

    /// What the sizes are counted in, but for a limit that is a share of the model's context.
    var unit: String
    var room: String
    var list: Given?
    var takes: Int
    var longest: [Filling]
    var costs: Int?
    var why: String?
}
