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

    /// Without those that were only seen before. Nothing before the first list, and while nothing is known.
    func count(on shelf: Shelf) -> Int? {
        library.read == nil || library.knowsNothing ? nil : library.skills.count { library.isKnown($0.id) && holds(shelf, $0) }
    }

    /// A number of skills on a shelf as it is shown, with a plus when there may be more.
    func words(_ count: Int, on shelf: Shelf) -> String {
        count.formatted() + (isShort(shelf) ? "+" : "")
    }

    /// How many of these rows count, and of how many.
    func tally(_ rows: [Skill]) -> String {
        guard let all = count(on: .all) else { return "" }
        let here = rows.count { library.isKnown($0.id) }
        return "\(here == all ? "" : words(here, on: shelf) + " of ")\(words(all, on: .all)) \(all == 1 ? "skill" : "skills")"
    }

    func start() async {
        await library.open()
        if chosen.flatMap(library.skill) == nil { chosen = shown.first?.id }
    }

    /// Whether something that could not be read may hide more of this shelf.
    func isShort(_ shelf: Shelf) -> Bool {
        if case .agent(let agent) = shelf { library.doubted.contains(agent) } else { !library.doubted.isEmpty }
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
        library.canChange && chosen.flatMap(library.skill)?.all.can.contains(want) ?? false
    }

    func press(_ want: Want) {
        if let chosen, canPress(want) { library.press(want, at: Library.Place(skill: chosen)) }
    }

    /// Takes the newest change back, and goes to the skill it was made on, so that the person sees what happened.
    func undo() {
        library.undo { self.chosen = $0.skill }
    }

    /// Makes it again, and goes there too.
    func redo() {
        library.redo { self.chosen = $0.skill }
    }

    private func holds(_ shelf: Shelf, _ skill: Skill) -> Bool {
        switch shelf {
        case .all: true
        case .want(let want): skill.each.contains { library.shown($0, of: skill.id).want == want }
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
