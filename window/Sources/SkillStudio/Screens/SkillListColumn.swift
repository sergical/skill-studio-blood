import SwiftUI

/// The search, the filters and the rows. Beside the grid, which has the rows, what was said about its chosen cell.
struct SkillListColumn: View {
    @Bindable var browser: Browser
    @FocusState private var focus: Part?
    @State private var hasFilters = false

    private enum Part { case filter, list }

    private var library: Library { browser.library }

    var body: some View {
        let shown = browser.shown
        // Two copies of one name look alike, so each tells its folder.
        let counts = Dictionary(shown.map { ($0.name, 1) }, uniquingKeysWith: +)
        Group {
            if browser.showsGrid {
                GridSide(browser: browser)
            } else {
                ScrollViewReader { scroll in
                    List(shown, selection: $browser.selection) { skill in
                        SkillRow(
                            skill: skill, shown: library.shown(skill.all, of: skill.id), loads: skill.each.map(library.loads), hasTwin: counts[skill.name] != 1,
                            used: browser.order.words(skill, by: browser.agent))
                            .listRowSeparator(.hidden)
                    }
                    .scrollContentBackground(.hidden)
                    .accessibilityLabel("Skills")
                    .focused($focus, equals: .list)
                    // Back from the grid.
                    .onAppear {
                        focus = .list
                        show(browser.chosen, scroll)
                    }
                    .onChange(of: browser.chosen) { _, chosen in
                        if focus == .filter { show(chosen, scroll) }
                    }
                    .onChange(of: browser.filters) { show(browser.chosen, scroll) }
                    .onChange(of: browser.order) { show(browser.shown.first?.id, scroll) }
                }
                .overlay { if shown.isEmpty { NoSkills(browser: browser) } }
            }
        }
        .background(Color("Page"))
        .safeAreaInset(edge: .top, spacing: 0) {
            VStack(spacing: 8) {
                HStack(spacing: 6) {
                    FilterField(words: $browser.filter)
                        .focused($focus, equals: .filter)
                        .onKeyPress(.downArrow) { step(1) }
                        .onKeyPress(.upArrow) { step(-1) }
                        .onKeyPress(.escape) { leaveFilter() }
                        .onSubmit { leave() }
                    if !browser.showsGrid {
                        Button("Filter and sort", systemImage: "line.3.horizontal.decrease.circle\(browser.filters.hasMore ? ".fill" : "")") { hasFilters = true }
                            .labelStyle(.iconOnly)
                            .buttonStyle(.borderless)
                            .imageScale(.large)
                            .help("Filter and sort")
                            .popover(isPresented: $hasFilters, arrowEdge: .bottom) {
                                Form {
                                    FilterPickers(browser: browser)
                                    SortPicker(browser: browser)
                                }
                                .padding(16)
                                .frame(width: 300)
                            }
                    }
                }
                if browser.filters.hasMore { FiltersOn(browser: browser) }
                if browser.filters.hasProblem, let trouble = browser.problemTrouble {
                    TroubleBar(words: "\(trouble.words)\(browser.problems == nil ? "" : " This is what was known before.")", browser: browser) { await browser.askProblems() }
                }
                if browser.order != .name || browser.filters.isUnused, let said = browser.activity.said { TroubleBar(words: said, browser: browser) { await browser.lookAgain() } }
                ListTrouble(browser: browser)
                let blocked = library.unread.filter(\.privacy)
                if let first = blocked.first {
                    TroubleBar(
                        words: "macOS keeps Skill Studio out of \(blocked.count == 1 ? first.place : "\(blocked.count) folders, such as \(first.place)"), so skills may be missing here. You can allow it in System Settings.",
                        browser: browser, blocked: first.path)
                }
                let closed = library.unread.filter { !$0.privacy }
                if !closed.isEmpty { UnreadBar(unread: closed, name: library.name) }
            }
            .padding(.horizontal, 12)
            .padding(.top, 6)
            .padding(.bottom, 6)
            .background(Color("Page"))
        }
        .navigationTitle(title)
        .navigationSubtitle(browser.tally(shown))
        .focusedSceneValue(\.isTyping, focus == .filter)
        .onChange(of: browser.filterCalls) { focus = .filter }
        .onChange(of: library.hasList, initial: true) { focus = .list }
        .toolbar {
            Button("Add Skills", systemImage: "plus") { browser.isAdding = true }
                .help("Add skills from a repo or a folder")
                .disabled(!library.canChange)
            if browser.shelf.agent == nil {
                Picker("Show skills as", selection: $browser.wantsGrid) {
                    Label("List", systemImage: "list.bullet").tag(false)
                    Label("Grid of skills by agents", systemImage: "tablecells").tag(true)
                }
                .pickerStyle(.segmented)
                .labelStyle(.iconOnly)
                .help("A list with the page of one skill, or a grid of all skills by agents")
            }
        }
    }

