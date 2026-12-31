import Foundation

/// What narrows the skills of a shelf, in the list and in the grid alike. All of it goes by what the program told of each skill.
struct Filters: Equatable {
    enum Source: Hashable { case named(String), byHand }
    enum Folder: Hashable { case wholeMac, repo(String) }

    /// Each of them is in the name or in the description.
    var words = ""
    var want: Want?
    /// Skills that it loads, and with `want` those that stand so for it.
    var agent: Agent.ID?
    var source: Source?
    var folder: Folder?
    var isUnused = false
    var hasProblem = false

    var isOn: Bool { self != Filters() }
    /// Whether anything but the words narrows it, which stand in their field.
    var hasMore: Bool { self != Filters(words: words) }

    /// What is on, as it is said to the person.
    func told(_ name: (Agent.ID) -> String) -> [String] {
        var all: [String] = []
        if let want { all.append(want.title) }
        if let agent { all.append(name(agent)) }
        switch source {
        case .named(let source): all.append("from \(source)")
        case .byHand: all.append("made by hand")
        case nil: break
        }
        switch folder {
        case .wholeMac: all.append("for the whole Mac")
        case .repo(let path): all.append("in \((path as NSString).lastPathComponent)")
        case nil: break
        }
        if isUnused { all.append("not used in 30 days") }
        if hasProblem { all.append("with a problem") }
        return all
    }
}

/// How the rows are sorted. What is not known comes last, as in `list --sort`.
enum Order: CaseIterable {
    case name, lastUse, uses

    var title: String {
        switch self {
        case .name: "Name"
        case .lastUse: "Last use"
        case .uses: "Uses in 30 days"
        }
    }

    /// `rows` come by name, and those that are equal stay so. The uses are those by this agent, or by all.
    func sorted(_ rows: [Skill], by agent: Agent.ID?) -> [Skill] {
        switch self {
        case .name: rows
        case .lastUse: ranked(rows) { $0.record?.used(by: agent).map { $0.last ?? "0" } ?? "" }
        case .uses: ranked(rows) { $0.record?.used(by: agent)?.sessions ?? -1 }
        }
    }

    private func ranked<Key: Comparable>(_ rows: [Skill], _ key: (Skill) -> Key) -> [Skill] {
        rows.enumerated().map { (at: $0.offset, skill: $0.element, key: key($0.element)) }.sorted { ($1.key, $0.at) < ($0.key, $1.at) }.map(\.skill)
    }

    /// What a row tells of it, or nothing for its name.
    func words(_ skill: Skill, by agent: Agent.ID?) -> String? {
        guard self != .name else { return nil }
        guard let used = skill.record?.used(by: agent) else { return "Not known" }
        return self == .uses ? used.sessions.formatted() : used.last.map { Self.day($0) } ?? "Not used"
    }

    /// The day in 2026-12-28T09:15:00+01:00 as the person writes it. It is that day wherever the Mac is now.
    static func day(_ time: String) -> String {
        let style = Date.ISO8601FormatStyle(timeZone: .current).year().month().day()
        return (try? Date(String(time.prefix(10)), strategy: style))?.formatted(date: .abbreviated, time: .omitted) ?? time
    }
}
