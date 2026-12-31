import Foundation
import Observation

/// A visit remembers the selection and its filters, never a sheet or a pending command.
struct Visit: Equatable {
    var repo: String?
    var shelf: Browser.Shelf
    var skill: Skill.ID?
    /// All rows that were chosen, when they were several.
    var skills: Set<Skill.ID> = []
    var column: Agent.ID?
    var filters: Filters
    var order: Order
    var grid: Bool
    var change: Past.ID?
    var need: Home.Item.ID?
    var lens: Month.Lens
    var day: Month.Day.ID?
    var source: Source.ID?
    var page: Skill.ID?
    var pageY: CGFloat = 0
}

@Observable
final class Navigation {
    /// Starting from a terminal is an explicit choice even when Blood has never seen a session there.
    let startingRepo: String?
    fileprivate var startingRoot: String?
    init(startingRepo: String?) { self.startingRepo = startingRepo }

    var repos: Repos?
    var requests = 0
    var problem: String?
    var managing = false
    var failure: String?
    var back: [Visit] = []
    var forward: [Visit] = []
    private var restored: Visit?
    private var visitedFromHistory: Set<String> = []
    /// A link can clear the filters to reveal its destination. Typing in the filter can also
    /// move the selection, but only the link should add a visit.
    @ObservationIgnored var link: Skill.ID?
    // Scrolling does not itself add a visit or redraw the window.
    @ObservationIgnored var pageY: CGFloat = 0
    @ObservationIgnored var returningTo: CGFloat?

    /// Dropping access to history can remove a repo without adding it to the hidden list.
    func offers(_ path: String?) -> Bool {
        guard let path, let repos else { return true }
        guard !repos.hidden.contains(path) else { return false }
        if path == startingRepo { return !repos.hidden.contains(startingRoot ?? path) }
        return visitedFromHistory.contains(path) ||
            repos.repos.contains { $0.repo == path } || repos.empty.contains(path)
    }

    func receive(_ result: Repos, current: String?) {
        // Blood omits a session repo when a branch has no skills. Keep only open or visited
        // folders from the previous list, and only while Blood still reports a history count.
        if result.counted != nil {
            var visited = Set(back.compactMap(\.repo))
            visited.formUnion(forward.compactMap(\.repo))
            if let current { visited.insert(current) }
            for row in repos?.repos ?? [] where !row.added && visited.contains(row.repo) {
                visitedFromHistory.insert(row.repo)
            }
            visitedFromHistory.formIntersection(visited)
            visitedFromHistory.subtract(result.hidden)
        } else {
            visitedFromHistory.removeAll()
        }
        (repos, problem) = (result, nil)
        back.removeAll { !offers($0.repo) }
        forward.removeAll { !offers($0.repo) }
    }

    private func leaving(_ visit: Visit, for next: Visit, restoring y: CGFloat = 0) -> Visit {
        var saved = visit
        saved.pageY = pageY
        if visit.repo != next.repo || visit.page != next.page {
            pageY = 0
            returningTo = next.page != nil && y > 0 ? y : nil
        }
        return saved
    }

    /// SwiftUI reports the whole transition at once, even if picking a shelf also chose its first row.
    func remember(_ old: Visit, _ new: Visit) {
        defer { restored = nil; link = nil }
        guard new != restored else { return }
        // A filter can change the page without adding a visit. A shelf can do the reverse.
        let saved = leaving(old, for: new)
        guard old.repo != new.repo || old.shelf != new.shelf ||
                (old.skill != new.skill && (old.filters == new.filters || link == new.skill && link != nil)) ||
                // From several to the first of them, where the chosen one stays the same.
                (!old.skills.isEmpty && new.skills.isEmpty && old.filters == new.filters) || old.change != new.change else { return }
        if offers(old.repo) { back.append(saved) }
        forward = []
    }

    func arrived(_ visit: Visit, from old: Visit, at y: CGFloat, goingBack: Bool) {
        restored = visit
        let saved = leaving(old, for: visit, restoring: y)
        if goingBack { forward.append(saved) } else { back.append(saved) }
    }
}

extension Browser {
    var visit: Visit {
        Visit(repo: library.repo, shelf: shelf, skill: chosen, skills: picks.isEmpty ? [] : selection, column: column, filters: filters, order: order,
              grid: wantsGrid, change: change, need: home.chosen, lens: activity.lens, day: activity.day, source: sources.chosen,
              page: shelf == .changes || (shelf.hasSkills && !showsGrid) ? chosen : nil)
    }

    var canNavigate: Bool {
        setup.isOpen && !setup.editing && !navigation.managing && library.canMove && library.hasList
    }

    var canBack: Bool { canNavigate && (!navigation.back.isEmpty || wayBack != nil) }
    var canForward: Bool { canNavigate && !navigation.forward.isEmpty }

    func readRepos() async {
        guard library.hasList else { return }
        // Keep the launch folder for commands, but remember its identity after leaving it.
        if library.repo == navigation.startingRepo { navigation.startingRoot = library.repoRoot }
        navigation.requests += 1
        let request = navigation.requests
        do {
            let result = try await library.repos()
            guard !Task.isCancelled, request == navigation.requests else { return }
            navigation.receive(result, current: library.repo)
            if !navigation.offers(library.repo), library.canMove {
                // Leaving changes what the window is reading and cancels this refresh.
                // The move must be allowed to finish independently of it.
                Task { await pick(nil) }
            }
        } catch {
            if !Task.isCancelled, request == navigation.requests { (navigation.repos, navigation.problem) = (nil, error.words) }
        }
    }

    func pick(_ path: String?) async {
        guard path != library.repo, navigation.offers(path), library.canMove else { return }
        do {
            try await library.visit(path)
            resetPages()
            (filters, shelf, chosen) = (Filters(), .all, library.skills.first?.id)
        } catch { navigation.failure = error.words }
    }

    func travel(back: Bool) async {
        guard canNavigate else { return }
        let old = visit
        while let next = back ? navigation.back.popLast() : navigation.forward.popLast() {
            if let agent = next.shelf.agent, !library.agents.contains(where: { $0.id == agent }) { continue }
            if next.shelf == .activity && library.historyAgents.isEmpty { continue }
            if next.repo != library.repo {
                do { try await library.visit(next.repo) }
                catch { navigation.failure = error.words; return }
                resetPages()
            } else if next.shelf.hasSkills, let id = next.skill, library.skill(id) == nil, !next.skills.contains(where: { library.skill($0) != nil }) { continue }
            (shelf, filters, order, wantsGrid, column) = (next.shelf, available(next.filters), next.order, next.grid, next.column)
            (change, home.chosen, sources.chosen) = (next.change, next.need, next.source)
            if !library.historyAgents.isEmpty {
                var lens = next.lens
                if let agent = lens.agent, !library.historyAgents.contains(agent) { lens.agent = nil }
                (activity.lens, activity.day) = (lens, next.day)
            }
            // Two copies can be pages of the same change. Restoring its row alone picks the first copy.
            if let id = ([next.skill].compactMap(\.self) + next.skills).first(where: { library.skill($0) != nil }), next.shelf.hasSkills || next.shelf == .changes {
                chosen = id
                if !next.skills.isEmpty {
                    selection = next.skills.filter { library.skill($0) != nil }
                    keepPickedInSight()
                }
            } else if next.shelf.hasSkills {
                chosen = next.skill == nil ? nil : shown.first?.id
            }
            let destination = visit
            navigation.arrived(destination, from: old, at: destination.page == next.page ? next.pageY : 0, goingBack: back)
            return
        }
        if back { goBack() }
    }
}
