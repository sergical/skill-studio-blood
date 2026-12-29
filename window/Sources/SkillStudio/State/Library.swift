import Foundation
import Observation

/// The skills exactly as the program last told them, and the changes it has not finished yet.
///
/// Nothing here guesses. A switch shows its new state only when the program has said so, and no state at all while
/// nobody knows it. A change that was started is followed until its program ends.
@Observable
final class Library {
    /// One switch: a skill, and one agent or all of them.
    struct Place: Hashable {
        var skill: Skill.ID
        var agent: Agent.ID?
    }

    /// What can be said about a switch now.
    enum Shown: Equatable {
        /// What the program told. Nothing when the agents differ, or when this one does not load the skill.
        case told(Want?)
        /// The program is still changing the skill, long after it was asked to stop.
        case working
        /// The program broke since it told, or could not read the skill's folder.
        case unknown

        var want: Want? { if case .told(let want) = self { want } else { nil } }
    }

    /// What the program said about a press that did not do all it should.
    struct Complaint: Equatable {
        var said: String
        /// What was not done, when the rest was.
        var left: [Change.Left] = []
        /// Takes back the part that was done.
        var undo: String?
    }

    /// The newest change the program told of, with what `undo` takes.
    struct Done: Equatable {
        var id: String
        var place: Place
        var skills: Set<Skill.ID>
    }

    private struct Press: Identifiable {
        enum Work { case set(Want), undo(String) }
        /// A late one no longer holds up the others.
        enum Phase { case waiting, running, late }

        let id = UUID()
        var work: Work
        /// The switch that shows how it goes. For `undo` the one that made the change.
        var place: Place
        var skills: Set<Skill.ID>
        var phase = Phase.waiting
    }

    private(set) var agents: [Agent] = []
    private(set) var skills: [Skill] = []
    private(set) var unread: [SkillList.Unread] = []
    /// When `skills` was read, or nothing before the first answer.
    private(set) var read: Date?
    /// Why the newest look failed. `skills` is then still the list from before.
    private(set) var trouble: Trouble?
    /// What the program said when it could give only a part of the newest list.
    private(set) var remark: String?
    /// One for each switch, until it is pressed again.
    private(set) var complaints: [Place: Complaint] = [:]
    /// Nothing also when the program broke in a change, because nobody knows then which change is the newest.
    private(set) var newest: Done?
    private var unsure: Set<Skill.ID> = []
    /// The look that is under way.
    private var looking: Task<Void, Never>?

    private let program: Program
    /// All that has not ended. One runs at a time, not counting the late ones.
    private var presses: [Press] = []
    /// Goes up with every change that ended. A look that began before it is out of date.
    private var changes = 0
    /// Goes up with every call for a look. One that came while a look was under way gets a look of its own after it.
    private var calls = 0

    var isLooking: Bool { looking != nil }
    /// Whether a press is held up by another one, or holds up others.
    var isBusy: Bool { presses.contains { $0.phase != .late } }
    /// Not while anything runs: which change is the newest is then about to change.
    var canUndo: Bool { newest != nil && presses.isEmpty }
    var knowsNothing: Bool { !skills.isEmpty && unsure.count == skills.count }

    init(program: Program) {
        self.program = program
    }

    func skill(_ id: Skill.ID) -> Skill? {
        skills.first { $0.id == id }
    }

    /// The one answer to "how does it stand?" for rows, filters, counts and switches.
    func shown(_ stand: any Stand, of skill: Skill.ID) -> Shown {
        if presses.contains(where: { $0.phase == .late && $0.skills.contains(skill) }) { return .working }
        return unsure.contains(skill) ? .unknown : .told(stand.state)
    }

    func text(of skill: Skill.ID) async throws(Trouble) -> String {
        try await program.text(of: skill)
    }

    func isWaiting(at place: Place) -> Bool {
        presses.contains { $0.place == place }
    }

    // MARK: Looking

    /// Asks the program for the whole list, as it is after this call. When that fails, the old list stays.
    func look() async {
        calls += 1
        let look = looking ?? Task {
            while await !lookOnce() {}
            looking = nil
        }
        looking = look
        await look.value
    }

