import SwiftUI

struct MainWindow: View {
    let browser: Browser
    let settings: AppSettings
    /// What Cmd-K leads to, once its sheet is gone.
    @State private var goal: Palette.Row?

    var body: some View {
        @Bindable var browser = browser
        @Bindable var setup = browser.setup
        @Bindable var navigation = browser.navigation
        @Bindable var library = browser.library
        @Bindable var settings = settings
        VStack(spacing: 0) {
            if setup.isOpen {
                if let notice = setup.notice {
                    HStack {
                        Text(notice).frame(maxWidth: .infinity, alignment: .leading).textSelection(.enabled)
                        Button("Settings…") { setup.edit() }
                    }
                    .padding()
                    .onAppear { AccessibilityNotification.Announcement(notice).post() }
                }
                split
            } else {
                AgentChoices(browser: browser, settings: settings)
            }
            UpdateBar(updates: settings.updates)
        }
        .frame(minWidth: 860, minHeight: 480)
        .sheet(isPresented: $navigation.managing) { RepoSettings(browser: browser) }
        .sheet(isPresented: $browser.isFinding, onDismiss: { goal?.act(); goal = nil }) { FindAnything(palette: browser.palette(settings)) { goal = $0 } }
        .sheet(isPresented: $browser.isAdding) { AddSkills(browser: browser) }
        .sheet(item: $library.review) { change in ReviewSwitch(change: change, library: library) }
        .sheet(item: $library.plan) { plan in ReviewAct(plan: plan, browser: browser) }
        .alert("Change settings shared through Git?", isPresented: Binding { library.consent != nil } set: { _ in }) {
            Button("Cancel", role: .cancel) { library.refuse() }
            Button("Change Them") { library.allow() }
        } message: { Text(library.consent?.said ?? "") }
        .alert("Couldn’t open repo", isPresented: Binding { navigation.failure != nil } set: { if !$0 { navigation.failure = nil } }) {
            Button("OK") { navigation.failure = nil }
        } message: { Text(navigation.failure ?? "") }
        .alert("Couldn’t open the skill", isPresented: Binding { settings.problem != nil } set: { if !$0 { settings.problem = nil } }) {
            Button("OK") { settings.problem = nil }
        } message: { Text(settings.problem ?? "") }
        .sheet(isPresented: $setup.editing) {
            AgentChoices(browser: browser, settings: settings)
                .frame(width: 504, height: 560)
                .interactiveDismissDisabled(setup.busy)
        }
    }

    private struct RepoRead: Equatable { var moment: Library.Moment, counted: Date?, canMove: Bool }

    private var split: some View {
        NavigationSplitView {
            Sidebar(browser: browser)
                .navigationSplitViewColumnWidth(min: 190, ideal: 210, max: 280)
        } content: {
            Group {
                switch browser.shelf {
                case .home: HomeColumn(browser: browser)
                case .activity: ActivityColumn(browser: browser)
                case .sources: SourcesColumn(browser: browser)
                case .changes: ChangesColumn(browser: browser)
                default: SkillListColumn(browser: browser)
                }
            }
            .id(browser.library.repo)
            .safeAreaInset(edge: .bottom, spacing: 0) { Unseen(browser: browser) }
            .navigationSplitViewColumnWidth(min: 260, ideal: 330, max: 460)
        } detail: {
            Group {
                if browser.shelf == .home {
                    HomePage(browser: browser)
                } else if case .agent(let id) = browser.page, let agent = browser.library.agents.first(where: { $0.id == id }) {
                    AgentPage(agent: agent, browser: browser).id(id)
                } else if browser.shelf == .activity {
                    ActivityPage(browser: browser)
                } else if browser.shelf == .sources {
                    if let source = browser.sources.source { SourcePage(source: source, browser: browser) } else { Color("Page").ignoresSafeArea() }
                } else if browser.showsGrid {
                    SkillGrid(browser: browser)
                } else if !browser.picks.isEmpty {
                    PickedPage(skills: browser.picks, library: browser.library, history: browser.history)
                } else if let id = browser.chosen, let skill = browser.library.skill(id) {
                    SkillPage(skill: skill, library: browser.library, history: browser.history, navigation: browser.navigation, open: browser.open, copy: browser.copy,
                              edit: { settings.open(skill) })
                } else if browser.shelf == .changes, browser.change != nil {
                    ContentUnavailableView("No page for this change", systemImage: "clock.arrow.circlepath", description: Text("It was about no skill, or about one that is not here now."))
                } else if browser.library.hasList {
                    ContentUnavailableView("No skill chosen", systemImage: "square.stack.3d.up")
                } else {
                    Color("Page").ignoresSafeArea()
                }
            }
            .id(browser.library.repo)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color("Page"), ignoresSafeAreaEdges: .all)
            .toolbar {
                ToolbarItemGroup(placement: .navigation) {
                    Button("Back", systemImage: "chevron.left") { Task { await browser.travel(back: true) } }
                        .help("Back").disabled(!browser.canBack)
                    Button("Forward", systemImage: "chevron.right") { Task { await browser.travel(back: false) } }
                        .help("Forward").disabled(!browser.canForward)
                    RepoPicker(browser: browser)
                }
            }
        }
        .disabled(browser.library.moving)
        .onChange(of: browser.visit) { old, new in browser.navigation.remember(old, new) }
        .task(id: RepoRead(moment: browser.library.moment, counted: browser.activity.counted, canMove: browser.library.canMove)) {
            if browser.library.canMove { await browser.readRepos() }
        }
        .toolbarBackgroundVisibility(.hidden, for: .windowToolbar)
        // Nobody hears of a change while the Mac sleeps.
        .onReceive(NSWorkspace.shared.notificationCenter.publisher(for: NSWorkspace.didWakeNotification)) { _ in
            Task { await browser.library.look() }
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await browser.comeBack() }
        }
        // A look comes after a change that somebody else made, and when the person comes back.
        .onChange(of: browser.library.moment) { Task { await browser.reread() } }
        .onChange(of: browser.library.access) { old, _ in
            if old != nil { browser.agentsChanged() }
        }
        // The system may tell this on any thread.
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged).receive(on: RunLoop.main)) { _ in
            // Today is another day.
            Task { await browser.readAnew() }
        }
        .onChange(of: browser.shelf) { _, shelf in
            if shelf == .activity { Task { await browser.count() } }
        }
        .onChange(of: browser.page) { _, page in
            if page != nil { Task { await browser.readAnew() } }
        }
        // Also while they are not on screen, for the number in the sidebar.
        .task(id: browser.library.moment) { if browser.library.hasList { await browser.sources.read() } }
        // It waits for the agents that the person chose, and never holds up the list.
        .task(id: browser.library.hasList) { if browser.library.hasList { await browser.sources.keepLooking() } }
        .task {
            await browser.start()
            #if MEASURE
                await Measure.run(browser)
            #endif
        }
    }
}

/// What an undo or a redo did where the person did not look, and the way there.
private struct Unseen: View {
    let browser: Browser

    var body: some View {
        if let words = browser.library.unseen?.words {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(words).lineLimit(7).frame(maxWidth: .infinity, alignment: .leading)
                Button("Show") { browser.showUnseen() }.controlSize(.small)
                Button("Close", systemImage: "xmark") { browser.library.unseen = nil }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
                    .help("Close")
            }
            .font(.callout)
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(.quaternary.opacity(0.4), in: .rect(cornerRadius: 8))
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .background(Color("Page"))
            .onChange(of: words, initial: true) { AccessibilityNotification.Announcement(words).post() }
        }
    }
}
