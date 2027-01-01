import Foundation
import Observation

/// How often skills were used in the last 30 days, and which of it the person looks at.
///
/// The program counts, and only when it is asked. This is the one place that asks it.
@Observable
final class Activity {
    private let library: Library
    /// The newest count. It stays while the next one runs, and when that fails.
    private(set) var told: Uses?
    private(set) var trouble: Trouble?
    private(set) var month = Month()
    /// Of all 30 days and all agents, whatever is looked at.
    private(set) var whole = Month.Tally()
    /// How many uses were found of each agent that left a history, with a plus when there may be more.
    private(set) var byAgent: [Agent.ID: String] = [:]
    /// Which skills those were, the most used first.
    private(set) var skillsByAgent: [Agent.ID: [Month.SkillRow]] = [:]
    /// The last sessions of each that used a skill.
    private(set) var sessionsByAgent: [Agent.ID: [Uses.Session]] = [:]
    /// Of the chosen day, or of all.
    private(set) var tally = Month.Tally()
    private var counting: Task<Void, Never>?
    /// How often numbers were asked for.
    private var asked = 0

    var lens = Month.Lens() { didSet { if lens != oldValue { group() } } }
    /// Nothing for all 30 days.
    var day: Month.Day.ID? { didSet { if day != oldValue { tally = month.tally(of: day) } } }

    /// Whether also the skills after the most used ones are shown.
    var showsAll = false

    init(library: Library) {
        self.library = library
    }

    var isCounting: Bool { counting != nil }
    /// When the newest count was made, as the program says.
    var counted: Date? { told?.countedAt }
    /// Why the last count failed, and from when the numbers are that are still shown.
    var said: String? { trouble.map { "\($0.words)\(counted.map { " These are the numbers from \($0.formatted(date: Calendar.current.isDateInToday($0) ? .omitted : .abbreviated, time: .shortened))." } ?? "")" } }
    var chosen: Month.Day? { month.days.first { $0.id == day } }

    /// By the newest count, or before the first one by what the list tells of one from before.
    var heard: [Uses.Heard] { told?.agents ?? library.heard }

    /// Whether some agent has a history here, or a use was found.
    var hasSomething: Bool { told?.uses.isEmpty == false || heard.contains(where: \.hasHistory) }
    /// Whether the sidebar names this screen. A count that failed is said here too.
    var isOffered: Bool { hasSomething || trouble != nil }

    /// Those of which nothing is known, of the agents that are looked at.
    var unheard: [Uses.Heard] { heard.filter { ($0.why != nil) && (lens.agent == nil || lens.agent == $0.id) } }

    /// A count made with earlier permissions must never fill the new view, even if the next count fails.
    func clear() {
        counting?.cancel()
        counting = nil
        (told, trouble, lens, day, whole, byAgent, skillsByAgent, sessionsByAgent) = (nil, nil, .init(), nil, .init(), [:], [:], [:])
        group()
    }

    /// Brings numbers from after this call. There is one count at a time, and one that has begun before the call is followed by one more, for all who asked meanwhile.
    /// Only a change of agents or permission stops it. Otherwise the next one would have to begin again.
    func count() async {
        guard !library.historyAgents.isEmpty else { return }
        asked += 1
        let count = counting ?? Task {
            var answered = 0
            while answered != asked {
                answered = asked
                do throws(Trouble) {
                    let result = try await library.count()
                    guard !Task.isCancelled else { return }
                    told = result
                    trouble = nil
                    group()
                    sum()
                } catch {
                    guard !Task.isCancelled else { return }
                    trouble = error
                }
            }
            counting = nil
        }
        counting = count
        await count.value
    }

    /// Returns when nothing is counted.
    func counted() async { await counting?.value }

    /// Goes some days on in the calendar, as the arrow keys do. The first press chooses the last day.
    func step(_ by: Int) {
        guard let last = month.days.indices.last else { return }
        let now = month.days.firstIndex { $0.id == day }
        let next = now.map { $0 + by } ?? last
        if month.days.indices.contains(next) { day = month.days[next].id }
    }

    private func sum() {
        guard let told else { return }
        whole = Month(told, .init()).tally(of: nil)
        (byAgent, skillsByAgent, sessionsByAgent) = ([:], [:], [:])
        for agent in told.agents where agent.hasHistory {
            let month = Month(told, .init(agent: agent.id))
            let tally = month.tally(of: nil)
            byAgent[agent.id] = tally.found.formatted() + (month.days.allSatisfy(\.isWhole) ? "" : "+")
            skillsByAgent[agent.id] = tally.skills
            sessionsByAgent[agent.id] = told.sessions(of: agent.id, 8)
        }
    }

    private func group() {
        month = told.map { Month($0, lens) } ?? Month()
        if chosen == nil { day = nil }
        tally = month.tally(of: day)
    }
}
