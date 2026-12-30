import Foundation
import Observation

/// What needs the person, and what is worth changing.
///
/// The program finds both, and only while they are shown. It is asked one question after another, again after each change of this window and each look.
@Observable
final class Home {
    /// All problems with one reason, one unfinished change, or one advice.
    enum Item: Identifiable, Hashable {
        case change(Past)
        case need([Problem])
        case advice(Advised.Advice)

        var id: String {
            switch self {
            case .change(let change): "change \(change.id)"
            case .need(let problems): "\(problems[0].kind) \(problems[0].say)"
            case .advice(let advice): "advice \(advice.name)"
            }
        }

        /// What the program offers for all of it. For skills with a command each, that stands beside their names.
        var ways: [Past.Way] {
            switch self {
            case .change(let change): change.next
            case .need(let problems): problems.allSatisfy { $0.next == problems[0].next } ? problems[0].next : []
            case .advice(let advice): [advice.next]
            }
        }

        /// The skills whose names go with a press on it. A command for many skills at once names none.
        var names: [String] {
            switch self {
            case .change: []
            case .need(let problems): problems.count == 1 ? problems.compactMap(\.name) : []
            case .advice(let advice): [advice.name]
            }
        }

        /// One command, and the skills it is for.
        struct Offer: Hashable {
            var way: Past.Way
            var names: [String]
            /// Where a name comes twice in the row, the folder of this one.
            var folder: String?

            /// The program's words with the name in them, for where the name does not stand beside it.
            var title: String {
                guard names.count == 1, let name = names.first else { return way.say }
                let short = name.count > 40 ? name.prefix(40) + "…" : name[...]
                let words = way.say.split(separator: " ")
                let said = words.contains("it") ? words.map { $0 == "it" ? short : $0 }.joined(separator: " ") : "\(way.say): \(short)"
                return said + (folder.map { " in \($0)" } ?? "")
            }
        }

        /// All that can be pressed in its row.
        var offers: [Offer] {
            let all = if case .need(let problems) = self, ways.isEmpty {
                problems.flatMap { problem in problem.next.map { Offer(way: $0, names: [problem.name].compactMap(\.self), folder: twinFolder(problem)) } }
            } else {
                ways.map { Offer(way: $0, names: names) }
            }
            return all.filter { !$0.way.args.isEmpty }
        }

        /// The folder of a skill whose name another one in this row has too.
        func twinFolder(_ problem: Problem) -> String? {
            guard case .need(let problems) = self, let name = problem.name, problems.count(where: { $0.name == name }) > 1 else { return nil }
            return problem.at.first.map { $0.hasSuffix("/SKILL.md") ? String($0.dropLast(9)) : $0 }
        }

        /// Where a press on one of its commands is known by.
        func place(of way: Past.Way) -> Library.Place {
            if case .change(let change) = self { .change(change.id) } else { .offer(way.args) }
        }

        /// All such places, each once.
        var places: [Library.Place] {
            switch self {
            case .change(let change): [.change(change.id)]
            case .need(let problems): Array(Set(problems.flatMap(\.next).filter { !$0.args.isEmpty }.map { .offer($0.args) }))
            case .advice(let advice): [.offer(advice.next.args)]
            }
        }

        /// What "Copy for an Agent" copies. Nothing for an advice, which is no problem.
        var prompt: String? { Prompt.text(self) }
    }

    private let library: Library
    private let history: History
    /// Counts what is new of the uses, which advice goes by.
    private let count: () async -> Void

    private(set) var problems: [Problem] = []
    private(set) var advised: Advised?
    /// What the program said beside the advice, which tells why there can be none.
    private(set) var remark = ""
    /// Whether the problems were told at all.
    private(set) var hasRead = false
    private(set) var trouble: Trouble?
    /// The row that is chosen.
    var chosen: Item.ID?
    /// Whether all advice is shown, and not only the first few.
    var showsAll = false

