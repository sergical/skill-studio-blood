import Foundation

/// Who put skills here, as `sources` tells it.
nonisolated struct Source: Decodable, Identifiable, Hashable, Sendable {
    struct Held: Decodable, Hashable, Sendable {
        var name: String
        var installed: Bool?
        var folders: [String]?
        /// Skills of one source can be held at different versions.
        var at: At
    }

    struct At: Decodable, Hashable, Sendable { var pin: String?, commit: String?, version: String? }

    /// One source can stand in the records of two installers, and in those of a repo.
    struct ID: Hashable, Sendable { var installer: String, name: String, address: String?, repo: String?, scope: String? }

    var installer: String
    var name: String
    var address: String?
    var repo: String?
    var scope: String?
    /// How a command takes this source and no other. Its name or its address can be those of a second one: by another installer, in another folder of the repo, or on another host.
    var asked: String
    var at: At
    /// Nothing when it is not known which skills a plugin has.
    var skills: [Held]?

    private enum CodingKeys: String, CodingKey { case installer, name, address, repo, scope, asked = "id", at, skills }

    var id: ID { ID(installer: installer, name: name, address: address, repo: repo, scope: scope) }
    /// Those that are on this Mac. A record can ask for one that was never put here.
    var here: [Held] { (skills ?? []).filter { $0.installed != false } }

    /// Who put it here, as a person knows it.
    var by: String {
        switch installer {
        case "npx-skills": "npx skills"
        case "claude-plugin": "Plugin of Claude Code"
        case "codex-plugin": "Plugin of Codex"
        case "claude-code": "Claude Code itself"
        case "skill-studio": "Skill Studio"
        default: installer
        }
    }

    /// Whether this app updates and removes what it brought. What a plugin brings only its agent does, with no way back.
    var isOurs: Bool { ["npx-skills", "dotagents", "skill-studio"].contains(installer) }
}

nonisolated struct SourceList: Decodable, Sendable {
    var sources: [Source]
    var unread: [SkillList.Unread]
}

/// What `outdated` answers: how the skills here stand to what their sources have now.
nonisolated struct Newer: Decodable, Sendable {
    struct Entry: Decodable, Sendable {
        var installer: String, name: String, address: String?, repo: String?, scope: String?
        /// Why it is not known.
        var why: String?
        var skills: [One]

        var id: Source.ID { Source.ID(installer: installer, name: name, address: address, repo: repo, scope: scope) }
    }

    struct One: Decodable, Hashable, Sendable {
        enum State: String, Decodable, Sendable { case same, newer, gone }

        var name: String
        /// Nothing when it is not known, and `why` says why.
        var state: State?
        var edited: Bool?
        var why: String?
    }

    var checked: String
    /// How many skills on this Mac have a newer version.
    var newer: Int
    var sources: [Entry]
}
