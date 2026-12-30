import Foundation
import Observation

/// How often skills were used in the last 30 days, and which of it the person looks at.
///
/// The program counts, and only when it is asked: when this screen is opened, when the person comes back to the window or a new day begins while it is
/// open, and once after the start while no agent is known to have a history, so that the sidebar can tell whether there is something to show.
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
    /// Of the chosen day, or of all.
    private(set) var tally = Month.Tally()
    private var counting: Task<Void, Never>?
    /// Whether the count that runs may miss what was asked for since it began.
    private var isDue = false
    /// Whether only Home or the page of an agent waits for the count that runs.
    private var isForHome = false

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

    /// Counts what is new. There is one count at a time, and who asks meanwhile waits for that one. With `again` one more follows it, however often that was asked.
    func count(again: Bool = false, forHome: Bool = false) async {
        // One that was stopped has no numbers for who asks now.
        while let counting, counting.isCancelled { await counting.value }
        isForHome = forHome && (isForHome || !isCounting)
        if again { askAgain() }
        let count = counting ?? Task {
            repeat {
                isDue = false
                do throws(Trouble) {
                    told = try await library.count()
                    trouble = nil
                    group()
                    sum()
                } catch { if !Task.isCancelled { trouble = error } }
            } while isDue && !Task.isCancelled
            counting = nil
        }
        counting = count
        await count.value
    }

    /// One more count follows the one that runs, if one does.
    func askAgain() { if isCounting { isDue = true } }

    /// Stops the count that runs, if nothing but Home or the page of an agent waits for it.
    func leaveHome() { if isForHome { counting?.cancel() } }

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
        (byAgent, skillsByAgent) = ([:], [:])
        for agent in told.agents where agent.hasHistory {
            let month = Month(told, .init(agent: agent.id))
            let tally = month.tally(of: nil)
            byAgent[agent.id] = tally.found.formatted() + (month.days.allSatisfy(\.isWhole) ? "" : "+")
            skillsByAgent[agent.id] = tally.skills
        }
    }

    private func group() {
        month = told.map { Month($0, lens) } ?? Month()
        if chosen == nil { day = nil }
        tally = month.tally(of: day)
    }
}
