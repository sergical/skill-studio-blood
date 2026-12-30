import Foundation

/// The days of one count, for one agent or all and one kind of start or all. It groups what the program counted, and counts nothing itself.
nonisolated struct Month: Equatable, Sendable {
    /// Whose uses are looked at, and how they came about. Nothing stands for all.
    struct Lens: Hashable, Sendable {
        var agent: Agent.ID?
        var kind: Uses.Kind?
    }

    struct Day: Identifiable, Hashable, Sendable {
        /// As 2026-12-28.
        var id: String
        /// How many uses were found.
        var found: Int
        /// Whether these are all, so far. Not on a day before the known history of one of the agents begins, nor while something of it cannot be read.
        var isWhole: Bool

        /// The number, with a plus when there may be more. Nothing when none was found and nobody knows whether there was one.
        var words: String? { isWhole ? found.formatted() : found > 0 ? "\(found.formatted())+" : nil }
    }

    /// A name with its number of uses.
    struct Row: Identifiable, Hashable, Sendable {
        /// Empty when it is not known.
        var id: String
        var found: Int
    }

    /// A skill with its number of uses, and who used it where, the most often first.
    struct SkillRow: Identifiable, Hashable, Sendable {
        struct By: Hashable, Sendable {
            var agent: Agent.ID
            var place: String?
        }

        var id: String
        var found: Int
        var by: [By]

        /// The copy that was used, as far as it can be told: one that an agent which used it loads, of the repo it was used in before one for the whole Mac.
        /// Nothing when none of those agents loads a skill of this name.
        func copy(in skills: [Skill]) -> Skill.ID? {
            let named = skills.filter { $0.name == id }
            func loaded(by agent: Agent.ID) -> [Skill] { named.filter { $0.each.contains { $0.agent == agent && $0.loads } } }
            for one in by {
                let copies = loaded(by: one.agent)
                if let copy = copies.first(where: { $0.repo != nil && $0.repo == one.place }) ?? copies.first(where: { $0.repo == nil }) { return copy.id }
            }
            return by.lazy.compactMap { loaded(by: $0.agent).first }.first?.id
        }
    }

    /// One day, or all of them together.
    struct Tally: Equatable, Sendable {
        var found = 0
        /// By the hour of the last use in each session.
        var hours = [Int](repeating: 0, count: 24)
        /// The most used first.
        var skills: [SkillRow] = []
        var places: [Row] = []
    }

    private(set) var days: [Day] = []
    /// The day of the count, which was not over then.
    private(set) var today: Day.ID?
    private var uses: [Uses.Use] = []

    init() {}

    init(_ told: Uses, _ lens: Lens) {
        uses = told.uses.filter { (lens.agent == nil || $0.agent == lens.agent) && lens.kind.map($0.kinds.contains) ?? true }
        let found = Dictionary(uses.map { ($0.day, 1) }, uniquingKeysWith: +)
        today = told.to
        // An agent that left no history has no part in the numbers of the others. The window names it beside them.
        let heard = told.agents.filter { (lens.agent == nil || $0.id == lens.agent) && $0.hasHistory }
        days = Self.days(from: told.from, to: told.to).map { day in
            Day(id: day, found: found[day] ?? 0, isWhole: !heard.isEmpty && heard.allSatisfy { agent in !agent.mayHaveMore && agent.since.map { $0 <= day } ?? false })
        }
    }

    /// All uses of one day, or of all days.
    func tally(of day: Day.ID?) -> Tally {
        var tally = Tally()
        var (skills, places): ([String: [SkillRow.By: Int]], [String: Int]) = ([:], [:])
        for use in uses where day == nil || use.day == day {
            tally.found += 1
            tally.hours[use.hour] += 1
            skills[use.skill, default: [:]][SkillRow.By(agent: use.agent, place: use.place), default: 0] += 1
            places[use.place ?? "", default: 0] += 1
        }
        tally.skills = skills.map { name, by in
            SkillRow(id: name, found: by.values.reduce(0, +), by: by.sorted { ($1.value, $0.key.agent, $0.key.place ?? "") < ($0.value, $1.key.agent, $1.key.place ?? "") }.map(\.key))
        }.sorted { ($1.found, $0.id) < ($0.found, $1.id) }
        tally.places = places.map(Row.init).sorted { ($1.found, $0.id) < ($0.found, $1.id) }
        return tally
    }

    /// What a usual day is, everywhere in the window: the middle one of the other days with a use, by their number of uses. Only days that are over and whole tell it,
    /// and nothing does with fewer than five of them.
    func usual(beside day: Day.ID) -> Int? {
        let others = days.filter { $0.id != day && $0.id != today && $0.isWhole && $0.found > 0 }.map(\.found).sorted()
        return others.count < 5 ? nil : others[others.count / 2]
    }

    /// How a day compares to a usual one, when that is sure: today is not over, and a day that is not whole may have had more.
    func comparison(of day: Day) -> String? {
        guard let usual = usual(beside: day.id), day.found > 0 else { return nil }
        let times = Double(day.found) / Double(usual)
        if times >= 1.5 {
            let words = times.formatted(.number.precision(.fractionLength(0...1)).rounded(rule: day.isWhole ? .toNearestOrEven : .down))
            return "\(day.isWhole ? "" : "At least ")\(words) times a usual day"
        }
        guard day.isWhole, day.id != today else { return nil }
        return times <= 0.6 ? "Quieter than a usual day" : "About a usual day"
    }

    /// A day has no time zone. This calendar only counts them.
    static let calendar: Calendar = {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        calendar.firstWeekday = Calendar.current.firstWeekday
        return calendar
    }()

    static func date(_ day: Day.ID) -> Date? { try? Date(day, strategy: .iso8601.year().month().day()) }

    private static func days(from: Day.ID, to: Day.ID) -> [Day.ID] {
        guard let first = date(from), let last = date(to), first <= last else { return [] }
        let count = calendar.dateComponents([.day], from: first, to: last).day ?? 0
        return (0...count).compactMap { calendar.date(byAdding: .day, value: $0, to: first)?.formatted(.iso8601.year().month().day()) }
    }
}
