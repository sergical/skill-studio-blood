import Foundation
import Observation

/// What needs the person, and beside it what is worth changing, or on the page of one agent how its list of skills stands.
///
/// The program finds all of it, and only while it is shown. It is asked one question after another, again after each change of this window and each look.
@Observable
final class Home {
    enum Page: Hashable {
        case all, agent(Agent.ID)

        var agent: Agent.ID? { if case .agent(let agent) = self { agent } else { nil } }
    }

    /// How the list of one agent stands. Without a limit `said` tells why none is known.
    struct Room {
        var agent: Agent.ID
        var limit: Limit?
        var said: String
        var next: [Past.Way]
    }

    /// All problems with one reason, one unfinished change, one advice, or what can be done about the list of an agent.
    enum Item: Identifiable, Hashable {
        case change(Past)
        case need([Problem])
        case advice(Advised.Advice)
        case room(Agent.ID, [Past.Way])

        var id: String {
            switch self {
            case .change(let change): "change \(change.id)"
            case .need(let problems): "\(problems[0].kind) \(problems[0].say)"
            case .advice(let advice): "advice \(advice.name)"
            case .room(let agent, _): "room \(agent)"
            }
        }

        /// What the program offers for all of it. For skills with a command each, that stands beside their names.
        var ways: [Past.Way] {
            switch self {
            case .change(let change): change.next
            case .need(let problems): problems.allSatisfy { $0.next == problems[0].next } ? problems[0].next : []
            case .advice(let advice): [advice.next]
            case .room(_, let ways): ways
            }
        }

