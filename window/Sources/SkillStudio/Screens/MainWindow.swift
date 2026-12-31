import SwiftUI

struct MainWindow: View {
    let browser: Browser
    let updates: Updates

    var body: some View {
        VStack(spacing: 0) {
            split
            UpdateBar(updates: updates)
        }
    }

    private var split: some View {
        NavigationSplitView {
            Sidebar(browser: browser)
                .navigationSplitViewColumnWidth(min: 190, ideal: 210, max: 280)
        } content: {
            Group {
                switch browser.shelf {
                case .home: HomeColumn(browser: browser)
                case .activity: ActivityColumn(browser: browser)
                case .changes: ChangesColumn(browser: browser)
                default: SkillListColumn(browser: browser)
                }
            }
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
                } else if browser.showsGrid {
                    SkillGrid(browser: browser)
                } else if let id = browser.chosen, let skill = browser.library.skill(id) {
                    SkillPage(skill: skill, library: browser.library, history: browser.history, open: browser.open, copy: browser.copy)
                } else if browser.shelf == .changes, browser.change != nil {
                    ContentUnavailableView("No page for this change", systemImage: "clock.arrow.circlepath", description: Text("It was about no skill, or about one that is not here now."))
                } else if browser.library.hasList {
                    ContentUnavailableView("No skill chosen", systemImage: "square.stack.3d.up")
                } else {
                    Color("Page").ignoresSafeArea()
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color("Page"), ignoresSafeAreaEdges: .all)
            .toolbar {
                // It stays while nothing is chosen, so that the title beside it does not jump.
                if case .agent = browser.shelf {
                    ToolbarItem(placement: .navigation) {
                        let words = "Back\(browser.wayBack.map { " to \($0.name)" } ?? "")"
                        Button(words, systemImage: "chevron.left") { browser.goBack() }.help(words).disabled(browser.wayBack == nil)
                    }
                }
            }
        }
        .toolbarBackgroundVisibility(.hidden, for: .windowToolbar)
        .frame(minWidth: 860, minHeight: 480)
        // Nobody hears of a change while the Mac sleeps.
        .onReceive(NSWorkspace.shared.notificationCenter.publisher(for: NSWorkspace.didWakeNotification)) { _ in
            Task { await browser.library.look() }
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            Task { await browser.comeBack() }
        }
        // A look comes after a change that somebody else made, and when the person comes back.
        .onChange(of: browser.library.moment) { Task { await browser.reread() } }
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
