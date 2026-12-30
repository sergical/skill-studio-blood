import Foundation
import Observation

/// The changes of the past, the newest first.
///
/// The program judges each of them anew each time, so only the newest are asked for, with every older one that did not finish, and more when the person
/// comes to the end. It is asked again after every change of this window and every look.
@Observable
final class History {
    private let library: Library
    private var limit: Int
    /// The limit that the rows were read with.
    private var knownLimit = 0
    private(set) var changes: [Past] = []
    /// Whether an answer came at all.
    private(set) var hasRead = false
    private(set) var trouble: Trouble?
    /// What had happened when the rows were asked for, and what has happened now.
    private var known: [Int] = []
    private var now: [Int] { [library.moment.changes, library.moment.looks, calls] }
    private var calls = 0
    private var reading: Task<Void, Never>?
    /// The question that has no answer yet.
    private var asking: Task<Result<[Past], Trouble>, Never>?

    init(library: Library, limit: Int = 50) {
        (self.library, self.limit) = (library, limit)
    }

    /// Whether the sidebar names it.
    var isOffered: Bool { !changes.isEmpty || trouble != nil }
    var unfinished: [Past] { changes.filter { $0.state == .unfinished } }
    /// Whether there may be older ones.
    var hasMore: Bool { hasRead && changes.count >= knownLimit }
    /// Whether the rows may be those from before. Then nothing can be pressed in them.
    var isResting: Bool { trouble != nil || known != now }

    /// Reads them as they are after this call. A question that something overtook is given up. While this window changes something there is none: its end calls for it again.
    func read() async {
        calls += 1
        asking?.cancel()
        let task = reading ?? Task {
            while known != now, !library.isBusy {
                let (asked, limit) = (now, limit)
                let question = Task { () -> Result<[Past], Trouble> in
                    do throws(Trouble) { return .success(try await library.history(limit: limit)) } catch { return .failure(error) }
                }
                asking = question
                let answer = await question.value
                guard asked == now, !library.isBusy else { continue }
                switch answer {
                case .success(let told): (changes, knownLimit, hasRead, trouble) = (told, limit, true, nil)
                case .failure(let error): trouble = error
                }
                known = asked
            }
            reading = nil
        }
        reading = task
        await task.value
    }

    /// The person came to the last row, maybe while the rows are read again. Then that reading is given up for one with more.
    func readMore() async {
        guard hasMore, limit == knownLimit else { return }
        limit *= 2
        await read()
    }

    /// Whether the program offers to take this change back, by the rows.
    func offersUndo(of change: Past.ID) -> Bool {
        changes.first { $0.id == change }?.next.contains { $0.args == ["undo", change] } ?? false
    }

    /// Does what the program offered for a change.
    func take(_ way: Past.Way, of change: Past) {
        if !isResting { library.take(way, of: change) }
    }
}
