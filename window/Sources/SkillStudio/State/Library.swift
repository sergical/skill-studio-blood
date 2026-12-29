import Foundation
import Observation

/// The skills as the program last told them, and the switches that still wait for its answer.
///
/// Nothing here guesses: a switch shows its new state only when the program has said so, and no state at all while
/// nobody knows it.
@Observable
final class Library {
    /// One switch: a skill, and one agent or all of them.
    struct Place: Hashable {
        var skill: Skill.ID
        var agent: Agent.ID?
    }

    /// What the program said about a press that did not do all it should.
    struct Complaint: Equatable {
        var said: String
        /// What was not done, when the rest was.
        var left: [Change.Left] = []
    }

    private struct Press {
        var want: Want
        var place: Place
    }

    private(set) var agents: [Agent] = []
    private(set) var skills: [Skill] = []
    private(set) var unread: [SkillList.Unread] = []
    /// When `skills` was read, or nothing before the first answer.
    private(set) var read: Date?
    /// Why the newest look failed. `skills` is then still the list from before.
    private(set) var trouble: Trouble?
    /// The skills whose state nobody knows, because the program broke since it told them.
    private(set) var unsure: Set<Skill.ID> = []
    /// One for each switch, until it is pressed again.
    private(set) var complaints: [Place: Complaint] = [:]
    /// The look that is under way.
    private var looking: Task<Void, Never>?

    private let program: Program
    /// The first one is with the program now. The program changes one thing at a time, so the others wait here.
    private var presses: [Press] = []
    /// Goes up with every answer to a press. A look that began before it is out of date.
    private var changes = 0
    /// Goes up with every call for a look. One that came while a look was under way gets a look of its own after it.
    private var calls = 0

    var isLooking: Bool { looking != nil }
    /// Whether a press still waits for its answer.
    var isBusy: Bool { !presses.isEmpty }

    init(program: Program) {
        self.program = program
    }

    func skill(_ id: Skill.ID) -> Skill? {
        skills.first { $0.id == id }
    }

    func text(of skill: Skill.ID) async throws(Trouble) -> String {
        try await program.text(of: skill)
    }

    func isWaiting(at place: Place) -> Bool {
        presses.contains { $0.place == place }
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
            let list = try await program.list()
            guard change == changes else { return false }
            (agents, skills, unread, read, trouble) = (list.agents, list.skills, list.unread, .now, nil)
            unsure = []
        } catch {
            trouble = error
            if error.isBroken { unsure = Set(skills.map(\.id)) }
        }
        return call == calls && change == changes
    }

    /// Asks the program to set a switch, also when it seems to stand there already. Presses are answered in order; one
    /// that has not started yet gives way to a newer one on the same switch.
    func press(_ want: Want, at place: Place) {
        let isIdle = presses.isEmpty
        complaints[place] = nil
        if presses.count > 1, presses.last?.place == place { presses.removeLast() }
        presses.append(Press(want: want, place: place))
        if isIdle { Task { await work() } }
    }

    private func work() async {
        while let press = presses.first {
            do {
                let reply = try await program.set(press.place.skill, to: press.want, for: press.place.agent)
                take(reply.content)
                complaints[press.place] = reply.isPartial ? Complaint(said: reply.said, left: reply.content.left) : nil
            } catch {
                complaints[press.place] = Complaint(said: error.words)
                if error.isBroken {
                    unsure = Set(skills.map(\.id))
                    // The bar over the list says if this fails too.
                    Task { await look() }
                }
            }
            changes += 1
            presses.removeFirst()
        }
    }

    private func take(_ change: Change) {
        for skill in change.skills {
            if let row = skills.firstIndex(where: { $0.id == skill.id }) { skills[row] = skill } else { skills.append(skill) }
            unsure.remove(skill.id)
        }
        skills.removeAll { change.gone.contains($0.id) }
    }
}