    /// Whether it is on the screen. Leaving it stops the question that runs.
    @ObservationIgnored var isShown = true {
        didSet {
            guard !isShown, reading != nil else { return }
            calls += 1
            giveUp()
        }
    }
    /// What had happened when each part was asked for, and what has happened now.
    private var knownNeeds: [Int] = []
    private var knownAdvice: [Int] = []
    private var now: [Int] { [library.moment.changes, library.moment.looks, calls] }
    private var calls = 0
    private var isCountDue = false
    private var reading: Task<Void, Never>?
    /// Gives up the question that has no answer yet.
    private var giveUp: () -> Void = {}

    init(library: Library, history: History, count: @escaping () async -> Void) {
        (self.library, self.history, self.count) = (library, history, count)
    }

    /// What did not finish comes first, and then the problems in the program's order, those with one reason together.
    var needs: [Item] {
        var groups: [(String, [Problem])] = []
        for problem in problems {
            let id = Item.need([problem]).id
            if let at = groups.firstIndex(where: { $0.0 == id }) { groups[at].1.append(problem) } else { groups.append((id, [problem])) }
        }
        return history.unfinished.map(Item.change) + groups.map { .need($0.1) }
    }
    var advice: [Item] { advised?.advice.map(Item.advice) ?? [] }
    var row: Item? { (needs + advice).first { $0.id == chosen } }

    /// Whether what is shown may be from before. Then nothing can be pressed.
    var isResting: Bool { trouble != nil || knownNeeds != now }
    var isAdviceResting: Bool { isResting || knownAdvice != now }

    /// The agents whose newest list had no room for all.
    var full: Set<Agent.ID> { Set(problems.filter { $0.kind == "list" }.flatMap(\.agents)) }

    /// Reads all as it is after this call, also when uses are to be counted first. The problems do not wait for that count, which can take minutes the first time.
    func read(counting: Bool = false) async {
        if counting { isCountDue = true }
        calls += 1
        giveUp()
        let task = reading ?? Task {
            while isShown, knownAdvice != now, !library.isBusy { await readOnce() }
            reading = nil
        }
        reading = task
        await task.value
    }

    private func readOnce() async {
        let asked = now
        if knownNeeds != asked {
            let answer = await ask { () async throws(Trouble) in try await self.library.problems() }
            guard asked == now, !library.isBusy else { return }
            switch answer {
            case .success(let told): (problems, hasRead, trouble) = (told, true, nil)
            case .failure(let error): trouble = error
            }
            knownNeeds = asked
        }
        if isCountDue {
            isCountDue = false
            await count()
            guard asked == now, isShown else { return }
        }
        if trouble == nil {
            let answer = await ask { () async throws(Trouble) in try await self.library.advice() }
            guard asked == now, !library.isBusy else { return }
            switch answer {
            case .success(let told): (advised, remark) = (told.content, told.said)
            case .failure(let error): trouble = error
            }
        }
        knownAdvice = asked
    }

    private func ask<Told: Sendable>(_ question: @escaping () async throws(Trouble) -> Told) async -> Result<Told, Trouble> {
        let task = Task { () -> Result<Told, Trouble> in
            do throws(Trouble) { return .success(try await question()) } catch { return .failure(error) }
        }
        giveUp = { task.cancel() }
        return await task.value
    }

    /// Does what the program offered. `about` are the skills it is for.
    func take(_ way: Past.Way, of item: Item, about names: [String] = []) {
        if case .change(let change) = item { return history.take(way, of: change) }
        let isAdvice = if case .advice = item { true } else { false }
        if !way.args.isEmpty, !(isAdvice ? isAdviceResting : isResting) { library.take(way, about: names) }
    }

    /// Whether a button of this row can be pressed.
    func rests(_ item: Item) -> Bool {
        switch item {
        case .change: history.isResting
        case .need: isResting
        case .advice: isAdviceResting
        }
    }
}
