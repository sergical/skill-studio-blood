import SwiftUI

/// Every filter and the order, as a form beside the search and as menus in the menu bar.
struct FilterPickers: View {
    @Bindable var browser: Browser

    var body: some View {
        let library = browser.library
        let sources = Set(library.skills.flatMap { $0.record?.sources ?? [] }).sorted()
        let repos = Set(library.skills.compactMap(\.repo)).sorted()
        if browser.shelf.want == nil {
            Picker("State", selection: $browser.filters.want) {
                Text("Any").tag(Want?.none)
                Divider()
                ForEach(Want.choices + [.agentOnly], id: \.self) { Text($0.title).tag(Want?.some($0)) }
            }
        }
        if browser.shelf.agent == nil {
            Picker("Agent", selection: $browser.filters.agent) {
                Text("Any").tag(Agent.ID?.none)
                Divider()
                ForEach(library.agents) { Text($0.name).tag(Agent.ID?.some($0.id)) }
            }
        }
        Picker("Source", selection: $browser.filters.source) {
            Text("Any").tag(Filters.Source?.none)
            Divider()
            Text("Made by hand").tag(Filters.Source?.some(.byHand))
            ForEach(sources, id: \.self) { Text($0).tag(Filters.Source?.some(.named($0))) }
        }
        // Without a skill of a repo there is nothing to tell apart.
        if !repos.isEmpty {
            Picker("Repo", selection: $browser.filters.folder) {
                Text("Any").tag(Filters.Folder?.none)
                Divider()
                Text("The whole Mac").tag(Filters.Folder?.some(.wholeMac))
                ForEach(repos, id: \.self) { Text(($0 as NSString).lastPathComponent).tag(Filters.Folder?.some(.repo($0))) }
            }
        }
        Toggle("Not used in 30 days", isOn: $browser.filters.isUnused).disabled(library.historyAgents.isEmpty)
        Toggle("With a problem", isOn: $browser.filters.hasProblem)
    }
}

struct SortPicker: View {
    @Bindable var browser: Browser

    var body: some View {
        Picker("Sort by", selection: $browser.order) { ForEach(Order.allCases, id: \.self) { Text($0.title) } }
    }
}

/// The filters that are on, and one press that clears them.
struct FiltersOn: View {
    let browser: Browser

    var body: some View {
        let (words, leftOut) = (browser.filters.told(browser.library.name).joined(separator: ", "), browser.leftOut)
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Only: \(words)").lineLimit(3)
                if leftOut > 0 { Text(Self.words(leftOut)).font(.caption).foregroundStyle(.secondary) }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            Button("Clear") { browser.filters = Filters() }.controlSize(.small).accessibilityLabel("Clear all filters")
        }
        .font(.callout)
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(.quaternary.opacity(0.4), in: .rect(cornerRadius: 8))
    }

    static func words(_ leftOut: Int) -> String { "\(leftOut.formatted()) left out, as it is not known whether \(leftOut == 1 ? "it was" : "they were") used" }
}

/// Why no skill is shown, in the list and in the grid.
struct NoSkills: View {
    let browser: Browser

    var body: some View {
        let library = browser.library
        if !library.hasList {
            NoListYet(browser: browser)
        } else if case .want = browser.shelf, library.knowsNothing {
            ContentUnavailableView("Not known at the moment", systemImage: "questionmark")
        } else if browser.filters.hasProblem, browser.problems == nil {
            // A bar over the rows, or beside the grid, says why.
            if browser.problemTrouble != nil {
                ContentUnavailableView("Problems could not be looked for", systemImage: "exclamationmark.triangle")
            } else {
                ProgressView("Looking for problems")
            }
        } else if browser.filters.isOn {
            ContentUnavailableView {
                Label("No skill has all of this", systemImage: "line.3.horizontal.decrease.circle")
            } description: {
                Text(why)
            } actions: {
                Button("Clear Filters") { browser.filters = Filters() }
            }
        } else {
            ContentUnavailableView(browser.isShort(browser.shelf) ? "No skills here that could be read" : "No skills here", systemImage: "square.stack.3d.up")
        }
    }

    private var why: String {
        let asked = (browser.filter.isEmpty ? [] : ["“\(browser.filter)”"]) + browser.filters.told(browser.library.name)
        let leftOut = browser.leftOut
        return asked.joined(separator: ", ") + "." + (leftOut > 0 ? " \(FiltersOn.words(leftOut))." : "")
    }
}
