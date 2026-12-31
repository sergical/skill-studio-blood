import Foundation
import Observation

/// Where the skills are from, and which of them have a newer version there.
@Observable
final class Sources {
    private let library: Library
    private(set) var all: [Source] = []
    private(set) var hasRead = false
    private(set) var trouble: Trouble?
    /// The newest answer of the sources. It stays while they are asked again, and when that fails.
    private(set) var newer: Newer?
    private(set) var newerTrouble: Trouble?
    private var states: [Source.ID: Newer.Entry] = [:]
    /// What was here when the sources were asked.
    private var asked: Set<Source> = []
    private var looking: Task<Void, Never>?
    /// The one that the person chose, or that a change is shown at.
    var chosen: Source.ID?

    /// How long an answer of the sources is good for.
    static let age = Duration.seconds(6 * 3600)

    init(library: Library) { self.library = library }

    var isLooking: Bool { looking != nil }
    var source: Source? { all.first { $0.id == chosen } ?? all.first }
    /// When they were asked.
    var checked: Date? { newer.flatMap { try? Date($0.checked, strategy: .iso8601) } }

    func state(of source: Source) -> Newer.Entry? { states[source.id] }
    func newer(of source: Source) -> [Newer.One] { states[source.id]?.skills.filter { $0.state == .newer } ?? [] }

    func read() async {
        do throws(Trouble) {
            let told = try await library.sources()
            (all, hasRead, trouble) = (sorted(told.sources), true, nil)
            // After an update, an undo or a removal the old answer is about files that are not here any more.
            let now = Set(all)
            if newer != nil, now != asked {
                for source in now.subtracting(asked) { states[source.id] = nil }
                asked = now
                Task { await look() }
            }
        } catch { trouble = error }
    }

    /// Asks every source what it has now. It needs the network, so it is asked when the person presses, and every few hours.
    func look() async {
        let task = looking ?? Task {
            do throws(Trouble) {
                // An answer about files that were changed while the sources were asked is an old one.
                var (before, told) = (Set(try await library.sources().sources), try await library.newer())
                for _ in 1...3 {
                    let now = Set(try await library.sources().sources)
                    if now == before { break }
                    (before, told) = (now, try await library.newer())
                }
                asked = before
                (newer, newerTrouble) = (told, nil)
                // A source whose skills are held at two versions has an entry for each.
                states = Dictionary(told.sources.map { ($0.id, $0) }) { one, other in
                    var both = one
                    both.skills += other.skills
                    both.why = one.why ?? other.why
                    return both
                }
                all = sorted(all)
            } catch { newerTrouble = error }
            looking = nil
        }
        looking = task
        await task.value
    }

    /// Asks again whenever the last answer is old, for as long as the window is open.
    func keepLooking() async {
        while !Task.isCancelled {
            await look()
            do { try await Task.sleep(for: Self.age) } catch { return }
        }
    }

    /// Those with something newer come first.
    private func sorted(_ sources: [Source]) -> [Source] {
        sources.sorted { one, other in
            let (a, b) = (newer(of: one).isEmpty, newer(of: other).isEmpty)
            if a != b { return b }
            let order = one.name.localizedStandardCompare(other.name)
            return order == .orderedSame ? (one.installer, one.repo ?? "") < (other.installer, other.repo ?? "") : order == .orderedAscending
        }
    }
}
