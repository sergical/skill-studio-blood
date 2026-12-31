import Foundation

/// All that Cmd-K can go to or do, as it stands when it opens. It only leads to what the window has elsewhere, so nothing is changed that no other button changes.
struct Palette {
    struct Row: Identifiable {
        enum Kind: String { case need = "Needs you", place = "Place", agent = "Agent", repo = "Repo", action = "Action", skill = "Skill" }

        var kind: Kind
        var title: String
        /// Beside the title, and found by words too.
        var detail = ""
        var symbol: String
        /// What tells it from others of the same title.
        var mark = ""
        var act: () -> Void

        var id: String { "\(kind) \(title) \(mark)" }
    }

    var rows: [Row]

    /// The rows that have every word, those with it in their title first, and before them those whose title begins so. Without words all of them, in their order.
    func found(_ typed: String) -> [Row] {
        let words = typed.split(whereSeparator: \.isWhitespace).map(String.init)
        guard !words.isEmpty else { return rows }
        let whole = words.joined(separator: " ")
        func rank(_ row: Row) -> Int? {
            if Self.at(whole, in: row.title) == row.title.startIndex { return 0 }
            if words.allSatisfy({ Self.at($0, in: row.title) != nil }) { return 1 }
            return words.allSatisfy { Self.at($0, in: row.title) != nil || Self.at($0, in: row.detail) != nil } ? 2 : nil
        }
        let ranked = rows.compactMap { row in rank(row).map { (rank: $0, row: row) } }
        return (0...2).flatMap { rank in ranked.filter { $0.rank == rank }.map(\.row) }
    }

    private static func at(_ words: String, in text: String) -> String.Index? {
        text.range(of: words, options: [.caseInsensitive, .diacriticInsensitive], locale: .current)?.lowerBound
    }
}

extension Browser {
    /// Not under another sheet, and not while a change waits for an answer.
    var canFind: Bool {
        canNavigate && !isAdding && !isFinding && library.plan == nil && library.review == nil && library.consent == nil
    }

    func palette(_ settings: AppSettings) -> Palette {
        Palette(rows: needRows + placeRows + actionRows(settings) + library.skills.map { skill in
            let twin = library.twins(of: skill).isEmpty ? "" : skill.folder
            return .init(kind: .skill, title: skill.name, detail: twin.isEmpty ? skill.about : twin, symbol: "square.stack.3d.up", mark: skill.id) { self.open(skill.id) }
        })
    }

    private var needRows: [Palette.Row] {
        home.needs.map { item in
            let (title, detail) = switch item {
            case .change(let change): (change.words(library.name).title, change.state.title)
            case .need(let problems): (problems[0].say, problems.compactMap(\.name).prefix(3).joined(separator: ", "))
            case .advice, .room: ("", "")
            }
            // Its row on Home says all of it and has its buttons.
            return .init(kind: .need, title: title, detail: detail, symbol: "exclamationmark.triangle", mark: item.id) { (self.shelf, self.home.chosen) = (.home, item.id) }
        }
    }

    private var placeRows: [Palette.Row] {
        func place(_ title: String, _ symbol: String, _ shelf: Shelf) -> Palette.Row { .init(kind: .place, title: title, symbol: symbol) { self.shelf = shelf } }
        var rows = [place("Home", "house", .home), place("Skills", "square.stack.3d.up", .all), place("Sources", "shippingbox", .sources)]
        if activity.isOffered { rows.append(place("Activity", "calendar", .activity)) }
        if history.isOffered { rows.append(place("Changes", "clock.arrow.circlepath", .changes)) }
        rows += Want.choices.map { place($0.title, $0.symbol, .want($0)) }
        rows += library.agents.map { agent in .init(kind: .agent, title: agent.name, symbol: "apple.terminal", mark: agent.id) { self.openPage(of: agent.id) } }
        let repos = navigation.repos?.repos ?? []
        if library.repo != nil { rows.append(.init(kind: .repo, title: "Home folder", symbol: "house") { Task { await self.pick(nil) } }) }
        rows += repos.filter { $0.repo != library.repo }.map { row in .init(kind: .repo, title: row.folder, symbol: "folder", mark: row.repo) { Task { await self.pick(row.repo) } } }
        return rows
    }

    private func actionRows(_ settings: AppSettings) -> [Palette.Row] {
        func action(_ title: String, _ detail: String = "", _ symbol: String, if can: Bool = true, _ act: @escaping () -> Void) -> [Palette.Row] {
            can ? [.init(kind: .action, title: title, detail: detail, symbol: symbol, act: act)] : []
        }
        let skill = reading
        return action("Add Skills…", "from a repo, a folder, skills.sh or a text", "plus", if: library.canChange) { self.isAdding = true }
            + action("Open in Editor", skill?.name ?? "", "pencil", if: skill != nil) { skill.map(settings.open) }
            + action("Undo", "", "arrow.uturn.backward", if: library.canUndo) { self.undo() }
            + action("Redo", "", "arrow.uturn.forward", if: library.canRedo) { self.redo() }
            + action("Look Again", "at all skills and their uses", "arrow.clockwise") { Task { await self.lookAgain() } }
            + action("Manage Repos…", "", "folder.badge.gearshape") { self.navigation.managing = true }
            + action("Settings…", "agents, history, colors, editor", "gearshape") { self.setup.edit() }
            + action("Check for Updates…", "", "arrow.down.circle", if: settings.updates.isOffered && settings.updates.canLook) { settings.updates.look() }
            + action("Send Feedback…", "on GitHub", "bubble.left") { AppSettings.sendFeedback() }
    }
}
