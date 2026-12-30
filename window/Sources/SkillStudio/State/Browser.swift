import Foundation
import Observation

/// Which skills the person looks at: the shelf in the sidebar, the filter words and the chosen skill.
@Observable
final class Browser {
    enum Shelf: Hashable {
        /// No list of skills, but what needs the person.
        case home
        case all
        /// Skills that at least one agent has in this state.
        case want(Want)
        /// Copies of skills this agent loads, and the page of the agent until one of them is chosen.
        case agent(Agent.ID)
        /// No skills, but how often they were used.
        case activity
        /// What was changed, and the page of a skill it was about.
        case changes
    }

    let library: Library
    let activity: Activity
    let history: History
    private(set) var home: Home!
    var shelf: Shelf = .home {
        didSet {
            if case .agent = shelf, shelf != oldValue { chosen = nil } else { keepChoiceInSight() }
            if shelf == .changes, oldValue != .changes {
                if change == nil { change = (history.unfinished.first ?? history.changes.first)?.id }
                turnPage()
            }
            turnHome()
        }
    }
    var filter = "" { didSet { keepChoiceInSight() } }
    var chosen: Skill.ID? { didSet { if chosen != oldValue { turnHome() } } }
    /// The row in the history. Its first skill is then the chosen one.
    var change: Past.ID? { didSet { if change != oldValue { turnPage() } } }
    var row: Past? { history.changes.first { $0.id == change } }
    /// Goes up when the menu asks for the filter field.
    private(set) var filterCalls = 0

    init(library: Library) {
        self.library = library
        activity = Activity(library: library)
        history = History(library: library)
        home = Home(library: library, history: history) { [weak self] in await self?.count(forHome: true) }
    }

    /// What of Home the window shows: all of it, or the page of an agent.
    var page: Home.Page? {
        switch shelf {
        case .home: .all
        case .agent(let agent): chosen == nil ? .agent(agent) : nil
        default: nil
        }
    }

    /// Stops what ran for the page that is left.
    private func turnHome() {
        guard page != home.page else { return }
        home.page = page
        // Activity needs the same count, and so does the sidebar until it knows of a history.
        if page == nil, shelf != .activity, activity.hasSomething { activity.leaveHome() }
    }

    /// The agent whose page the person came from to the page of a skill, and can go back to.
    var wayBack: Agent? {
        if case .agent(let agent) = shelf, chosen != nil { library.agents.first { $0.id == agent } } else { nil }
    }

    func goBack() {
        if wayBack != nil { chosen = nil }
    }

    var shown: [Skill] {
        let words = filter.split(separator: " ")
        return library.skills.filter { skill in
            holds(shelf, skill) && words.allSatisfy { skill.name.localizedStandardContains($0) || skill.about.localizedStandardContains($0) }
        }
    }

    /// Without those that were only seen before. Nothing before the first list, and while nothing is known.
    func count(on shelf: Shelf) -> Int? {
        !library.hasList || library.knowsNothing ? nil : library.skills.count { library.isKnown($0.id) && holds(shelf, $0) }
    }

    /// A number of skills on a shelf as it is shown, with a plus when there may be more.
    func words(_ count: Int, on shelf: Shelf) -> String {
        count.formatted() + (isShort(shelf) ? "+" : "")
    }

    /// How many skills this agent may start by itself, also those that only an agent may start, as `look` has it. Counted as the sidebar counts.
    func automatic(for agent: Agent.ID) -> Int? {
        !library.hasList || library.knowsNothing ? nil : library.skills.count { skill in
            library.isKnown(skill.id) && skill.each.contains { $0.agent == agent && $0.loads && [.automatic, .agentOnly].contains(library.shown($0, of: skill.id).want) }
        }
    }

    /// How many of these rows count, and of how many.
    func tally(_ rows: [Skill]) -> String {
        guard let all = count(on: .all) else { return "" }
        let here = rows.count { library.isKnown($0.id) }
        return "\(here == all ? "" : words(here, on: shelf) + " of ")\(words(all, on: .all)) \(all == 1 ? "skill" : "skills")"
    }

    func start() async {
        await library.open()
        if page == nil, chosen.flatMap(library.skill) == nil { chosen = shown.first?.id }
        await reread(counting: true)
        if page == nil { await recount() }
    }

    /// Counts uses while they are shown, and until an agent has a history. Not at other times: it reads logs. With `again` a count that runs already is not enough.
    func recount(again: Bool = false) async {
        guard library.hasList, shelf == .activity || !activity.hasSomething else { return }
        await count(again: again)
    }

    /// Look Again: all is read again, and the uses are counted wherever the person is, as the page of a skill tells them too.
    func lookAgain() async {
        await library.look()
        guard library.hasList else { return }
        let before = activity.told?.uses
        if page != nil {
            activity.askAgain()
            await reread(counting: true)
        } else { await count(again: true) }
        // The page of a skill is read again after a look.
        if activity.told?.uses != before { await library.look() }
    }

