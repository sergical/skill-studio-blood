import Foundation
import Observation

/// The skills exactly as the program last told them, and the changes that wait for it.
///
/// Nothing here guesses. A switch shows its new state only when the program has said so, and no state at all while
/// nobody knows it. Changes run one at a time, in the order of the presses.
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

    /// A change that `undo` can take back, and the switch that made it.
    struct Done: Equatable {
        var id: String
        var place: Place
    }

    /// How far a press is that has no answer yet.
    enum Progress { case working, waiting }

    private struct Press {
        /// Nothing takes back the change that is the newest when its turn comes.
        var want: Want?
        /// The switch that shows how it goes.
        var place: Place
        /// Hears where an undo works, as soon as that is known.
        var found: (Place) -> Void = { _ in }
    }

    private(set) var agents: [Agent] = []
    private(set) var skills: [Skill] = []
    private(set) var unread: [SkillList.Unread] = []
    /// When `skills` was read, or nothing before the first answer.
    private(set) var read: Date?
    /// Why the newest look failed. `skills` is then still the list from before.
    private(set) var trouble: Trouble?
    /// Whether the person's shell did not tell where agents keep their folders. The list is then that of the usual places.
    private(set) var isShellSilent = false
    /// What the program said when it could give only a part of the newest list.
    private(set) var remark: String?
    /// One for each switch, until it is pressed again.
    private(set) var complaints: [Place: Complaint] = [:]
    /// The changes made in this window and not taken back, the newest last. None after the program broke in a change,
    /// because nobody knows then which one is the newest.
    private var made: [Done] = []
    private var unsure: Set<Skill.ID> = []
    /// The look that is under way.
    private var looking: Task<Void, Never>?

    private var program: Program
    /// The person's own shell, until it has told its environment. Nothing when nobody needs to ask.
    private var shell: String?
    /// The first one is with the program now.
    private var presses: [Press] = []
    /// Goes up with every change that ended. A look that began before it is out of date.
    private var changes = 0
    /// Goes up with every call for a look. One that came while a look was under way gets a look of its own after it.
    private var calls = 0

    var isLooking: Bool { looking != nil }
    /// Whether a press still has no answer.
    var isBusy: Bool { !presses.isEmpty }
    var newest: Done? { made.last }
    var canUndo: Bool { !made.isEmpty || isBusy }
    var knowsNothing: Bool { !skills.isEmpty && unsure.count == skills.count }

    init(program: Program, shell: String? = nil) {
        self.program = program
        self.shell = shell
    }

    func skill(_ id: Skill.ID) -> Skill? {
        skills.first { $0.id == id }
    }

    /// The one answer to "how does it stand?" for rows, filters, counts and switches.
    func shown(_ stand: any Stand, of skill: Skill.ID) -> Shown {
        unsure.contains(skill) ? .unknown : .told(stand.state)
    }

    func page(of skill: Skill.ID) async throws(Trouble) -> Page {
        try await program.page(of: skill)
    }

    func name(of agent: Agent.ID) -> String {
        agents.first { $0.id == agent }?.name ?? agent
    }

    /// The other copies of a skill, in the order of the list.
    func twins(of skill: Skill) -> [Skill] {
        skills.filter { $0.name == skill.name && $0.id != skill.id }
    }

    func progress(at place: Place) -> Progress? {
        if presses.first?.place == place { return .working }
        return presses.contains { $0.place == place } ? .waiting : nil
    }

    // MARK: Looking

    /// The first look, and another try when the shell was silent. Nothing is read before the shell has answered or its time
    /// is over: a list from the usual places would be a wrong one for a person who moved an agent's folder.
    func open() async {
        if let shell {
            let told = await program.inTerminal(of: shell)
            isShellSilent = told == nil
            if let told { (program, self.shell) = (told, nil) }
        }
        await look()
    }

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

    /// Asks the program to set a switch, also when it seems to stand there already. One that has not started yet gives
    /// way to a newer one on the same switch.
    func press(_ want: Want, at place: Place) {
        // An undo takes back what was pressed before it, so that has to stay.
        let first = max(1, (presses.lastIndex { $0.want == nil } ?? 0) + 1)
        if first < presses.count { presses[first...].removeAll { $0.place == place } }
        begin(Press(want: want, place: place))
    }

    /// Takes back the newest change, with those that still wait. That is a change too, so a second one brings it back.
    /// Which one it is, is known only when its turn comes.
    func undo(found: @escaping (Place) -> Void = { _ in }) {
        guard let place = presses.last?.place ?? newest?.place else { return }
        begin(Press(want: nil, place: place, found: found))
    }

    private func begin(_ press: Press) {
        complaints[press.place] = nil
        presses.append(press)
        if presses.count == 1 { Task { await work() } }
    }

    private func work() async {
        while let press = presses.first {
            let isUnclear = await run(press)
            changes += 1
            if isUnclear {
                await look()
                // The bar over the list says why. The states in it are from before the change.
                if trouble != nil { unsure = Set(skills.map(\.id)) }
            }
            presses.removeFirst()
        }
    }

    /// Whether only a fresh list can tell what holds now.
    private func run(_ press: Press) async -> Bool {
        var place = press.place
        do {
            let reply: Reply<Change?>
            if let want = press.want {
                reply = try await program.set(place.skill, to: want, for: place.agent)
            } else if let newest {
                place = newest.place
                presses[0].place = place
                press.found(place)
                reply = try await program.undo(newest.id)
            } else {
                press.found(place)
                // After what the press before it said, which tells why.
                let before = complaints[place].map { $0.said + " " } ?? ""
                complaints[place] = Complaint(said: before + "Nothing was taken back, because no change is known to have been made.")
                return false
            }
            // One that was taken back only in part is still open, and the same ID goes on with it.
            if press.want == nil, !reply.isPartial { made.removeLast() }
            if let id = reply.undo, id != made.last?.id { made.append(Done(id: id, place: place)) }
            complaints[place] = reply.isPartial ? Complaint(said: reply.said, left: reply.content?.left ?? [], undo: reply.undo) : nil
            // Without content only a new list tells what changed.
            return reply.content.map(take) ?? true
        } catch {
            complaints[place] = Complaint(said: error.words)
            if error.isBroken {
                unsure = Set(skills.map(\.id))
                made = []
            }
            // Also when it did nothing: it may have settled an earlier change first.
            return true
        }
    }

    /// Whether a skill came, went or has another name now. Only a list tells where it belongs.
    private func take(_ change: Change) -> Bool {
        let known = Dictionary(uniqueKeysWithValues: skills.map { ($0.id, $0.name) })
        for skill in change.skills {
            if let row = skills.firstIndex(where: { $0.id == skill.id }) { skills[row] = skill } else { skills.append(skill) }
            unsure.remove(skill.id)
        }
        skills.removeAll { change.gone.contains($0.id) }
        unsure.subtract(change.gone)
        return !change.gone.isEmpty || change.skills.contains { known[$0.id] != $0.name }
    }
}