    /// Gives the keyboard to the rows, wherever they are.
    private func leave() {
        if browser.showsGrid { browser.callRows() } else { focus = .list }
    }

    /// Brings a row in sight, once the rows are those of now: before that it would go to where the row was. An optional is not the same ID to `scrollTo`.
    private func show(_ skill: Skill.ID?, _ scroll: ScrollViewProxy) {
        if let skill { Task { scroll.scrollTo(skill) } }
    }

    private var title: String {
        switch browser.shelf {
        case .all: "Skills"
        case .want(let want): want.title
        case .agent(let id): library.agents.first { $0.id == id }?.name ?? id
        case .home, .activity, .sources, .changes: ""
        }
    }

    private func step(_ by: Int) -> KeyPress.Result {
        browser.step(by)
        return .handled
    }

    /// The first Escape clears the words, the next one goes back to the list.
    private func leaveFilter() -> KeyPress.Result {
        if browser.filter.isEmpty { leave() } else { browser.filter = "" }
        return .handled
    }
}

private struct SkillRow: View {
    let skill: Skill
    let shown: Library.Shown
    /// For each agent. Nothing where that is not known.
    let loads: [Bool?]
    let hasTwin: Bool
    /// Its uses or its last use, when the rows are sorted by them.
    let used: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(skill.name).fontWeight(.medium).lineLimit(1)
                Spacer(minLength: 0)
                // Automatic is how almost every skill stands, so only the others are marked.
                if skill.header != nil {
                    Image(systemName: "exclamationmark.triangle.fill").font(.caption).foregroundStyle(.orange)
                        .accessibilityLabel("some agents cannot load it")
                }
                if let used { Text(used).font(.caption).monospacedDigit().foregroundStyle(.secondary) }
                if let mark { Text(mark.short).font(.caption).foregroundStyle(.secondary).accessibilityLabel(mark.full) }
            }
            Text(skill.about.isEmpty ? "No description" : skill.about).font(.callout).foregroundStyle(.secondary).lineLimit(1)
            if hasTwin { Text(skill.folder).font(.caption).foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle) }
        }
        .padding(.vertical, 3)
        .accessibilityElement(children: .combine)
    }

    private var mark: (short: String, full: String)? {
        switch shown {
        case .told(.automatic): nil
        case .told(.ask): ("Ask", "only when I ask")
        case .told(.off): ("Off", "off")
        case .told(.agentOnly): ("Agent", "only the agent may start it")
        case .told(nil) where !loads.contains { $0 != false }: ("Not loaded", "no agent loads it")
        case .told(nil) where !loads.contains(true) || skill.each.contains { $0.loads && $0.state == nil }: ("Not known", "not known for every agent")
        case .told(nil): ("Mixed", "differs by agent")
        case .unknown: ("Not known", "not known")
        }
    }
}

private struct FilterField: View {
    @Binding var words: String

    var body: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass").foregroundStyle(.secondary).accessibilityHidden(true)
            TextField("Filter skills", text: $words)
                .accessibilityLabel("Filter skills")
                .textFieldStyle(.plain)
            if !words.isEmpty {
                Button("Clear", systemImage: "xmark.circle.fill") { words = "" }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.horizontal, 8)
        .frame(height: 28)
        .background(.quaternary.opacity(0.6), in: .rect(cornerRadius: 7))
    }
}

/// Stands where skills will be: why there is no list, or that it is still read.
struct NoListYet: View {
    let browser: Browser
    /// The shell has not answered for a while.
    @State private var isShellSlow = false