    private func count(again: Bool = false, forHome: Bool = false) async {
        let isFirst = library.heard.isEmpty
        await activity.count(again: again, forHome: forHome)
        // The page of a skill tells its uses too, and until now nobody knew any.
        if isFirst, activity.trouble == nil { await library.look() }
    }

    /// Reads what was changed, also while it is not shown: the sidebar tells whether there is something, and what did not finish. After it what needs the person, while that is shown,
    /// and with `counting` after a count of the uses.
    func reread(counting: Bool = false) async {
        guard library.hasList else { return }
        await history.read()
        // The skill of the chosen row may be there again.
        if shelf == .changes, chosen.flatMap(library.skill) == nil { turnPage() }
        if page != nil { await home.read(counting: counting) }
    }

    /// Goes to the page of the first skill of the chosen row.
    private func turnPage() {
        if let row { chosen = row.words(library.name).skills.lazy.compactMap { self.copy($0) }.first }
    }

    /// Goes to the page of a skill, from wherever the person is. The history has it beside its rows, and no row is chosen there that is not about it.
    func open(_ skill: Skill.ID) {
        if shelf == .activity || shelf == .home { (shelf, filter) = (.all, "") }
        if shelf == .changes, let row, let name = library.skill(skill)?.name, !row.words(library.name).skills.contains(name) { change = nil }
        chosen = skill
    }

    /// Goes to where something was pressed.
    func open(_ place: Library.Place) {
        switch place {
        case .one(let skill, _): open(skill)
        case .change(let id): (shelf, change) = (.changes, id)
        case .offer(_, let agent):
            if let agent = library.page(of: agent) { (shelf, chosen) = (.agent(agent), nil) } else { shelf = .home }
        }
    }

    /// Goes from Home to the page of an agent and all its skills, which are the ones that Home has counted.
    func openPage(of agent: Agent.ID) { (shelf, filter) = (.agent(agent), "") }

    /// Goes to all uses of the last 30 days, of one agent or of all, which are the ones that Home and the page of the agent have counted.
    func openActivity(of agent: Agent.ID? = nil) {
        (activity.lens, activity.day) = (.init(agent: agent), nil)
        shelf = .activity
    }

    /// Where a row of Home leads: to its change, or to its first skill that is here.
    func open(_ item: Home.Item) {
        switch item {
        case .change(let change): open(.change(change.id))
        case .need(let problems): if let skill = problems.lazy.flatMap(\.ids).first(where: { library.skill($0) != nil }) { open(skill) }
        case .advice(let advice): if let skill = advice.ids.first(where: { library.skill($0) != nil }) { open(skill) }
        case .room(let agent, _): openPage(of: agent)
        }
    }

    /// What can be done on this page: for the chosen row of Home, or for all of an agent.
    var offers: [(item: Home.Item, offer: Home.Item.Offer)] {
        let items: [Home.Item] = switch page {
        case .all: [home.row].compactMap(\.self)
        case .agent(let agent): [.room(agent, home.room(of: agent)?.next ?? [])] + home.needs(of: agent)
        case nil: []
        }
        return items.flatMap { item in item.offers.map { (item, $0) } }
    }

    /// Whether there is no skill and nothing else to say, for certain.
    var isEmpty: Bool { library.hasList && !library.knowsNothing && library.trouble == nil && library.skills.isEmpty && library.unread.isEmpty && home.hasRead && home.needs.isEmpty }

    /// The copy that the history means by a name: it has no more than that, so the one for the whole Mac comes first. Nothing when there is none now.
    func copy(_ name: String) -> Skill.ID? {
        let copies = library.skills.filter { $0.name == name }
        return (copies.first { $0.repo == nil } ?? copies.first)?.id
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
        shelf != .activity && shelf != .home && library.canChange && chosen.flatMap(library.skill)?.all.can.contains(want) ?? false
    }

    func press(_ want: Want) {
        if let chosen, canPress(want) { library.press(want, at: Library.Place(skill: chosen)) }
    }

    /// Takes the newest change back, and goes to the skill it was made on, so that the person sees what happened.
    func undo() {
        library.undo { self.open($0) }
    }

    /// Makes it again, and goes there too.
    func redo() {
        library.redo { self.open($0) }
    }

    private func holds(_ shelf: Shelf, _ skill: Skill) -> Bool {
        switch shelf {
        case .all, .home, .activity, .changes: true
        case .want(let want): skill.each.contains { library.shown($0, of: skill.id).want == want }
        case .agent(let agent): skill.each.contains { $0.agent == agent && $0.loads }
        }
    }

    /// Only a new shelf or new words move the choice. A switch that takes a skill off its shelf leaves its page open,
    /// so that the person can take it back. Beside the skills of an agent its page needs no choice.
    private func keepChoiceInSight() {
        let rows = shown
        if case .agent = shelf, chosen == nil { return }
        if !rows.contains(where: { $0.id == chosen }) { chosen = rows.first?.id }
    }
}
