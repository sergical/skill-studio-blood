import Foundation

/// What `add SOURCE --preview` answers: the skills of a git repo, or for a folder on this Mac what would come of it.
nonisolated struct Offer: Decodable, Hashable, Sendable {
    struct Source: Decodable, Hashable, Sendable {
        /// `owner/repo` on GitHub, else the address.
        var name: String
        var commit: String
    }

    struct Scripts: Decodable, Hashable, Sendable {
        struct Line: Decodable, Hashable, Sendable { var file: String }
        var mayHide: [Line], notLookedAt: [Line]

        private enum CodingKeys: String, CodingKey { case mayHide = "may_hide", notLookedAt = "not_looked_at" }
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
        var scripts: Scripts?

        var id: String { inside ?? name }
        /// As `add` takes it: a word without `/` would be a name.
        var asked: String { id.contains("/") ? id : "./" + id }

        private enum CodingKeys: String, CodingKey { case name, about, inside, canAdd = "can_add", why, here, blocked, scripts }
    }

    /// Why `add` takes a word of trust.
    enum Doubt: String, Decodable, Sendable {
        case newSource = "new-source", bareCommit = "bare-commit", mayHideCode = "may-hide-code", notLookedAt = "not-looked-at"
    }

    /// Nothing for a folder on this Mac.
    var source: Source?
    var skills: [Skill]
    var trust: [Doubt]

    private enum Key: String, CodingKey { case source, skills, trust, offered }

    init(from decoder: any Decoder) throws {
        let fields = try decoder.container(keyedBy: Key.self)
        source = try fields.decodeIfPresent(Source.self, forKey: .source)
        skills = source == nil ? try fields.decodeIfPresent([Skill].self, forKey: .offered) ?? [] : try fields.decode([Skill].self, forKey: .skills)
        let asked = source == nil ? [] : try fields.decode([Doubt].self, forKey: .trust)
        // For a folder, and for a skill that is here and only gets a link, the program asks for no word of trust, and still what a script may hide is to be seen.
        let seen: [Doubt] = (skills.contains { $0.scripts?.mayHide.isEmpty == false } ? [.mayHideCode] : []) + (skills.contains { $0.scripts?.notLookedAt.isEmpty == false } ? [.notLookedAt] : [])
        trust = asked + seen.filter { !asked.contains($0) }
    }
}

/// One answer about a source, and the words that add exactly what it told.
nonisolated struct Offered: Hashable, Sendable {
    var said: String
    var offer: Offer
    var confirm: [String]?
}