        /// The skills whose names go with a press on it. A command for many skills at once names none.
        var names: [String] {
            switch self {
            case .change, .room: []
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

        /// What a press on one of its commands is known by, on the page of this agent or else on Home.
        func place(of way: Past.Way, on agent: Agent.ID?) -> Library.Place {
            if case .change(let change) = self { .change(change.id) } else { .offer(way.args, agent) }
        }

        /// All such places, each once.
        func places(on agent: Agent.ID?) -> [Library.Place] {
            switch self {
            case .change(let change): [.change(change.id)]
            case .need(let problems): Array(Set(problems.flatMap(\.next).filter { !$0.args.isEmpty }.map { .offer($0.args, agent) }))
            case .advice(let advice): [.offer(advice.next.args, agent)]
            case .room(_, let ways): ways.filter { !$0.args.isEmpty }.map { .offer($0.args, agent) }
            }
        }

        /// What "Copy for an Agent" copies. Nothing for what is no problem.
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
    private var room: Room?
    /// Whether the problems were told at all.
    private(set) var hasRead = false
    private(set) var trouble: Trouble?
    /// The row that is chosen.
    var chosen: Item.ID?
    /// Whether all advice is shown, and not only the first few.
    var showsAll = false

    /// What of it is on the screen, if any. Leaving it stops the question that runs, and what comes next is read before anything in it can be pressed.
    @ObservationIgnored var page: Page? = .all {
        didSet {
            guard page != oldValue else { return }
            calls += 1
            giveUp()
        }
    }
    /// What had happened when each part was asked for, and what has happened now.
    private var knownNeeds: [Int] = []
    /// The same for all of the page: advice, or the room of an agent.
    private var knownAll: [Int] = []
    private var now: [Int] { [library.moment.changes, library.moment.looks, calls] }
    private var calls = 0
    /// Whether uses are to be counted, or a count was asked for whose end was not waited for.
    private var isCountDue = false
    private var reading: Task<Void, Never>?
    /// Gives up the question that has no answer yet.
    private var giveUp: () -> Void = {}

    init(library: Library, history: History, count: @escaping () async -> Void) {
        (self.library, self.history, self.count) = (library, history, count)
    }

    /// What did not finish comes first, and then the problems.
    var needs: [Item] { history.unfinished.map(Item.change) + Self.together(problems) }

    /// How the list of this agent stands, once that was told.
    func room(of agent: Agent.ID) -> Room? { room?.agent == agent ? room : nil }

    /// The problems that name this agent, but for its list, of which its room tells.
    func needs(of agent: Agent.ID) -> [Item] { Self.together(problems.filter { $0.kind != "list" && $0.agents.contains(agent) }) }

    /// In the program's order, those with one reason together.
    private static func together(_ problems: [Problem]) -> [Item] {
        var groups: [(String, [Problem])] = []
        for problem in problems {
            let id = Item.need([problem]).id
            if let at = groups.firstIndex(where: { $0.0 == id }) { groups[at].1.append(problem) } else { groups.append((id, [problem])) }
        }
        return groups.map { .need($0.1) }
    }
    var advice: [Item] { advised?.advice.map(Item.advice) ?? [] }
    var row: Item? { (needs + advice).first { $0.id == chosen } }

    /// Whether what is shown may be from before. Then nothing can be pressed.
    var isResting: Bool { trouble != nil || knownNeeds != now }
    var isAdviceResting: Bool { isResting || knownAll != now }

    /// The agents whose newest list had no room for all.
    var full: Set<Agent.ID> { Set(problems.filter { $0.kind == "list" }.flatMap(\.agents)) }

    /// What the program says of that for one agent.
    func fullness(of agent: Agent.ID) -> Problem? { problems.first { $0.kind == "list" && $0.agents.contains(agent) } }

    /// Reads all as it is after this call, also when uses are to be counted first. The problems do not wait for that count, which can take minutes the first time.
    func read(counting: Bool = false) async {
        if counting { isCountDue = true }
        calls += 1
        giveUp()
        let task = reading ?? Task {
            while page != nil, knownAll != now, !library.isBusy { await readOnce() }
            reading = nil
        }
        reading = task
        await task.value
    }

    private func readOnce() async {
        let (asked, page) = (now, page)
        if knownNeeds != asked {
            let answer = await ask { () async throws(Trouble) in try await self.library.problems() }
            guard asked == now, !library.isBusy else { return }
            switch answer {
            case .success(let told): (problems, hasRead, trouble) = (told, true, nil)
            case .failure(let error): trouble = error
            }
            knownNeeds = asked
        }
        if case .agent(let agent) = page, trouble == nil {
            let answer = await ask { () async throws(Trouble) in try await self.library.limit(of: agent) }
            guard asked == now, !library.isBusy else { return }
            switch answer {
            case .success(let told): room = Room(agent: agent, limit: told.content, said: told.said, next: told.next)
            case .failure(.refused(let why)): room = Room(agent: agent, limit: nil, said: why, next: [])
            case .failure(let error): trouble = error
            }
            // A count can take minutes, and none of it goes into the limit.
            if trouble == nil { knownAll = asked }
        }
        if isCountDue {
            await counted()
            guard asked == now else { return }
            isCountDue = false
        }
        if page == .all, trouble == nil {
            let answer = await ask { () async throws(Trouble) in try await self.library.advice() }
            guard asked == now, !library.isBusy else { return }
            switch answer {
            case .success(let told): (advised, remark) = (told.content, told.said)
            case .failure(let error): trouble = error
            }
        }
        knownAll = asked
    }

    /// Returns when the uses are counted, or when nobody here waits for that any more. The count is not only for this page.
    private func counted() async {
        await withCheckedContinuation { waiting in
            var waiting: CheckedContinuation<Void, Never>? = waiting
            func end() {
                waiting?.resume()
                waiting = nil
            }
            giveUp = end
            Task {
                await count()
                end()
            }
        }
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
        if !way.args.isEmpty, !rests(item) { library.take(way, about: names, on: page?.agent) }
    }

    /// Whether a button of this row can be pressed.
    func rests(_ item: Item) -> Bool {
        switch item {
        case .change: history.isResting
        case .need: isResting
        case .advice, .room: isAdviceResting
        }
    }
}