    /// Whether nothing happened meanwhile that calls for another look.
    private func lookOnce() async -> Bool {
        let (call, change) = (calls, changes)
        do {
            let reply = try await program.list()
            guard change == changes else { return false }
            take(reply.content)
            (read, trouble, remark) = (.now, nil, reply.isPartial ? reply.said : nil)
        } catch {
            trouble = error
            if error.isBroken { unsure = Set(skills.map(\.id)) }
        }
        return call == calls && change == changes
    }

    /// A skill that is not in the list is gone, unless its folder could not be read. Then it stays where it was, and
    /// how it stands is not known.
    private func take(_ list: SkillList) {
        var rows = list.skills
        let told = Set(rows.map(\.id))
        let hidden = skills.filter { skill in !told.contains(skill.id) && list.unread.contains { $0.holds(skill) } }
        unsure = Set(hidden.map(\.id))
        if !hidden.isEmpty {
            var next = 0
            for skill in skills {
                if let row = rows.firstIndex(where: { $0.id == skill.id }) {
                    next = row + 1
                } else if unsure.contains(skill.id) {
                    rows.insert(skill, at: next)
                    next += 1
                }
            }
        }
        (agents, skills, unread) = (list.agents, rows, list.unread)
    }

    // MARK: Changing

    /// Asks the program to set a switch, also when it seems to stand there already. Presses are answered in order; one
    /// that has not started yet gives way to a newer one on the same switch.
    func press(_ want: Want, at place: Place) {
        if let last = presses.last, last.phase == .waiting, last.place == place { presses.removeLast() }
        begin(Press(work: .set(want), place: place, skills: [place.skill]))
    }

    /// Takes the newest change back. That is a change too, so a second one brings it back again.
    func undo() {
        guard canUndo, let newest else { return }
        begin(Press(work: .undo(newest.id), place: newest.place, skills: newest.skills))
    }

    private func begin(_ press: Press) {
        complaints[press.place] = nil
        presses.append(press)
        runNext()
    }

    private func runNext() {
        guard !presses.contains(where: { $0.phase == .running }), let at = presses.firstIndex(where: { $0.phase == .waiting }) else { return }
        presses[at].phase = .running
        let press = presses[at]
        // First the program is asked to stop. When it goes on all the same, the others go on too.
        let patience = Task {
            try await Task.sleep(for: program.patience * 2)
            guard let at = presses.firstIndex(where: { $0.id == press.id }) else { return }
            presses[at].phase = .late
            runNext()
        }
        Task {
            let isUnclear = await run(press)
            patience.cancel()
            changes += 1
            let isLate = presses.contains { $0.id == press.id && $0.phase == .late }
            presses.removeAll { $0.id == press.id }
            runNext()
            // While a late one went on, others may have changed the same skill. The bar over the list says if this fails too.
            if isUnclear || isLate { await look() }
        }
    }

    /// Whether only a fresh list can tell what holds now.
    private func run(_ press: Press) async -> Bool {
        do {
            let reply =
                switch press.work {
                case .set(let want): try await program.set(press.place.skill, to: want, for: press.place.agent)
                case .undo(let change): try await program.undo(change)
                }
            let isBack = take(reply.content)
            if let id = reply.undo { newest = Done(id: id, place: press.place, skills: Set(reply.content.skills.map(\.id))) }
            complaints[press.place] = reply.isPartial ? Complaint(said: reply.said, left: reply.content.left ?? [], undo: reply.undo) : nil
            return isBack
        } catch {
            complaints[press.place] = Complaint(said: error.words)
            if error.isBroken {
                unsure = Set(skills.map(\.id))
                newest = nil
            }
            return error.isBroken
        }
    }

    /// Whether a skill is back that was not in the list. Only a list tells where it belongs.
    private func take(_ change: Change) -> Bool {
        let known = Set(skills.map(\.id))
        for skill in change.skills {
            if let row = skills.firstIndex(where: { $0.id == skill.id }) { skills[row] = skill } else { skills.append(skill) }
            unsure.remove(skill.id)
        }
        skills.removeAll { change.gone.contains($0.id) }
        unsure.subtract(change.gone)
        return change.skills.contains { !known.contains($0.id) }
    }
}
