import Foundation
import Observation

/// How often skills were used in the last 30 days, and which of it the person looks at.
///
/// The program counts, and only when it is asked: when this screen is opened, when the person comes back to the window while it is open, and once
/// after the start while no agent is known to have a history, so that the sidebar can tell whether there is something to show.
@Observable
final class Activity {
    private let library: Library
    /// The newest count. It stays while the next one runs, and when that fails.
    private(set) var told: Uses?
    /// When it was made.
    private(set) var counted: Date?
    private(set) var trouble: Trouble?
    private(set) var month = Month()
    /// Of the chosen day, or of all.
    private(set) var tally = Month.Tally()
    private var counting: Task<Void, Never>?

    var lens = Month.Lens() { didSet { if lens != oldValue { group() } } }
    /// Nothing for all 30 days.
    var day: Month.Day.ID? { didSet { if day != oldValue { tally = month.tally(of: day) } } }

    /// Whether also the skills after the most used ones are shown.
    var showsAll = false

    init(library: Library) {
        self.library = library
    }

    var isCounting: Bool { counting != nil }
    var chosen: Month.Day? { month.days.first { $0.id == day } }

    /// By the newest count, or before the first one by what the list tells of one from before.
    var heard: [Uses.Heard] { told?.agents ?? library.heard }

    /// Whether some agent has a history that can be counted, or a use was found.
    var hasSomething: Bool { told?.uses.isEmpty == false || heard.contains { $0.since != nil } }

    /// Those of which nothing is known, of the agents that are looked at.
    var unheard: [Uses.Heard] { heard.filter { ($0.why != nil) && (lens.agent == nil || lens.agent == $0.id) } }

    /// Counts what is new. There is one count at a time, and who asks meanwhile waits for that one.
    func count() async {
        let count = counting ?? Task {
            do throws(Trouble) {
                let new = try await library.count()
                (counted, trouble) = (.now, nil)
                if new != told {
                    told = new
                    group()
                }
            } catch { trouble = error }
            counting = nil
        }
        counting = count
        await count.value
    }

    /// Goes some days on in the calendar, as the arrow keys do. The first press chooses the last day.
    func step(_ by: Int) {
        guard let last = month.days.indices.last else { return }
        let now = month.days.firstIndex { $0.id == day }
        let next = now.map { $0 + by } ?? last
        if month.days.indices.contains(next) { day = month.days[next].id }
    }

    private func group() {
        month = told.map { Month($0, lens) } ?? Month()
        if chosen == nil { day = nil }
        tally = month.tally(of: day)
    }
}
