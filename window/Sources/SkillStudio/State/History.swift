import Foundation
import Observation

/// The changes of the past, the newest first: of all skills, or of those with one name.
///
/// The program judges each of them anew each time, so the newest come first and are shown at once, and then the rest. It is asked again after every change
/// of this window and every look, while somebody sees it.
@Observable
final class History {
    /// How many are asked for first.
    static let first = 50

    private let library: Library
    /// Of which skill, or nothing for all.
    private let name: String?
    private let limit: Int
    private(set) var changes: [Past] = []
    /// Whether an answer came at all.
    private(set) var hasRead = false
    private(set) var trouble: Trouble?
    /// The last change of this window that the rows know of.
    private var known = -1
    private var reading: Task<Void, Never>?
    /// Whether something changed since the reading that runs began.
    private var isDue = false
    /// Whether the next reading is of all of them.
    private var needsAll = false

    /// With a name only the newest few are read.
    init(library: Library, name: String? = nil, limit: Int = History.first) {
        (self.library, self.name, self.limit) = (library, name, limit)
    }

    /// Whether the sidebar names it.
    var isOffered: Bool { !changes.isEmpty || trouble != nil }
    var unfinished: [Past] { changes.filter { $0.state == .unfinished } }

    /// One reading at a time, and one more when this was called meanwhile. With `newest` the older ones are left as they were.
    func read(newest: Bool = false) async {
        if reading != nil { isDue = true }
        if !newest { needsAll = true }
        let task = reading ?? Task {
            repeat {
                isDue = false
                let newest = !needsAll
                needsAll = false
                await readOnce(newest: newest)
            } while isDue
            reading = nil
        }
        reading = task
        await task.value
    }

    private func readOnce(newest: Bool) async {
        let turn = library.changes
        do throws(Trouble) {
            let first = try await library.history(of: name, limit: limit)
            let isAll = first.count < limit || name != nil
            // Until the rest is there, what is older stays as it was. An ID begins with its time.
            let older = isAll ? [] : changes.filter { $0.id < first.last!.id }
            (changes, hasRead, trouble) = (first + older, true, nil)
            if !isAll, !newest { changes = try await library.history(of: nil, limit: nil) }
            if isAll || !newest { known = turn }
        } catch { trouble = error }
    }

    /// Whether this one is being changed, or was and has not been read again. Its buttons are then those from before.
    func isStale(_ change: Past) -> Bool {
        library.progress(at: .change(change.id)) != nil || library.turned[change.id].map { $0 > known } ?? false
    }

    /// Does what the program offered for a change.
    func take(_ way: Past.Way, of change: Past) {
        if !isStale(change) { library.take(way, of: change) }
    }
}