    var body: some View {
        let library = browser.library
        if let trouble = library.trouble {
            ContentUnavailableView {
                Label("Your skills could not be read", systemImage: "exclamationmark.triangle")
            } description: {
                Text(trouble.words)
            } actions: {
                Button("Try Again") { Task { await browser.start() } }
            }
        } else {
            ProgressView(isShellSlow ? "Waiting for your shell, which knows where your agents keep their skills" : "Reading your skills")
                .multilineTextAlignment(.center)
                .padding()
                .task(id: library.isAskingShell) {
                    if library.isAskingShell { try? await Task.sleep(for: .seconds(2)) }
                    if !Task.isCancelled { isShellSlow = library.isAskingShell }
                }
        }
    }
}

/// Why the list is an old one, or not a whole one, but for places that could not be read.
struct ListTrouble: View {
    let browser: Browser

    var body: some View {
        let library = browser.library
        if library.isShellSilent {
            TroubleBar(
                words: library.isAskingShell
                    ? "Waiting for your shell…"
                    : "Your shell did not answer. These are the skills in the usual folders. If you moved the folder of an agent, a change would go to the wrong file, so nothing can be changed yet.",
                browser: browser)
        }
        if library.hasList {
            if let trouble = library.trouble, let read = library.read {
                TroubleBar(words: "\(trouble.words) This is the list from \(read.formatted(date: .omitted, time: .shortened)).", browser: browser)
            } else if let remark = library.remark {
                TroubleBar(words: remark, browser: browser)
            }
            if !library.isFollowing, library.trouble == nil {
                TroubleBar(words: "macOS does not tell Skill Studio of changes at the moment. What is changed elsewhere shows only after Try Again.", browser: browser)
            }
        }
    }
}

/// Says why the list is an old one, or not a whole one.
struct TroubleBar: View {
    let words: String
    let browser: Browser
    /// A place that macOS keeps closed.
    var blocked: String?
    /// What to try again, if not the look at the skills.
    var again: (() async -> Void)?
    @Environment(\.openURL) private var openURL

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.orange).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 8) {
                Text(words)
                    .font(.callout)
                    // Not `fixedSize`: measured at no width it asks for more height than the window has, and all of it slides up.
                    .lineLimit(7)
                    .frame(maxWidth: .infinity, alignment: .leading)
                HStack {
                    if let blocked { Button("Open System Settings") { openURL(Self.settings(for: blocked)) } }
                    Group {
                        Button("Try Again") { Task { if let again { await again() } else { await browser.start() } } }
                        if browser.library.isShellSilent { Button("Use the Usual Folders") { browser.library.useUsualFolders() } }
                    }
                    .disabled(browser.library.isLooking)
                }
                .controlSize(.small)
            }
        }
        .padding(10)
        .background(.orange.opacity(0.12), in: .rect(cornerRadius: 8))
    }
    /// The page where a person can let the app in: the one for the three folders and for other disks, or that for all the rest.
    static func settings(for path: String) -> URL {
        let own = [URL.desktopDirectory, .documentsDirectory, .downloadsDirectory].map(\.path) + ["/Volumes"]
        let page = own.contains { path == $0 || path.hasPrefix($0 + "/") } ? "FilesAndFolders" : "AllFiles"
        return URL(string: "x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_\(page)")!
    }
}

/// Names the places whose skills are missing from the list, or shown as last seen.
private struct UnreadBar: View {
    let unread: [SkillList.Unread]
    let name: (Agent.ID) -> String

    var body: some View {
        DisclosureGroup {
            ForEach(unread, id: \.path) { one in
                Text("\(one.place): \(one.why)\(one.agents.isEmpty ? "" : " For \(one.agents.map(name).formatted(.list(type: .and))).")")
                    .foregroundStyle(.secondary)
                    .textSelection(.enabled)
                    .lineLimit(4)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        } label: {
            Text(unread.count == 1 ? "1 place could not be read" : "\(unread.count) places could not be read")
        }
        .font(.callout)
        .padding(.horizontal, 10)
        .padding(.vertical, 6)
        .background(.quaternary.opacity(0.4), in: .rect(cornerRadius: 8))
    }
}
