import Foundation
import Observation

/// A visit remembers the selection and its filters, never a sheet or a pending command.
struct Visit: Equatable {
    var repo: String?
    var shelf: Browser.Shelf
    var skill: Skill.ID?
    var column: Agent.ID?
    var filters: Filters
    var order: Order
    var grid: Bool
    var change: Past.ID?
    var need: Home.Item.ID?
    var lens: Month.Lens
    var day: Month.Day.ID?
    var pageY: CGFloat = 0
}

@Observable
final class Navigation {
    /// Starting from a terminal is an explicit choice even when Blood has never seen a session there.
    let startingRepo: String?
    init(startingRepo: String?) { self.startingRepo = startingRepo }

    var repos: Repos?
    var requests = 0
    var problem: String?
    var managing = false
    var failure: String?
    var back: [Visit] = []
    var forward: [Visit] = []
    private var restored: Visit?
    /// A link can clear the filters to reveal its destination. Typing in the filter can also
    /// move the selection, but only the link should add a visit.
    @ObservationIgnored var link: Skill.ID?
    // Scrolling does not itself add a visit or redraw the window.
    @ObservationIgnored var pageY: CGFloat = 0
    @ObservationIgnored var returningTo: CGFloat?

    /// Dropping access to history can remove a repo without adding it to the hidden list.
    func offers(_ path: String?) -> Bool {
        guard let path, let repos else { return true }
        return !repos.hidden.contains(path) && (path == startingRepo || repos.repos.contains { $0.repo == path } || repos.empty.contains(path))
    }

    func receive(_ result: Repos) {
        (repos, problem) = (result, nil)
        back.removeAll { !offers($0.repo) }
        forward.removeAll { !offers($0.repo) }
    }

    private func leaving(_ visit: Visit) -> Visit {
        var saved = visit
        saved.pageY = pageY
        pageY = 0
        return saved
    }

    /// SwiftUI reports the whole transition at once, even if picking a shelf also chose its first row.
    func remember(_ old: Visit, _ new: Visit) {
        defer { restored = nil; link = nil }
        guard new != restored, old.repo != new.repo || old.shelf != new.shelf ||
                (old.skill != new.skill && (old.filters == new.filters || link == new.skill && link != nil)) || old.change != new.change else { return }
        returningTo = nil
        if offers(old.repo) { back.append(leaving(old)) }
        forward = []
    }

    func arrived(_ visit: Visit, from old: Visit, at y: CGFloat, goingBack: Bool) {
        restored = visit
        returningTo = y > 0 ? y : nil
        if goingBack { forward.append(leaving(old)) } else { back.append(leaving(old)) }
    }
}

extension Browser {
    var visit: Visit {
        Visit(repo: library.repo, shelf: shelf, skill: chosen, column: column, filters: filters, order: order,
              grid: wantsGrid, change: change, need: home.chosen, lens: activity.lens, day: activity.day)
    }

    var canNavigate: Bool {
        setup.isOpen && !setup.editing && !navigation.managing && library.canMove && library.hasList
    }

    var canBack: Bool { canNavigate && (!navigation.back.isEmpty || wayBack != nil) }
    var canForward: Bool { canNavigate && !navigation.forward.isEmpty }

    func readRepos() async {
        guard library.hasList else { return }
        navigation.requests += 1
        let request = navigation.requests
        do {
            let result = try await library.repos()
            guard !Task.isCancelled, request == navigation.requests else { return }
            navigation.receive(result)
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
            } else if next.shelf.hasSkills, let id = next.skill, library.skill(id) == nil { continue }
            (shelf, filters, order, wantsGrid, column) = (next.shelf, available(next.filters), next.order, next.grid, next.column)
            (change, home.chosen) = (next.change, next.need)
            if !library.historyAgents.isEmpty {
                var lens = next.lens
                if let agent = lens.agent, !library.historyAgents.contains(agent) { lens.agent = nil }
                (activity.lens, activity.day) = (lens, next.day)
            }
            // Two copies can be pages of the same change. Restoring its row alone picks the first copy.
            if let id = next.skill, library.skill(id) != nil, next.shelf.hasSkills || next.shelf == .changes {
                chosen = id
            } else if next.shelf.hasSkills {
                chosen = next.skill == nil ? nil : shown.first?.id
            }
            navigation.arrived(visit, from: old, at: next.pageY, goingBack: back)
            return
        }
        if back { goBack() }
    }
}
