import Foundation
import Observation

/// Which skills the person looks at: the shelf in the sidebar, the filter words and the chosen skill.
@Observable
final class Browser {
    enum Shelf: Hashable {
        case all
        /// Skills that at least one agent has in this state.
        case want(Want)
        /// Copies of skills this agent loads.
        case agent(Agent.ID)
    }

    let library: Library
    var shelf: Shelf = .all { didSet { keepChoiceInSight() } }
    var filter = "" { didSet { keepChoiceInSight() } }
    var chosen: Skill.ID?
    /// Goes up when the menu asks for the filter field.
    private(set) var filterCalls = 0

    init(library: Library) {
        self.library = library
    }

    var shown: [Skill] {
        let words = filter.split(separator: " ")
        return library.skills.filter { skill in
            holds(shelf, skill) && words.allSatisfy { skill.name.localizedStandardContains($0) || skill.about.localizedStandardContains($0) }
        }
    }

    func count(on shelf: Shelf) -> Int {
        library.skills.count { holds(shelf, $0) }
    }

    func start() async {
        await library.look()
        if chosen == nil { chosen = shown.first?.id }
    }

    func callFilter() {
        filterCalls += 1
    }

    /// Moves the choice up or down in the list, as the arrow keys do while the filter field has the keyboard.
    func step(_ by: Int) {
        let rows = shown
        guard !rows.isEmpty else { return }
        let now = rows.firstIndex { $0.id == chosen } ?? (by > 0 ? -1 : rows.count)
        chosen = rows[min(max(now + by, 0), rows.count - 1)].id
    }

    /// Whether the chosen skill can be set to this for all agents.
    func canPress(_ want: Want) -> Bool {
        chosen.flatMap(library.skill)?.all.can.contains(want) ?? false
    }

    func press(_ want: Want) {
        if let chosen, canPress(want) { library.press(want, at: Library.Place(skill: chosen)) }
    }

    private func holds(_ shelf: Shelf, _ skill: Skill) -> Bool {
        switch shelf {
        case .all: true
        case .want(let want): skill.each.contains { $0.state == want }
        case .agent(let agent): skill.each.contains { $0.agent == agent && $0.loads }
        }
    }

    /// Only a new shelf or new words move the choice. A switch that takes a skill off its shelf leaves its page open,
    /// so that the person can take it back.
    private func keepChoiceInSight() {
        let rows = shown
        if !rows.contains(where: { $0.id == chosen }) { chosen = rows.first?.id }
    }
}
