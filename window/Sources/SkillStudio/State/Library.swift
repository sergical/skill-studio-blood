import Foundation
import Observation

/// The skills as the program last told them, and the switches that still wait for its answer.
///
/// Nothing here guesses: a switch shows its new state only when the program has said so.
@Observable
final class Library {
    /// One switch: a skill, and one agent or all of them.
    struct Place: Hashable {
        var skill: Skill.ID
        var agent: Agent.ID?
    }

    private struct Press {
        var want: Want
        var place: Place
    }

    private(set) var agents: [Agent] = []
    private(set) var skills: [Skill] = []
    /// When `skills` was read, or nothing before the first answer.
    private(set) var read: Date?
    /// Why the newest look failed. `skills` is then still the list from before.
    private(set) var trouble: Trouble?
    private(set) var isLooking = false
    /// Why a switch did not move, until it is pressed again.
    private(set) var refusals: [Place: String] = [:]

    private let program: Program
    /// The first one is with the program now. The program changes one thing at a time, so the others wait here.
    private var presses: [Press] = []
    /// Goes up with every answer to a press. A look that began before it is out of date.
    private var changes = 0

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

    /// Asks the program for the whole list. When that fails, the old list stays.
    func look() async {
        guard !isLooking else { return }
        isLooking = true
        defer { isLooking = false }
        while true {
            let began = changes
            do {
                let list = try await program.list()
                guard began == changes else { continue }
                (agents, skills, read, trouble) = (list.agents, list.skills, .now, nil)
            } catch {
                trouble = error
            }
            return
        }
    }

    /// Asks the program to set a switch. Presses are answered in order; one that has not started yet gives way to a
    /// newer one on the same switch.
    func press(_ want: Want, at place: Place) {
        let isIdle = presses.isEmpty
        if isIdle, stand(at: place)?.state == want { return }
        refusals[place] = nil
        if presses.count > 1, presses.last?.place == place { presses.removeLast() }
        presses.append(Press(want: want, place: place))
        if isIdle { Task { await work() } }
    }

    private func work() async {
        while let press = presses.first {
            do {
                for changed in try await program.set(press.place.skill, to: press.want, for: press.place.agent) {
                    if let row = skills.firstIndex(where: { $0.id == changed.id }) { skills[row] = changed }
                }
                refusals[press.place] = nil
            } catch {
                refusals[press.place] = error.words
                // Without an answer nobody knows what happened to the files, so look again. The banner says if that fails too.
                if case .refused = error {} else { Task { await look() } }
            }
            changes += 1
            presses.removeFirst()
        }
    }

    private func stand(at place: Place) -> Stand? {
        guard let skill = skill(place.skill) else { return nil }
        guard let agent = place.agent else { return skill.all }
        return skill.agents.first { $0.agent == agent }
    }
}
