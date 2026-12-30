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

        var want: Want? { if case .want(let want) = self { want } else { nil } }
        var agent: Agent.ID? { if case .agent(let agent) = self { agent } else { nil } }
        /// Whether skills are on it.
        var hasSkills: Bool { ![.home, .activity, .changes].contains(self) }
    }

    let library: Library
    let activity: Activity
    let history: History
    private(set) var home: Home!
    var shelf: Shelf = .home {
        didSet {
            if shelf != oldValue {
                // The shelf says it already.
                if shelf.want != nil { filters.want = nil }
                if shelf.agent != nil { filters.agent = nil }
            }
            if case .agent = shelf, shelf != oldValue { chosen = nil } else { keepChoiceInSight() }
            if shelf == .changes, oldValue != .changes {
                if change == nil { change = (history.unfinished.first ?? history.changes.first)?.id }
                turnPage()
            }
            turnHome()
            // The page of an agent counts by itself.
            if shelf.hasSkills, !oldValue.hasSkills, page == nil { countAnew() }
        }
    }
    var filters = Filters() {
        didSet {
            keepChoiceInSight()
            if filters.hasProblem, !oldValue.hasProblem { Task { await askProblems() } }
            if filters.isUnused, !oldValue.isUnused { countAnew() }
        }
    }
    /// The words of the search.
    var filter: String {
        get { filters.words }
        set { filters.words = newValue }
    }
    var order = Order.name { didSet { if order != oldValue, order != .name { countAnew() } } }
    /// The agent whose skills and uses are looked at, or nothing for all.
    var agent: Agent.ID? { shelf.agent ?? filters.agent }
    /// The skills with a problem, once the program told them for the filter.
    private(set) var problems: Set<Skill.ID>?
    /// Why it did not.
    private(set) var problemTrouble: Trouble?
    /// Whether skills are shown as a grid of skills by agents, where the shelf has one: an agent has its page beside its skills.
    var wantsGrid = false
    var showsGrid: Bool { wantsGrid && shelf.hasSkills && shelf.agent == nil }
    /// The agent whose cell is chosen in the grid, in the row of the chosen skill.
    var column: Agent.ID? {
        get { library.agents.contains { $0.id == lastColumn } ? lastColumn : library.agents.first?.id }
        set { lastColumn = newValue }
    }
    private var lastColumn: Agent.ID?
    /// When the person last came back to the window.
    private var cameBack: ContinuousClock.Instant?
    /// Whether uses were counted that the list has not told yet.
    private var hasNewUses = false
    var chosen: Skill.ID? { didSet { if chosen != oldValue { turnHome() } } }
    /// The row in the history. Its first skill is then the chosen one.
    var change: Past.ID? { didSet { if change != oldValue { turnPage() } } }
    var row: Past? { history.changes.first { $0.id == change } }
    /// Goes up when the menu asks for the filter field.
    private(set) var filterCalls = 0
    /// Goes up when the filter field gives the keyboard back to the rows.
    private(set) var rowCalls = 0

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
        // Activity needs the same count, so does a skill of the agent that was left, and so does the sidebar until it knows of a history.
        if page == nil, shelf != .activity, shelf.agent == nil, activity.hasSomething { activity.leaveHome() }
    }

    /// The agent whose page the person came from to the page of a skill, and can go back to.
    var wayBack: Agent? {
        if case .agent(let agent) = shelf, chosen != nil { library.agents.first { $0.id == agent } } else { nil }
    }

    func goBack() {
        if wayBack != nil { chosen = nil }
    }

    var shown: [Skill] { order.sorted(library.skills.filter(passing(filters)), by: agent) }

    /// How many skills are left out only because it is not known whether they were used.
    var leftOut: Int {
        guard filters.isUnused else { return 0 }
        var others = filters
        others.isUnused = false
        return library.skills.filter(passing(others)).count { $0.record?.used(by: agent) == nil }
    }

    /// Whether a skill is on the shelf and has all that is asked for: the rules of `list`, but that an agent also has the skills it has off, as on its shelf.
    private func passing(_ filters: Filters) -> (Skill) -> Bool {
        let words = filters.words.split(separator: " ")
        let (agent, want) = (shelf.agent ?? filters.agent, shelf.want ?? filters.want)
        return { [self] skill in
            guard words.allSatisfy({ skill.name.localizedStandardContains($0) || skill.about.localizedStandardContains($0) }) else { return false }
            if agent != nil || want != nil {
                guard skill.each.contains(where: { $0.loads && (agent == nil || $0.agent == agent) && (want == nil || library.shown($0, of: skill.id).want == want) }) else { return false }
            }
            switch filters.source {
            case .named(let source): if skill.record?.sources?.contains(source) != true { return false }
            case .byHand: if skill.record?.sources?.isEmpty != true { return false }
            case nil: break
            }
            switch filters.folder {
            case .wholeMac: if skill.repo != nil { return false }
            case .repo(let path): if skill.repo != path { return false }
            case nil: break
            }
            return !(filters.isUnused && skill.record?.used(by: agent)?.sessions != 0) && !(filters.hasProblem && problems?.contains(skill.id) != true)
        }
    }

    /// Asks which skills have a problem, until the answer is that of now.
    func askProblems() async {
        while filters.hasProblem {
            let now = library.moment
            do throws(Trouble) {
                let told = try await library.withProblem()
                (problems, problemTrouble) = (told, nil)
            } catch { problemTrouble = error }
            if now == library.moment { return keepChoiceInSight() }
        }
    }

    /// The list tells the uses of the last count, so it is read again after a new one, while skills are shown.
    private func learnUses() async {
        guard hasNewUses else { return }
        hasNewUses = false
        await library.look()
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

    /// Counts uses while they are shown, or may be asked for by a filter or the order, and until an agent has a history. With `again` a count that runs already is not enough.
    func recount(again: Bool = false) async {
        guard library.hasList, shelf == .activity || shelf.hasSkills || !activity.hasSomething else { return }
        await count(again: again)
    }

    /// The uses that a filter or the order goes by are those of now.
    private func countAnew() { Task { await recount(again: true) } }

    /// The person comes back from another app, where skills are used and edited, and macOS does not tell of every edit. So all is read again, but not for each of a few quick turns.
    /// The look waits for a change that runs. Equal rows are not drawn again, and the choice stays.
    func comeBack() async {
        let now = ContinuousClock.now
        guard library.hasList, cameBack.map({ now - $0 > .seconds(3) }) ?? true else { return }
        cameBack = now
        // Home reads all of it after the look, and counts then.
        if page != nil { home.isCountDue = true }
        async let look: Void = library.look()
        if page == nil { await count() }
        await look
    }

    /// Look Again: all is read again, and the uses are counted wherever the person is, as the page of a skill tells them too.
    func lookAgain() async {
        await library.look()
        guard library.hasList else { return }
        if page != nil {
            activity.askAgain()
            await reread(counting: true)
        } else { await count(again: true) }
        // The page of a skill is read again after a look.
        await learnUses()
    }

    private func count(again: Bool = false, forHome: Bool = false) async {
        let (isFirst, before) = (library.heard.isEmpty, activity.told?.uses)
        await activity.count(again: again, forHome: forHome)
        // The page of a skill tells its uses too, and until now nobody knew any.
        if activity.trouble == nil, isFirst || activity.told?.uses != before { hasNewUses = true }
        if isFirst || shelf.hasSkills { await learnUses() }
    }

    /// Reads what was changed, also while it is not shown: the sidebar tells whether there is something, and what did not finish. After it what needs the person, while that is shown,
    /// and with `counting` after a count of the uses.
    func reread(counting: Bool = false) async {
        guard library.hasList else { return }
        if filters.hasProblem { Task { await askProblems() } }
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
        if shelf == .activity || shelf == .home { (shelf, filters, wantsGrid) = (.all, Filters(), false) }
        if shelf == .changes, let row, let name = library.skill(skill)?.name, !row.words(library.name).skills.contains(name) { change = nil }
        chosen = skill
        reveal(skill)
    }

    /// Clears what hides the skill that the person was brought to: the filters, and the shelf of a state that it is not in.
    private func reveal(_ skill: Skill.ID) {
        guard chosen == skill, shelf.hasSkills, let row = library.skill(skill), !passing(filters)(row) else { return }
        filters = Filters()
        if shelf.want != nil, !passing(filters)(row) { shelf = .all }
        chosen = skill
    }

    /// Goes to where something was pressed.
    func open(_ place: Library.Place) {
        switch place {
        case .one(let skill, let agent):
            open(skill)
            if let agent { column = agent }
        case .change(let id): (shelf, change) = (.changes, id)
        case .offer(_, let agent):
            if let agent = library.page(of: agent) { (shelf, chosen) = (.agent(agent), nil) } else { shelf = .home }
        }
    }

    /// Goes from Home to the page of an agent and all its skills, which are the ones that Home has counted.
    func openPage(of agent: Agent.ID) { (shelf, filters) = (.agent(agent), Filters()) }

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

    func callRows() {
        rowCalls += 1
    }

    /// Goes one agent to the left or to the right in the grid.
    func stepColumn(_ by: Int) {
        let all = library.agents.map(\.id)
        guard let now = all.firstIndex(where: { $0 == column }), all.indices.contains(now + by) else { return }
        column = all[now + by]
    }

    /// Moves the choice up or down in the list, as the arrow keys do while the filter field has the keyboard.
    func step(_ by: Int) {
        let rows = shown
        guard !rows.isEmpty else { return }
        let now = rows.firstIndex { $0.id == chosen } ?? (by > 0 ? -1 : rows.count)
        chosen = rows[min(max(now + by, 0), rows.count - 1)].id
    }

    /// The switch that the menu presses: that of the chosen cell in the grid, and elsewhere the one for all agents.
    var target: (place: Library.Place, stand: any Stand)? {
        guard shelf != .activity, shelf != .home, let skill = chosen.flatMap(library.skill) else { return nil }
        guard showsGrid else { return (Library.Place(skill: skill.id), skill.all) }
        return skill.each.first { $0.agent == column }.map { (Library.Place(skill: skill.id, agent: $0.agent), $0) }
    }

    /// Whether the person sees the skill that a key would change: its page, or its row in the grid.
    private var isInSight: Bool { !showsGrid || chosen.flatMap(library.skill).map(passing(filters)) == true }

    func canPress(_ want: Want) -> Bool { library.canChange && isInSight && target?.stand.can.contains(want) == true }

    func press(_ want: Want) {
        if let target, canPress(want) { library.press(want, at: target.place) }
    }

    /// Takes the newest change back, and goes to the skill it was made on, so that the person sees what happened.
    func undo() {
        library.undo(found: open, ended: seeAgain)
    }

    /// Makes it again, and goes there too.
    func redo() {
        library.redo(found: open, ended: seeAgain)
    }

    /// What was taken back or made again can have another state now, which the filters hide.
    private func seeAgain(_ place: Library.Place) {
        if case .one(let skill, _) = place { reveal(skill) }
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
