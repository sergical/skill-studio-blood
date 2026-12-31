import Foundation

/// What `add SOURCE --preview` answers: the skills of a git repo, or for a folder on this Mac what would come of it.
nonisolated struct Offer: Decodable, Hashable, Sendable {
    struct Source: Decodable, Hashable, Sendable {
        /// `owner/repo` on GitHub, else the address.
        var name: String
        var commit: String
    }

    struct Skill: Decodable, Hashable, Identifiable, Sendable {
        struct Here: Decodable, Hashable, Sendable {
            /// Nothing when no record names where that one is from.
            var isSameSource: Bool?

            private enum CodingKeys: String, CodingKey { case isSameSource = "same_source" }
        }

        var name: String
        var about: String
        /// Its folder in the repo, by which `add` takes it. Nothing for one on this Mac.
        var inside: String?
        var canAdd: Bool?
        var why: String?
        /// Those of that name on this Mac.
        var here: [Here]?
        /// What on this Mac keeps it from being put here.
        var blocked: String?

        var id: String { inside ?? name }
        /// As `add` takes it: a word without `/` would be a name.
        var asked: String { id.contains("/") ? id : "./" + id }

        private enum CodingKeys: String, CodingKey { case name, about, inside, canAdd = "can_add", why, here, blocked }
    }

    /// Why `add` takes a word of trust.
    enum Doubt: String, Decodable, Sendable {
        case newSource = "new-source", bareCommit = "bare-commit", mayHideCode = "may-hide-code", notLookedAt = "not-looked-at"
    }

    /// Nothing for a folder on this Mac.
    var source: Source?
    var skills: [Skill]
    var trust: [Doubt]?
}

/// One answer about a source, and the words that add exactly what it told.
nonisolated struct Offered: Hashable, Sendable {
    var said: String
    var offer: Offer
    var confirm: [String]?
}
