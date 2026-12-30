import SwiftUI

struct MainWindow: View {
    let browser: Browser

    var body: some View {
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
        // New uses are made in another window, so they are counted when the person comes back from it.
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            if browser.page == nil { Task { await browser.recount() } }
            Task { await browser.reread(counting: true) }
        }
        // A look comes after a change that somebody else made.
        .onChange(of: browser.library.moment) { Task { await browser.reread() } }
        // The system may tell this on any thread.
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged).receive(on: RunLoop.main)) { _ in
            if browser.shelf == .activity { Task { await browser.recount(again: true) } }
            // Today is another day.
            Task { await browser.reread(counting: true) }
        }
        .onChange(of: browser.shelf) { _, shelf in
            if shelf == .activity { Task { await browser.recount() } }
        }
        .onChange(of: browser.page) { _, page in
            if page != nil { Task { await browser.home.read(counting: true) } }
        }
        .task {
            await browser.start()
            #if MEASURE
                await Measure.run(browser)
            #endif
        }
    }
}
