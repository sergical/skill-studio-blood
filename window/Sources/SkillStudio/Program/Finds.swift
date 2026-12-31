import Foundation

/// What `find` answers: skills that skills.sh has for some words, in its order, or its most installed ones.
nonisolated struct Finds: Decodable, Sendable {
    struct Found: Decodable, Hashable, Identifiable, Sendable {
        var name: String
        /// `owner/repo` on GitHub, or a web site.
        var source: String
        /// Nothing when it is no repo on GitHub, and then `add` cannot take the skill.
        var address: String?
        var installs: Int?
        /// Those of that name on this Mac.
        var here: [Offer.Skill.Here]

        var id: [String] { [source, name] }
    }

    /// Empty for the most installed ones.
    var words: String
    var skills: [Found]
}
